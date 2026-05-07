<p align="center">
  <img src="assets/character.jpeg" width="120" style="border-radius:50%;" alt="Aero 캐릭터"/>
</p>

<h1 align="center">✈ MZC Aero — AI 영업 비서</h1>

<p align="center">
  <b>MZC 영업팀 전담 AI 에이전트 | Gemini · Claude 구동 | MEDDPICC 기반 딜 분석</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-blue?logo=python" alt="Python"/>
  <img src="https://img.shields.io/badge/LLM-Gemini%20%7C%20Claude-orange?logo=google" alt="LLM"/>
  <img src="https://img.shields.io/badge/UI-CustomTkinter-pink" alt="UI"/>
  <img src="https://img.shields.io/badge/CRM-Salesforce-00A1E0?logo=salesforce" alt="SFDC"/>
  <img src="https://img.shields.io/badge/demo--mode-지원-green" alt="Demo"/>
</p>

---

## 무엇인가요?

**Aero**는 MZC 영업팀을 위한 **바탕화면 상주형 AI 비서**입니다.  
귀엽고 밝은 캐릭터가 바탕화면 한 켠에 떠서, 실시간으로 파이프라인을 브리핑하고, 딜 분석·이메일 초안·클라우드 견적까지 자연어 한 마디로 처리해줍니다.

> "딱딱한 업무 도구가 아니라, 같이 일하는 귀여운 동료 같은 비서"

---

## 주요 기능 (9대 Use Case)

| # | 기능 | 설명 |
|---|------|------|
| 1 | **Pre-Meeting Briefing** | 미팅 전 고객사 정보·딜 현황 자동 요약 |
| 2 | **Post-Meeting CRM Update** | 미팅 후 메모 → SFDC 업데이트 초안 생성 |
| 3 | **MEDDPICC Scoring** | 8개 항목 자동 채점 + 등급(S/A/B/C/D) 산출 |
| 4 | **Pipeline Dashboard** | 현재 파이프라인 현황·KPI 실시간 브리핑 |
| 5 | **Stage-Based Smart Email** | 영업 단계별 맞춤 이메일 초안 자동 작성 |
| 6 | **Sales Event Alert** | 갱신·이벤트 알림 + Google Calendar 연동 |
| 7 | **Win Wire / Lost Report** | 수주·실패 보고서 자동 생성 |
| 8 | **Cloud Quick Quote** | AWS / GCP 클라우드 견적 즉시 산출 |
| 9 | **자연어 채팅** | 위 모든 기능을 대화형으로 호출 |

---
## 데모영상

https://github.com/user-attachments/assets/687ff2cd-26cc-458a-90d4-41db30cffa3d


---
## 스크린샷

> 바탕화면 우측에 상주하는 Aero 캐릭터 창  
> 말풍선으로 실시간 파이프라인 브리핑 → 채팅창에서 딜 분석까지

```
┌────────────────────────┐
│ ✈  MZC Aero  ● 준비됐어요! │  ← 상태 표시
├────────────────────────┤
│ 🤖  [캐릭터]  ┌────────┐ │
│              │말풍선  │ │  ← 실시간 브리핑
│              └────────┘ │
├──────────────────────────┤
│ 📊3건 💰15억 🎯14.2점 🔔2건 │  ← KPI 카드
├──────────────────────────┤
│  채팅 영역                │
│  🤖 Aero: 안녕하세요! 😊  │
├──────────────────────────┤
│ [📊파이프][🎯스코어][🔔갱신] │  ← 빠른 버튼
├──────────────────────────┤
│ [입력창_______________][전송] │
└──────────────────────────┘
```

---

## 아키텍처

```
mzc_aero/
├── desktop_bot.py       # 메인 데스크톱 앱 (CustomTkinter)
├── main.py              # CLI 진입점 (demo / chat / pipeline)
├── app.py               # Streamlit 웹 대시보드 (보조)
│
├── core/
│   ├── agent.py         # 중앙 오케스트레이터 (인텐트 분류 → 기능 라우팅)
│   ├── llm_engine.py    # LLM 스위처 (Gemini primary / Claude fallback)
│   ├── sfdc_client.py   # Salesforce 연동 + Demo Mock 데이터
│   └── meddpicc_scorer.py
│
├── features/            # 9대 Use Case 모듈
├── models/              # Pydantic 데이터 모델 (Opportunity, MEDDPICC 등)
├── config/settings.py   # pydantic-settings 기반 환경 설정
└── assets/              # 캐릭터 이미지 등 리소스
```

**LLM 흐름:**  
`사용자 입력` → `agent.py (인텐트 분류)` → `features/*.py` → `llm_engine.py` → `Gemini / Claude` → `응답 반환`

---

## 빠른 시작

### 1. 환경 설정

```bash
# Python 3.12 가상 환경 (uv 사용)
uv venv
.venv\Scripts\activate

# 패키지 설치
uv pip install -r requirements.txt
```

### 2. 환경 변수

`.env.example`을 복사해 `.env`로 저장 후 키를 입력합니다.

```env
# LLM
LLM_PROVIDER=gemini          # gemini 또는 claude
GEMINI_API_KEY=your_key_here
ANTHROPIC_API_KEY=your_key_here

# Salesforce (없으면 Demo Mode로 동작)
SFDC_USERNAME=
SFDC_PASSWORD=
SFDC_TOKEN=

# Demo Mode (API 키 없이 테스트)
DEMO_MODE=true
```

> **DEMO_MODE=true** 상태에서는 실제 API 없이 Mock 데이터로 전체 기능을 체험할 수 있습니다.

### 3. 실행

```bash
# 데스크톱 캐릭터 비서 (메인)
.venv\Scripts\pythonw.exe desktop_bot.py

# CLI 데모 (전체 기능 순차 실행)
.venv\Scripts\python.exe main.py demo

# 대화형 CLI
.venv\Scripts\python.exe main.py chat
```

---

## 기술 스택

| 구분 | 기술 |
|------|------|
| **언어** | Python 3.12 |
| **UI** | CustomTkinter, Pillow, pystray |
| **LLM** | Google Gemini 1.5 Pro / Anthropic Claude |
| **CRM** | Salesforce (simple-salesforce) |
| **데이터** | Pydantic v2, pydantic-settings |
| **패키지 관리** | uv |
| **로깅** | loguru |
| **재시도** | tenacity |

---

## 주의사항

- `.env` 파일은 **절대 커밋하지 마세요** (`.gitignore`에 포함되어 있습니다)
- Human-in-the-loop 원칙: 이메일 발송·SFDC 저장 등 **실제 액션은 반드시 사람이 최종 확인**합니다
- 본 프로젝트는 MZC 내부 PoC 용도입니다

---

## 개발

**MZC Operations Team**  
Phase 1 PoC · 2025년 기획안 v1.3 기반 구현
