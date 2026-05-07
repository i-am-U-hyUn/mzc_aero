"""④ 스마트 이메일 발송 — Stage-Based Smart Email (기획안 §3-④)."""
from __future__ import annotations

from core.llm_engine import LLMEngine
from core.sfdc_client import SFDCClient
from models import OpportunityStage

EMAIL_SYSTEM = """당신은 MZC 클라우드 MSP 영업팀의 이메일 작성 전문가입니다.
고객과의 신뢰를 구축하는 전문적이고 간결한 한국어 비즈니스 이메일을 작성합니다.
이메일은 담당자가 검토 후 발송하므로 자연스럽고 개인화된 톤으로 작성합니다."""

EMAIL_PROMPTS = {
    OpportunityStage.DISCOVERY: """
Discovery 단계 Follow-up 이메일을 작성해주세요.
- 목적: 미팅 감사 + 다음 단계 안내
- 고객사: {account_name} / 담당자: {contact_name}
- 논의 내용: {context}
- 제안할 Next Step: {next_step}
""",
    OpportunityStage.PROPOSAL: """
Proposal 제출 후 Follow-up 이메일을 작성해주세요.
- 목적: 제안서 제출 확인 + 검토 요청 + 질문 유도
- 고객사: {account_name} / 담당자: {contact_name}
- 제안 핵심: {context}
- MEDDPICC Pain 포인트: {pain_points}
- Next Step: {next_step}
""",
    OpportunityStage.NEGOTIATION: """
Negotiation 단계 이메일을 작성해주세요.
- 목적: 계약 조건 확인 + 의사결정 촉진
- 고객사: {account_name} / 담당자: {contact_name}
- 현안: {context}
- Close Date 목표: {close_date}
""",
    OpportunityStage.CLOSED_WON: """
계약 체결 후 감사 이메일을 작성해주세요.
- 목적: 계약 체결 감사 + Onboarding 안내
- 고객사: {account_name} / 담당자: {contact_name}
- 계약 내용: {context}
""",
    OpportunityStage.AT_RISK: """
At Risk 고객 Re-engagement 이메일을 작성해주세요.
- 목적: 관계 회복 + 우려사항 청취
- 고객사: {account_name} / 담당자: {contact_name}
- 상황: {context}
""",
}


class SmartEmail:
    def __init__(self, llm: LLMEngine, sfdc: SFDCClient):
        self.llm = llm
        self.sfdc = sfdc

    def draft_email(
        self,
        opp_id: str,
        context: str = "",
        stage_override: OpportunityStage | None = None,
    ) -> dict:
        opp = self.sfdc.get_opportunity(opp_id)
        if not opp:
            return {"error": f"Opportunity {opp_id}를 찾을 수 없습니다."}

        account = self.sfdc.get_account(opp.account_id)
        stage = stage_override or opp.stage
        prompt_template = EMAIL_PROMPTS.get(stage)

        if not prompt_template:
            prompt_template = """
일반 Follow-up 이메일을 작성해주세요.
- 고객사: {account_name} / 담당자: {contact_name}
- 상황: {context}
- Next Step: {next_step}
"""

        prompt = prompt_template.format(
            account_name=opp.account_name,
            contact_name=account.primary_contact_name if account else "담당자",
            context=context or opp.description or "",
            next_step=opp.next_step or "다음 미팅 일정 협의",
            pain_points=opp.description or "",
            close_date=str(opp.close_date) if opp.close_date else "미설정",
        )

        draft = self.llm.generate(prompt, system=EMAIL_SYSTEM)

        return {
            "to": account.primary_contact_email if account else "",
            "subject": self._generate_subject(opp, stage),
            "body": draft,
            "opp_id": opp_id,
            "stage": stage.value,
            "disclaimer": "⚠ 이 이메일은 AI 초안입니다. 내용을 검토하고 수정한 뒤 발송해주세요.",
        }

    def _generate_subject(self, opp, stage: OpportunityStage) -> str:
        subjects = {
            OpportunityStage.DISCOVERY: f"[MZC] {opp.account_name} 미팅 후속 안내",
            OpportunityStage.PROPOSAL: f"[MZC] {opp.account_name} 제안서 검토 요청",
            OpportunityStage.NEGOTIATION: f"[MZC] {opp.account_name} 계약 조건 확인",
            OpportunityStage.CLOSED_WON: f"[MZC] {opp.account_name} 계약 체결 감사",
            OpportunityStage.AT_RISK: f"[MZC] {opp.account_name} 현황 공유 요청",
        }
        return subjects.get(stage, f"[MZC] {opp.account_name} 관련 안내")

    def format_preview(self, draft: dict) -> str:
        lines = [
            "## 이메일 초안 (확인 후 발송)",
            f"**To**: {draft.get('to', '미설정')}",
            f"**Subject**: {draft.get('subject', '')}",
            "",
            "---",
            draft.get("body", ""),
            "---",
            "",
            draft.get("disclaimer", ""),
            "",
            "✅ 발송하시겠습니까? (Y/N)",
        ]
        return "\n".join(lines)
