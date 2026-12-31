from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, NamedTuple

from sqlalchemy import Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.validation import BusinessError
from app.order.enums import OrderStatus

if TYPE_CHECKING:
    from app.customer.models import Customer
    from app.product.models import Product
    from app.system_user.models import SystemUser


class OrderLine(NamedTuple):
    """建立一筆訂單明細所需的資料；unit_price、unit_cost 是成交當下的價格。"""

    product: "Product"
    quantity: int
    unit_price: Decimal
    unit_cost: Decimal
    discount_rate: Decimal


# [SD 3.1.1 類別圖 - 訂單]
class Order(Base):
    __tablename__ = "orders"

    o_id: Mapped[int] = mapped_column("oId", primary_key=True)
    order_date: Mapped[datetime] = mapped_column(index=True)  # orderDate
    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            native_enum=False,
            length=20,
            values_callable=lambda statuses: [status.value for status in statuses],
        )
    )

    # [SD 3.1.2 類別圖 - 顧客 1 — 0..* 訂單、系統使用者 1 — 0..* 訂單]
    customer_id: Mapped[int] = mapped_column("custId", ForeignKey("customers.custId"), index=True)
    created_by_id: Mapped[int] = mapped_column("eId", ForeignKey("system_users.eId"))
    customer: Mapped["Customer"] = relationship(back_populates="orders")
    created_by: Mapped["SystemUser"] = relationship()
    # [SD 3.1.2 類別圖 - 訂單 1 — 1..* 訂單明細] 明細不能脫離訂單存在，以組合關係實作
    details: Mapped[list["OrderDetail"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="OrderDetail.order_detail_id",
    )

    @classmethod
    def create_order(
        cls,
        customer: "Customer",
        created_by: "SystemUser",
        order_date: datetime,
        lines: list[OrderLine],
    ) -> "Order":
        """[SD 3.2.1 循序圖 Step 6-9: createOrder() -> createOrderDetail()]"""
        if not lines:
            raise BusinessError("訂單至少需要一筆明細。")
        return cls(
            customer=customer,
            created_by=created_by,
            order_date=order_date,
            status=OrderStatus.PENDING,
            details=[OrderDetail.create_order_detail(line) for line in lines],
        )

    def update_order(
        self,
        customer: "Customer",
        order_date: datetime,
        removed_detail_ids: set[int],
        new_lines: list[OrderLine],
    ) -> None:
        """既有明細保留成交價，只能刪除；要改數量請刪除後重新加入（沿用原專案規則）。"""
        if self.is_final:
            raise BusinessError(f"訂單{self.status.label}，不能再修改內容。")

        removed = [d for d in self.details if d.order_detail_id in removed_detail_ids]
        if len(removed) == len(self.details) and not new_lines:
            raise BusinessError("訂單至少需要一筆明細。")

        self.customer = customer
        self.order_date = order_date
        for detail in removed:
            detail.delete_order_detail()
        self.details.extend(OrderDetail.create_order_detail(line) for line in new_lines)

    def delete_order(self) -> None:
        """檢查能否刪除；實際刪除由 controller 在交易中執行。"""
        if self.status is OrderStatus.COMPLETED:
            raise BusinessError("已完成的訂單已扣除庫存，無法刪除。")

    def get_order_info(self) -> "Order":
        return self

    def change_order_status(self, status: OrderStatus) -> None:
        """[SD 3.2.2 循序圖 Step 11: changeOrderStatus(status)]
        已完成、已取消為最終狀態，避免同一張訂單重複完成而重複扣庫存。"""
        if self.is_final:
            raise BusinessError(f"訂單{self.status.label}，不能再變更狀態。")
        self.status = status

    def calculate_total(self) -> Decimal:
        """[SD 3.2.8 循序圖 Step 13: calculateTotal()]"""
        return sum((detail.calculate_subtotal() for detail in self.details), Decimal("0.00"))

    @property
    def is_final(self) -> bool:
        return self.status in (OrderStatus.COMPLETED, OrderStatus.CANCELLED)


# [SD 3.1.1 類別圖 - 訂單明細]
class OrderDetail(Base):
    __tablename__ = "order_details"

    order_detail_id: Mapped[int] = mapped_column("orderDetailId", primary_key=True)
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))  # unitPrice，成交當下售價
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2))  # unitCost，成交當下成本
    discount_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4))  # discountRate，0.1 = 折扣 10%

    order_id: Mapped[int] = mapped_column("oId", ForeignKey("orders.oId"), index=True)
    order: Mapped["Order"] = relationship(back_populates="details")
    # [SD 3.1.2 類別圖 - 商品 — 0..* 訂單明細]
    product_id: Mapped[int] = mapped_column("pId", ForeignKey("products.pId"), index=True)
    product: Mapped["Product"] = relationship(back_populates="order_details")

    @classmethod
    def create_order_detail(cls, line: OrderLine) -> "OrderDetail":
        """[SD 3.2.1 循序圖 Step 7: createOrderDetail()]"""
        return cls(**line._asdict())

    def delete_order_detail(self) -> None:
        """從訂單移除；cascade="delete-orphan" 會在存檔時刪除資料列。"""
        self.order.details.remove(self)

    def get_order_detail_info(self) -> "OrderDetail":
        return self

    def calculate_subtotal(self) -> Decimal:
        """[SD 3.2.8 循序圖 Step 11: calculateSubtotal()] 單價 x 數量 x (1 - 折扣率)，取到分。"""
        subtotal = self.unit_price * self.quantity * (1 - self.discount_rate)
        return subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
