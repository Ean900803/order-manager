"""庫存控制器。[SD 3.2.9 循序圖 - 查詢庫存] [SD 2.1 使用案例圖 - 更新庫存 <<include>>]"""

from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import Page, lock_or_404, paginate
from app.inventory.models import Inventory
from app.product.models import Product


class InventoryRow(NamedTuple):
    product: Product
    available_quantity: int


class InventoryController:
    def __init__(self, session: Session):
        self.session = session

    def search(self, product_name: str, page: int) -> Page:
        """依商品名稱查詢；從未進貨的商品沒有庫存紀錄，數量視為 0。"""
        statement = (
            select(Product)
            .options(
                joinedload(Product.category),
                joinedload(Product.unit),
                joinedload(Product.inventory),
            )
            .order_by(Product.p_id)
        )
        if product_name:
            statement = statement.where(Product.name.contains(product_name, autoescape=True))
        result = paginate(self.session, statement, page)

        # Step 5-8：getProductInfo() -> getAvailableQuantity()
        result.items = [
            InventoryRow(
                product=product.get_product_info(),
                available_quantity=(
                    product.inventory.get_available_quantity() if product.inventory else 0
                ),
            )
            for product in result.items
        ]
        return result

    # ── 以下供進貨、訂單控制器在自己的交易中呼叫，這裡不 commit ──

    def receive(self, product: Product, quantity: int) -> Inventory:
        """[SD 3.2.3 Step 8-10] 已有庫存則累加，沒有則新增庫存紀錄。"""
        inventory = self._lock_inventory(product)
        if inventory:
            inventory.increase_stock(quantity)
            return inventory
        return self._create(product, quantity)

    def deduct(self, product: Product, quantity: int) -> Inventory:
        """[SD 3.2.2 Step 13-14] 從未進貨的商品先建立數量 0 的庫存，才能記下缺貨數量。"""
        inventory = self._lock_inventory(product) or self._create(product, quantity=0)
        inventory.decrease_stock(quantity)
        return inventory

    def _lock_inventory(self, product: Product) -> Inventory | None:
        # 鎖商品而非庫存：第一次進貨時庫存尚不存在，鎖商品才能避免重複建立
        lock_or_404(self.session, Product, product.p_id)
        return self.session.scalar(
            select(Inventory)
            .where(Inventory.product_id == product.p_id)
            .execution_options(populate_existing=True)
        )

    def _create(self, product: Product, quantity: int) -> Inventory:
        inventory = Inventory.create_inventory(product, quantity)
        self.session.add(inventory)
        return inventory
