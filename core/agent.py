"""Aero 메인 Agent — 자연어 명령을 기능 라우팅하는 오케스트레이터."""
from __future__ import annotations

import re
from enum import Enum

from loguru import logger

from core.llm_engine import LLMEngine, get_llm_engine
from core.sfdc_client import SFDCClient
from core.meddpicc_scorer import MEDDPICCScorer
from features.pre_meeting_briefing import PreMeetingBriefing
from features.post_meeting_update import PostMeetingUpdate
from features.meddpicc_scoring import MEDDPICCScoringFeature
from features.smart_email import SmartEmail
from features.cloud_quick_quote import CloudQuickQuote
from features.win_loss_report import WinLossReport
from features.sales_event_alert import SalesEventAlert

INTENT_SYSTEM = """당신은 MZC AI 영업 에이전트 Aero입니다.
사용자 메시지의 의도를 분석하여 다음 중 하나의 코드로만 응답합니다:

CODES:
- PRE_MEETING: 미팅 준비, 브리핑, 고객 정보 요약
- POST_MEETING: 미팅 후 CRM 업데이트, 노트 정리, SFDC 저장
- MEDDPICC_SCORE: MEDDPICC 스코어링, 딜 점수, 자격심사
- PIPELINE_DASHBOARD: 파이프라인 현황, 대시보드, 내 딜 목록
- SMART_EMAIL: 이메일 작성, Follow-up 메일, 고객 이메일
- CLOUD_QUOTE: 클라우드 견적, AWS 가격, GCP 비용, 비교 견적
- WIN_WIRE: Win Wire 작성, Closed Won 보고서
- LOST_REPORT: Lost Report 작성, Closed Lost 분석
- SALES_ALERT: 계약 갱신, 영업 이벤트, Calendar 알림
- HELP: 도움말, 기능 안내

코드 한 단어만 반환하세요."""


class Intent(str, Enum):
    PRE_MEETING = "PRE_MEETING"
    POST_MEETING = "POST_MEETING"
    MEDDPICC_SCORE = "MEDDPICC_SCORE"
    PIPELINE_DASHBOARD = "PIPELINE_DASHBOARD"
    SMART_EMAIL = "SMART_EMAIL"
    CLOUD_QUOTE = "CLOUD_QUOTE"
    WIN_WIRE = "WIN_WIRE"
    LOST_REPORT = "LOST_REPORT"
    SALES_ALERT = "SALES_ALERT"
    HELP = "HELP"
    UNKNOWN = "UNKNOWN"


KEYWORD_MAP = {
    Intent.PRE_MEETING: ["미팅 준비", "브리핑", "준비해줘", "미팅 전"],
    Intent.POST_MEETING: ["미팅 끝", "노트 정리", "CRM 업데이트", "sfdc 저장", "미팅 후"],
    Intent.MEDDPICC_SCORE: ["스코어링", "meddpicc", "딜 점수", "자격심사"],
    Intent.PIPELINE_DASHBOARD: ["파이프라인", "대시보드", "내 딜", "opp 현황", "이번 주 현황"],
    Intent.SMART_EMAIL: ["이메일", "메일 작성", "follow-up", "후속 메일"],
    Intent.CLOUD_QUOTE: ["견적", "aws 가격", "gcp 비용", "cloud quote", "클라우드 비용"],
    Intent.WIN_WIRE: ["win wire", "won", "계약 성사", "승인 보고"],
    Intent.LOST_REPORT: ["lost report", "패인 분석", "딜 잃", "클로즈 실패"],
    Intent.SALES_ALERT: ["갱신", "계약 만료", "calendar", "캘린더", "영업 이벤트"],
    Intent.HELP: ["도움말", "help", "기능", "뭘 할 수 있어"],
}


def _extract_account_name(text: str) -> str | None:
    patterns = [r"(\w+사)\s", r"([A-Z]사)\s", r"고객[:\s]+(\S+)"]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return m.group(1)
    return None


def _extract_opp_id(text: str) -> str | None:
    m = re.search(r"OPP\d+", text, re.IGNORECASE)
    return m.group(0).upper() if m else None


class AeroAgent:
    def __init__(self):
        self.llm = get_llm_engine()
        self.sfdc = SFDCClient()
        self.scorer = MEDDPICCScorer(self.llm)

        self.pre_meeting = PreMeetingBriefing(self.llm, self.sfdc, self.scorer)
        self.post_meeting = PostMeetingUpdate(self.llm, self.sfdc)
        self.meddpicc = MEDDPICCScoringFeature(self.llm, self.sfdc, self.scorer)
        self.smart_email = SmartEmail(self.llm, self.sfdc)
        self.cloud_quote = CloudQuickQuote()
        self.win_loss = WinLossReport(self.llm, self.sfdc)
        self.sales_alert = SalesEventAlert(self.sfdc)

    def classify_intent(self, user_message: str) -> Intent:
        msg_lower = user_message.lower()
        for intent, keywords in KEYWORD_MAP.items():
            if any(kw in msg_lower for kw in keywords):
                return intent

        raw = self.llm.generate(user_message, system=INTENT_SYSTEM, max_tokens=20)
        intent_str = raw.strip().upper().split()[0] if raw.strip() else "UNKNOWN"
        try:
            return Intent(intent_str)
        except ValueError:
            return Intent.UNKNOWN

    def handle(self, user_message: str) -> str:
        intent = self.classify_intent(user_message)
        logger.debug(f"Intent: {intent} | 메시지: {user_message[:60]}")

        account_name = _extract_account_name(user_message) or "A사"
        opp_id = _extract_opp_id(user_message) or "OPP001"

        if intent == Intent.PRE_MEETING:
            return self.pre_meeting.generate(account_name, opp_id)

        elif intent == Intent.POST_MEETING:
            note_start = max(
                user_message.find("노트:") + 3,
                user_message.find("내용:") + 3,
                50,
            )
            raw_notes = user_message[note_start:] or user_message
            result = self.post_meeting.parse_meeting_notes(raw_notes, opp_id)
            return result.preview_text(opp_id)

        elif intent == Intent.MEDDPICC_SCORE:
            _, report = self.meddpicc.score_deal(opp_id, user_message)
            return report or "스코어링 실패"

        elif intent == Intent.PIPELINE_DASHBOARD:
            return self.meddpicc.pipeline_dashboard()

        elif intent == Intent.SMART_EMAIL:
            draft = self.smart_email.draft_email(opp_id, context=user_message)
            return self.smart_email.format_preview(draft)

        elif intent == Intent.CLOUD_QUOTE:
            quote = self.cloud_quote.build_aws_quote()
            return quote.format_table(show_discount=False)

        elif intent == Intent.WIN_WIRE:
            return self.win_loss.generate_win_wire(opp_id)

        elif intent == Intent.LOST_REPORT:
            return self.win_loss.generate_lost_report(opp_id)

        elif intent == Intent.SALES_ALERT:
            return self.sales_alert.generate_alert_report()

        elif intent == Intent.HELP:
            return self._help_message()

        else:
            return self.llm.generate(
                f"MZC 영업 Agent Aero로서 다음 질문에 답해주세요: {user_message}",
                system="당신은 MZC 클라우드 MSP 영업팀 AI 파트너 Aero입니다.",
            )

    def _help_message(self) -> str:
        return """
# Aero 도움말

Aero는 MZC 영업팀 AI 파트너입니다. 다음과 같이 말씀해 주세요:

| 기능 | 예시 명령어 |
|------|------------|
| 미팅 준비 | "A사 미팅 준비해줘" |
| 미팅 후 CRM | "미팅 끝났어. 노트 정리해줘: [내용]" |
| MEDDPICC 스코어링 | "A사 딜 스코어링 해줘" |
| 파이프라인 대시보드 | "이번 주 파이프라인 보여줘" |
| 이메일 작성 | "A사에 Follow-up 메일 작성해줘" |
| 클라우드 견적 | "A사 AWS 견적 만들어줘" |
| Win Wire | "A사 Win Wire 초안 만들어줘" |
| Lost Report | "B사 Lost Report 작성해줘" |
| 영업 이벤트 알림 | "계약 갱신 일정 확인해줘" |
""".strip()
