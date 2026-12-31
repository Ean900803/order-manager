"""訂單控制器。[SD 3.2.1 建立訂單] [SD 3.2.2 完成訂單] [SD 3.2.8 查詢訂單]"""

from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from itertools import zip_longest
from typing import Any, NamedTuple

from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import Page, get_or_404, lock_or_404, paginate
from app.core.validation import BusinessError, FormReader
from app.customer.models import Customer
from app.inventory.controller import InventoryController
from app.inventory.models import Inventory
from app.order.enums import OrderStatus
from app.order.models import Order, OrderLine
from app.product.models import Product
from app.stock_entry.controller import StockEntryController
from app.system_user.models import SystemUser

MAX_LINES = 100


class OrderRow(NamedTuple):
    order: Order
    customer: Customer
    total: Decimal


def read_line_rows(form: Any) -> list[dict[str, str]]:
    """把明細的同名欄位（product_id、quantity、discount_percent）組回一列一筆。"""
    columns = ("product_id", "quantity", "discount_percent")
    values = zip_longest(*(form.getlist(column) for column in columns), fillvalue="")
    return [dict(zip(columns, row, strict=True)) for row in values]


class OrderController:
    def __init__(self, session: Session):
        self.session = session

    def search(self, keyword: str, status: str, page: int) -> Page:
        statement = (
            select(Order)
            .join(Order.customer)
            .options(joinedload(Order.customer), selectinload(Order.details))
            .order_by(Order.order_date.desc(), Order.o_id.desc())
        )
        if keyword:
            statement = statement.where(
                or_(
                    Customer.name.contains(keyword, autoescape=True),
                    cast(Order.o_id, String).contains(keyword, autoescape=True),
                )
            )
        if status in list(OrderStatus):
            statement = statement.where(Order.status == OrderStatus(status))
        result = paginate(self.session, statement, page)

        # Step 5-14：getOrderInfo() -> getCustomerInfo() -> calculateTotal()
        result.items = [
            OrderRow(
                order=order.get_order_info(),
                customer=order.customer.get_customer_info(),
                total=order.calculate_total(),
            )
            for order in result.items
        ]
        return result

    def get(self, o_id: int) -> Order:
        return get_or_404(self.session, Order, o_id).get_order_info()

    def list_customers(self) -> Sequence[Customer]:
        return self.session.scalars(select(Customer).order_by(Customer.name)).all()

    def create(self, form: Any, operator: SystemUser) -> Order:
        # Step 5：驗證訂單
        customer, order_date, lines = self._validate(form)

        # Step 6-10：createOrder() -> createOrderDetail() -> 儲存訂單
        order = Order.create_order(
            customer=customer,
            created_by=operator,
            order_date=order_date,
            lines=lines,
        )
        self.session.add(order)
        self.session.commit()
        return order

    def update(self, o_id: int, form: Any) -> Order:
        order = lock_or_404(self.session, Order, o_id)
        customer, order_date, lines = self._validate(form)
        order.update_order(
            customer=customer,
            order_date=order_date,
            removed_detail_ids={
                int(value) for value in form.getlist("removed_detail_ids") if value.isdecimal()
            },
            new_lines=lines,
        )
        self.session.commit()
        return order

    def delete(self, o_id: int) -> None:
        order = lock_or_404(self.session, Order, o_id)
        order.delete_order()
        self.session.delete(order)
        self.session.commit()

    def change_status(self, o_id: int, status: str) -> list[Inventory]:
        """[SD 3.2.2 循序圖 Step 10-15] 回傳扣減後變成負數的庫存，供畫面顯示警示。"""
        if status not in list(OrderStatus):
            raise BusinessError("請選擇訂單狀態。")

        # Step 11-12：鎖定訂單後才檢查狀態，兩人同時按完成也只會扣一次庫存
        order = lock_or_404(self.session, Order, o_id)
        order.change_order_status(OrderStatus(status))

        # Step 13-14：狀態為已完成時，依訂單明細逐項扣減庫存
        # [SD 2.3.2 活動圖] 庫存不足只警示、不阻擋，原專案也是扣成負庫存
        shortages: dict[int, Inventory] = {}
        if order.status is OrderStatus.COMPLETED:
            inventory_controller = InventoryController(self.session)
            # 固定依商品編號順序鎖定，避免兩張訂單互相等待
            for detail in sorted(order.details, key=lambda detail: detail.product_id):
                inventory = inventory_controller.deduct(detail.product, detail.quantity)
                if inventory.get_available_quantity() < 0:
                    shortages[detail.product_id] = inventory

        # 訂單狀態與庫存在同一個交易儲存，任一步失敗就全部復原
        self.session.commit()
        return list(shortages.values())

    def find_shortages(self, order: Order) -> list[tuple[Product, int]]:
        """沿用原專案：建立或修改訂單後，提醒目前庫存不夠出貨的商品與缺少數量。"""
        needed: Counter[Product] = Counter()
        for detail in order.details:
            needed[detail.product] += detail.quantity

        shortages = []
        for product, quantity in needed.items():
            available = product.inventory.get_available_quantity() if product.inventory else 0
            if quantity > available:
                shortages.append((product, quantity - available))
        return shortages

    def _validate(self, form: Any) -> tuple[Customer, datetime, list[OrderLine]]:
        reader = FormReader(form)
        order_date = reader.date_time("order_date", "訂單日期")
        customer = self.session.get(Customer, reader.record_id("customer_id", "客戶"))
        if customer is None:
            reader.errors["customer_id"] = "請選擇客戶"

        rows = read_line_rows(form)
        if len(rows) > MAX_LINES:
            raise BusinessError(f"一次最多新增 {MAX_LINES} 筆明細。")

        lines = []
        for number, row in enumerate(rows, start=1):
            line_reader = FormReader(row)
            quantity = line_reader.integer("quantity", "數量")
            discount = line_reader.decimal("discount_percent", "折扣", maximum=Decimal("100"))
            product = self.session.get(Product, line_reader.record_id("product_id", "商品"))
            if product is None or product.deactivated_at:
                line_reader.errors["product_id"] = "請選擇商品"

            if line_reader.errors:
                message = "、".join(line_reader.errors.values())
                reader.errors[f"line_{number}"] = f"第 {number} 列：{message}"
                continue

            # 售價與成本由後端帶入成交當下的值，不接受表單傳入
            lines.append(
                OrderLine(
                    product=product,
                    quantity=quantity,
                    unit_price=product.get_product_pricing(product.unit),
                    unit_cost=StockEntryController(self.session).get_latest_unit_cost(product),
                    discount_rate=discount / 100,
                )
            )

        reader.raise_if_invalid()
        return customer, order_date, lines
