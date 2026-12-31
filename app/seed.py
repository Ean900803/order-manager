"""建立資料表並匯入展示資料：python -m app.seed [--reset]

商品、單位、分類、進貨資料取自原 order-manager 的 seed_csv；進貨與訂單都透過控制器建立，
因此庫存、成交價與成本的計算和實際操作相同。
"""

import csv
import sys
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.database import Base, SessionLocal, engine, local_now
from app.models import Category, Customer, Product, SystemUser, Unit
from app.order.controller import OrderController
from app.order.enums import OrderStatus
from app.stock_entry.controller import StockEntryController
from app.system_user.enums import Role

SEED_DIR = Path(__file__).parent.parent / "seed_csv"

# 四種職位各一組，僅供本機展示
DEMO_USERS = [
    ("admin", "admin12345", "展示管理員", Role.ADMINISTRATOR),
    ("supervisor", "supervisor12345", "展示主管", Role.SUPERVISOR),
    ("sales", "sales12345", "展示業務", Role.SALES),
    ("employee", "employee12345", "展示員工", Role.EMPLOYEE),
]


def read_csv(name: str) -> list[dict[str, str]]:
    with (SEED_DIR / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def seed(session: Session) -> None:
    users = {
        username: SystemUser.create_employee(
            username=username,
            password=password,
            name=name,
            phone="0900000000",
            address="",
            role=role,
        )
        for username, password, name, role in DEMO_USERS
    }
    units = {row["name"]: Unit.create_unit(row["name"]) for row in read_csv("units.csv")}
    categories = {
        row["name"]: Category.create_category(row["name"]) for row in read_csv("categories.csv")
    }
    products = {
        row["name"]: Product.create_product(
            name=row["name"],
            description="",
            price=Decimal(row["price"]),
            note="",
            category=categories[row["category"]],
            unit=units[row["unit"]],
        )
        for row in read_csv("products.csv")
    }
    customers = [
        Customer.create_customer(**row, created_by=users["sales"])
        for row in read_csv("customers.csv")
    ]
    for records in (users.values(), products.values(), units.values(), categories.values()):
        session.add_all(records)
    session.add_all(customers)
    session.commit()

    today = local_now().date().isoformat()
    for row in read_csv("stock_entries.csv"):
        form = {
            "product_id": str(products[row["product"]].p_id),
            "quantity": row["quantity"],
            "unit_cost": row["unit_cost"],
            "restocked_date": today,
        }
        StockEntryController(session).create(form, operator=users["supervisor"])

    # 四種狀態的訂單各一張
    for index, status in enumerate(OrderStatus):
        lines = [("可樂", "10", "0"), ("雪碧", str(index + 1), "10")]
        form = FormData(
            [
                ("customer_id", str(customers[index].cust_id)),
                ("order_date", local_now().isoformat()),
                *(("product_id", str(products[name].p_id)) for name, _, _ in lines),
                *(("quantity", quantity) for _, quantity, _ in lines),
                *(("discount_percent", discount) for _, _, discount in lines),
            ]
        )
        order = OrderController(session).create(form, operator=users["employee"])
        OrderController(session).change_status(order.o_id, status.value)


def main() -> None:
    if "--reset" in sys.argv:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with SessionLocal() as session:
        if session.scalar(select(SystemUser).limit(1)):
            print("資料庫已有資料，略過匯入。要清空重建請加上 --reset。")
            return
        seed(session)
    print("展示資料建立完成，帳號請見 README。")


if __name__ == "__main__":
    main()
