"""Schema dữ liệu cho API đánh giá sau tất toán (FR-30) và phản hồi của cửa hàng (FR-31)."""

from typing import Any, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class OrderReviewCreateSchema(BaseModel):
    """Dữ liệu khách thuê gửi lên để chấm điểm (1-5 sao) và nhận xét về xe và cửa hàng."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    order_id: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("order_id", "orderId", "order"),
    )
    rating: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices("rating", "overall_rating", "stars", "so_sao", "số_sao"),
        description="Số sao đánh giá chung (1-5) nếu không tách riêng xe/cửa hàng",
    )
    vehicle_rating: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices("vehicle_rating", "vehicleRating", "car_rating", "rating_vehicle"),
        description="Số sao đánh giá xe (1-5)",
    )
    store_rating: Optional[Any] = Field(
        default=None,
        validation_alias=AliasChoices("store_rating", "storeRating", "shop_rating", "service_rating", "rating_store"),
        description="Số sao đánh giá cửa hàng (1-5)",
    )
    comment: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("comment", "review", "content", "nhan_xet", "nhận_xét", "text"),
        description="Nhận xét chung về trải nghiệm thuê xe",
    )
    vehicle_comment: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("vehicle_comment", "vehicleComment", "car_comment"),
        description="Nhận xét riêng về xe",
    )
    store_comment: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("store_comment", "storeComment", "shop_comment"),
        description="Nhận xét riêng về cửa hàng",
    )
    tags: Any = Field(
        default_factory=list,
        validation_alias=AliasChoices("tags", "review_tags", "labels"),
        description="Thẻ nhận xét nhanh (VD: Xe sạch sẽ, Giao đúng hẹn)",
    )
    images: Any = Field(
        default_factory=list,
        validation_alias=AliasChoices("images", "photos", "image_urls", "photo_urls", "imageUrls", "photoUrls"),
        description="Ảnh đính kèm đánh giá (tùy chọn)",
    )


class ReviewReplyCreateSchema(BaseModel):
    """Dữ liệu cửa hàng gửi lên khi phản hồi công khai một đánh giá."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    reply_content: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("reply_content", "reply", "content", "response", "phan_hoi", "phản_hồi", "message"),
        description="Nội dung phản hồi công khai của cửa hàng (chỉ được gửi 1 lần)",
    )
