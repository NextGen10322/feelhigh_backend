from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, field_validator


# ---------- USER ----------

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    phone: str
    gender: Optional[str] = None
    address: Optional[str] = None
    password: str


class UserLogin(BaseModel):
    email_or_phone: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    gender: Optional[str] = None
    address: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- SELLER ----------

class SellerLogin(BaseModel):
    email: EmailStr
    password: str


class SellerOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    password_plain: Optional[str] = None
    is_active: bool

    class Config:
        from_attributes = True


class SellerProfileOut(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    is_active: bool

    class Config:
        from_attributes = True


# ---------- CATEGORY ----------

class CategoryCreate(BaseModel):
    name: str


class CategoryOut(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


# ---------- PRODUCT ----------

class ProductCreate(BaseModel):
    name: str
    category_id: int
    price: float
    discount: Optional[float] = 0
    quantity: int
    image_1: Optional[str] = None
    image_2: Optional[str] = None
    image_3: Optional[str] = None
    description: Optional[str] = None
    customization_available: Optional[bool] = False


class ProductUpdate(BaseModel):
    price: Optional[float] = None
    discount: Optional[float] = None
    quantity: Optional[int] = None
    is_active: Optional[bool] = None


class ProductOut(BaseModel):
    id: int
    product_code: str
    name: str
    category_id: int
    category: Optional[str] = None
    seller_id: Optional[int] = None
    price: float
    discount: float
    quantity: int
    image_1: Optional[str] = None
    image_2: Optional[str] = None
    image_3: Optional[str] = None
    description: Optional[str] = None
    customization_available: bool
    is_active: bool

    @field_validator("category", mode="before")
    @classmethod
    def extract_category_name(cls, v):
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if hasattr(v, "name"):
            return v.name
        if isinstance(v, dict):
            return v.get("name")
        return str(v)

    class Config:
        from_attributes = True


# ---------- CART / ORDER ITEM ----------

class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int
    is_customized: Optional[bool] = False
    customization_instructions: Optional[str] = None
    whatsapp_number: Optional[str] = None
    customization_image_urls: Optional[List[str]] = []


# ---------- ORDER ----------

class OrderCreate(BaseModel):
    user_id: Optional[int] = None
    guest_name: str
    guest_email: str
    guest_phone: str
    guest_address: str
    guest_pin_code: Optional[str] = None
    guest_city: Optional[str] = None
    guest_state: Optional[str] = None
    payment_method: str = "online"   # notun
    items: List[OrderItemCreate]


class OrderOut(BaseModel):
    id: int
    order_code: str
    guest_name: str
    guest_phone: str
    subtotal: float
    delivery_charge: float
    discount: float
    platform_fee_total: float
    total: float
    payment_method: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class PlatformSettingsOut(BaseModel):
    platform_fee: float

    class Config:
        from_attributes = True


class PlatformSettingsUpdate(BaseModel):
    platform_fee: float



class OrderTrackRequest(BaseModel):
    order_code: str
    phone_or_email: str


class OrderStatusUpdate(BaseModel):
    status: str
    rejection_reason: Optional[str] = None


# ---------- SUPPORT ----------

class SupportTicketCreate(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    order_code: Optional[str] = None
    issue_type: str
    message: str


class SupportTicketOut(BaseModel):
    id: int
    name: str
    issue_type: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
        

class SellerApplicationCreate(BaseModel):
    company_name: str
    email: EmailStr
    phone: str
    product_details: str


class SellerApplicationOut(BaseModel):
    id: int
    company_name: str
    email: str
    phone: str
    product_details: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
        
        
class PaymentCreate(BaseModel):
    order_id: int
    amount: float
    utr_reference: Optional[str] = None


class PaymentOut(BaseModel):
    id: int
    order_id: int
    amount: float
    utr_reference: Optional[str] = None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class PaymentSettingsUpdate(BaseModel):
    qr_image_url: Optional[str] = None
    upi_id: Optional[str] = None


class PaymentSettingsOut(BaseModel):
    qr_image_url: Optional[str] = None
    upi_id: Optional[str] = None

    class Config:
        from_attributes = True

class ProductReviewCreate(BaseModel):
    product_id: int
    reviewer_email: EmailStr
    rating: int
    comment: Optional[str] = None


class ProductReviewOut(BaseModel):
    id: int
    product_id: int
    reviewer_email: str
    rating: int
    comment: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SellerProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    company_name: Optional[str] = None
    address: Optional[str] = None
    pan_image_url: Optional[str] = None
    aadhar_image_url: Optional[str] = None
    upi_id: Optional[str] = None
    qr_image_url: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    bank_holder_name: Optional[str] = None


class SellerProfileOut(BaseModel):
    full_name: Optional[str] = None
    company_name: Optional[str] = None
    address: Optional[str] = None
    pan_image_url: Optional[str] = None
    aadhar_image_url: Optional[str] = None
    upi_id: Optional[str] = None
    qr_image_url: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    bank_holder_name: Optional[str] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SellerPayoutOut(BaseModel):
    id: int
    order_id: int
    amount: float
    status: str
    created_at: datetime
    paid_at: Optional[datetime] = None

    class Config:
        from_attributes = True
