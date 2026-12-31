from enum import StrEnum


# [SD 3.1.1 類別圖 - 列舉 訂單狀態]
class OrderStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return {
            OrderStatus.PENDING: "待確認",
            OrderStatus.CONFIRMED: "已確認",
            OrderStatus.COMPLETED: "已完成",
            OrderStatus.CANCELLED: "已取消",
        }[self]
