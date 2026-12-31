"""單位控制器。[SD 3.2.11 循序圖 - 建立商品單位]"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Page, get_or_404, paginate
from app.core.validation import FormReader
from app.unit.models import Unit


class UnitController:
    def __init__(self, session: Session):
        self.session = session

    def list(self, page: int) -> Page:
        return paginate(self.session, select(Unit).order_by(Unit.u_id), page)

    def get(self, u_id: int) -> Unit:
        return get_or_404(self.session, Unit, u_id).get_unit_info()

    def create(self, form: Mapping[str, Any]) -> Unit:
        # Step 5-8：驗證 -> createUnit() -> 儲存
        unit = Unit.create_unit(self._validate_name(form))
        self.session.add(unit)
        self.session.commit()
        return unit

    def update(self, u_id: int, form: Mapping[str, Any]) -> None:
        unit = self.get(u_id)
        unit.update_unit(self._validate_name(form, current=unit))
        self.session.commit()

    def delete(self, u_id: int) -> None:
        unit = self.get(u_id)
        unit.delete_unit()
        self.session.delete(unit)
        self.session.commit()

    def _validate_name(self, form: Mapping[str, Any], current: Unit | None = None) -> str:
        reader = FormReader(form)
        name = reader.text("name", "單位名稱", max_length=10)
        same_name = self.session.scalar(select(Unit).where(Unit.name == name))
        if same_name and same_name is not current:
            reader.errors["name"] = "此單位已存在"
        reader.raise_if_invalid()
        return name
