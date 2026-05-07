"""SFDC API 클라이언트 — 읽기/쓰기 + Demo 모드 지원."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

from loguru import logger

from config.settings import settings
from models import Account, Opportunity, OpportunityStage


class SFDCClient:
    def __init__(self):
        self._sf = None
        if not settings.demo_mode:
            self._connect()

    def _connect(self):
        from simple_salesforce import Salesforce
        self._sf = Salesforce(
            username=settings.sfdc_username,
            password=settings.sfdc_password,
            security_token=settings.sfdc_security_token,
            domain=settings.sfdc_domain,
        )
        logger.info("SFDC 연결 완료")

    # ─── 조회 ───────────────────────────────────────────────────
    def get_opportunity(self, opp_id: str) -> Optional[Opportunity]:
        if settings.demo_mode:
            return self._demo_opportunity(opp_id)
        result = self._sf.Opportunity.get(opp_id)
        return self._parse_opportunity(result)

    def get_opportunities_by_owner(self, owner_id: str = "me") -> list[Opportunity]:
        if settings.demo_mode:
            return self._demo_pipeline()
        soql = f"""
            SELECT Id, Name, AccountId, Account.Name, OwnerId, Owner.Name,
                   StageName, Amount, CloseDate, Description, NextStep, Probability,
                   LastActivityDate,
                   MEDDPICC_Total_Score__c, MEDDPICC_Grade__c,
                   MEDDPICC_M_Score__c, MEDDPICC_E_Score__c,
                   MEDDPICC_D1_Score__c, MEDDPICC_D2_Score__c,
                   MEDDPICC_P_Score__c, MEDDPICC_I_Score__c,
                   MEDDPICC_C1_Score__c, MEDDPICC_C2_Score__c,
                   MEDDPICC_Weak_Items__c, MEDDPICC_Next_Steps__c
            FROM Opportunity
            WHERE OwnerId = '{owner_id}'
              AND IsClosed = false
            ORDER BY CloseDate ASC
        """
        records = self._sf.query_all(soql)["records"]
        return [self._parse_opportunity(r) for r in records]

    def get_account(self, account_id: str) -> Optional[Account]:
        if settings.demo_mode:
            return self._demo_account(account_id)
        result = self._sf.Account.get(account_id)
        return self._parse_account(result)

    def get_stalled_opportunities(self, days: int = 30) -> list[Opportunity]:
        if settings.demo_mode:
            return [o for o in self._demo_pipeline() if o.stage == OpportunityStage.PROPOSAL]
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        soql = f"""
            SELECT Id, Name, AccountId, Account.Name, StageName, Amount, CloseDate,
                   MEDDPICC_Total_Score__c, MEDDPICC_Grade__c
            FROM Opportunity
            WHERE IsClosed = false
              AND LastActivityDate < {cutoff}
            ORDER BY LastActivityDate ASC
        """
        records = self._sf.query_all(soql)["records"]
        return [self._parse_opportunity(r) for r in records]

    def get_renewal_alerts(self, days_ahead: int = 90) -> list[Account]:
        """계약 갱신 D-90 이내 고객 조회."""
        if settings.demo_mode:
            return self._demo_renewal_accounts()
        cutoff = (date.today() + timedelta(days=days_ahead)).isoformat()
        soql = f"""
            SELECT Id, Name, ContractEndDate__c, OwnerId
            FROM Account
            WHERE ContractEndDate__c <= {cutoff}
              AND ContractEndDate__c >= TODAY
            ORDER BY ContractEndDate__c ASC
        """
        records = self._sf.query_all(soql)["records"]
        return [self._parse_account(r) for r in records]

    # ─── 쓰기 (Human-in-the-loop: 항상 preview 후 confirm) ────────
    def update_opportunity(self, opp_id: str, fields: dict) -> bool:
        if settings.demo_mode:
            logger.info(f"[DEMO] SFDC Opportunity {opp_id} 업데이트: {fields}")
            return True
        self._sf.Opportunity.update(opp_id, fields)
        logger.info(f"SFDC Opportunity {opp_id} 업데이트 완료")
        return True

    def create_activity(self, opp_id: str, subject: str, description: str) -> str:
        if settings.demo_mode:
            logger.info(f"[DEMO] SFDC Activity 생성: {subject}")
            return "DEMO_ACTIVITY_ID_001"
        result = self._sf.Task.create({
            "WhatId": opp_id,
            "Subject": subject,
            "Description": description,
            "Status": "Completed",
            "ActivityDate": date.today().isoformat(),
        })
        return result["id"]

    def save_meddpicc_scores(self, opp_id: str, scores: dict) -> bool:
        fields = {
            "MEDDPICC_Total_Score__c": scores.get("total"),
            "MEDDPICC_Grade__c": scores.get("grade"),
            "MEDDPICC_M_Score__c": scores.get("M"),
            "MEDDPICC_E_Score__c": scores.get("E"),
            "MEDDPICC_D1_Score__c": scores.get("D1"),
            "MEDDPICC_D2_Score__c": scores.get("D2"),
            "MEDDPICC_P_Score__c": scores.get("P"),
            "MEDDPICC_I_Score__c": scores.get("I"),
            "MEDDPICC_C1_Score__c": scores.get("C1"),
            "MEDDPICC_C2_Score__c": scores.get("C2"),
            "MEDDPICC_Weak_Items__c": scores.get("weak_items"),
            "MEDDPICC_Next_Steps__c": scores.get("next_steps"),
            "MEDDPICC_Last_Scored__c": datetime.now().isoformat(),
        }
        return self.update_opportunity(opp_id, {k: v for k, v in fields.items() if v is not None})

    # ─── Demo 데이터 ───────────────────────────────────────────
    def _demo_opportunity(self, opp_id: str) -> Opportunity:
        return Opportunity(
            id=opp_id,
            name="A사 AWS MSP 전환 프로젝트",
            account_id="ACC001",
            account_name="A사",
            owner_id="USER001",
            owner_name="홍길동 AE",
            stage=OpportunityStage.PROPOSAL,
            amount=120_000_000,
            close_date=date.today() + timedelta(days=45),
            next_step="CFO와 ROI 미팅 설정",
            description="레거시 IDC에서 AWS MSP로 전환. 연간 $1.2M 규모 예상.",
            probability=60.0,
            last_activity_date=datetime.now() - timedelta(days=5),
            meddpicc_total_score=14,
            meddpicc_grade="B",
        )

    def _demo_pipeline(self) -> list[Opportunity]:
        today = date.today()
        return [
            Opportunity(
                id="OPP001", name="A사 AWS MSP 전환", account_id="ACC001",
                account_name="A사", owner_id="ME", owner_name="홍길동",
                stage=OpportunityStage.PROPOSAL, amount=120_000_000,
                close_date=today + timedelta(days=45), probability=60.0,
                meddpicc_total_score=14, meddpicc_grade="B",
                last_activity_date=datetime.now() - timedelta(days=5),
            ),
            Opportunity(
                id="OPP002", name="B사 GCP 데이터 분석 플랫폼", account_id="ACC002",
                account_name="B사", owner_id="ME", owner_name="홍길동",
                stage=OpportunityStage.NEGOTIATION, amount=85_000_000,
                close_date=today + timedelta(days=20), probability=80.0,
                meddpicc_total_score=19, meddpicc_grade="A",
                last_activity_date=datetime.now() - timedelta(days=2),
            ),
            Opportunity(
                id="OPP003", name="C사 멀티클라우드 컨설팅", account_id="ACC003",
                account_name="C사", owner_id="ME", owner_name="홍길동",
                stage=OpportunityStage.DISCOVERY, amount=45_000_000,
                close_date=today + timedelta(days=90), probability=30.0,
                meddpicc_total_score=8, meddpicc_grade="C",
                last_activity_date=datetime.now() - timedelta(days=32),
            ),
        ]

    def _demo_account(self, account_id: str) -> Account:
        return Account(
            id=account_id, name="A사",
            industry="제조", annual_revenue=50_000_000_000,
            employee_count=3000, tier="Enterprise",
            contract_start_date=date(2024, 1, 1),
            contract_end_date=date.today() + timedelta(days=62),
            csm_name="이CSM", primary_contact_name="김CTO",
            primary_contact_email="cto@a-company.com",
            current_products=["AWS EC2", "AWS RDS", "CloudWatch"],
        )

    def _demo_renewal_accounts(self) -> list[Account]:
        today = date.today()
        return [
            Account(id="ACC001", name="A사", tier="Enterprise",
                    contract_end_date=today + timedelta(days=62),
                    primary_contact_name="김CTO"),
            Account(id="ACC004", name="D사", tier="Mid-Market",
                    contract_end_date=today + timedelta(days=28),
                    primary_contact_name="박팀장"),
        ]

    def _parse_opportunity(self, record: dict) -> Opportunity:
        return Opportunity(
            id=record["Id"],
            name=record["Name"],
            account_id=record.get("AccountId", ""),
            account_name=record.get("Account", {}).get("Name", "") if record.get("Account") else "",
            owner_id=record.get("OwnerId", ""),
            owner_name=record.get("Owner", {}).get("Name", "") if record.get("Owner") else "",
            stage=OpportunityStage(record.get("StageName", "Prospecting")),
            amount=record.get("Amount") or 0.0,
            close_date=date.fromisoformat(record["CloseDate"]) if record.get("CloseDate") else None,
            description=record.get("Description"),
            next_step=record.get("NextStep"),
            probability=record.get("Probability") or 0.0,
            meddpicc_total_score=record.get("MEDDPICC_Total_Score__c"),
            meddpicc_grade=record.get("MEDDPICC_Grade__c"),
        )

    def _parse_account(self, record: dict) -> Account:
        return Account(
            id=record["Id"],
            name=record["Name"],
            contract_end_date=date.fromisoformat(record["ContractEndDate__c"])
            if record.get("ContractEndDate__c") else None,
        )
