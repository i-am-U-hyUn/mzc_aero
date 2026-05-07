"""⑧ Win Wire / Lost Report 자동 초안 생성 (기획안 §3-⑧)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from core.llm_engine import LLMEngine
from core.sfdc_client import SFDCClient

WIN_WIRE_SYSTEM = """당신은 MZC 영업 조직의 Win Wire 작성 전문가입니다.
MEDDPICC 스코어와 영업 이력을 분석해 재현 가능한 교훈이 담긴 Win Wire를 작성합니다."""

LOST_REPORT_SYSTEM = """당신은 MZC 영업 조직의 Lost Report 작성 전문가입니다.
MEDDPICC 취약 항목을 중심으로 패인 원인을 분석하고 재발 방지 액션을 도출합니다."""

WIN_WIRE_PROMPT = """
다음 딜 정보를 바탕으로 Win Wire를 작성해주세요.

## 딜 정보
- 고객사: {account_name}
- 솔루션: {solution}
- 계약 금액: {amount:,.0f}원
- Sales Cycle: {sales_cycle_days}일
- 담당 AE/AM: {owner_name}
- MEDDPICC 최종 점수: {meddpicc_score}점 ({meddpicc_grade}등급)
- 항목별 점수: {meddpicc_detail}

## 영업 이력 요약
{activity_summary}

다음 구성으로 Win Wire를 작성하세요:
1. **딜 개요 (Deal Summary)** — 고객명, 솔루션, 금액, 기간, 담당자
2. **핵심 승인 요인 (Why We Won)** — MZC 차별화 포인트, 챔피언 역할, Metrics 효과
3. **MEDDPICC 최종 스코어 하이라이트** — 강점 항목 중심
4. **전환점 (Turning Point)** — 딜 흐름을 바꾼 결정적 순간
5. **경쟁 구도 결과** — 경쟁사 대비 선택 이유
6. **재현 가능한 교훈 (Lessons)** — 다른 AE/AM이 활용 가능한 전략 3가지
7. **추천 Next Use Case** — Upsell/Cross-sell 기회
"""

LOST_REPORT_PROMPT = """
다음 딜 정보를 바탕으로 Lost Report를 작성해주세요.

## 딜 정보
- 고객사: {account_name}
- 솔루션: {solution}
- 예상 금액: {amount:,.0f}원
- Sales Cycle: {sales_cycle_days}일
- 결과: {lost_reason}
- 담당 AE/AM: {owner_name}
- MEDDPICC 최종 점수: {meddpicc_score}점 ({meddpicc_grade}등급)
- 항목별 점수: {meddpicc_detail}
- 취약 항목: {weak_items}

## 영업 이력 요약
{activity_summary}

다음 구성으로 Lost Report를 작성하세요:
1. **딜 개요 (Deal Summary)**
2. **주요 패인 원인 분석 (Why We Lost)** — MEDDPICC 취약 항목 중심
3. **MEDDPICC 최종 스코어** — 어느 항목에서 무너졌는지 분석
4. **전환점 (Tipping Point)** — 딜을 잃게 된 결정적 순간
5. **경쟁사 선택 이유** — 고객 피드백 기반
6. **재발 방지 액션 (Prevention)** — 개선 포인트 3가지
7. **재접촉 전략 (Re-engage Plan)** — 6~12개월 후 전략
"""


class WinLossReport:
    def __init__(self, llm: LLMEngine, sfdc: SFDCClient):
        self.llm = llm
        self.sfdc = sfdc

    def generate_win_wire(self, opp_id: str, extra_context: str = "") -> str:
        opp = self.sfdc.get_opportunity(opp_id)
        if not opp:
            return f"Opportunity {opp_id}를 찾을 수 없습니다."

        prompt = WIN_WIRE_PROMPT.format(
            account_name=opp.account_name,
            solution=opp.description or "클라우드 MSP 서비스",
            amount=opp.amount,
            sales_cycle_days=90,
            owner_name=opp.owner_name,
            meddpicc_score=opp.meddpicc_total_score or "미측정",
            meddpicc_grade=opp.meddpicc_grade or "?",
            meddpicc_detail=self._format_meddpicc_detail(opp),
            activity_summary=extra_context or "SFDC 활동 이력 기반 분석 (DEMO)",
        )
        draft = self.llm.generate(prompt, system=WIN_WIRE_SYSTEM)
        return self._wrap_report("Win Wire", opp.account_name, draft)

    def generate_lost_report(
        self, opp_id: str, lost_reason: str = "경쟁사 선택", extra_context: str = ""
    ) -> str:
        opp = self.sfdc.get_opportunity(opp_id)
        if not opp:
            return f"Opportunity {opp_id}를 찾을 수 없습니다."

        prompt = LOST_REPORT_PROMPT.format(
            account_name=opp.account_name,
            solution=opp.description or "클라우드 MSP 서비스",
            amount=opp.amount,
            sales_cycle_days=90,
            lost_reason=lost_reason,
            owner_name=opp.owner_name,
            meddpicc_score=opp.meddpicc_total_score or "미측정",
            meddpicc_grade=opp.meddpicc_grade or "?",
            meddpicc_detail=self._format_meddpicc_detail(opp),
            weak_items=opp.meddpicc_weak_items or "미분석",
            activity_summary=extra_context or "SFDC 활동 이력 기반 분석 (DEMO)",
        )
        draft = self.llm.generate(prompt, system=LOST_REPORT_SYSTEM)
        return self._wrap_report("Lost Report", opp.account_name, draft)

    def _format_meddpicc_detail(self, opp) -> str:
        scores = {
            "M": opp.meddpicc_m_score, "E": opp.meddpicc_e_score,
            "D1": opp.meddpicc_d1_score, "D2": opp.meddpicc_d2_score,
            "P": opp.meddpicc_p_score, "I": opp.meddpicc_i_score,
            "C1": opp.meddpicc_c1_score, "C2": opp.meddpicc_c2_score,
        }
        parts = [f"{k}:{v}" for k, v in scores.items() if v is not None]
        return " / ".join(parts) if parts else "스코어 미입력"

    def _wrap_report(self, report_type: str, account_name: str, content: str) -> str:
        header = (
            f"# {report_type} — {account_name}\n"
            f"*생성일시: {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
            f"Aero AI 초안 — 담당자 검토 후 제출*\n\n"
            f"---\n\n"
        )
        footer = (
            "\n\n---\n"
            "⚠ **이 보고서는 AI 초안입니다.** 내용을 검토하고 보완한 뒤 SFDC에 제출해주세요.\n"
            "SFDC에 저장하시겠습니까? (Y/N)"
        )
        return header + content + footer
