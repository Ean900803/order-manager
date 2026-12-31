"""員工管理畫面。[SD 2.1 使用案例圖 - 權限：僅管理員可操作]"""

from fastapi import APIRouter, Depends, Request

from app.auth.controller import CurrentUser, require_administrator
from app.core.database import PageNumber, RecordId, SessionDep
from app.core.templating import flash, redirect, render
from app.core.validation import BusinessError, FormDep
from app.system_user.controller import EmployeeController
from app.system_user.enums import EmploymentStatus

router = APIRouter(prefix="/employees", dependencies=[Depends(require_administrator)])


@router.get("")
def list_employees(request: Request, session: SessionDep, page: PageNumber = 1):
    result = EmployeeController(session).list(page)
    return render(request, "system_user/list.html", page=result)


# [SD 3.2.12 循序圖 - 新增員工帳號]
@router.get("/new")
def show_create(request: Request):
    return render(request, "system_user/form.html", form={}, errors={})


@router.post("/new")
def create(request: Request, form: FormDep, session: SessionDep):
    try:
        employee = EmployeeController(session).create(form)
    except BusinessError as error:
        return render(
            request,
            "system_user/form.html",
            status_code=422,
            form=form,
            errors=error.errors,
        )
    flash(request, f"員工「{employee.name}」新增成功。")
    return redirect("/employees")


# [SD 3.2.6 循序圖 Step 5-11] 彈出視窗按下確定後才會送到這裡
@router.post("/{eid}/employment-status/{new_status}")
def update_employment_status(
    request: Request,
    eid: RecordId,
    new_status: EmploymentStatus,
    user: CurrentUser,
    session: SessionDep,
):
    try:
        employee = EmployeeController(session).update_employment_status(eid, new_status, user)
        flash(request, f"「{employee.name}」的任職狀態已更改為{new_status.label}。")
    except BusinessError as error:
        flash(request, error.message, "danger")
    return redirect("/employees")
