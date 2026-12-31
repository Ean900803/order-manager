"""分類管理畫面。[SD 3.2.10 循序圖] [SD 2.1 使用案例圖 - 權限：業務、主管、管理員]"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.auth.controller import require_privileged
from app.category.controller import CategoryController
from app.core.database import PageNumber, RecordId, SessionDep
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep

router = APIRouter(prefix="/categories", dependencies=[Depends(require_privileged)])


@router.get("")
def list_categories(request: Request, session: SessionDep, page: PageNumber = 1):
    result = CategoryController(session).list(page)
    return render(request, "category/list.html", page=result)


@router.get("/new")
def show_create(request: Request):
    return render(request, "category/form.html", action="新增", form={}, errors={})


@router.post("/new")
def create(request: Request, form: FormDep, session: SessionDep):
    try:
        category = CategoryController(session).create(form)
    except BusinessError as error:
        return render(
            request,
            "category/form.html",
            status_code=422,
            action="新增",
            form=form,
            errors=error.errors,
        )
    flash(request, f"分類「{category.name}」新增成功。")
    return redirect("/categories")


# [SD 2.3.4 活動圖 - 無合適分類或單位] 新增商品頁的彈窗使用，不離開頁面即可新增
@router.post("/quick")
def quick_create(form: FormDep, session: SessionDep):
    try:
        category = CategoryController(session).create(form)
    except BusinessError as error:
        return JSONResponse({"error": error.errors["name"]}, status_code=422)
    return {"id": category.cat_id, "name": category.name}


@router.get("/{cat_id}/edit")
def show_edit(request: Request, cat_id: RecordId, session: SessionDep):
    category = CategoryController(session).get(cat_id)
    form = {"name": category.name}
    return render(request, "category/form.html", action="編輯", form=form, errors={})


@router.post("/{cat_id}/edit")
def update(request: Request, cat_id: RecordId, form: FormDep, session: SessionDep):
    try:
        CategoryController(session).update(cat_id, form)
    except BusinessError as error:
        return render(
            request,
            "category/form.html",
            status_code=422,
            action="編輯",
            form=form,
            errors=error.errors,
        )
    flash(request, "分類更新成功。")
    return redirect("/categories")


@router.post("/{cat_id}/deactivate")
def deactivate(request: Request, cat_id: RecordId, session: SessionDep):
    CategoryController(session).deactivate(cat_id)
    flash(request, "分類已停用。")
    return redirect("/categories")


@router.post("/{cat_id}/reactivate")
def reactivate(request: Request, cat_id: RecordId, session: SessionDep):
    CategoryController(session).reactivate(cat_id)
    flash(request, "分類已重新啟用。")
    return redirect("/categories")
