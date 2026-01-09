"""
Database models and schemas
"""
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date
from enum import Enum

class UserRole(str, Enum):
    ADMIN = "admin"
    OWNER = "owner"
    EMPLOYEE = "employee"

class CollectionType(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"

class CollectionStatus(str, Enum):
    PAID = "paid"
    SKIPPED = "skipped"
    PENDING = "pending"

# Authentication Models
class OTPRequest(BaseModel):
    mobile_number: str = Field(..., min_length=10, max_length=10)

class OTPVerify(BaseModel):
    mobile_number: str = Field(..., min_length=10, max_length=10)
    otp_code: str = Field(..., min_length=4, max_length=6)

class LoginResponse(BaseModel):
    session_token: str
    user_id: int
    role: str
    owner_id: Optional[int] = None
    trial_days_remaining: Optional[int] = None

# User Models
class UserCreate(BaseModel):
    mobile_number: str = Field(..., min_length=10, max_length=10)
    role: UserRole
    owner_id: Optional[int] = None

class UserResponse(BaseModel):
    id: int
    mobile_number: str
    role: str
    owner_id: Optional[int]
    is_active: bool
    created_at: str

# Customer Models
class CustomerCreate(BaseModel):
    name: str
    mobile_number: str = Field(..., min_length=10, max_length=10)
    total_amount: float = Field(..., gt=0)
    collection_type: CollectionType
    start_date: date
    duration: int = Field(default=70, ge=1)
    employee_id: Optional[int] = None

class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    mobile_number: Optional[str] = Field(None, min_length=10, max_length=10)
    total_amount: Optional[float] = Field(None, gt=0)
    collection_type: Optional[CollectionType] = None
    start_date: Optional[date] = None
    duration: Optional[int] = Field(None, ge=1)
    employee_id: Optional[int] = None

class CustomerResponse(BaseModel):
    id: int
    owner_id: int
    employee_id: Optional[int]
    name: str
    mobile_number: str
    total_amount: float
    collection_type: str
    start_date: str
    duration: int
    created_at: str

# Collection Models
class CollectionCreate(BaseModel):
    customer_id: int
    day_number: int = Field(..., ge=1, le=70)
    collection_date: date
    amount: Optional[float] = None
    status: CollectionStatus = CollectionStatus.PENDING
    remarks: Optional[str] = None

class CollectionUpdate(BaseModel):
    amount: Optional[float] = None
    status: Optional[CollectionStatus] = None
    remarks: Optional[str] = None
    collection_date: Optional[date] = None

class CollectionResponse(BaseModel):
    id: int
    customer_id: int
    day_number: int
    collection_date: str
    amount: Optional[float]
    status: str
    remarks: Optional[str]
    collected_by: Optional[int]
    collected_at: Optional[str]
    created_at: str
    updated_at: str

# Subscription Models
class SubscriptionResponse(BaseModel):
    id: int
    user_id: int
    trial_start_date: Optional[str]
    trial_end_date: Optional[str]
    subscription_start_date: Optional[str]
    subscription_end_date: Optional[str]
    is_active: bool
    trial_days_remaining: Optional[int] = None

# Dashboard Models
class DashboardStats(BaseModel):
    total_customers: int
    total_collections: int
    pending_collections: int
    paid_collections: int
    skipped_collections: int
    total_amount_collected: float
    total_amount_pending: float

class EmployeeCollectionStats(BaseModel):
    employee_id: int
    employee_name: str
    total_customers: int
    collections_today: int
    total_collected: float

# Report Models
class ReportRequest(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    customer_id: Optional[int] = None
    employee_id: Optional[int] = None
    format: str = Field(default="json", pattern="^(json|csv)$")
