"""登入控制器與權限檢查。[SD 3.2.7 循序圖 - 登入系統] [SD 2.1 使用案例圖 - 角色權限]"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionDep
from app.core.validation import BusinessError
from app.system_user.enums import EmploymentStatus
from app.system_user.models import SystemUser


class LoginController:
    def __init__(self, session: Session):
        self.session = session

    def login(self, username: str, password: str) -> SystemUser:
        """[SD 3.2.7 Step 4-7] 失敗原因不細分，避免洩漏帳號是否存在。"""
        user = self.session.scalar(select(SystemUser).where(SystemUser.username == username))
        if user is None or not user.login(password):
            raise BusinessError("登入失敗：帳號或密碼錯誤，或帳號已停用。")
        return user

    def logout(self, user: SystemUser) -> None:
        user.logout()
        self.session.commit()


class LoginRequired(Exception):
    """未登入或登入已失效，由 main.py 統一導回登入畫面。"""


def get_current_user(request: Request, session: SessionDep) -> SystemUser:
    """每次請求都重新查詢使用者，因此離職後既有登入會立即失效。[SD 1.1]"""
    user = session.get(SystemUser, request.session.get("eid", 0))
    is_valid = (
        user is not None
        and user.employment_status is EmploymentStatus.ACTIVE
        and user.session_version == request.session.get("session_version")
    )
    if not is_valid:
        request.session.clear()
        raise LoginRequired

    request.state.user = user  # 供 base.html 顯示姓名與選單
    return user


CurrentUser = Annotated[SystemUser, Depends(get_current_user)]


# [SD 2.1 使用案例圖 - 具權限的在職人員：業務、主管、管理員]
def require_privileged(user: CurrentUser) -> None:
    if not user.is_privileged:
        raise HTTPException(403, "您的職位沒有此功能的權限")


# [SD 2.1 使用案例圖 - 僅管理員]
def require_administrator(user: CurrentUser) -> None:
    if not user.is_administrator:
        raise HTTPException(403, "此功能僅限管理員使用")
