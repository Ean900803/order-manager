from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.validation import BusinessError

if TYPE_CHECKING:
    from app.product.models import Product


# [SD 3.1.1 類別圖 - 單位]
class Unit(Base):
    __tablename__ = "units"

    u_id: Mapped[int] = mapped_column("uId", primary_key=True)
    name: Mapped[str] = mapped_column(String(10), unique=True)

    # [SD 3.1.2 類別圖 - 單位 1 — 0..* 商品]
    products: Mapped[list["Product"]] = relationship(back_populates="unit")

    @classmethod
    def create_unit(cls, name: str) -> "Unit":
        """[SD 3.2.11 循序圖 Step 6: createUnit()]"""
        return cls(name=name)

    def update_unit(self, name: str) -> None:
        self.name = name

    def delete_unit(self) -> None:
        """檢查能否刪除。進貨與庫存的單位必等於商品單位，因此只需檢查商品。"""
        if self.products:
            raise BusinessError(f"單位「{self.name}」仍有商品使用，無法刪除。")

    def get_unit_info(self) -> "Unit":
        return self
