"""Schema dữ liệu cho API lập biên bản giao xe (FR-26).

Payload được chấp nhận với nhiều tên field khác nhau (tiếng Việt / tiếng Anh)
để tương thích với cả client web và client di động.
"""

from typing import Any, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.utils.handover_report_utils import HANDOVER_REPORT_MIN_IMAGES


class HandoverImageSchema(BaseModel):
    """Một ảnh trong biên bản: đường dẫn/base64 và góc chụp (tùy chọn)."""

    model_config = ConfigDict(extra="ignore")

    url: str = Field(description="URL, base64 hoặc tên file đã upload")
    angle: Optional[str] = Field(default=None, description="Góc chụp: trước/sau/trái/phải/nội thất/đồng hồ")


class HandoverReportCreateSchema(BaseModel):
    """Dữ liệu nhân viên gửi lên khi lập biên bản giao xe."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    images: List[Any] = Field(
        default_factory=list,
        validation_alias=AliasChoices(
            "images", "photos", "image_urls", "photo_urls", "handover_images",
            "vehicle_images", "imageUrls", "photoUrls", "image", "photo",
        ),
        description="Tối thiểu 6 ảnh xe theo các góc quy định",
    )
    mileage_km: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices(
            "mileage_km", "odometer_km", "current_mileage_km", "current_km",
            "current_mileage", "mileage", "odometer", "km", "so_km", "số_km",
        ),
        description="Số ki-lô-mét hiện tại của xe",
    )
    fuel_level: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices(
            "fuel_level", "fuel_level_percent", "fuel_percent", "fuel_percentage",
            "current_fuel", "fuel", "gas_level", "battery_level", "muc_xang", "mức_xăng",
        ),
        description="Mức xăng hiện tại (%, phân số hoặc 'Đầy'/'Full'/'0')",
    )
    note: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("note", "notes", "condition_note", "description", "ghi_chu", "comment"),
        description="Ghi chú tình trạng xe",
    )
    order_id: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("order_id", "orderId", "order"),
    )

    @field_validator("images")
    @classmethod
    def validate_images_count(cls, value: List[Any]) -> List[Any]:
        # multipart upload không nằm trong field này; service sẽ gộp file vào rồi
        # kiểm tra tổng số ảnh (tối thiểu 6) sau khi chuẩn hoá.
        if value and len(value) < HANDOVER_REPORT_MIN_IMAGES:
            raise ValueError("Biên bản giao xe cần tối thiểu 6 ảnh xe theo các góc quy định.")
        return value
