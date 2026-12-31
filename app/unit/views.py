"""單位管理畫面。[SD 3.2.11 循序圖] [SD 2.1 使用案例圖 - 權限：業務、主管、管理員]"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.auth.controller import require_privileged
from app.core.database import PageNumber, RecordId, SessionDep
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep
from app.unit.controller import UnitController

router = APIRouter(prefix="/units", dependencies=[Depends(require_privileged)])


@router.get("")
def list_units(request: Request, session: SessionDep, page: PageNumber = 1):
    result = UnitController(session).list(page)
    return render(request, "unit/list.html", page=result)


@router.get("/new")
def show_create(request: Request):
    return render(request, "unit/form.html", action="新增", form={}, errors={})


@router.post("/new")
def create(request: Request, form: FormDep, session: SessionDep):
    try:
        unit = UnitController(session).create(form)
    except BusinessError as error:
        return render(
            request,
            "unit/form.html",
            status_code=422,
            action="新增",
            form=form,
            errors=error.errors,
        )
    flash(request, f"單位「{unit.name}」新增成功。")
    return redirect("/units")


# [SD 2.3.4 活動圖 - 無合適分類或單位] 新增商品頁的彈窗使用，不離開頁面即可新增
@router.post("/quick")
def quick_create(form: FormDep, session: SessionDep):
    try:
        unit = UnitController(session).create(form)
    except BusinessError as error:
        return JSONResponse({"error": error.errors["name"]}, status_code=422)
    return {"id": unit.u_id, "name": unit.name}


@router.get("/{u_id}/edit")
def show_edit(request: Request, u_id: RecordId, session: SessionDep):
    unit = UnitController(session).get(u_id)
    return render(request, "unit/form.html", action="編輯", form={"name": unit.name}, errors={})


@router.post("/{u_id}/edit")
def update(request: Request, u_id: RecordId, form: FormDep, session: SessionDep):
    try:
        UnitController(session).update(u_id, form)
    except BusinessError as error:
        return render(
            request,
            "unit/form.html",
            status_code=422,
            action="編輯",
            form=form,
            errors=error.errors,
        )
    flash(request, "單位更新成功。")
    return redirect("/units")


@router.post("/{u_id}/delete")
def delete(request: Request, u_id: RecordId, session: SessionDep):
    try:
        UnitController(session).delete(u_id)
        flash(request, "單位已刪除。")
    except BusinessError as error:
        flash(request, error.message, "danger")
    return redirect("/units")
