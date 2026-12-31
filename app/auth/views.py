"""登入畫面。[SD 3.2.7 循序圖] [SD 2.3.7 活動圖]"""

from fastapi import APIRouter, Request

from app.auth.controller import CurrentUser, LoginController
from app.core.database import SessionDep
from app.core.templating import redirect, render
from app.core.validation import BusinessError, FormDep

router = APIRouter()


@router.get("/login")
def show_login(request: Request):
    return render(request, "auth/login.html")


@router.post("/login")
def login(request: Request, form: FormDep, session: SessionDep):
    username = str(form.get("username") or "").strip()
    password = str(form.get("password") or "")
    try:
        user = LoginController(session).login(username, password)
    except BusinessError as error:
        return render(
            request,
            "auth/login.html",
            status_code=401,
            username=username,
            error=error.message,
        )

    request.session.clear()
    request.session["eid"] = user.eid
    request.session["session_version"] = user.session_version
    return redirect("/orders")


@router.post("/logout")
def logout(request: Request, user: CurrentUser, session: SessionDep):
    LoginController(session).logout(user)
    request.session.clear()
    return redirect("/login")
