from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, local_now
from app.core.validation import BusinessError

if TYPE_CHECKING:
    from app.category.models import Category
    from app.inventory.models import Inventory
    from app.order.models import OrderDetail
    from app.stock_entry.models import StockEntry
    from app.unit.models import Unit


# [SD 3.1.1 類別圖 - 商品]
class Product(Base):
    __tablename__ = "products"

    p_id: Mapped[int] = mapped_column("pId", primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    note: Mapped[str] = mapped_column(Text, default="")
    deactivated_at: Mapped[datetime | None]  # deactivatedAt，空值代表啟用中

    # [SD 3.1.2 類別圖 - 分類 1 — 0..* 商品、單位 1 — 0..* 商品]
    category_id: Mapped[int] = mapped_column("catId", ForeignKey("categories.catId"))
    unit_id: Mapped[int] = mapped_column("uId", ForeignKey("units.uId"))
    category: Mapped["Category"] = relationship()
    unit: Mapped["Unit"] = relationship(back_populates="products")
    # [SD 3.1.2 類別圖 - 商品 1 — 0..1 庫存、1 — 0..* 進貨、1 — 0..* 訂單明細]
    inventory: Mapped["Inventory | None"] = relationship(back_populates="product")
    stock_entries: Mapped[list["StockEntry"]] = relationship(back_populates="product")
    order_details: Mapped[list["OrderDetail"]] = relationship(back_populates="product")

    @classmethod
    def create_product(
        cls,
        name: str,
        description: str,
        price: Decimal,
        note: str,
        category: "Category",
        unit: "Unit",
    ) -> "Product":
        """[SD 3.2.4 循序圖 Step 6: createProduct()]"""
        return cls(
            name=name,
            description=description,
            price=price,
            note=note,
            category=category,
            unit=unit,
        )

    def update_product(
        self,
        name: str,
        description: str,
        price: Decimal,
        note: str,
        category: "Category",
        unit: "Unit",
    ) -> None:
        # 數量都以商品單位計算，已有進貨或訂單後再換單位會讓舊數字失去意義
        if unit is not self.unit and (self.stock_entries or self.order_details):
            message = "此商品已有進貨或訂單，不能更換單位"
            raise BusinessError(message, {"unit_id": message})
        self.name = name
        self.description = description
        self.price = price
        self.note = note
        self.category = category
        self.unit = unit

    def deactivate_product(self) -> None:
        """停用後不能再下單或進貨；既有訂單仍可完成。"""
        self.deactivated_at = local_now()

    def reactivate_product(self) -> None:
        self.deactivated_at = None

    def get_product_info(self) -> "Product":
        return self

    def get_product_pricing(self, unit: "Unit") -> Decimal:
        """getProductPricing(unit)：類別圖中商品只有一個單位與一個售價，
        因此這裡檢核傳入的單位是否為該商品的單位，相符才回傳售價。"""
        if unit is not self.unit:
            raise BusinessError(f"商品「{self.name}」不以「{unit.name}」為單位銷售。")
        return self.price
