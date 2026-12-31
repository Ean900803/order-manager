"""表單驗證：對應各循序圖控制器的「驗證資料」步驟，失敗時提示使用者補齊。"""

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from fastapi import Depends, Request

MAX_QUANTITY = 1_000_000
MAX_AMOUNT = Decimal("99999999.99")  # 對應資料庫 NUMERIC(10, 2)


async def read_form(request: Request) -> Mapping[str, Any]:
    return await request.form()


FormDep = Annotated[Mapping[str, Any], Depends(read_form)]


class BusinessError(Exception):
    """可直接顯示給使用者的錯誤。errors 的 key 為欄位名稱，供表單在欄位旁顯示。"""

    def __init__(self, message: str, errors: dict[str, str] | None = None):
        super().__init__(message)
        self.message = message
        self.errors = errors or {}


class FormReader:
    """逐欄讀取表單並收集錯誤，最後由 raise_if_invalid() 一次回報。"""

    def __init__(self, form: Mapping[str, Any]):
        self.form = form
        self.errors: dict[str, str] = {}

    def raw(self, name: str) -> str:
        value = self.form.get(name)
        return value.strip() if isinstance(value, str) else ""

    def text(self, name: str, label: str, max_length: int, required: bool = True) -> str:
        value = self.raw(name)
        if required and not value:
            self.errors[name] = f"請填寫{label}"
        elif len(value) > max_length:
            self.errors[name] = f"{label}不可超過 {max_length} 個字"
        return value

    def integer(self, name: str, label: str) -> int:
        value = self.raw(name)
        is_number = value.isascii() and value.isdigit() and len(value) <= 10
        if not is_number or not 1 <= int(value) <= MAX_QUANTITY:
            self.errors[name] = f"{label}需為 1 到 {MAX_QUANTITY} 的整數"
            return 0
        return int(value)

    def decimal(self, name: str, label: str, maximum: Decimal = MAX_AMOUNT) -> Decimal:
        try:
            value = Decimal(self.raw(name))
        except InvalidOperation:
            value = Decimal("NaN")

        if not value.is_finite() or not 0 <= value <= maximum or value != round(value, 2):
            self.errors[name] = f"{label}需為 0 到 {maximum} 的數字，最多兩位小數"
            return Decimal("0")
        return round(value, 2)

    def date_time(self, name: str, label: str) -> datetime | None:
        try:
            value = datetime.fromisoformat(self.raw(name))
        except ValueError:
            value = None
        if value is None or value.tzinfo:
            self.errors[name] = f"請填寫正確的{label}"
            return None
        return value

    def date(self, name: str, label: str) -> date | None:
        try:
            return date.fromisoformat(self.raw(name))
        except ValueError:
            self.errors[name] = f"請填寫正確的{label}"
            return None

    def record_id(self, name: str, label: str) -> int:
        """下拉選單的主鍵值；資料是否存在由 controller 查詢確認。"""
        value = self.raw(name)
        if not (value.isascii() and value.isdigit() and len(value) <= 9):
            self.errors[name] = f"請選擇{label}"
            return 0
        return int(value)

    def raise_if_invalid(self) -> None:
        if self.errors:
            raise BusinessError("資料不完整，請依提示補齊。", self.errors)
