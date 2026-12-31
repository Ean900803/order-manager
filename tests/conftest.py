import os
import tempfile
from decimal import Decimal

# 必須在匯入 app 之前設定，避免動到開發用資料庫
os.environ["SECRET_KEY"] = "test-secret"
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["SESSION_HTTPS_ONLY"] = "False"

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, SessionLocal, engine
from app.main import app
from app.models import Category, Customer, Product, SystemUser, Unit
from app.system_user.enums import Role

PASSWORD = "password123"


@pytest.fixture
def session():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        for role in Role:
            session.add(
                SystemUser.create_employee(
                    username=role.value,
                    password=PASSWORD,
                    name=f"測試{role.label}",
                    phone="0900000000",
                    address="",
                    role=role,
                )
            )
        session.commit()
        yield session


@pytest.fixture
def login(session):
    """login("sales") 回傳已登入該帳號的瀏覽器，不自動跟隨重新導向。"""

    def _login(username: str) -> TestClient:
        client = TestClient(app, follow_redirects=False)
        response = client.post("/login", data={"username": username, "password": PASSWORD})
        assert response.status_code == 303
        return client

    return _login


@pytest.fixture
def product(session) -> Product:
    unit = Unit.create_unit("瓶")
    category = Category.create_category("飲料")
    product = Product.create_product(
        name="綠茶",
        description="",
        price=Decimal("25.50"),
        note="",
        category=category,
        unit=unit,
    )
    session.add(product)
    session.commit()
    return product


@pytest.fixture
def customer(session) -> Customer:
    sales = session.query(SystemUser).filter_by(username="sales").one()
    customer = Customer.create_customer("測試商行", "0200000000", "", "", created_by=sales)
    session.add(customer)
    session.commit()
    return customer
