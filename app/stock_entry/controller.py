"""進貨控制器。[SD 3.2.3 循序圖 - 商品入庫]"""

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import Page, paginate
from app.core.validation import FormReader
from app.inventory.controller import InventoryController
from app.product.models import Product
from app.stock_entry.models import StockEntry
from app.system_user.models import SystemUser


class StockEntryController:
    def __init__(self, session: Session):
        self.session = session

    def list(self, page: int) -> Page:
        statement = (
            select(StockEntry)
            .options(
                joinedload(StockEntry.product),
                joinedload(StockEntry.unit),
                joinedload(StockEntry.restocked_by),
            )
            .order_by(StockEntry.stock_entry_id.desc())
        )
        return paginate(self.session, statement, page)

    def get_latest_unit_cost(self, product: Product) -> Decimal:
        """類別圖的商品沒有成本欄位，訂單的成交成本取最近一次進貨成本；從未進貨則為 0。"""
        latest = (
            select(StockEntry.unit_cost)
            .where(StockEntry.product_id == product.p_id)
            .order_by(StockEntry.stock_entry_id.desc())
            .limit(1)
        )
        return self.session.scalar(latest) or Decimal("0.00")

    def create(self, form: Mapping[str, Any], operator: SystemUser) -> StockEntry:
        # Step 5：驗證資料
        reader = FormReader(form)
        quantity = reader.integer("quantity", "進貨數量")
        unit_cost = reader.decimal("unit_cost", "單位成本")
        restocked_date = reader.date("restocked_date", "進貨日期")
        product = self.session.get(Product, reader.record_id("product_id", "商品"))
        if product is None or product.deactivated_at:
            reader.errors["product_id"] = "請選擇商品"
        reader.raise_if_invalid()

        # 進貨紀錄要等庫存確定後才能存檔，先關閉查詢前的自動寫入
        with self.session.no_autoflush:
            # Step 6-7：建立進貨記錄
            entry = StockEntry.create_stock_entry(
                product=product,
                quantity=quantity,
                unit_cost=unit_cost,
                restocked_by=operator,
                restocked_date=restocked_date,
            )
            # Step 8-10：increaseStock() 或 createInventory()
            entry.inventory = InventoryController(self.session).receive(product, quantity)

        # 先前超賣時，這批貨會先補足缺口，剩餘數量不會超過目前庫存
        available = entry.inventory.get_available_quantity()
        entry.remaining_quantity = min(quantity, max(available, 0))

        # Step 11：進貨與庫存在同一個交易儲存
        self.session.add(entry)
        self.session.commit()
        return entry
