from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, local_now


# [SD 3.1.1 類別圖 - 分類]
class Category(Base):
    __tablename__ = "categories"

    cat_id: Mapped[int] = mapped_column("catId", primary_key=True)
    name: Mapped[str] = mapped_column(String(20))
    deactivated_at: Mapped[datetime | None]  # deactivatedAt，空值代表啟用中

    @classmethod
    def create_category(cls, name: str) -> "Category":
        """[SD 3.2.10 循序圖 Step 6: createCategory()]"""
        return cls(name=name)

    def update_category(self, name: str) -> None:
        self.name = name

    def deactivate_category(self) -> None:
        """停用後不能再被新商品選用，既有商品不受影響。"""
        self.deactivated_at = local_now()

    def reactivate_category(self) -> None:
        self.deactivated_at = None

    def get_category_info(self) -> "Category":
        return self
