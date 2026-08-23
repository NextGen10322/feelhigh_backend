import enum
from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Boolean, Float, DateTime,
    ForeignKey, Text, Enum
)
from sqlalchemy.orm import relationship

from db import Base


class OrderStatus(str, enum.Enum):
    PLACED = "placed"
    ACCEPTED = "accepted"
    PACKING = "packing"
    SHIPPING = "shipping"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    PAYMENT_INCOMPLETE = "payment_incomplete"


class TicketStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, unique=True, index=True, nullable=False)
    gender = Column(String, nullable=True)
    address = Column(String, nullable=True)
    password_hash = Column(String, nullable=False)
    is_banned = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    orders = relationship("Order", back_populates="user")


class Seller(Base):
    __tablename__ = "sellers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, nullable=False)
    password_hash = Column(String, nullable=False)
    password_plain = Column(String, nullable=False) 
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    products = relationship("Product", back_populates="seller")
    profile = relationship("SellerProfile", uselist=False)



class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    products = relationship("Product", back_populates="category")


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    product_code = Column(String, unique=True, index=True, nullable=False)  # FH-MUG-00124
    name = Column(String, nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    seller_id = Column(Integer, ForeignKey("sellers.id"), nullable=True)  
    price = Column(Float, nullable=False)
    discount = Column(Float, nullable=True, default=0)
    quantity = Column(Integer, nullable=False, default=0)
    image_1 = Column(String, nullable=True)
    image_2 = Column(String, nullable=True)
    image_3 = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    customization_available = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    category = relationship("Category", back_populates="products")
    seller = relationship("Seller", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    order_code = Column(String, unique=True, index=True, nullable=False)  # FH202607230001
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # null = guest order
    guest_name = Column(String, nullable=False)
    guest_email = Column(String, nullable=False)
    guest_phone = Column(String, nullable=False)
    guest_address = Column(String, nullable=False)
    guest_pin_code = Column(String, nullable=True)
    guest_city = Column(String, nullable=True)
    guest_state = Column(String, nullable=True)
    subtotal = Column(Float, nullable=False)
    delivery_charge = Column(Float, default=0)
    discount = Column(Float, default=0)
    platform_fee_total = Column(Float, default=0)
    total = Column(Float, nullable=False)
    
    payment_method = Column(String, default="online")   # "online" or "cod"
    status = Column(Enum(OrderStatus), default=OrderStatus.PLACED)
    rejection_reason = Column(String, nullable=True)

    delivery_boy_name = Column(String, nullable=True)     # notun
    delivery_boy_phone = Column(String, nullable=True)    # notun

    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")
    status_logs = relationship("OrderStatusLog", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    seller_id = Column(Integer, ForeignKey("sellers.id"), nullable=True)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    discount = Column(Float, default=0)
    final_price = Column(Float, nullable=False)
    is_customized = Column(Boolean, default=False)
    customization_instructions = Column(Text, nullable=True)
    whatsapp_number = Column(String, nullable=True)
    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")
    customization_images = relationship("CustomizationImage", back_populates="order_item")


class CustomizationImage(Base):
    __tablename__ = "customization_images"
    id = Column(Integer, primary_key=True, index=True)
    order_item_id = Column(Integer, ForeignKey("order_items.id"), nullable=False)
    image_url = Column(String, nullable=False)
    order_item = relationship("OrderItem", back_populates="customization_images")


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    order_code = Column(String, nullable=True)
    issue_type = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    status = Column(Enum(TicketStatus), default=TicketStatus.OPEN)
    created_at = Column(DateTime, default=datetime.utcnow)
    
class SellerApplication(Base):
    __tablename__ = "seller_applications"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    phone = Column(String, nullable=False)
    product_details = Column(Text, nullable=False)
    status = Column(String, default="new")  # new / contacted / closed
    created_at = Column(DateTime, default=datetime.utcnow)
    
    
class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    amount = Column(Float, nullable=False)
    utr_reference = Column(String, nullable=True)  
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)

    order = relationship("Order")


class PaymentSettings(Base):
    __tablename__ = "payment_settings"

    id = Column(Integer, primary_key=True, index=True)
    qr_image_url = Column(String, nullable=True)
    upi_id = Column(String, nullable=True)


class OrderStatusLog(Base):
    __tablename__ = "order_status_logs"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    status = Column(String, nullable=False)
    changed_at = Column(DateTime, default=datetime.utcnow)

    order = relationship("Order", back_populates="status_logs")


class ProductReview(Base):
    __tablename__ = "product_reviews"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    reviewer_email = Column(String, nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product")


class PlatformSettings(Base):
    __tablename__ = "platform_settings"

    id = Column(Integer, primary_key=True, index=True)
    platform_fee = Column(Float, default=10.0)   # per product/item


class SellerProfile(Base):
    __tablename__ = "seller_profiles"

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("sellers.id"), unique=True, nullable=False)

    full_name = Column(String, nullable=True)
    company_name = Column(String, nullable=True)
    address = Column(String, nullable=True)

    pan_image_url = Column(String, nullable=True)
    aadhar_image_url = Column(String, nullable=True)

    upi_id = Column(String, nullable=True)
    qr_image_url = Column(String, nullable=True)

    bank_account_number = Column(String, nullable=True)
    bank_ifsc = Column(String, nullable=True)
    bank_holder_name = Column(String, nullable=True)

    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    seller = relationship("Seller")


class PayoutStatus(str, enum.Enum):
    PENDING = "pending"
    PAID = "paid"


class SellerPayout(Base):
    __tablename__ = "seller_payouts"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    seller_id = Column(Integer, ForeignKey("sellers.id"), nullable=False)
    amount = Column(Float, nullable=False)   # Product price total only (excluding platform fee)
    status = Column(Enum(PayoutStatus), default=PayoutStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)   # 24hr timer start
    paid_at = Column(DateTime, nullable=True)

    order = relationship("Order")
    seller = relationship("Seller")
