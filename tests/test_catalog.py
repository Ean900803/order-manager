"""分類、單位、商品、客戶。[SD 3.2.4] [SD 3.2.5] [SD 3.2.10] [SD 3.2.11]"""

from decimal import Decimal

import pytest

from app.core.validation import BusinessError
from app.models import Category, Customer, Order, Product, Unit


def test_create_category_unit_and_product(session, login):
    client = login("sales")
    assert client.post("/categories/new", data={"name": "飲料"}).status_code == 303
    # 新增商品頁的彈窗：不離開頁面即可新增 [SD 2.3.4]
    unit = client.post("/units/quick", data={"name": "瓶"}).json()
    assert unit["name"] == "瓶"

    category = session.query(Category).one()
    form = {
        "name": "綠茶",
        "category_id": category.cat_id,
        "unit_id": unit["id"],
        "price": "25.5",
        "description": "",
        "note": "",
    }
    assert client.post("/products/new", data=form).status_code == 303
    product = session.query(Product).one()
    assert product.price == Decimal("25.50")
    assert product.category is category
    assert "綠茶" in client.get("/products?q=飲料").text


@pytest.mark.parametrize("price", ["", "-1", "abc", "NaN", "1.234", "1e30"])
def test_invalid_product_keeps_input_and_shows_errors(session, login, price):
    response = login("sales").post("/products/new", data={"name": "保留我", "price": price})
    assert response.status_code == 422
    assert "保留我" in response.text
    for message in ["請選擇分類", "請選擇單位", "售價需為"]:
        assert message in response.text


def test_blank_or_duplicate_names_are_rejected(login, product):
    client = login("sales")
    assert "請填寫分類名稱" in client.post("/categories/new", data={"name": " "}).text
    duplicated = client.post("/units/quick", data={"name": "瓶"})
    assert duplicated.status_code == 422
    assert duplicated.json() == {"error": "此單位已存在"}


def test_deactivated_items_cannot_be_selected(session, login, product, customer):
    client = login("sales")
    category_option = f'value="{product.category_id}"'
    product_option = f'value="{product.p_id}"'

    client.post(f"/categories/{product.category_id}/deactivate")
    assert category_option not in client.get("/products/new").text.split('name="unit_id"')[0]
    client.post(f"/categories/{product.category_id}/reactivate")
    assert category_option in client.get("/products/new").text.split('name="unit_id"')[0]

    client.post(f"/products/{product.p_id}/deactivate")
    assert product_option not in client.get("/stock-entries/new").text
    order_form = {
        "customer_id": customer.cust_id,
        "order_date": "2026-01-01T10:00",
        "product_id": product.p_id,
        "quantity": "1",
        "discount_percent": "0",
    }
    assert client.post("/orders/new", data=order_form).status_code == 422
    client.post(f"/products/{product.p_id}/reactivate")
    assert client.post("/orders/new", data=order_form).status_code == 303
    assert session.query(Order).count() == 1


def test_product_pricing_checks_unit(product):
    assert product.get_product_pricing(product.unit) == Decimal("25.50")
    with pytest.raises(BusinessError):
        product.get_product_pricing(Unit.create_unit("箱"))


def test_unit_in_use_cannot_be_deleted(session, login, product):
    client = login("sales")
    client.post(f"/units/{product.unit_id}/delete")
    assert "無法刪除" in client.get("/units").text
    assert session.query(Unit).count() == 1


def test_customer_create_update_delete(session, login):
    client = login("supervisor")
    assert "請填寫客戶名稱" in client.post("/customers/new", data={"name": ""}).text

    form = {"name": "甲商行", "phone": "0200000000", "address": "", "note": ""}
    assert client.post("/customers/new", data=form).status_code == 303
    customer = session.query(Customer).one()
    assert customer.created_by.username == "supervisor"

    client.post(f"/customers/{customer.cust_id}/edit", data={**form, "name": "乙商行"})
    session.refresh(customer)
    assert customer.name == "乙商行"

    client.post(f"/customers/{customer.cust_id}/delete")
    assert session.query(Customer).count() == 0
