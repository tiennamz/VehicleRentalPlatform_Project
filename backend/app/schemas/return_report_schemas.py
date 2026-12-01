"""Schema dữ liệu cho API biên bản nhận lại xe và đối chiếu song song (FR-28)."""

from typing import Any, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.utils.return_report_utils import RETURN_REPORT_MIN_IMAGES


class ReturnReportCreateSchema(BaseModel):
    """Dữ liệu nhân viên cửa hàng gửi lên khi lập biên bản nhận lại xe."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    images: Any = Field(
        default_factory=list,
        validation_alias=AliasChoices(
            "return_images", "return_photos", "return_image_urls", "return_photo_urls",
            "returnImages", "returnPhotos",
            "images", "photos", "image_urls", "photo_urls", "handover_images",
            "vehicle_images", "imageUrls", "photoUrls", "image", "photo",
        ),
        description="Tối thiểu 6 ảnh xe lúc nhận lại theo các góc quy định",
    )
    mileage_km: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices(
            "mileage_km", "return_mileage_km", "odometer_km", "current_mileage_km",
            "current_km", "current_mileage", "mileage", "odometer", "km", "so_km", "số_km",
        ),
        description="Số ki-lô-mét lúc nhận lại xe",
    )
    fuel_level: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices(
            "fuel_level", "return_fuel_level", "fuel_level_percent", "fuel_percent",
            "fuel_percentage", "current_fuel", "fuel", "gas_level", "battery_level",
            "muc_xang", "mức_xăng",
        ),
        description="Mức xăng lúc nhận lại xe (%, phân số hoặc chữ)",
    )
    note: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "note", "notes", "condition_note", "return_note", "description", "ghi_chu", "comment"
        ),
        description="Ghi chú tình trạng xe lúc nhận lại",
    )
    order_id: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("order_id", "orderId", "order"),
    )

    @field_validator("images")
    @classmethod
    def validate_images_count(cls, value: Any) -> Any:
        if isinstance(value, (list, tuple)) and value and len(value) < RETURN_REPORT_MIN_IMAGES:
            raise ValueError("Biên bản nhận lại xe cần tối thiểu 6 ảnh xe theo các góc quy định.")
        return value


class ReturnComparisonConfirmSchema(BaseModel):
    """Ghi chú xác nhận đối chiếu biên bản nhận lại xe từ nhân viên hoặc khách thuê."""

    model_config = ConfigDict(extra="ignore")

    condition_note: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Ghi chú khi xác nhận đối chiếu lúc trả xe",
    )
