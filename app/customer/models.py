from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.validation import BusinessError

if TYPE_CHECKING:
    from app.order.models import Order
    from app.system_user.models import SystemUser


# [SD 3.1.1 類別圖 - 顧客]（循序圖 3.2.5 稱「客戶」）
class Customer(Base):
    __tablename__ = "customers"

    cust_id: Mapped[int] = mapped_column("custId", primary_key=True)
    name: Mapped[str] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(20), default="")
    address: Mapped[str] = mapped_column(String(100), default="")
    note: Mapped[str] = mapped_column(Text, default="")

    # [SD 3.1.2 類別圖 - 系統使用者 1 — 0..* 顧客] 建立這筆客戶資料的人
    created_by_id: Mapped[int] = mapped_column("eId", ForeignKey("system_users.eId"))
    created_by: Mapped["SystemUser"] = relationship()
    # [SD 3.1.2 類別圖 - 顧客 1 — 0..* 訂單]
    orders: Mapped[list["Order"]] = relationship(back_populates="customer")

    @classmethod
    def create_customer(
        cls, name: str, phone: str, address: str, note: str, created_by: "SystemUser"
    ) -> "Customer":
        """[SD 3.2.5 循序圖 Step 6: createCustomer()]"""
        return cls(name=name, phone=phone, address=address, note=note, created_by=created_by)

    def update_customer(self, name: str, phone: str, address: str, note: str) -> None:
        self.name = name
        self.phone = phone
        self.address = address
        self.note = note

    def delete_customer(self) -> None:
        """檢查能否刪除；實際刪除由 controller 在交易中執行。"""
        if self.orders:
            raise BusinessError(f"客戶「{self.name}」已有訂單，無法刪除。")

    def get_customer_info(self) -> "Customer":
        return self
