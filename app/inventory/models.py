from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.product.models import Product
    from app.stock_entry.models import StockEntry
    from app.unit.models import Unit


# [SD 3.1.1 類別圖 - 庫存]
class Inventory(Base):
    __tablename__ = "inventories"

    s_id: Mapped[int] = mapped_column("sId", primary_key=True)
    quantity: Mapped[int]  # 負數代表已出貨但缺貨的數量，見 decrease_stock

    # [SD 3.1.2 類別圖 - 商品 1 — 0..1 庫存、單位 1 — 庫存]
    product_id: Mapped[int] = mapped_column("pId", ForeignKey("products.pId"), unique=True)
    unit_id: Mapped[int] = mapped_column("uId", ForeignKey("units.uId"))
    product: Mapped["Product"] = relationship(back_populates="inventory")
    unit: Mapped["Unit"] = relationship()
    # [SD 3.1.2 類別圖 - 庫存 — 1..* 進貨] 依進貨順序排列，供先進先出扣減
    stock_entries: Mapped[list["StockEntry"]] = relationship(
        back_populates="inventory", order_by="StockEntry.stock_entry_id"
    )

    @classmethod
    def create_inventory(cls, product: "Product", quantity: int) -> "Inventory":
        """[SD 3.2.3 循序圖 Step 10b: createInventory()]"""
        return cls(product=product, unit=product.unit, quantity=quantity)

    def increase_stock(self, quantity: int) -> None:
        """[SD 3.2.3 循序圖 Step 10a: increaseStock(quantity)]"""
        self.quantity += quantity

    def decrease_stock(self, quantity: int) -> None:
        """[SD 3.2.2 循序圖 Step 13: decreaseStock(quantity)]

        [SD 2.3.2 活動圖] 庫存不足時仍會扣減並完成訂單，因此數量可為負數。
        各批進貨的剩餘數量沿用原專案做法，先進先出扣減，扣到 0 為止。
        """
        self.quantity -= quantity
        for entry in self.stock_entries:
            used = min(entry.remaining_quantity, quantity)
            entry.remaining_quantity -= used
            quantity -= used

    def get_available_quantity(self) -> int:
        return self.quantity

    def get_inventory_info(self) -> "Inventory":
        return self
