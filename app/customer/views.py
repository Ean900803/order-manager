"""客戶管理畫面。[SD 3.2.5 循序圖] [SD 2.1 使用案例圖 - 權限：業務、主管、管理員]"""

from fastapi import APIRouter, Depends, Request

from app.auth.controller import CurrentUser, require_privileged
from app.core.database import PageNumber, RecordId, SessionDep
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep
from app.customer.controller import CustomerController

router = APIRouter(prefix="/customers", dependencies=[Depends(require_privileged)])


@router.get("")
def list_customers(request: Request, session: SessionDep, q: str = "", page: PageNumber = 1):
    keyword = q.strip()
    result = CustomerController(session).search(keyword, page)
    return render(request, "customer/list.html", page=result, q=keyword)


@router.get("/new")
def show_create(request: Request):
    return render(request, "customer/form.html", action="新增", form={}, errors={})


@router.post("/new")
def create(request: Request, form: FormDep, user: CurrentUser, session: SessionDep):
    try:
        customer = CustomerController(session).create(form, operator=user)
    except BusinessError as error:
        return render(
            request,
            "customer/form.html",
            status_code=422,
            action="新增",
            form=form,
            errors=error.errors,
        )
    flash(request, f"客戶「{customer.name}」新增成功。")
    return redirect("/customers")


@router.get("/{cust_id}/edit")
def show_edit(request: Request, cust_id: RecordId, session: SessionDep):
    customer = CustomerController(session).get(cust_id)
    form = {
        "name": customer.name,
        "phone": customer.phone,
        "address": customer.address,
        "note": customer.note,
    }
    return render(request, "customer/form.html", action="編輯", form=form, errors={})


@router.post("/{cust_id}/edit")
def update(request: Request, cust_id: RecordId, form: FormDep, session: SessionDep):
    try:
        CustomerController(session).update(cust_id, form)
    except BusinessError as error:
        return render(
            request,
            "customer/form.html",
            status_code=422,
            action="編輯",
            form=form,
            errors=error.errors,
        )
    flash(request, "客戶資料更新成功。")
    return redirect("/customers")


@router.post("/{cust_id}/delete")
def delete(request: Request, cust_id: RecordId, session: SessionDep):
    try:
        CustomerController(session).delete(cust_id)
        flash(request, "客戶已刪除。")
    except BusinessError as error:
        flash(request, error.message, "danger")
    return redirect("/customers")
