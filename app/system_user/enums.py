from enum import StrEnum


# [SD 3.1.1 類別圖 - 列舉 職位]
class Role(StrEnum):
    EMPLOYEE = "employee"
    SALES = "sales"
    SUPERVISOR = "supervisor"
    ADMINISTRATOR = "administrator"

    @property
    def label(self) -> str:
        return {
            Role.EMPLOYEE: "一般員工",
            Role.SALES: "業務",
            Role.SUPERVISOR: "主管",
            Role.ADMINISTRATOR: "管理員",
        }[self]


# [SD 3.1.1 類別圖 - 列舉 任職狀態]
class EmploymentStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"

    @property
    def label(self) -> str:
        return "在職" if self is EmploymentStatus.ACTIVE else "已離職"
