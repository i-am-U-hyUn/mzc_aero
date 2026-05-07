"""② 미팅 후 CRM 업데이트 — Post-Meeting Update (기획안 §3-②)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from loguru import logger

from core.llm_engine import LLMEngine
from core.sfdc_client import SFDCClient

PARSE_SYSTEM = """당신은 영업 미팅 노트를 구조화하는 전문가입니다.
비구조화된 미팅 메모를 분석하여 SFDC Activity 로그와 MEDDPICC 업데이트 사항을 추출합니다.
반드시 JSON만 반환하세요."""

PARSE_PROMPT = """
다음 미팅 노트를 분석하여 JSON으로 구조화해주세요.

## 영업기회
- 딜명: {opp_name}
- 고객사: {account_name}
- 현재 Stage: {stage}

## 미팅 노트 (원문)
{raw_notes}

다음 JSON 형식으로 반환하세요:
{{
  "meeting_summary": "미팅 핵심 내용 2~3문장 요약",
  "key_decisions": ["결정사항1", "결정사항2"],
  "next_steps": ["담당자 액션1", "담당자 액션2"],
  "stage_update": "변경 권고 Stage 또는 null (현재 유지)",
  "meddpicc_updates": {{
    "M": "발견된 Metrics 정보 또는 null",
    "E": "발견된 Economic Buyer 정보 또는 null",
    "D1": "발견된 Decision Criteria 정보 또는 null",
    "D2": "발견된 Decision Process 정보 또는 null",
    "P": "발견된 Paper Process 정보 또는 null",
    "I": "발견된 Pain 정보 또는 null",
    "C1": "발견된 Champion 정보 또는 null",
    "C2": "발견된 Competition 정보 또는 null"
  }},
  "follow_up_tasks": [
    {{"subject": "태스크명", "due_days": 7, "description": "상세"}}
  ]
}}
"""


@dataclass
class MeetingUpdateResult:
    summary: str
    key_decisions: list[str]
    next_steps: list[str]
    stage_update: str | None
    meddpicc_updates: dict[str, str | None]
    follow_up_tasks: list[dict]
    raw_note: str
    sfdc_activity_id: str | None = None

    def preview_text(self, opp_name: str) -> str:
        lines = [
            f"## 미팅 업데이트 미리보기 — {opp_name}",
            "",
            f"**요약**: {self.summary}",
            "",
        ]
        if self.key_decisions:
            lines.append("**결정사항**")
            for d in self.key_decisions:
                lines.append(f"- {d}")
            lines.append("")
        if self.next_steps:
            lines.append("**Next Steps**")
            for s in self.next_steps:
                lines.append(f"- {s}")
            lines.append("")
        if self.stage_update:
            lines.append(f"**Stage 변경 권고**: → {self.stage_update}")
            lines.append("")

        meddpicc_found = {k: v for k, v in self.meddpicc_updates.items() if v}
        if meddpicc_found:
            lines.append("**MEDDPICC 업데이트 감지**")
            for item, info in meddpicc_found.items():
                lines.append(f"- {item}: {info}")
            lines.append("")

        lines.append("---")
        lines.append("✅ SFDC에 저장하시겠습니까? (담당자 확인 후 저장됩니다)")
        return "\n".join(lines)


class PostMeetingUpdate:
    def __init__(self, llm: LLMEngine, sfdc: SFDCClient):
        self.llm = llm
        self.sfdc = sfdc

    def parse_meeting_notes(self, raw_notes: str, opp_id: str) -> MeetingUpdateResult:
        opp = self.sfdc.get_opportunity(opp_id)
        if not opp:
            raise ValueError(f"Opportunity {opp_id}를 찾을 수 없습니다.")

        prompt = PARSE_PROMPT.format(
            opp_name=opp.name,
            account_name=opp.account_name,
            stage=opp.stage.value,
            raw_notes=raw_notes,
        )
        raw_response = self.llm.generate(prompt, system=PARSE_SYSTEM)
        return self._parse_response(raw_response, raw_notes)

    def _parse_response(self, raw: str, raw_notes: str) -> MeetingUpdateResult:
        json_match = re.search(r"\{[\s\S]+\}", raw)
        if not json_match:
            return MeetingUpdateResult(
                summary=raw[:200],
                key_decisions=[], next_steps=[],
                stage_update=None,
                meddpicc_updates={},
                follow_up_tasks=[],
                raw_note=raw_notes,
            )
        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            data = {}

        return MeetingUpdateResult(
            summary=data.get("meeting_summary", ""),
            key_decisions=data.get("key_decisions", []),
            next_steps=data.get("next_steps", []),
            stage_update=data.get("stage_update"),
            meddpicc_updates=data.get("meddpicc_updates", {}),
            follow_up_tasks=data.get("follow_up_tasks", []),
            raw_note=raw_notes,
        )

    def save_to_sfdc(self, result: MeetingUpdateResult, opp_id: str) -> bool:
        """담당자 승인 후 호출 — Human-in-the-loop 원칙."""
        opp = self.sfdc.get_opportunity(opp_id)
        activity_description = (
            f"요약: {result.summary}\n\n"
            f"결정사항: {'; '.join(result.key_decisions)}\n\n"
            f"Next Steps: {'; '.join(result.next_steps)}\n\n"
            f"원문 노트:\n{result.raw_note}"
        )
        activity_id = self.sfdc.create_activity(
            opp_id=opp_id,
            subject=f"미팅 노트 — {opp.account_name if opp else opp_id}",
            description=activity_description,
        )
        result.sfdc_activity_id = activity_id

        if result.stage_update and opp and result.stage_update != opp.stage.value:
            self.sfdc.update_opportunity(opp_id, {"StageName": result.stage_update})

        logger.info(f"SFDC 저장 완료: Activity {activity_id}")
        return True
