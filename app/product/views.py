"""商品管理畫面。[SD 3.2.4 循序圖] [SD 2.1 使用案例圖 - 權限：業務、主管、管理員]"""

from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth.controller import require_privileged
from app.core.database import PageNumber, RecordId, SessionDep
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep
from app.product.controller import ProductController
from app.product.models import Product

router = APIRouter(prefix="/products", dependencies=[Depends(require_privileged)])


def _render_form(
    request: Request,
    session: Session,
    form: Mapping[str, Any],
    errors: Mapping[str, str],
    product: Product | None = None,
):
    controller = ProductController(session)
    return render(
        request,
        "product/form.html",
        status_code=422 if errors else 200,
        action="編輯" if product else "新增",
        form=form,
        errors=errors,
        categories=controller.list_categories(product),
        units=controller.list_units(),
    )


@router.get("")
def list_products(request: Request, session: SessionDep, q: str = "", page: PageNumber = 1):
    keyword = q.strip()
    result = ProductController(session).search(keyword, page)
    return render(request, "product/list.html", page=result, q=keyword)


@router.get("/new")
def show_create(request: Request, session: SessionDep):
    return _render_form(request, session, form={}, errors={})


@router.post("/new")
def create(request: Request, form: FormDep, session: SessionDep):
    try:
        product = ProductController(session).create(form)
    except BusinessError as error:
        return _render_form(request, session, form, error.errors)
    flash(request, f"商品「{product.name}」新增成功。")
    return redirect("/products")


@router.get("/{p_id}/edit")
def show_edit(request: Request, p_id: RecordId, session: SessionDep):
    product = ProductController(session).get(p_id)
    form = {
        "name": product.name,
        "category_id": product.category_id,
        "unit_id": product.unit_id,
        "price": product.price,
        "description": product.description,
        "note": product.note,
    }
    return _render_form(request, session, form, errors={}, product=product)


@router.post("/{p_id}/edit")
def update(request: Request, p_id: RecordId, form: FormDep, session: SessionDep):
    controller = ProductController(session)
    try:
        controller.update(p_id, form)
    except BusinessError as error:
        return _render_form(request, session, form, error.errors, product=controller.get(p_id))
    flash(request, "商品更新成功。")
    return redirect("/products")


@router.post("/{p_id}/deactivate")
def deactivate(request: Request, p_id: RecordId, session: SessionDep):
    ProductController(session).deactivate(p_id)
    flash(request, "商品已停用。")
    return redirect("/products")


@router.post("/{p_id}/reactivate")
def reactivate(request: Request, p_id: RecordId, session: SessionDep):
    ProductController(session).reactivate(p_id)
    flash(request, "商品已重新啟用。")
    return redirect("/products")
