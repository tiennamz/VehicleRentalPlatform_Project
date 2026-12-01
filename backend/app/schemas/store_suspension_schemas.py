"""Schema dữ liệu cho quy tắc BR-08: Tạm khóa gian hàng khi tỷ lệ hủy đơn vượt 20%."""

from decimal import Decimal
from typing import Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class StoreCancelOrderSchema(BaseModel):
    """Dữ liệu cửa hàng gửi lên khi hủy/từ chối đơn thuê."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    reason: str = Field(
        ...,
        min_length=3,
        max_length=500,
        validation_alias=AliasChoices("reason", "cancel_reason", "rejection_reason", "ly_do"),
        description="Lý do cửa hàng hủy/từ chối đơn thuê (tối thiểu 3 ký tự)",
    )


class StoreUnlockSchema(BaseModel):
    """Dữ liệu quản trị viên gửi lên khi mở khóa tạm khóa gian hàng."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    unlock_reason: Optional[str] = Field(
        default="Quản trị viên xác nhận mở khóa gian hàng.",
        max_length=500,
        validation_alias=AliasChoices("unlock_reason", "reason", "note", "ly_do"),
    )


class StoreEvaluateBatchSchema(BaseModel):
    """Tham số rà soát BR-08 theo cửa sổ ngày và ngưỡng phần trăm."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    window_days: int = Field(default=30, ge=1, le=365)
    threshold_percent: Decimal = Field(default=Decimal("20.00"), gt=Decimal("0"), le=Decimal("100"))
