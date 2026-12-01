"""Schema dữ liệu cho API ghi nhận phí phát sinh và tất toán đơn thuê (FR-29)."""

from typing import Any, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class OrderSurchargeCreateSchema(BaseModel):
    """Dữ liệu nhân viên cửa hàng gửi lên khi ghi nhận phí hư hỏng hoặc trả trễ."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    order_id: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("order_id", "orderId", "order"),
    )
    handover_id: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("handover_id", "handoverId"),
    )
    charge_type: Optional[Any] = Field(
        default="damage",
        validation_alias=AliasChoices(
            "charge_type", "chargeType", "fee_type", "feeType", "type", "loai_phi", "loại_phí"
        ),
        description="Loại phí: damage (hư hỏng), late_return (trả trễ), fuel, other",
    )
    amount: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices(
            "amount", "fee_amount", "feeAmount", "surcharge_amount", "so_tien", "số_tiền", "price"
        ),
        description="Số tiền phí phát sinh (> 0)",
    )
    description: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "description", "reason", "detail", "note", "mo_ta", "mô_tả", "ly_do", "ghi_chu"
        ),
        description="Mô tả chi tiết lý do phát sinh phí",
    )
    images: Any = Field(
        default_factory=list,
        validation_alias=AliasChoices(
            "evidence_images", "evidence_image_urls", "evidenceImages", "proof_images",
            "proof_urls", "damage_images", "images", "photos", "image_urls",
            "photo_urls", "imageUrls", "photoUrls", "image", "photo",
        ),
        description="Danh sách ảnh minh chứng phí phát sinh (tối thiểu 1 ảnh)",
    )


class OrderSettleSchema(BaseModel):
    """Thông tin tùy chọn khi tất toán đơn thuê."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    payment_method: Optional[str] = Field(
        default="Tiền mặt",
        validation_alias=AliasChoices("payment_method", "paymentMethod"),
        description="Tiền mặt, Thẻ tín dụng hoặc Chuyển khoản ngân hàng",
    )
    settlement_note: Optional[str] = Field(
        default=None,
        max_length=500,
        validation_alias=AliasChoices("settlement_note", "note", "ghi_chu"),
    )
    vehicle_status: Optional[str] = Field(
        default="Sẵn sàng",
        validation_alias=AliasChoices("vehicle_status", "vehicleStatus"),
        description="Trạng thái xe sau khi nhận lại (Sẵn sàng hoặc Bảo trì)",
    )
