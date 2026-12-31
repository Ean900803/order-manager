"""應用程式進入點：組裝各 domain 模組的畫面路由與共用錯誤處理。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.sessions import SessionMiddleware

from app import models  # noqa: F401  載入所有 models，見 app/models.py
from app.auth.controller import LoginRequired
from app.auth.views import router as auth_router
from app.category.views import router as category_router
from app.core.config import SECRET_KEY, SESSION_HTTPS_ONLY
from app.core.database import Base, engine
from app.core.security import is_cross_site_post
from app.core.templating import redirect, render
from app.customer.views import router as customer_router
from app.inventory.views import router as inventory_router
from app.order.views import router as order_router
from app.product.views import router as product_router
from app.stock_entry.views import router as stock_entry_router
from app.system_user.views import router as system_user_router
from app.unit.views import router as unit_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(engine)  # 只建立不存在的資料表，不會更動既有資料
    yield


app = FastAPI(
    title="訂單庫存管理系統", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
)


@app.middleware("http")
async def reject_cross_site_post(request: Request, call_next):
    if is_cross_site_post(request):
        return PlainTextResponse("拒絕跨站請求", status_code=403)
    return await call_next(request)


app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",  # 其他網站送出的 POST 不會帶上登入 cookie
    https_only=SESSION_HTTPS_ONLY,
    max_age=8 * 60 * 60,
)


@app.exception_handler(LoginRequired)
def handle_login_required(_request: Request, _error: LoginRequired):
    return redirect("/login")


@app.exception_handler(HTTPException)
def handle_http_error(request: Request, error: HTTPException):
    return render(request, "error.html", status_code=error.status_code, message=error.detail)


@app.exception_handler(RequestValidationError)
def handle_invalid_url(request: Request, _error: RequestValidationError):
    return render(request, "error.html", status_code=422, message="網址或查詢條件格式不正確")


@app.get("/")
def home():
    return redirect("/orders")


for router in (
    auth_router,
    order_router,
    inventory_router,
    stock_entry_router,
    product_router,
    category_router,
    unit_router,
    customer_router,
    system_user_router,
):
    app.include_router(router)

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
