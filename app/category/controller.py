"""分類控制器。[SD 3.2.10 循序圖 - 建立商品分類]"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.category.models import Category
from app.core.database import Page, get_or_404, paginate
from app.core.validation import FormReader


class CategoryController:
    def __init__(self, session: Session):
        self.session = session

    def list(self, page: int) -> Page:
        return paginate(self.session, select(Category).order_by(Category.cat_id), page)

    def get(self, cat_id: int) -> Category:
        return get_or_404(self.session, Category, cat_id).get_category_info()

    def create(self, form: Mapping[str, Any]) -> Category:
        # Step 5-8：驗證 -> createCategory() -> 儲存
        category = Category.create_category(self._validate_name(form))
        self.session.add(category)
        self.session.commit()
        return category

    def update(self, cat_id: int, form: Mapping[str, Any]) -> None:
        self.get(cat_id).update_category(self._validate_name(form))
        self.session.commit()

    def deactivate(self, cat_id: int) -> None:
        self.get(cat_id).deactivate_category()
        self.session.commit()

    def reactivate(self, cat_id: int) -> None:
        self.get(cat_id).reactivate_category()
        self.session.commit()

    def _validate_name(self, form: Mapping[str, Any]) -> str:
        reader = FormReader(form)
        name = reader.text("name", "分類名稱", max_length=20)
        reader.raise_if_invalid()
        return name
