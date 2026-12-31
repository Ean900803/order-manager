"""集中載入所有 models。

跨模組關聯以字串類別名稱宣告，必須全部載入後 SQLAlchemy 才能解析；
main、seed、測試都從這裡匯入，不需各自列舉。
"""

from app.category.models import Category
from app.customer.models import Customer
from app.inventory.models import Inventory
from app.order.models import Order, OrderDetail
from app.product.models import Product
from app.stock_entry.models import StockEntry
from app.system_user.models import SystemUser
from app.unit.models import Unit

__all__ = [
    "Category",
    "Customer",
    "Inventory",
    "Order",
    "OrderDetail",
    "Product",
    "StockEntry",
    "SystemUser",
    "Unit",
]
