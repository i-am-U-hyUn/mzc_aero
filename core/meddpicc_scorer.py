"""MEDDPICC 스코어링 엔진 — 기획안 §3-③ 구현."""
from __future__ import annotations

import json
import re
from datetime import datetime

from loguru import logger

from core.llm_engine import LLMEngine
from models.meddpicc import (
    MEDDPICCItem,
    MEDDPICCScore,
    MEDDPICC_DESCRIPTIONS,
    MEDDPICC_EVAL_QUESTIONS,
    GRADE_LABELS,
    SCORE_LABELS,
)


SCORING_SYSTEM_PROMPT = """당신은 MZC 클라우드 MSP 영업 전문가입니다.
MEDDPICC 방법론을 기반으로 영업기회를 0~3점 척도로 채점합니다.

채점 기준:
- 3점(완전 확보): 해당 항목 정보 완전 파악 및 문서화
- 2점(부분 확보): 어느 정도 파악, 추가 검증 필요
- 1점(위험 신호): 정보 부재 또는 불확실
- 0점(미확인): 전혀 확인되지 않음

반드시 JSON 형식으로만 응답하세요. 추가 설명 없이 JSON만 반환.
"""

SCORING_PROMPT_TEMPLATE = """
다음 영업기회 정보를 분석하여 MEDDPICC 항목별 점수를 매겨주세요.

## 영업기회 정보
- 딜명: {opp_name}
- Account: {account_name}
- Stage: {stage}
- 금액: {amount:,.0f}원
- Close Date: {close_date}
- 담당자 노트: {notes}

## 최근 활동 요약
{activity_summary}

다음 JSON 형식으로만 응답하세요:
{{
  "M": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "E": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "D1": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "D2": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "P": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "I": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "C1": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "C2": {{"score": 0-3, "rationale": "한 문장 근거"}},
  "next_steps": ["Step 1", "Step 2", "Step 3"]
}}
"""


class MEDDPICCScorer:
    def __init__(self, llm: LLMEngine):
        self.llm = llm

    def score_opportunity(
        self,
        opp_name: str,
        account_name: str,
        stage: str,
        amount: float,
        close_date: str,
        notes: str,
        activity_summary: str = "",
        opportunity_id: str = "UNKNOWN",
    ) -> MEDDPICCScore:
        prompt = SCORING_PROMPT_TEMPLATE.format(
            opp_name=opp_name,
            account_name=account_name,
            stage=stage,
            amount=amount,
            close_date=close_date,
            notes=notes,
            activity_summary=activity_summary or "최근 활동 기록 없음",
        )

        raw = self.llm.generate(prompt, system=SCORING_SYSTEM_PROMPT)
        return self._parse_scoring_response(raw, opportunity_id, opp_name)

    def _parse_scoring_response(
        self, raw: str, opp_id: str, opp_name: str
    ) -> MEDDPICCScore:
        # JSON 블록 추출
        json_match = re.search(r"\{[\s\S]+\}", raw)
        if not json_match:
            logger.warning("JSON 파싱 실패, 기본 스코어 반환")
            return self._default_score(opp_id, opp_name)

        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            logger.warning("JSON 디코드 실패")
            return self._default_score(opp_id, opp_name)

        item_map = {
            "M": MEDDPICCItem.M, "E": MEDDPICCItem.E,
            "D1": MEDDPICCItem.D1, "D2": MEDDPICCItem.D2,
            "P": MEDDPICCItem.P, "I": MEDDPICCItem.I,
            "C1": MEDDPICCItem.C1, "C2": MEDDPICCItem.C2,
        }

        scores = {}
        rationale = {}
        for key, item in item_map.items():
            entry = data.get(key, {})
            scores[item] = max(0, min(3, int(entry.get("score", 0))))
            rationale[item] = entry.get("rationale", "")

        return MEDDPICCScore(
            opportunity_id=opp_id,
            opportunity_name=opp_name,
            scores=scores,
            rationale=rationale,
            next_steps=data.get("next_steps", []),
            scored_at=datetime.now(),
        )

    def _default_score(self, opp_id: str, opp_name: str) -> MEDDPICCScore:
        scores = {item: 1 for item in MEDDPICCItem}
        return MEDDPICCScore(
            opportunity_id=opp_id,
            opportunity_name=opp_name,
            scores=scores,
            rationale={item: "자동 분석 불가 — 수동 입력 필요" for item in MEDDPICCItem},
            next_steps=["담당 AE가 직접 MEDDPICC 항목을 검토하세요."],
        )

    def format_score_report(self, score: MEDDPICCScore) -> str:
        grade_label, grade_action = GRADE_LABELS[score.grade]
        lines = [
            f"## MEDDPICC 스코어링 — {score.opportunity_name}",
            f"**종합: {score.total_score}/24점 | {score.grade.value}등급 | {grade_label}**",
            "",
            "### 항목별 점수",
        ]

        for item in MEDDPICCItem:
            s = score.scores.get(item, 0)
            label, _ = SCORE_LABELS[s]
            r = score.rationale.get(item, "")
            lines.append(f"- **{item.value}**: {s}점 {label}")
            if r:
                lines.append(f"  -> {r}")

        if score.weak_items:
            lines.append("")
            lines.append("### ⚠ 취약 항목 (즉시 조치 필요)")
            for item in score.weak_items:
                s = score.scores.get(item, 0)
                lines.append(f"- **{item.value}** ({s}점): 발굴 질문:")
                for q in MEDDPICC_EVAL_QUESTIONS.get(item, [])[:2]:
                    lines.append(f"  - {q}")

        if score.next_steps:
            lines.append("")
            lines.append("### 📋 Aero 권고 Next Steps")
            for i, step in enumerate(score.next_steps, 1):
                lines.append(f"{i}. {step}")

        lines.append("")
        lines.append(f"*스코어링 일시: {score.scored_at.strftime('%Y-%m-%d %H:%M')}*")
        return "\n".join(lines)
