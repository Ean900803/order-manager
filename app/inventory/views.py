"""庫存查詢畫面。[SD 3.2.9 循序圖] [SD 2.1 使用案例圖 - 權限：所有在職人員]"""

from fastapi import APIRouter, Depends, Request

from app.auth.controller import get_current_user
from app.core.database import PageNumber, SessionDep
from app.core.templating import render
from app.inventory.controller import InventoryController

router = APIRouter(prefix="/inventory", dependencies=[Depends(get_current_user)])


@router.get("")
def search_inventory(request: Request, session: SessionDep, q: str = "", page: PageNumber = 1):
    product_name = q.strip()
    result = InventoryController(session).search(product_name, page)
    return render(request, "inventory/list.html", page=result, q=product_name)
