"""員工控制器。[SD 3.2.6 循序圖 - 管理員工任職狀態] [SD 3.2.12 循序圖 - 新增員工帳號]"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Page, lock_or_404, paginate
from app.core.validation import BusinessError, FormReader
from app.system_user.enums import EmploymentStatus, Role
from app.system_user.models import SystemUser

MIN_PASSWORD_LENGTH = 8


class EmployeeController:
    def __init__(self, session: Session):
        self.session = session

    def list(self, page: int) -> Page:
        return paginate(self.session, select(SystemUser).order_by(SystemUser.eid), page)

    def create(self, form: Mapping[str, Any]) -> SystemUser:
        # Step 5：驗證資料完整性及帳號是否重複 [SD 2.3.12 活動圖]
        reader = FormReader(form)
        username = reader.text("username", "帳號", max_length=20)
        name = reader.text("name", "姓名", max_length=20)
        phone = reader.text("phone", "手機", max_length=10)
        address = reader.text("address", "地址", max_length=100, required=False)

        password = str(form.get("password") or "")  # 密碼保留原樣，不去除空白
        if not MIN_PASSWORD_LENGTH <= len(password) <= 128:
            reader.errors["password"] = f"密碼長度需為 {MIN_PASSWORD_LENGTH} 到 128 個字"
        if phone and not (phone.isascii() and phone.isdigit() and len(phone) == 10):
            reader.errors["phone"] = "手機號碼需為 10 位數字"
        if reader.raw("role") not in list(Role):
            reader.errors["role"] = "請選擇職位"

        same_username = select(SystemUser).where(SystemUser.username == username)
        if username and self.session.scalar(same_username):
            reader.errors["username"] = "此帳號已存在"
        reader.raise_if_invalid()

        # Step 6-8：建立並儲存員工
        employee = SystemUser.create_employee(
            username=username,
            password=password,
            name=name,
            phone=phone,
            address=address,
            role=Role(reader.raw("role")),
        )
        self.session.add(employee)
        self.session.commit()
        return employee

    def update_employment_status(
        self, eid: int, new_status: EmploymentStatus, operator: SystemUser
    ) -> SystemUser:
        if eid == operator.eid:
            raise BusinessError("不能變更自己的任職狀態。")

        # Step 7-9：更改並儲存狀態
        employee = lock_or_404(self.session, SystemUser, eid)
        employee.update_employment_status(new_status)
        self.session.commit()
        return employee
