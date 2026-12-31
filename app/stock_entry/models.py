from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.inventory.models import Inventory
    from app.product.models import Product
    from app.system_user.models import SystemUser
    from app.unit.models import Unit


# [SD 3.1.1 類別圖 - 進貨]
class StockEntry(Base):
    __tablename__ = "stock_entries"

    stock_entry_id: Mapped[int] = mapped_column("stockEntryId", primary_key=True)
    quantity: Mapped[int]
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2))  # unitCost
    restocked_date: Mapped[date]  # restockedDate
    remaining_quantity: Mapped[int]  # remainingQuantity

    # restockedBy：類別圖型別寫 Employee，但圖中沒有這個類別，對應系統使用者
    restocked_by_id: Mapped[int] = mapped_column("eId", ForeignKey("system_users.eId"))
    restocked_by: Mapped["SystemUser"] = relationship()
    # [SD 3.1.2 類別圖 - 商品 1 — 0..* 進貨、單位 1 — 0..* 進貨]
    product_id: Mapped[int] = mapped_column("pId", ForeignKey("products.pId"), index=True)
    unit_id: Mapped[int] = mapped_column("uId", ForeignKey("units.uId"))
    product: Mapped["Product"] = relationship(back_populates="stock_entries")
    unit: Mapped["Unit"] = relationship()
    # [SD 3.1.2 類別圖 - 進貨與庫存] 圖上兩端都標 1..*，但一筆進貨只有一個商品、
    # 一個商品最多一筆庫存，所以一筆進貨只會對應一筆庫存
    inventory_id: Mapped[int] = mapped_column("sId", ForeignKey("inventories.sId"), index=True)
    inventory: Mapped["Inventory"] = relationship(back_populates="stock_entries")

    @classmethod
    def create_stock_entry(
        cls,
        product: "Product",
        quantity: int,
        unit_cost: Decimal,
        restocked_by: "SystemUser",
        restocked_date: date,
    ) -> "StockEntry":
        """[SD 3.2.3 循序圖 Step 6: 建立進貨記錄] 進貨單位固定為商品的單位。"""
        return cls(
            product=product,
            unit=product.unit,
            quantity=quantity,
            remaining_quantity=quantity,
            unit_cost=unit_cost,
            restocked_by=restocked_by,
            restocked_date=restocked_date,
        )

    def get_stock_entry_info(self) -> "StockEntry":
        return self

    def calculate_total_cost(self) -> Decimal:
        return self.unit_cost * self.quantity

    def get_remaining_quantity(self) -> int:
        return self.remaining_quantity
