"""⑤ 영업 이벤트 알림 — Sales Event Alert + Google Calendar (기획안 §3-⑤)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from loguru import logger

from config.settings import settings
from core.sfdc_client import SFDCClient

RENEWAL_ALERT_DAYS = [90, 60, 30, 14, 7]


@dataclass
class SalesEvent:
    event_type: str              # renewal | close_imminent | stalled | promo_expiry
    account_name: str
    opp_name: Optional[str]
    event_date: date
    days_remaining: int
    amount: Optional[float]
    description: str
    priority: str                # HIGH | MEDIUM | LOW


class SalesEventAlert:
    def __init__(self, sfdc: SFDCClient):
        self.sfdc = sfdc
        self._calendar_service = None

    def _get_calendar_service(self):
        if settings.demo_mode:
            return None
        if self._calendar_service is None:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            from google.auth.transport.requests import Request
            import os, pickle

            creds = None
            token_path = settings.google_token_file
            if os.path.exists(token_path):
                with open(token_path, "rb") as f:
                    creds = pickle.load(f)
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
            self._calendar_service = build("calendar", "v3", credentials=creds)
        return self._calendar_service

    def scan_renewal_alerts(self, days_ahead: int = 90) -> list[SalesEvent]:
        accounts = self.sfdc.get_renewal_alerts(days_ahead)
        events = []
        for account in accounts:
            if account.contract_end_date is None:
                continue
            remaining = (account.contract_end_date - date.today()).days
            priority = "HIGH" if remaining <= 30 else ("MEDIUM" if remaining <= 60 else "LOW")
            events.append(SalesEvent(
                event_type="renewal",
                account_name=account.name,
                opp_name=None,
                event_date=account.contract_end_date,
                days_remaining=remaining,
                amount=None,
                description=(
                    f"계약 갱신 D-{remaining} | {account.name} | "
                    f"담당 Contact: {account.primary_contact_name or '미입력'}"
                ),
                priority=priority,
            ))
        return sorted(events, key=lambda e: e.days_remaining)

    def scan_close_imminent(self, days_ahead: int = 30) -> list[SalesEvent]:
        opps = self.sfdc.get_opportunities_by_owner()
        events = []
        cutoff = date.today() + timedelta(days=days_ahead)
        for opp in opps:
            if opp.close_date and opp.close_date <= cutoff:
                remaining = (opp.close_date - date.today()).days
                events.append(SalesEvent(
                    event_type="close_imminent",
                    account_name=opp.account_name,
                    opp_name=opp.name,
                    event_date=opp.close_date,
                    days_remaining=remaining,
                    amount=opp.amount,
                    description=(
                        f"Close Date D-{remaining} | {opp.name} | "
                        f"{opp.amount:,.0f}원 | {opp.stage.value} | "
                        f"MEDDPICC {opp.meddpicc_total_score or '?'}점"
                    ),
                    priority="HIGH" if remaining <= 14 else "MEDIUM",
                ))
        return events

    def register_calendar_event(
        self, event: SalesEvent, calendar_id: str | None = None
    ) -> str:
        if settings.demo_mode:
            logger.info(f"[DEMO] Google Calendar 등록: {event.description}")
            return f"DEMO_CALENDAR_EVENT_{event.account_name}"

        service = self._get_calendar_service()
        cal_id = calendar_id or settings.google_calendar_id
        body = {
            "summary": f"[Aero] {event.event_type.upper()} — {event.account_name}",
            "description": event.description,
            "start": {"date": event.event_date.isoformat()},
            "end": {"date": event.event_date.isoformat()},
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "popup", "minutes": 24 * 60},
                    {"method": "email", "minutes": 24 * 60 * 3},
                ],
            },
            "colorId": "11" if event.priority == "HIGH" else "5",
        }
        created = service.events().insert(calendarId=cal_id, body=body).execute()
        return created.get("id", "")

    def generate_alert_report(self) -> str:
        renewal = self.scan_renewal_alerts()
        close_imminent = self.scan_close_imminent()

        lines = [
            "# 영업 이벤트 알림 리포트",
            f"*{datetime.now().strftime('%Y-%m-%d %H:%M')} 기준*",
            "",
        ]

        if renewal:
            lines.append("## 🔔 계약 갱신 알림")
            for e in renewal:
                icon = "🔴" if e.priority == "HIGH" else ("🟡" if e.priority == "MEDIUM" else "🟢")
                lines.append(f"{icon} D-{e.days_remaining} | **{e.account_name}** | {e.event_date}")
            lines.append("")

        if close_imminent:
            lines.append("## ⏰ Close Date 임박")
            for e in close_imminent:
                icon = "🔴" if e.priority == "HIGH" else "🟡"
                amount_str = f"{e.amount:,.0f}원" if e.amount else "금액 미설정"
                lines.append(f"{icon} D-{e.days_remaining} | **{e.opp_name}** | {amount_str}")
            lines.append("")

        if not renewal and not close_imminent:
            lines.append("✅ 이번 주 임박한 영업 이벤트가 없습니다.")

        lines.append("---")
        lines.append("Google Calendar에 알림을 등록하시겠습니까? (Y/N)")
        return "\n".join(lines)
