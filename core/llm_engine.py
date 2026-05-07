"""LLM 엔진 — Gemini(primary) / Claude(fallback) 스위처블 구조."""
from __future__ import annotations

import anthropic
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings


class LLMEngine:
    def __init__(self):
        self.provider = settings.llm_provider
        self._init_clients()

    def _init_clients(self):
        if settings.gemini_api_key:
            from google import genai as google_genai
            self._gemini_client = google_genai.Client(api_key=settings.gemini_api_key)
        else:
            self._gemini_client = None

        if settings.anthropic_api_key:
            self._claude = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        else:
            self._claude = None

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def generate(self, prompt: str, system: str = "", max_tokens: int = 4096) -> str:
        if settings.demo_mode:
            return self._demo_response(prompt)

        if self.provider == "gemini" and self._gemini:
            return self._call_gemini(prompt, system)
        elif self._claude:
            return self._call_claude(prompt, system, max_tokens)
        else:
            raise RuntimeError("LLM API 키가 설정되지 않았습니다. .env 파일을 확인하세요.")

    def _call_gemini(self, prompt: str, system: str) -> str:
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        response = self._gemini_client.models.generate_content(
            model=settings.gemini_model,
            contents=full_prompt,
        )
        return response.text

    def _call_claude(self, prompt: str, system: str, max_tokens: int) -> str:
        kwargs = {
            "model": settings.claude_model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system
        response = self._claude.messages.create(**kwargs)
        return response.content[0].text

    def _demo_response(self, prompt: str) -> str:
        """DEMO_MODE=true 시 실제 API 호출 없이 구조화된 샘플 응답 반환."""
        import json as _json
        prompt_lower = prompt.lower()
        if "meddpicc" in prompt_lower or "스코어링" in prompt_lower or '"M"' in prompt:
            return _json.dumps({
                "M":  {"score": 3, "rationale": "클라우드 비용 30% 절감 목표 수치 확인 완료"},
                "E":  {"score": 2, "rationale": "CFO 접촉 완료, 예산 확보 여부 재확인 필요"},
                "D1": {"score": 2, "rationale": "기술 기준 확인, 보안 요건 추가 검토 필요"},
                "D2": {"score": 1, "rationale": "이사회 승인 단계 미확인"},
                "P":  {"score": 0, "rationale": "법무 검토 일정 미파악"},
                "I":  {"score": 3, "rationale": "레거시 인프라 유지비 월 $80K 페인 명확히 파악"},
                "C1": {"score": 2, "rationale": "IT 팀장 내부 지지자 확인, EB 접촉 역할 검증 필요"},
                "C2": {"score": 1, "rationale": "AWS Direct 검토 중 확인, 차별화 전달 미완"},
                "next_steps": [
                    "이번 주: CFO와 ROI 시나리오 미팅 설정",
                    "2주 내: 법무팀 계약 양식 및 Paper Process 타임라인 확인",
                    "3주 내: 챔피언과 경쟁사 AWS Direct 대응 전략 공동 수립",
                ],
            }, ensure_ascii=False)
        elif "브리핑" in prompt_lower or "미팅 준비" in prompt_lower or "briefing" in prompt_lower:
            return (
                "## 미팅 브리핑 시트\n\n"
                "**1. 핵심 이슈**\n"
                "- 계약 갱신 D-60, 경쟁사 AWS Direct 검토 중\n"
                "- MEDDPICC Paper Process 0점 - 법무 일정 미파악\n\n"
                "**2. 이번 미팅 대화 포인트**\n"
                "- ROI 워크숍 결과 공유 (비용 절감 30% 시나리오)\n"
                "- '법무팀 계약 검토는 언제 시작하실 계획인가요?'\n\n"
                "**3. MEDDPICC 갭 & 확인 사항**\n"
                "- Paper Process(0점): 법무 검토 일정 이번 미팅에서 반드시 확인\n"
                "- Decision Process(1점): 이사회 승인 관문 여부 확인\n\n"
                "**4. 주의사항**\n"
                "- CFO는 비용 절감 수치에 민감 - 구체적 ROI 시나리오 필수 지참"
            )
        elif "이메일" in prompt_lower or "email" in prompt_lower or "follow" in prompt_lower:
            return (
                "안녕하세요, 담당자님.\n\n"
                "지난번 미팅에서 공유해 주신 클라우드 전환 목표에 대해 감사드립니다.\n"
                "말씀 주신 30% 비용 절감 목표를 바탕으로 MZC MSP 제안서를 첨부하였습니다.\n\n"
                "이번 주 내로 짧게 30분 콜을 제안 드려도 될까요?\n\n"
                "감사합니다,\nMZC 영업팀 드림"
            )
        elif "win wire" in prompt_lower or "won" in prompt_lower:
            return (
                "## Win Wire - A사\n\n"
                "**1. 딜 개요**: A사 AWS MSP 전환, 1억 2천만원, 90일 Sales Cycle\n\n"
                "**2. 핵심 승인 요인**: ROI 워크숍에서 연간 $500K 절감 수치 제시, "
                "IT팀장(챔피언)의 적극적 내부 지지\n\n"
                "**3. 전환점**: CFO와의 직접 ROI 미팅에서 비용 절감 시나리오 동의\n\n"
                "**4. 재현 가능한 교훈**:\n"
                "1. 챔피언 조기 확보 후 EB 접촉 경로 확보\n"
                "2. 정량적 ROI 워크숍 필수 (수치 없으면 EB 설득 불가)\n"
                "3. Paper Process는 Proposal 단계부터 확인 시작\n\n"
                "**5. Next Use Case**: Kubernetes 관리형 서비스(EKS) Upsell 기회 존재"
            )
        elif "lost" in prompt_lower or "패인" in prompt_lower:
            return (
                "## Lost Report - B사\n\n"
                "**1. 주요 패인 원인**: Paper Process 미확인으로 계약 지연, "
                "그 사이 경쟁사 PoC 허용\n\n"
                "**2. MEDDPICC 취약 항목**: P(0점), D2(1점) - 계약 절차 및 의사결정 프로세스 미파악\n\n"
                "**3. 재발 방지 액션**:\n"
                "1. Proposal 단계 진입 시 즉시 Paper Process 확인 의무화\n"
                "2. 경쟁사 PoC 요청 시 대응 프로토콜 수립\n"
                "3. Decision Process D2 점수 1점 이하 시 즉시 에스컬레이션\n\n"
                "**4. 재접촉 전략**: 6개월 후 계약 갱신 시즌에 비용 최적화 보고서로 재접촉"
            )
        else:
            return (
                "안녕하세요! Aero입니다. 무엇을 도와드릴까요?\n\n"
                "주요 기능: 미팅 준비 / MEDDPICC 스코어링 / 파이프라인 대시보드 / "
                "클라우드 견적 / 이메일 작성 / Win Wire / Lost Report / 영업 이벤트 알림"
            )


_llm_engine: LLMEngine | None = None


def get_llm_engine() -> LLMEngine:
    global _llm_engine
    if _llm_engine is None:
        _llm_engine = LLMEngine()
    return _llm_engine
