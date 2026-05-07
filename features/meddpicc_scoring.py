"""③ MEDDPICC 스코어링 & Opp Dashboard (기획안 §3-③)."""
from __future__ import annotations

from datetime import datetime

from core.llm_engine import LLMEngine
from core.sfdc_client import SFDCClient
from core.meddpicc_scorer import MEDDPICCScorer
from models import Opportunity, OpportunityStage
from models.meddpicc import MEDDPICCScore, GRADE_LABELS


class MEDDPICCScoringFeature:
    def __init__(self, llm: LLMEngine, sfdc: SFDCClient, scorer: MEDDPICCScorer):
        self.llm = llm
        self.sfdc = sfdc
        self.scorer = scorer

    def score_deal(self, opp_id: str, extra_notes: str = "") -> tuple[MEDDPICCScore, str]:
        opp = self.sfdc.get_opportunity(opp_id)
        if not opp:
            return None, f"Opportunity {opp_id}를 찾을 수 없습니다."

        score = self.scorer.score_opportunity(
            opp_name=opp.name,
            account_name=opp.account_name,
            stage=opp.stage.value,
            amount=opp.amount,
            close_date=str(opp.close_date),
            notes=extra_notes or opp.description or "",
            activity_summary="",
            opportunity_id=opp_id,
        )
        report = self.scorer.format_score_report(score)
        return score, report

    def save_scores(self, score: MEDDPICCScore) -> bool:
        """Human-in-the-loop: 담당자 확인 후 호출."""
        item_keys = {
            "M": "M", "E": "E", "D1": "D1", "D2": "D2",
            "P": "P", "I": "I", "C1": "C1", "C2": "C2",
        }
        from models.meddpicc import MEDDPICCItem
        scores_payload = {
            "total": score.total_score,
            "grade": score.grade.value,
            "weak_items": ", ".join(i.value for i in score.weak_items),
            "next_steps": "\n".join(f"{i+1}. {s}" for i, s in enumerate(score.next_steps)),
        }
        for key_str, item in [
            ("M", MEDDPICCItem.M), ("E", MEDDPICCItem.E),
            ("D1", MEDDPICCItem.D1), ("D2", MEDDPICCItem.D2),
            ("P", MEDDPICCItem.P), ("I", MEDDPICCItem.I),
            ("C1", MEDDPICCItem.C1), ("C2", MEDDPICCItem.C2),
        ]:
            scores_payload[key_str] = score.scores.get(item, 0)

        return self.sfdc.save_meddpicc_scores(score.opportunity_id, scores_payload)

    def pipeline_dashboard(self) -> str:
        opps = self.sfdc.get_opportunities_by_owner()
        stalled = self.sfdc.get_stalled_opportunities(days=30)

        lines = [
            "# My Pipeline Dashboard",
            f"*{datetime.now().strftime('%Y-%m-%d %H:%M')} 기준*",
            "",
        ]

        # Stage별 집계
        stage_summary: dict[str, list[Opportunity]] = {}
        for opp in opps:
            stage_summary.setdefault(opp.stage.value, []).append(opp)

        lines.append("## Stage별 현황")
        total_amount = sum(o.amount for o in opps)
        for stage, stage_opps in stage_summary.items():
            amt = sum(o.amount for o in stage_opps)
            lines.append(
                f"- **{stage}**: {len(stage_opps)}건 / {amt:,.0f}원"
            )
        lines.append(f"\n**총 파이프라인: {len(opps)}건 / {total_amount:,.0f}원**")
        lines.append("")

        # 딜별 MEDDPICC 등급
        lines.append("## 딜별 MEDDPICC 등급")
        for opp in sorted(opps, key=lambda o: (o.meddpicc_total_score or 0), reverse=True):
            grade = opp.meddpicc_grade or "?"
            score = opp.meddpicc_total_score or 0
            days = f"D{opp.days_to_close:+d}" if opp.days_to_close is not None else "날짜 미설정"
            hygiene = opp.hygiene_score
            lines.append(
                f"- [{grade}등급/{score}점] **{opp.name}** | {opp.stage.value} | "
                f"{opp.amount:,.0f}원 | {days} | Hygiene {hygiene}%"
            )
        lines.append("")

        # Top 3 Action Items (MEDDPICC 취약 기반)
        lines.append("## 📋 Today's Top 3 Action Items")
        low_score_opps = [o for o in opps if (o.meddpicc_total_score or 24) < 15]
        low_score_opps.sort(key=lambda o: o.meddpicc_total_score or 24)
        for i, opp in enumerate(low_score_opps[:3], 1):
            lines.append(
                f"{i}. **{opp.account_name}** ({opp.name}): "
                f"MEDDPICC {opp.meddpicc_total_score}점 — 취약 항목 즉시 보강 필요"
            )
        if not low_score_opps:
            lines.append("✅ 모든 딜 A등급 이상 — 클로징 집중!")
        lines.append("")

        # Stalled Opp 경고
        if stalled:
            lines.append("## ⚠ Stalled Opportunities (30일 이상 활동 없음)")
            for opp in stalled:
                lines.append(f"- **{opp.name}** ({opp.stage.value}) — 즉시 Follow-up 필요")

        return "\n".join(lines)

    def hygiene_scorecard(self) -> str:
        opps = self.sfdc.get_opportunities_by_owner()
        lines = ["## Hygiene Score Card"]
        for opp in opps:
            h = opp.hygiene_score
            bar = "█" * int(h / 10) + "░" * (10 - int(h / 10))
            flag = "✅" if h >= 80 else ("⚠" if h >= 50 else "🔴")
            lines.append(f"{flag} [{bar}] {h:5.1f}% — {opp.name}")
        return "\n".join(lines)
