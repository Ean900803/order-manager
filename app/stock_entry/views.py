"""進貨紀錄與新增進貨畫面。[SD 3.2.3 循序圖] [SD 2.1 使用案例圖 - 權限：業務、主管、管理員]"""

from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth.controller import CurrentUser, require_privileged
from app.core.database import PageNumber, SessionDep, local_now
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep
from app.product.controller import ProductController
from app.stock_entry.controller import StockEntryController

router = APIRouter(prefix="/stock-entries", dependencies=[Depends(require_privileged)])


def _render_form(
    request: Request, session: Session, form: Mapping[str, Any], errors: Mapping[str, str]
):
    return render(
        request,
        "stock_entry/form.html",
        status_code=422 if errors else 200,
        form=form,
        errors=errors,
        products=ProductController(session).list_active(),
    )


@router.get("")
def list_stock_entries(request: Request, session: SessionDep, page: PageNumber = 1):
    result = StockEntryController(session).list(page)
    return render(request, "stock_entry/list.html", page=result)


@router.get("/new")
def show_create(request: Request, session: SessionDep):
    form = {"restocked_date": local_now().date().isoformat()}
    return _render_form(request, session, form, errors={})


@router.post("/new")
def create(request: Request, form: FormDep, user: CurrentUser, session: SessionDep):
    try:
        entry = StockEntryController(session).create(form, operator=user)
    except BusinessError as error:
        return _render_form(request, session, form, error.errors)

    available = entry.inventory.get_available_quantity()
    flash(
        request,
        f"進貨成功：{entry.product.name} {entry.quantity} {entry.unit.name}，"
        f"目前庫存 {available} {entry.unit.name}。",
    )
    return redirect("/stock-entries")
