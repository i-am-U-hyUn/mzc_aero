from pydantic import BaseModel
from typing import Optional
from datetime import date


class Account(BaseModel):
    id: str
    name: str
    industry: Optional[str] = None
    annual_revenue: Optional[float] = None
    employee_count: Optional[int] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    tier: Optional[str] = None          # Enterprise / Mid-Market / SMB
    csm_name: Optional[str] = None
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[str] = None
    current_products: list[str] = []
    notes: Optional[str] = None

    @property
    def days_to_renewal(self) -> Optional[int]:
        if self.contract_end_date:
            return (self.contract_end_date - date.today()).days
        return None
