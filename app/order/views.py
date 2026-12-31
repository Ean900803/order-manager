"""訂單管理、新增訂單畫面。

[SD 2.1 使用案例圖 - 權限] 建立與查詢：所有在職人員；變更狀態、修改、刪除：業務、主管、管理員。
"""

from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth.controller import CurrentUser, get_current_user, require_privileged
from app.core.database import PageNumber, RecordId, SessionDep, local_now
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep
from app.order.controller import OrderController, read_line_rows
from app.order.models import Order
from app.product.controller import ProductController

router = APIRouter(prefix="/orders", dependencies=[Depends(get_current_user)])

EMPTY_LINE = {"product_id": "", "quantity": "1", "discount_percent": "0"}


def _render_form(
    request: Request,
    session: Session,
    form: Mapping[str, Any],
    rows: list[dict[str, str]],
    order: Order | None = None,
    error: BusinessError | None = None,
):
    return render(
        request,
        "order/form.html",
        status_code=422 if error else 200,
        form=form,
        rows=rows,
        order=order,
        error=error,
        empty_line=EMPTY_LINE,
        customers=OrderController(session).list_customers(),
        products=ProductController(session).list_active(),
    )


def _flash_expected_shortages(request: Request, session: Session, order: Order) -> None:
    for product, missing in OrderController(session).find_shortages(order):
        flash(
            request,
            f"庫存不足提醒：「{product.name}」目前尚缺 {missing} {product.unit.name}。",
            "warning",
        )


# [SD 3.2.8 循序圖 - 查詢訂單]
@router.get("")
def list_orders(
    request: Request,
    session: SessionDep,
    q: str = "",
    status: str = "",
    page: PageNumber = 1,
):
    keyword = q.strip()
    result = OrderController(session).search(keyword, status, page)
    return render(request, "order/list.html", page=result, q=keyword, status=status)


# [SD 3.2.1 循序圖 - 建立訂單]
@router.get("/new")
def show_create(request: Request, session: SessionDep):
    form = {"order_date": local_now().strftime("%Y-%m-%dT%H:%M")}
    return _render_form(request, session, form, rows=[EMPTY_LINE])


@router.post("/new")
def create(request: Request, form: FormDep, user: CurrentUser, session: SessionDep):
    try:
        order = OrderController(session).create(form, operator=user)
    except BusinessError as error:
        return _render_form(request, session, form, read_line_rows(form), error=error)

    flash(request, f"訂單 #{order.o_id} 建立成功。")
    _flash_expected_shortages(request, session, order)
    return redirect(f"/orders/{order.o_id}")


@router.get("/{o_id}")
def show_detail(request: Request, o_id: RecordId, session: SessionDep):
    order = OrderController(session).get(o_id)
    return render(request, "order/detail.html", order=order)


@router.get("/{o_id}/edit", dependencies=[Depends(require_privileged)])
def show_edit(request: Request, o_id: RecordId, session: SessionDep):
    order = OrderController(session).get(o_id)
    if order.is_final:
        flash(request, f"訂單{order.status.label}，不能再修改內容。", "danger")
        return redirect(f"/orders/{o_id}")

    form = {
        "customer_id": order.customer_id,
        "order_date": order.order_date.strftime("%Y-%m-%dT%H:%M"),
    }
    return _render_form(request, session, form, rows=[], order=order)


@router.post("/{o_id}/edit", dependencies=[Depends(require_privileged)])
def update(request: Request, o_id: RecordId, form: FormDep, session: SessionDep):
    controller = OrderController(session)
    try:
        order = controller.update(o_id, form)
    except BusinessError as error:
        order = controller.get(o_id)
        return _render_form(request, session, form, read_line_rows(form), order=order, error=error)

    flash(request, "訂單內容已更新。")
    _flash_expected_shortages(request, session, order)
    return redirect(f"/orders/{o_id}")


# [SD 3.2.2 循序圖 - 完成訂單 Step 9-16]
@router.post("/{o_id}/status", dependencies=[Depends(require_privileged)])
def change_status(request: Request, o_id: RecordId, form: FormDep, session: SessionDep):
    try:
        shortages = OrderController(session).change_status(o_id, str(form.get("status")))
    except BusinessError as error:
        flash(request, error.message, "danger")
        return redirect(f"/orders/{o_id}")

    # [SD 2.3.2 活動圖] 庫存不足 -> 顯示庫存不足警示 -> 訂單狀態更新成功
    for inventory in shortages:
        flash(
            request,
            f"庫存不足警示：「{inventory.product.name}」庫存為 "
            f"{inventory.get_available_quantity()} {inventory.unit.name}，請盡快補貨。",
            "warning",
        )
    flash(request, "訂單狀態更新成功。")
    return redirect(f"/orders/{o_id}")


@router.post("/{o_id}/delete", dependencies=[Depends(require_privileged)])
def delete(request: Request, o_id: RecordId, session: SessionDep):
    try:
        OrderController(session).delete(o_id)
    except BusinessError as error:
        flash(request, error.message, "danger")
        return redirect(f"/orders/{o_id}")
    flash(request, f"訂單 #{o_id} 已刪除。")
    return redirect("/orders")
