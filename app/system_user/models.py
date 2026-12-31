from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.security import hash_password, verify_password
from app.system_user.enums import EmploymentStatus, Role


def _enum_column(enum_class):
    # 存 enum 的值（如 "sales"）而非名稱，與規格書列舉文字一致
    return Enum(
        enum_class, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]
    )


# [SD 3.1.1 類別圖 - 系統使用者]
# 規格書中進貨 restockedBy 的型別 Employee、循序圖 3.2.6 的「員工」都是指這個類別
class SystemUser(Base):
    __tablename__ = "system_users"

    eid: Mapped[int] = mapped_column("eId", primary_key=True)
    username: Mapped[str] = mapped_column(String(20), unique=True)
    _password_hash: Mapped[str] = mapped_column("password_hash", String(200))  # - passwordHash
    name: Mapped[str] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(20))
    address: Mapped[str] = mapped_column(String(100), default="")
    role: Mapped[Role] = mapped_column(_enum_column(Role))
    employment_status: Mapped[EmploymentStatus] = mapped_column(  # employmentStatus
        _enum_column(EmploymentStatus), default=EmploymentStatus.ACTIVE
    )
    # 規格書外的技術欄位：登入時寫進 cookie，數字不同即代表該次登入已失效
    session_version: Mapped[int] = mapped_column(default=1)

    @classmethod
    def create_employee(
        cls, username: str, password: str, name: str, phone: str, address: str, role: Role
    ) -> "SystemUser":
        """[SD 3.2.12 循序圖 Step 6: createEmployee()]"""
        return cls(
            username=username,
            _password_hash=hash_password(password),
            name=name,
            phone=phone,
            address=address,
            role=role,
            employment_status=EmploymentStatus.ACTIVE,
            session_version=1,
        )

    def login(self, password: str) -> bool:
        """[SD 3.2.7 循序圖 Step 5: login(password)] 密碼正確且在職才算成功。"""
        is_active = self.employment_status is EmploymentStatus.ACTIVE
        return verify_password(password, self._password_hash) and is_active

    def logout(self) -> None:
        """讓此人目前所有登入（含其他裝置）立即失效。"""
        self.session_version += 1

    def update_employment_status(self, new_status: EmploymentStatus) -> None:
        """[SD 3.2.6 循序圖 Step 7: updateEmploymentStatus(newStatus)] 離職時一併強制登出。"""
        self.employment_status = new_status
        if new_status is EmploymentStatus.INACTIVE:
            self.logout()

    @property
    def is_privileged(self) -> bool:
        """[SD 2.1 使用案例圖] 具權限的在職人員 = 業務、主管、管理員。"""
        return self.role is not Role.EMPLOYEE

    @property
    def is_administrator(self) -> bool:
        return self.role is Role.ADMINISTRATOR
