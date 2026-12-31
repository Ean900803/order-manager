"""商品控制器。[SD 3.2.4 循序圖 - 商品資料]"""

from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.category.models import Category
from app.core.database import Page, get_or_404, paginate
from app.core.validation import FormReader
from app.product.models import Product
from app.unit.models import Unit


class ProductController:
    def __init__(self, session: Session):
        self.session = session

    def search(self, keyword: str, page: int) -> Page:
        statement = (
            select(Product)
            .join(Product.category)
            .options(joinedload(Product.category), joinedload(Product.unit))
            .order_by(Product.p_id)
        )
        if keyword:
            statement = statement.where(
                or_(
                    Product.name.contains(keyword, autoescape=True),
                    Category.name.contains(keyword, autoescape=True),
                )
            )
        return paginate(self.session, statement, page)

    def list_active(self) -> Sequence[Product]:
        """供訂單、進貨的下拉選單使用，不含已停用商品。"""
        statement = (
            select(Product)
            .where(Product.deactivated_at.is_(None))
            .options(joinedload(Product.unit), joinedload(Product.inventory))
            .order_by(Product.p_id)
        )
        return self.session.scalars(statement).all()

    def list_categories(self, current: Product | None = None) -> Sequence[Category]:
        """可選分類：啟用中的分類，加上商品目前使用的分類（即使已停用）。"""
        is_selectable = Category.deactivated_at.is_(None)
        if current:
            is_selectable = or_(is_selectable, Category.cat_id == current.category_id)
        statement = select(Category).where(is_selectable).order_by(Category.cat_id)
        return self.session.scalars(statement).all()

    def list_units(self) -> Sequence[Unit]:
        return self.session.scalars(select(Unit).order_by(Unit.u_id)).all()

    def get(self, p_id: int) -> Product:
        return get_or_404(self.session, Product, p_id).get_product_info()

    def create(self, form: Mapping[str, Any]) -> Product:
        # Step 5-8：驗證 -> createProduct() -> 儲存
        product = Product.create_product(**self._validate(form))
        self.session.add(product)
        self.session.commit()
        return product

    def update(self, p_id: int, form: Mapping[str, Any]) -> None:
        product = self.get(p_id)
        product.update_product(**self._validate(form, current=product))
        self.session.commit()

    def deactivate(self, p_id: int) -> None:
        self.get(p_id).deactivate_product()
        self.session.commit()

    def reactivate(self, p_id: int) -> None:
        self.get(p_id).reactivate_product()
        self.session.commit()

    def _validate(self, form: Mapping[str, Any], current: Product | None = None) -> dict[str, Any]:
        reader = FormReader(form)
        data = {
            "name": reader.text("name", "商品名稱", max_length=50),
            "description": reader.text("description", "商品描述", max_length=1000, required=False),
            "price": reader.decimal("price", "售價"),
            "note": reader.text("note", "備註", max_length=1000, required=False),
        }

        category = self.session.get(Category, reader.record_id("category_id", "分類"))
        if category not in self.list_categories(current):
            reader.errors["category_id"] = "請選擇分類"
        unit = self.session.get(Unit, reader.record_id("unit_id", "單位"))
        if unit is None:
            reader.errors["unit_id"] = "請選擇單位"

        reader.raise_if_invalid()
        return {**data, "category": category, "unit": unit}
