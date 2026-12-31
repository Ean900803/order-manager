"""進貨、庫存、訂單。[SD 3.2.1] [SD 3.2.2] [SD 3.2.3] [SD 3.2.8] [SD 3.2.9]"""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from app.models import Customer, Inventory, Order, OrderDetail, Product, StockEntry, Unit
from app.order.enums import OrderStatus


@pytest.fixture
def client(login):
    return login("sales")


@pytest.fixture
def restock(client, product):
    def _restock(quantity, unit_cost="10"):
        form = {
            "product_id": product.p_id,
            "quantity": quantity,
            "unit_cost": unit_cost,
            "restocked_date": "2026-01-01",
        }
        return client.post("/stock-entries/new", data=form)

    return _restock


@pytest.fixture
def create_order(client, session, product, customer):
    """建立訂單；lines 為 (數量, 折扣百分比) 清單，商品皆為 product。"""

    def _create_order(*lines) -> Order:
        form = {
            "customer_id": customer.cust_id,
            "order_date": "2026-01-02T10:00",
            "product_id": [product.p_id] * len(lines),
            "quantity": [quantity for quantity, _ in lines],
            "discount_percent": [discount for _, discount in lines],
        }
        response = client.post("/orders/new", data=form)
        assert response.status_code == 303
        return session.get(Order, int(response.headers["location"].split("/")[-1]))

    return _create_order


def change_status(client, session, order, status):
    client.post(f"/orders/{order.o_id}/status", data={"status": status})
    session.expire_all()
    return client.get(f"/orders/{order.o_id}").text


def test_first_restock_creates_inventory_then_accumulates(session, restock, product):
    assert restock(10, "12.5").status_code == 303
    inventory = session.query(Inventory).one()
    assert (inventory.quantity, inventory.unit) == (10, product.unit)

    restock(5)
    session.expire_all()
    assert session.query(Inventory).one().get_available_quantity() == 15

    first, second = inventory.stock_entries
    assert first.calculate_total_cost() == Decimal("125.00")
    assert second.get_remaining_quantity() == 5
    assert first.restocked_by.username == "sales"


def test_invalid_restock_is_rejected(session, client):
    form = {"product_id": "", "quantity": "0", "unit_cost": "-1", "restocked_date": "昨天"}
    response = client.post("/stock-entries/new", data=form)
    assert response.status_code == 422
    for message in ["請選擇商品", "進貨數量需為", "單位成本需為", "請填寫正確的進貨日期"]:
        assert message in response.text
    assert session.query(StockEntry).count() == 0


def test_order_keeps_deal_price_cost_and_total(session, client, restock, product, create_order):
    restock(100, "10")
    restock(100, "11.25")
    order = create_order((3, "0"), (1, "12.35"))

    # 之後調整售價不影響已成立的訂單
    product.price = Decimal("99")
    session.commit()

    first, second = order.details
    assert first.unit_price == Decimal("25.50")
    assert first.unit_cost == Decimal("11.25")
    assert first.calculate_subtotal() == Decimal("76.50")
    assert second.discount_rate == Decimal("0.1235")
    assert second.calculate_subtotal() == Decimal("22.35")  # 25.50 x 0.8765 = 22.35075
    assert order.calculate_total() == Decimal("98.85")
    assert "$98.85" in client.get(f"/orders/{order.o_id}").text


def test_subtotal_rounds_half_up():
    detail = OrderDetail(quantity=1, unit_price=Decimal("0.05"), discount_rate=Decimal("0.5"))
    assert detail.calculate_subtotal() == Decimal("0.03")


def test_order_requires_customer_and_details(session, client, product, customer):
    empty = client.post("/orders/new", data={"customer_id": "", "order_date": ""})
    assert empty.status_code == 422
    assert "請選擇客戶" in empty.text
    assert "請填寫正確的訂單日期" in empty.text

    form = {"customer_id": customer.cust_id, "order_date": "2026-01-02T10:00"}
    assert "至少需要一筆明細" in client.post("/orders/new", data=form).text

    line = {"product_id": product.p_id, "quantity": "0", "discount_percent": "101"}
    assert "第 1 列" in client.post("/orders/new", data={**form, **line}).text
    assert session.query(Order).count() == 0


def test_complete_order_deducts_stock_once(session, client, restock, create_order):
    restock(4)
    restock(10)
    order = create_order((3, "0"), (2, "0"))

    page = change_status(client, session, order, "completed")
    assert "訂單狀態更新成功" in page
    assert "庫存不足" not in page
    assert order.status is OrderStatus.COMPLETED
    inventory = session.query(Inventory).one()
    assert inventory.quantity == 9
    assert [entry.remaining_quantity for entry in inventory.stock_entries] == [0, 9]

    # 已完成的訂單不能再變更，也不會重複扣庫存
    for status in ["completed", "pending", "cancelled"]:
        assert "不能再變更狀態" in change_status(client, session, order, status)
    assert session.query(Inventory).one().quantity == 9
    client.post(f"/orders/{order.o_id}/delete")
    assert session.query(Order).count() == 1


def test_concurrent_completion_deducts_once(session, login, restock, create_order):
    restock(10)
    order = create_order((3, "0"))
    url = f"/orders/{order.o_id}/status"
    session.commit()

    clients = [login("sales") for _ in range(4)]
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda c: c.post(url, data={"status": "completed"}), clients))
    session.expire_all()
    assert session.query(Inventory).one().quantity == 7


def test_other_statuses_do_not_deduct_stock(session, client, restock, create_order):
    restock(10)
    order = create_order((3, "0"))
    change_status(client, session, order, "confirmed")
    change_status(client, session, order, "cancelled")
    assert order.status is OrderStatus.CANCELLED
    assert session.query(Inventory).one().quantity == 10


def test_shortage_completes_with_warning_and_restock_covers_it(
    session, client, restock, create_order
):
    """[SD 2.3.2 活動圖] 庫存不足：顯示警示，訂單仍更新成功。"""
    restock(2)
    order = create_order((5, "0"))
    assert "庫存不足提醒" in client.get("/orders").text  # 建立時先提醒，但仍可建立

    page = change_status(client, session, order, "completed")
    assert "庫存不足警示" in page
    assert "訂單狀態更新成功" in page
    assert session.query(Inventory).one().quantity == -3

    # 補貨先補足缺口，該批剩餘數量與總庫存一致
    restock(10)
    session.expire_all()
    inventory = session.query(Inventory).one()
    assert inventory.quantity == 7
    assert [entry.remaining_quantity for entry in inventory.stock_entries] == [0, 7]


def test_complete_order_for_product_never_restocked(session, client, create_order):
    order = create_order((2, "0"))
    assert order.details[0].unit_cost == Decimal("0.00")
    assert "庫存不足警示" in change_status(client, session, order, "completed")
    assert session.query(Inventory).one().quantity == -2


def test_failed_deduction_rolls_back_status(session, client, restock, create_order, monkeypatch):
    restock(10)
    order = create_order((3, "0"))

    def fail(*_args):
        raise RuntimeError("扣庫存失敗")

    monkeypatch.setattr(Inventory, "decrease_stock", fail)
    with pytest.raises(RuntimeError):
        client.post(f"/orders/{order.o_id}/status", data={"status": "completed"})
    session.expire_all()
    assert order.status is OrderStatus.PENDING


def test_update_order_replaces_details(session, client, create_order, customer, product):
    order = create_order((1, "0"))
    url = f"/orders/{order.o_id}/edit"
    form = {
        "customer_id": customer.cust_id,
        "order_date": "2026-01-03T10:00",
        "removed_detail_ids": order.details[0].order_detail_id,
    }
    assert client.get(url).status_code == 200
    assert "至少需要一筆明細" in client.post(url, data=form).text

    line = {"product_id": product.p_id, "quantity": "4", "discount_percent": "0"}
    assert client.post(url, data={**form, **line}).status_code == 303
    session.expire_all()
    assert [detail.quantity for detail in order.details] == [4]
    assert session.query(OrderDetail).count() == 1


def test_references_block_changes(session, client, create_order, customer, product):
    create_order((1, "0"))
    client.post(f"/customers/{customer.cust_id}/delete")
    assert session.query(Customer).count() == 1

    box = Unit.create_unit("箱")
    session.add(box)
    session.commit()
    form = {
        "name": product.name,
        "category_id": product.category_id,
        "unit_id": box.u_id,
        "price": "1",
    }
    response = client.post(f"/products/{product.p_id}/edit", data=form)
    assert "不能更換單位" in response.text
    session.expire_all()
    assert session.query(Product).one().unit.name == "瓶"


def test_search_orders(client, create_order):
    order = create_order((2, "0"))
    link = f"/orders/{order.o_id}"
    for query in ["", "?q=測試商行", f"?q={order.o_id}", "?status=pending"]:
        page = client.get(f"/orders{query}").text
        assert link in page
        assert "$51.00" in page
    for query in ["?q=不存在", "?q=%25", "?status=completed"]:
        assert "查無符合條件的訂單" in client.get(f"/orders{query}").text


def test_search_inventory(client, restock, product):
    assert "無庫存" in client.get("/inventory?q=綠").text
    restock(8)
    assert '<td class="fw-semibold">8</td>' in client.get("/inventory?q=綠茶").text
    assert "查無此商品" in client.get("/inventory?q=不存在").text
