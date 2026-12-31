"""Jinja2 畫面共用工具：頁面輸出、一次性訊息、重新導向。"""

from pathlib import Path

from fastapi import Request
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.order.enums import OrderStatus
from app.system_user.enums import EmploymentStatus, Role

templates = Jinja2Templates(directory=Path(__file__).parent.parent / "templates")
templates.env.globals.update(
    Role=Role,
    EmploymentStatus=EmploymentStatus,
    OrderStatus=OrderStatus,
)


def flash(request: Request, message: str, level: str = "success") -> None:
    """level 對應 Bootstrap alert 樣式：success / warning / danger。"""
    messages = request.session.get("messages", [])
    request.session["messages"] = [*messages, {"text": message, "level": level}]


def render(request: Request, template: str, status_code: int = 200, **context) -> Response:
    context["user"] = getattr(request.state, "user", None)
    context["messages"] = request.session.pop("messages", [])
    return templates.TemplateResponse(request, template, context, status_code=status_code)


def redirect(url: str) -> RedirectResponse:
    # 303：POST 之後一律改用 GET 開新頁，避免重新整理時重複送出
    return RedirectResponse(url, status_code=303)
