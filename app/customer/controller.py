"""客戶控制器。[SD 3.2.5 循序圖 - 客戶資料]"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import Page, get_or_404, paginate
from app.core.validation import FormReader
from app.customer.models import Customer
from app.system_user.models import SystemUser


class CustomerController:
    def __init__(self, session: Session):
        self.session = session

    def search(self, keyword: str, page: int) -> Page:
        statement = select(Customer).order_by(Customer.cust_id)
        if keyword:
            statement = statement.where(
                or_(
                    Customer.name.contains(keyword, autoescape=True),
                    Customer.phone.contains(keyword, autoescape=True),
                )
            )
        return paginate(self.session, statement, page)

    def get(self, cust_id: int) -> Customer:
        return get_or_404(self.session, Customer, cust_id).get_customer_info()

    def create(self, form: Mapping[str, Any], operator: SystemUser) -> Customer:
        # Step 5-8：驗證 -> createCustomer() -> 儲存
        data = self._validate(form)
        customer = Customer.create_customer(**data, created_by=operator)
        self.session.add(customer)
        self.session.commit()
        return customer

    def update(self, cust_id: int, form: Mapping[str, Any]) -> None:
        customer = self.get(cust_id)
        customer.update_customer(**self._validate(form))
        self.session.commit()

    def delete(self, cust_id: int) -> None:
        customer = self.get(cust_id)
        customer.delete_customer()
        self.session.delete(customer)
        self.session.commit()

    def _validate(self, form: Mapping[str, Any]) -> dict[str, str]:
        reader = FormReader(form)
        data = {
            "name": reader.text("name", "客戶名稱", max_length=20),
            "phone": reader.text("phone", "電話", max_length=20, required=False),
            "address": reader.text("address", "地址", max_length=100, required=False),
            "note": reader.text("note", "備註", max_length=1000, required=False),
        }
        reader.raise_if_invalid()
        return data
