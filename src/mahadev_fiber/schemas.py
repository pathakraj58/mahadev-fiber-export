"""Validated API request and response models."""
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from pydantic import AnyHttpUrl, BaseModel, Field, StringConstraints

CompanyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=250)]
ProductName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=250)]
CountryCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]

class LeadType(StrEnum):
    BUYER = "buyer"
    SELLER = "seller"
    BOTH = "both"

class LeadCreate(BaseModel):
    """A sourced buyer/seller lead awaiting human review."""
    company_name: CompanyName
    lead_type: LeadType
    product_or_service: ProductName
    source_url: AnyHttpUrl
    country_code: CountryCode | None = None
    website: AnyHttpUrl | None = None
    requirement: str | None = Field(default=None, max_length=10000)
    source_note: str | None = Field(default=None, max_length=5000)
    quantity: Decimal | None = Field(default=None, gt=0)
    quantity_unit: str | None = Field(default=None, max_length=50)

class LeadAccepted(BaseModel):
    """Acknowledgement after lead and source evidence are stored."""
    company_id: str
    lead_id: str
    status: str = "review_required"
    requires_human_review: bool = True
