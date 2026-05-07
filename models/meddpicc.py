from pydantic import BaseModel, Field, computed_field
from typing import Optional
from datetime import datetime
from enum import Enum


class MEDDPICCItem(str, Enum):
    M = "Metrics"
    E = "Economic Buyer"
    D1 = "Decision Criteria"
    D2 = "Decision Process"
    P = "Paper Process"
    I = "Identify Pain"
    C1 = "Champion"
    C2 = "Competition"


MEDDPICC_DESCRIPTIONS = {
    MEDDPICCItem.M: "고객이 정량적으로 표현한 도입 목표 KPI / ROI",
    MEDDPICCItem.E: "예산 집행 권한을 가진 최종 의사결정자 (CFO, CIO 등)",
    MEDDPICCItem.D1: "고객이 솔루션을 평가하는 기술/비즈니스/벤더 기준",
    MEDDPICCItem.D2: "구매 결정 절차, 참여자, 타임라인",
    MEDDPICCItem.P: "법무/구매/행정 계약 체결 절차",
    MEDDPICCItem.I: "고객의 핵심 비즈니스 문제와 그로 인한 비용",
    MEDDPICCItem.C1: "내부에서 우리 솔루션을 적극 옹호하는 영향력자",
    MEDDPICCItem.C2: "현재 고려 중인 경쟁 솔루션 및 Status Quo",
}

MEDDPICC_EVAL_QUESTIONS = {
    MEDDPICCItem.M: [
        "클라우드 비용 절감 목표를 수치로 확인했는가?",
        "ROI를 고객과 함께 산출한 문서가 있는가?",
        "EB가 승인할 만한 비즈니스 케이스가 준비되었는가?",
    ],
    MEDDPICCItem.E: [
        "최종 서명 권한자를 직접 만났는가?",
        "예산이 확보 또는 확보 계획이 명확한가?",
        "EB의 구매 우선순위와 우리 솔루션 연관성을 확인했는가?",
    ],
    MEDDPICCItem.D1: [
        "기술·보안·가격 등 주요 평가 기준을 문서로 확인했는가?",
        "MZC가 경쟁사 대비 유리한 기준 항목을 3개 이상 파악했는가?",
    ],
    MEDDPICCItem.D2: [
        "최종 결정까지 단계별 프로세스와 참여자를 파악했는가?",
        "의사결정 타임라인을 고객이 공유했는가?",
        "이사회 승인 등 추가 관문이 있는가?",
    ],
    MEDDPICCItem.P: [
        "법무 검토·구매팀 승인 등 계약 전 단계를 확인했는가?",
        "예상 계약 소요 기간을 역산하여 Close Date에 반영했는가?",
    ],
    MEDDPICCItem.I: [
        "핵심 Pain을 고객 언어로 파악했는가?",
        "Pain 미해결 시 비용을 고객이 인식하는가?",
        "Pain의 긴급성(Why Now)을 고객이 표현했는가?",
    ],
    MEDDPICCItem.C1: [
        "고객 내부에 적극적 지지자가 있는가?",
        "챔피언이 의사결정자에게 영향을 행사할 수 있는가?",
        "챔피언이 실질적 내부 활동을 한 적 있는가?",
    ],
    MEDDPICCItem.C2: [
        "고객이 검토 중인 경쟁사를 파악했는가?",
        "MZC의 차별화 포인트를 고객에게 명확히 전달했는가?",
        "Status Quo 대비 비교 우위를 제시했는가?",
    ],
}


class MEDDPICCGrade(str, Enum):
    S = "S"
    A = "A"
    B = "B"
    C = "C"
    D = "D"


GRADE_LABELS = {
    MEDDPICCGrade.S: ("Commit", "클로징 일정 확정 + 계약 프로세스 집중 관리"),
    MEDDPICCGrade.A: ("Best Case", "1~2개 취약 항목 즉시 보강 후 포캐스트 상향"),
    MEDDPICCGrade.B: ("Upside", "Champion·Pain 구체화 우선, 3주 내 재평가"),
    MEDDPICCGrade.C: ("Pipeline", "자격심사 재검토, 리소스 투입 여부 재판단"),
    MEDDPICCGrade.D: ("Disqualify", "딜 보류 또는 조기 탈락 검토, 리소스 재배치"),
}

SCORE_LABELS = {
    3: ("완전 확보 [OK]", "현 상태 유지 권고, 딜 진행 가속"),
    2: ("부분 확보 [..]", "구체화 액션 제안"),
    1: ("위험 신호 [!]", "즉시 조치 필요 항목으로 플래그"),
    0: ("미확인 [X]", "발굴 질문 스크립트 자동 생성"),
}


class MEDDPICCScore(BaseModel):
    opportunity_id: str
    opportunity_name: str
    scores: dict[MEDDPICCItem, int] = Field(default_factory=dict)
    rationale: dict[MEDDPICCItem, str] = Field(default_factory=dict)
    next_steps: list[str] = Field(default_factory=list)
    scored_at: datetime = Field(default_factory=datetime.now)

    @computed_field
    @property
    def total_score(self) -> int:
        return sum(self.scores.values())

    @computed_field
    @property
    def grade(self) -> MEDDPICCGrade:
        total = self.total_score
        if total >= 20:
            return MEDDPICCGrade.S
        elif total >= 15:
            return MEDDPICCGrade.A
        elif total >= 10:
            return MEDDPICCGrade.B
        elif total >= 5:
            return MEDDPICCGrade.C
        else:
            return MEDDPICCGrade.D

    @computed_field
    @property
    def forecast_category(self) -> str:
        return GRADE_LABELS[self.grade][0]

    @computed_field
    @property
    def weak_items(self) -> list[MEDDPICCItem]:
        return [item for item, score in self.scores.items() if score <= 1]

    def score_summary_line(self) -> str:
        parts = [f"{item.value[:1]}:{self.scores.get(item, 0)}" for item in MEDDPICCItem]
        return " ".join(parts) + f" => 총 {self.total_score}점 / {self.grade.value}등급"
