"""① 고객 미팅 준비 — Pre-Meeting Briefing (기획안 §3-①)."""
from __future__ import annotations

from core.llm_engine import LLMEngine
from core.sfdc_client import SFDCClient
from core.meddpicc_scorer import MEDDPICCScorer
from models import MEDDPICCGrade

BRIEFING_SYSTEM = """당신은 MZC 영업팀 AI 파트너 Aero입니다.
영업담당자가 고객 미팅에서 최고의 성과를 낼 수 있도록 간결하고 실용적인 브리핑을 제공합니다.
한국어로 작성하며, 영업담당자가 5분 안에 읽을 수 있는 분량으로 정리합니다."""

BRIEFING_PROMPT = """
다음 정보를 바탕으로 미팅 브리핑 시트를 작성해주세요.

## Account 정보
- 고객사: {account_name}
- 업종: {industry}
- 담당 Contact: {contact_name} ({contact_email})
- 현재 사용 제품: {current_products}
- 계약 만료: {contract_end}

## 현재 영업기회
- 딜명: {opp_name}
- Stage: {stage}
- 금액: {amount:,.0f}원
- Close Date: {close_date} (D{days_to_close:+d})
- Next Step: {next_step}

## MEDDPICC 현황
{meddpicc_summary}

## 최근 활동 요약
{recent_activity}

위 정보를 바탕으로 아래 형식으로 브리핑 시트를 작성하세요:
1. **핵심 이슈** (3가지 이내)
2. **이번 미팅 대화 포인트** (실제 사용 가능한 질문/발언 포함)
3. **MEDDPICC 갭 & 이번 미팅에서 꼭 확인할 것**
4. **주의사항** (위험 요소, 경쟁사 동향 등)
"""


class PreMeetingBriefing:
    def __init__(self, llm: LLMEngine, sfdc: SFDCClient, scorer: MEDDPICCScorer):
        self.llm = llm
        self.sfdc = sfdc
        self.scorer = scorer

    def generate(self, account_name: str, opp_id: str | None = None) -> str:
        # 영업기회 조회
        if opp_id:
            opp = self.sfdc.get_opportunity(opp_id)
        else:
            opps = self.sfdc.get_opportunities_by_owner()
            opp = next((o for o in opps if account_name in o.account_name), None)
            if not opp and opps:
                opp = opps[0]

        if not opp:
            return f"'{account_name}' 관련 영업기회를 SFDC에서 찾을 수 없습니다."

        account = self.sfdc.get_account(opp.account_id)

        # MEDDPICC 현황 요약
        meddpicc_summary = self._build_meddpicc_summary(opp)

        prompt = BRIEFING_PROMPT.format(
            account_name=account.name if account else opp.account_name,
            industry=account.industry or "미입력" if account else "미입력",
            contact_name=account.primary_contact_name or "미입력" if account else "미입력",
            contact_email=account.primary_contact_email or "" if account else "",
            current_products=", ".join(account.current_products) if account else "미입력",
            contract_end=str(account.contract_end_date) if account and account.contract_end_date else "미입력",
            opp_name=opp.name,
            stage=opp.stage.value,
            amount=opp.amount,
            close_date=str(opp.close_date) if opp.close_date else "미설정",
            days_to_close=opp.days_to_close or 0,
            next_step=opp.next_step or "미설정",
            meddpicc_summary=meddpicc_summary,
            recent_activity="최근 5일 전 미팅 진행 (DEMO 데이터)",
        )

        briefing = self.llm.generate(prompt, system=BRIEFING_SYSTEM)
        header = (
            f"# 미팅 브리핑 — {account_name}\n"
            f"*생성일시: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}*\n\n"
        )
        return header + briefing

    def _build_meddpicc_summary(self, opp) -> str:
        if opp.meddpicc_total_score is not None:
            return (
                f"- 종합 점수: {opp.meddpicc_total_score}/24 ({opp.meddpicc_grade}등급)\n"
                f"- 취약 항목: {opp.meddpicc_weak_items or '없음'}\n"
                f"- Next Steps: {opp.meddpicc_next_steps or '미설정'}"
            )
        return "MEDDPICC 스코어링 미실시 — 이번 미팅 전 스코어링 권고"
