from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime
from enum import Enum


class OpportunityStage(str, Enum):
    PROSPECTING = "Prospecting"
    DISCOVERY = "Discovery"
    PROPOSAL = "Proposal"
    NEGOTIATION = "Negotiation"
    CLOSED_WON = "Closed Won"
    CLOSED_LOST = "Closed Lost"
    AT_RISK = "At Risk"


class Opportunity(BaseModel):
    id: str
    name: str
    account_id: str
    account_name: str
    owner_id: str
    owner_name: str
    stage: OpportunityStage
    amount: float = 0.0
    close_date: Optional[date] = None
    description: Optional[str] = None
    next_step: Optional[str] = None
    probability: float = 0.0
    contract_end_date: Optional[date] = None
    last_activity_date: Optional[datetime] = None

    # MEDDPICC 커스텀 필드 (SFDC Custom Fields)
    meddpicc_total_score: Optional[int] = Field(None, alias="MEDDPICC_Total_Score__c")
    meddpicc_grade: Optional[str] = Field(None, alias="MEDDPICC_Grade__c")
    meddpicc_m_score: Optional[int] = Field(None, alias="MEDDPICC_M_Score__c")
    meddpicc_e_score: Optional[int] = Field(None, alias="MEDDPICC_E_Score__c")
    meddpicc_d1_score: Optional[int] = Field(None, alias="MEDDPICC_D1_Score__c")
    meddpicc_d2_score: Optional[int] = Field(None, alias="MEDDPICC_D2_Score__c")
    meddpicc_p_score: Optional[int] = Field(None, alias="MEDDPICC_P_Score__c")
    meddpicc_i_score: Optional[int] = Field(None, alias="MEDDPICC_I_Score__c")
    meddpicc_c1_score: Optional[int] = Field(None, alias="MEDDPICC_C1_Score__c")
    meddpicc_c2_score: Optional[int] = Field(None, alias="MEDDPICC_C2_Score__c")
    meddpicc_weak_items: Optional[str] = Field(None, alias="MEDDPICC_Weak_Items__c")
    meddpicc_next_steps: Optional[str] = Field(None, alias="MEDDPICC_Next_Steps__c")
    meddpicc_last_scored: Optional[datetime] = Field(None, alias="MEDDPICC_Last_Scored__c")

    model_config = {"populate_by_name": True}

    @property
    def hygiene_score(self) -> float:
        required_fields = [
            self.amount, self.close_date, self.next_step,
            self.description, self.probability
        ]
        filled = sum(1 for f in required_fields if f is not None and f != 0)
        return round(filled / len(required_fields) * 100, 1)

    @property
    def days_to_close(self) -> Optional[int]:
        if self.close_date:
            return (self.close_date - date.today()).days
        return None
