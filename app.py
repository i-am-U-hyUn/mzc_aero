"""MZC Aero — Streamlit 시각화 대시보드."""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from datetime import date, datetime
import pandas as pd

from config.settings import settings
from core.agent import AeroAgent
from core.sfdc_client import SFDCClient
from models.meddpicc import MEDDPICCItem, GRADE_LABELS, MEDDPICC_DESCRIPTIONS

# ─── 페이지 설정 ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="MZC Aero — AI Sales Agent",
    page_icon="✈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS ────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* 전체 배경 */
.stApp { background-color: #0f1117; }

/* 메트릭 카드 */
div[data-testid="metric-container"] {
    background: linear-gradient(135deg, #1a1d2e 0%, #16213e 100%);
    border: 1px solid #2d3561;
    border-radius: 12px;
    padding: 16px 20px;
}
div[data-testid="metric-container"] label { color: #8892b0 !important; font-size: 12px; }
div[data-testid="metric-container"] [data-testid="stMetricValue"] {
    color: #ccd6f6 !important; font-size: 28px; font-weight: 700;
}
div[data-testid="metric-container"] [data-testid="stMetricDelta"] { font-size: 12px; }

/* 사이드바 */
[data-testid="stSidebar"] { background-color: #0a0e1a; border-right: 1px solid #1e2a4a; }
[data-testid="stSidebar"] .stSelectbox label { color: #8892b0; }

/* 탭 */
.stTabs [data-baseweb="tab-list"] { background-color: #0f1117; gap: 4px; }
.stTabs [data-baseweb="tab"] {
    background-color: #1a1d2e; color: #8892b0;
    border-radius: 8px 8px 0 0; border: 1px solid #2d3561;
    padding: 8px 20px; font-weight: 500;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #1e3a5f 0%, #2d5986 100%) !important;
    color: #64ffda !important; border-color: #64ffda !important;
}

/* 채팅 */
.chat-user {
    background: linear-gradient(135deg, #1e3a5f, #2d5986);
    border-radius: 18px 18px 4px 18px;
    padding: 12px 16px; margin: 8px 0; margin-left: 20%;
    color: #ccd6f6; font-size: 14px;
}
.chat-aero {
    background: linear-gradient(135deg, #1a1d2e, #16213e);
    border: 1px solid #2d3561;
    border-radius: 18px 18px 18px 4px;
    padding: 12px 16px; margin: 8px 0; margin-right: 20%;
    color: #ccd6f6; font-size: 14px;
}
.chat-label-user { text-align: right; font-size: 11px; color: #64ffda; margin-bottom: 2px; }
.chat-label-aero { font-size: 11px; color: #8892b0; margin-bottom: 2px; }

/* 딜 카드 */
.deal-card {
    background: #1a1d2e; border: 1px solid #2d3561; border-radius: 10px;
    padding: 14px 18px; margin: 6px 0;
}
.grade-S { border-left: 4px solid #64ffda; }
.grade-A { border-left: 4px solid #52d9f5; }
.grade-B { border-left: 4px solid #f5a623; }
.grade-C { border-left: 4px solid #ff6b6b; }
.grade-D { border-left: 4px solid #8892b0; }

/* 헤더 */
.aero-header {
    background: linear-gradient(135deg, #0a0e1a 0%, #1a1d2e 100%);
    border-bottom: 1px solid #2d3561;
    padding: 16px 0; margin-bottom: 24px;
}
</style>
""", unsafe_allow_html=True)


# ─── 공유 리소스 (캐시) ────────────────────────────────────────────────────
@st.cache_resource
def get_agent():
    return AeroAgent()


@st.cache_resource
def get_sfdc():
    return SFDCClient()


@st.cache_data(ttl=60)
def load_pipeline():
    sfdc = SFDCClient()
    return sfdc.get_opportunities_by_owner()


@st.cache_data(ttl=60)
def load_renewal_alerts():
    sfdc = SFDCClient()
    return sfdc.get_renewal_alerts(90)


# ─── 사이드바 ───────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ✈ MZC Aero")
    st.markdown("<small style='color:#8892b0'>AI Sales Agent</small>", unsafe_allow_html=True)
    st.divider()

    demo_badge = "🟢 DEMO MODE" if settings.demo_mode else "🔵 LIVE"
    st.markdown(f"**상태**: {demo_badge}")
    st.markdown(f"**LLM**: {settings.llm_provider.upper()}")
    st.divider()

    st.markdown("#### 빠른 액션")
    if st.button("🔄 데이터 새로고침", use_container_width=True):
        load_pipeline.clear()
        load_renewal_alerts.clear()
        st.rerun()

    if st.button("📋 파이프라인 리뷰", use_container_width=True):
        st.session_state["active_tab"] = 0

    if st.button("📊 MEDDPICC 스코어", use_container_width=True):
        st.session_state["active_tab"] = 1

    if st.button("💬 Aero 채팅", use_container_width=True):
        st.session_state["active_tab"] = 2

    st.divider()
    st.markdown("<small style='color:#8892b0'>MZC Operations | v1.3</small>", unsafe_allow_html=True)


# ─── 헤더 ──────────────────────────────────────────────────────────────────
st.markdown("""
<div class="aero-header">
    <h2 style="margin:0; color:#ccd6f6;">✈ MZC Aero <span style="color:#64ffda;">Dashboard</span></h2>
    <p style="margin:4px 0 0; color:#8892b0; font-size:13px;">AI Sales Agent — MEDDPICC 기반 영업 인텔리전스</p>
</div>
""", unsafe_allow_html=True)


# ─── 데이터 로드 ───────────────────────────────────────────────────────────
opps = load_pipeline()
renewals = load_renewal_alerts()

# DataFrame 변환
opp_data = []
for o in opps:
    opp_data.append({
        "id": o.id,
        "name": o.name,
        "account": o.account_name,
        "stage": o.stage.value,
        "amount": o.amount,
        "amount_억": round(o.amount / 100_000_000, 2),
        "close_date": o.close_date,
        "days_to_close": o.days_to_close or 0,
        "meddpicc_total": o.meddpicc_total_score or 0,
        "meddpicc_grade": o.meddpicc_grade or "?",
        "hygiene": o.hygiene_score,
        "probability": o.probability,
    })
df = pd.DataFrame(opp_data)


# ─── KPI 메트릭 행 ─────────────────────────────────────────────────────────
total_pipeline = df["amount"].sum()
total_deals = len(df)
avg_meddpicc = df["meddpicc_total"].mean() if not df.empty else 0
avg_hygiene = df["hygiene"].mean() if not df.empty else 0
high_risk_deals = len(df[df["meddpicc_total"] < 10]) if not df.empty else 0
renewal_count = len(renewals)

col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("총 파이프라인", f"{total_pipeline/100_000_000:.1f}억원", f"{total_deals}건")
col2.metric("평균 MEDDPICC", f"{avg_meddpicc:.1f}점", "/24점")
col3.metric("Hygiene Score", f"{avg_hygiene:.0f}%", "목표: 90%+")
col4.metric("위험 딜 (B등급↓)", f"{high_risk_deals}건", delta_color="inverse")
col5.metric("갱신 알림 (D-90)", f"{renewal_count}건", delta_color="inverse" if renewal_count > 0 else "normal")
col6.metric("Win Rate 목표", "+18%", "MEDDPICC 기대효과")

st.divider()


# ─── 탭 구성 ───────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 파이프라인 현황",
    "🎯 MEDDPICC 스코어",
    "💬 Aero 채팅",
    "☁ 클라우드 견적",
])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — 파이프라인 현황
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    if df.empty:
        st.info("SFDC에서 영업기회를 찾을 수 없습니다.")
    else:
        col_left, col_right = st.columns([1, 1])

        # ── Stage별 금액 Funnel ──────────────────────────────────────────────
        with col_left:
            st.markdown("#### Stage별 파이프라인")
            stage_order = ["Prospecting", "Discovery", "Proposal", "Negotiation",
                           "At Risk", "Closed Won", "Closed Lost"]
            stage_df = df.groupby("stage").agg(
                건수=("id", "count"), 금액=("amount", "sum")
            ).reset_index()

            fig_funnel = go.Figure(go.Funnel(
                y=stage_df["stage"],
                x=stage_df["금액"] / 100_000_000,
                text=[f"{r['건수']}건<br>{r['금액']/100_000_000:.1f}억" for _, r in stage_df.iterrows()],
                textinfo="text",
                marker=dict(
                    color=["#64ffda", "#52d9f5", "#f5a623", "#ff9f43", "#ff6b6b", "#2ecc71", "#8892b0"],
                    line=dict(color="#0f1117", width=2),
                ),
                connector=dict(line=dict(color="#2d3561", width=1)),
            ))
            fig_funnel.update_layout(
                paper_bgcolor="#0f1117", plot_bgcolor="#0f1117",
                font=dict(color="#ccd6f6", size=12),
                margin=dict(l=10, r=10, t=10, b=10),
                height=300,
            )
            st.plotly_chart(fig_funnel, use_container_width=True)

        # ── Close Date 타임라인 ──────────────────────────────────────────────
        with col_right:
            st.markdown("#### Close Date 타임라인")
            df_sorted = df.sort_values("days_to_close")
            colors = []
            for d in df_sorted["days_to_close"]:
                if d <= 14:
                    colors.append("#ff6b6b")
                elif d <= 30:
                    colors.append("#f5a623")
                else:
                    colors.append("#64ffda")

            fig_timeline = go.Figure(go.Bar(
                x=df_sorted["days_to_close"],
                y=df_sorted["account"],
                orientation="h",
                marker=dict(color=colors, line=dict(color="#0f1117", width=1)),
                text=[f"D-{d}" for d in df_sorted["days_to_close"]],
                textposition="outside",
                textfont=dict(color="#ccd6f6", size=11),
                customdata=df_sorted[["amount_억", "stage"]],
                hovertemplate="<b>%{y}</b><br>D-%{x}일<br>%{customdata[0]}억원<br>%{customdata[1]}<extra></extra>",
            ))
            fig_timeline.update_layout(
                paper_bgcolor="#0f1117", plot_bgcolor="#1a1d2e",
                font=dict(color="#ccd6f6", size=12),
                xaxis=dict(title="Close까지 남은 일수", color="#8892b0", gridcolor="#2d3561"),
                yaxis=dict(color="#8892b0"),
                margin=dict(l=10, r=60, t=10, b=30),
                height=300,
            )
            st.plotly_chart(fig_timeline, use_container_width=True)

        # ── 딜 카드 목록 ────────────────────────────────────────────────────
        st.markdown("#### 딜별 상세 현황")
        for _, row in df.sort_values("meddpicc_total", ascending=False).iterrows():
            grade = row["meddpicc_grade"]
            grade_class = f"grade-{grade}" if grade in "SABCD" else "grade-D"
            days = row["days_to_close"]
            days_str = f"D-{days}" if days >= 0 else f"D+{abs(days)} (초과)"
            days_color = "#ff6b6b" if days <= 14 else ("#f5a623" if days <= 30 else "#64ffda")

            hygiene_bar_filled = int(row["hygiene"] / 10)
            hygiene_bar = "█" * hygiene_bar_filled + "░" * (10 - hygiene_bar_filled)
            hygiene_color = "#64ffda" if row["hygiene"] >= 80 else ("#f5a623" if row["hygiene"] >= 50 else "#ff6b6b")

            st.markdown(f"""
<div class="deal-card {grade_class}">
    <div style="display:flex; justify-content:space-between; align-items:center;">
        <div>
            <span style="color:#ccd6f6; font-weight:600; font-size:15px;">{row['account']}</span>
            <span style="color:#8892b0; font-size:12px; margin-left:8px;">{row['name']}</span>
        </div>
        <div style="text-align:right;">
            <span style="background:#2d3561; color:#ccd6f6; padding:2px 10px; border-radius:20px; font-size:12px;">{row['stage']}</span>
        </div>
    </div>
    <div style="display:flex; gap:24px; margin-top:10px; flex-wrap:wrap;">
        <span style="color:#8892b0; font-size:12px;">💰 <b style="color:#ccd6f6">{row['amount_억']:.1f}억원</b></span>
        <span style="color:#8892b0; font-size:12px;">📅 <b style="color:{days_color}">{days_str}</b></span>
        <span style="color:#8892b0; font-size:12px;">🎯 MEDDPICC <b style="color:#64ffda">{row['meddpicc_total']}/24점</b>
            <span style="background:#1e3a5f; color:#64ffda; padding:1px 8px; border-radius:10px; font-size:11px; margin-left:4px;">{grade}등급</span>
        </span>
        <span style="color:#8892b0; font-size:12px;">🏥 Hygiene <span style="color:{hygiene_color}; font-family:monospace;">{hygiene_bar}</span> {row['hygiene']:.0f}%</span>
    </div>
</div>
""", unsafe_allow_html=True)

        # ── 갱신 알림 ────────────────────────────────────────────────────────
        if renewals:
            st.markdown("#### 🔔 계약 갱신 알림")
            for acc in renewals:
                remaining = acc.days_to_renewal
                color = "#ff6b6b" if remaining and remaining <= 30 else "#f5a623"
                st.markdown(f"""
<div class="deal-card" style="border-left:4px solid {color};">
    <span style="color:#ccd6f6; font-weight:600;">{acc.name}</span>
    <span style="color:{color}; margin-left:12px; font-size:13px;">D-{remaining}일 남음</span>
    <span style="color:#8892b0; font-size:12px; margin-left:12px;">만료일: {acc.contract_end_date}</span>
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — MEDDPICC 스코어
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    col_sel, col_action = st.columns([3, 1])
    with col_sel:
        deal_options = {f"{o.account_name} — {o.name}": o for o in opps}
        selected_label = st.selectbox("딜 선택", options=list(deal_options.keys()))
    with col_action:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        rescore = st.button("🔄 AI 재스코어링", use_container_width=True)

    selected_opp = deal_options[selected_label]

    if rescore or "meddpicc_result" not in st.session_state or \
            st.session_state.get("meddpicc_opp_id") != selected_opp.id:
        with st.spinner("MEDDPICC 분석 중..."):
            agent = get_agent()
            score_obj, report_text = agent.meddpicc.score_deal(selected_opp.id)
            st.session_state["meddpicc_result"] = (score_obj, report_text)
            st.session_state["meddpicc_opp_id"] = selected_opp.id

    score_obj, report_text = st.session_state["meddpicc_result"]

    if score_obj:
        # 등급 배지
        grade_colors = {"S": "#64ffda", "A": "#52d9f5", "B": "#f5a623", "C": "#ff9f43", "D": "#ff6b6b"}
        grade_color = grade_colors.get(score_obj.grade.value, "#8892b0")
        forecast = GRADE_LABELS[score_obj.grade][0]
        action = GRADE_LABELS[score_obj.grade][1]

        st.markdown(f"""
<div style="background:linear-gradient(135deg,#1a1d2e,#16213e); border:1px solid {grade_color};
            border-radius:12px; padding:20px; margin:12px 0; text-align:center;">
    <span style="font-size:48px; font-weight:800; color:{grade_color};">{score_obj.grade.value}등급</span>
    <span style="font-size:24px; color:#ccd6f6; margin-left:16px;">{score_obj.total_score} / 24점</span>
    <br>
    <span style="color:#8892b0; font-size:13px;">{forecast} &nbsp;|&nbsp; {action}</span>
</div>
""", unsafe_allow_html=True)

        col_radar, col_bar = st.columns([1, 1])

        # ── 레이더 차트 ──────────────────────────────────────────────────────
        with col_radar:
            st.markdown("#### MEDDPICC 레이더")
            items = list(MEDDPICCItem)
            labels = [i.value.split(" ")[0] for i in items]
            values = [score_obj.scores.get(i, 0) for i in items]
            values_closed = values + [values[0]]
            labels_closed = labels + [labels[0]]

            fig_radar = go.Figure()
            fig_radar.add_trace(go.Scatterpolar(
                r=values_closed, theta=labels_closed,
                fill="toself",
                fillcolor=f"rgba(100,255,218,0.15)",
                line=dict(color="#64ffda", width=2),
                marker=dict(size=6, color="#64ffda"),
                name="현재 스코어",
            ))
            fig_radar.add_trace(go.Scatterpolar(
                r=[3] * 9, theta=labels_closed,
                fill="toself",
                fillcolor="rgba(255,255,255,0.03)",
                line=dict(color="#2d3561", width=1, dash="dot"),
                name="만점 (3점)",
                showlegend=False,
            ))
            fig_radar.update_layout(
                polar=dict(
                    bgcolor="#1a1d2e",
                    radialaxis=dict(visible=True, range=[0, 3], color="#8892b0",
                                   tickfont=dict(size=10), gridcolor="#2d3561"),
                    angularaxis=dict(color="#ccd6f6", gridcolor="#2d3561"),
                ),
                paper_bgcolor="#0f1117",
                font=dict(color="#ccd6f6", size=11),
                legend=dict(x=0.8, y=1.1, font=dict(size=10)),
                margin=dict(l=40, r=40, t=30, b=30),
                height=350,
            )
            st.plotly_chart(fig_radar, use_container_width=True)

        # ── 항목별 바 차트 ────────────────────────────────────────────────────
        with col_bar:
            st.markdown("#### 항목별 점수")
            bar_colors = []
            for v in values:
                if v >= 3:
                    bar_colors.append("#64ffda")
                elif v >= 2:
                    bar_colors.append("#52d9f5")
                elif v >= 1:
                    bar_colors.append("#f5a623")
                else:
                    bar_colors.append("#ff6b6b")

            rationale_texts = [score_obj.rationale.get(i, "") for i in items]

            fig_bar = go.Figure(go.Bar(
                x=labels, y=values,
                marker=dict(color=bar_colors, line=dict(color="#0f1117", width=1)),
                text=values, textposition="outside",
                textfont=dict(color="#ccd6f6", size=12, family="monospace"),
                customdata=rationale_texts,
                hovertemplate="<b>%{x}</b><br>%{y}점<br><i>%{customdata}</i><extra></extra>",
            ))
            fig_bar.update_layout(
                paper_bgcolor="#0f1117", plot_bgcolor="#1a1d2e",
                font=dict(color="#ccd6f6", size=11),
                xaxis=dict(color="#8892b0", gridcolor="#0f1117"),
                yaxis=dict(range=[0, 3.5], color="#8892b0", gridcolor="#2d3561", dtick=1),
                margin=dict(l=10, r=10, t=20, b=10),
                height=350,
                showlegend=False,
            )
            # 기준선
            for y_val, label, color in [(3, "만점", "#64ffda"), (2, "양호", "#52d9f5"),
                                         (1, "위험", "#f5a623"), (0.5, "미확인", "#ff6b6b")]:
                fig_bar.add_hline(y=y_val, line=dict(color=color, width=1, dash="dot"),
                                   annotation_text=label,
                                   annotation=dict(font=dict(color=color, size=9), x=1))
            st.plotly_chart(fig_bar, use_container_width=True)

        # ── 취약 항목 + Next Steps ────────────────────────────────────────────
        if score_obj.weak_items:
            st.markdown("#### ⚠ 취약 항목 (즉시 조치 필요)")
            weak_cols = st.columns(len(score_obj.weak_items))
            for col, item in zip(weak_cols, score_obj.weak_items):
                s = score_obj.scores.get(item, 0)
                color = "#ff6b6b" if s == 0 else "#f5a623"
                col.markdown(f"""
<div style="background:#1a1d2e; border:1px solid {color}; border-radius:8px; padding:12px; text-align:center;">
    <div style="color:{color}; font-size:18px; font-weight:700;">{item.value.split()[0]}</div>
    <div style="color:{color}; font-size:24px; font-weight:800;">{s}점</div>
    <div style="color:#8892b0; font-size:11px; margin-top:4px;">{MEDDPICC_DESCRIPTIONS[item][:30]}...</div>
</div>
""", unsafe_allow_html=True)

        if score_obj.next_steps:
            st.markdown("#### 📋 Aero 권고 Next Steps")
            for i, step in enumerate(score_obj.next_steps, 1):
                st.markdown(f"""
<div style="background:#1a1d2e; border-left:3px solid #64ffda; border-radius:0 8px 8px 0;
            padding:10px 16px; margin:6px 0; color:#ccd6f6; font-size:14px;">
    <span style="color:#64ffda; font-weight:700; margin-right:8px;">{i}.</span>{step}
</div>
""", unsafe_allow_html=True)

        # SFDC 저장 버튼
        st.divider()
        col_save, col_info = st.columns([1, 3])
        with col_save:
            if st.button("💾 SFDC에 저장 (확인 후)", use_container_width=True, type="primary"):
                agent = get_agent()
                ok = agent.meddpicc.save_scores(score_obj)
                if ok:
                    st.success("SFDC MEDDPICC 커스텀 필드 저장 완료!")
                else:
                    st.error("저장 실패 — SFDC 연결을 확인하세요.")
        with col_info:
            st.info("Human-in-the-loop: 저장 버튼을 누르면 SFDC Opportunity 커스텀 필드에 기록됩니다.")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — Aero 채팅
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown("#### 💬 Aero에게 물어보세요")
    st.markdown(
        "<small style='color:#8892b0'>자연어로 질문하세요 — 파이프라인, MEDDPICC 스코어, 이메일, 견적, 갱신 알림 등</small>",
        unsafe_allow_html=True,
    )

    # 세션 채팅 기록 초기화
    if "messages" not in st.session_state:
        st.session_state["messages"] = [
            {
                "role": "aero",
                "content": (
                    "안녕하세요! MZC Aero입니다. 무엇을 도와드릴까요?\n\n"
                    "**예시 질문:**\n"
                    "- 이번 주 파이프라인 보여줘\n"
                    "- A사 OPP001 MEDDPICC 스코어링 해줘\n"
                    "- 계약 갱신 알림 확인해줘\n"
                    "- A사 Follow-up 이메일 작성해줘\n"
                    "- A사 AWS 견적 만들어줘"
                ),
            }
        ]

    # 빠른 질문 버튼
    st.markdown("**빠른 질문**")
    quick_cols = st.columns(5)
    quick_questions = [
        ("📊 파이프라인", "이번 주 파이프라인 보여줘"),
        ("🎯 MEDDPICC", "A사 OPP001 스코어링 해줘"),
        ("🔔 갱신 알림", "계약 갱신 일정 확인해줘"),
        ("✉ 이메일", "A사 Follow-up 이메일 작성해줘"),
        ("☁ AWS 견적", "A사 AWS 견적 만들어줘"),
    ]
    for col, (label, question) in zip(quick_cols, quick_questions):
        if col.button(label, use_container_width=True):
            st.session_state["pending_question"] = question

    st.divider()

    # 채팅 히스토리 렌더링
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state["messages"]:
            if msg["role"] == "user":
                st.markdown(f'<div class="chat-label-user">You</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="chat-user">{msg["content"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="chat-label-aero">🤖 Aero</div>', unsafe_allow_html=True)
                # 마크다운이 많으면 expander로
                content = msg["content"]
                if len(content) > 600:
                    preview = content[:300] + "..."
                    st.markdown(f'<div class="chat-aero">{preview}</div>', unsafe_allow_html=True)
                    with st.expander("전체 내용 보기"):
                        st.markdown(content)
                else:
                    st.markdown(f'<div class="chat-aero">{content}</div>', unsafe_allow_html=True)

    # 입력창
    user_input = st.chat_input("Aero에게 메시지를 보내세요...")

    # pending_question (빠른 버튼) 처리
    if "pending_question" in st.session_state:
        user_input = st.session_state.pop("pending_question")

    if user_input:
        st.session_state["messages"].append({"role": "user", "content": user_input})
        with st.spinner("Aero가 분석 중..."):
            agent = get_agent()
            response = agent.handle(user_input)
        st.session_state["messages"].append({"role": "aero", "content": response})
        st.rerun()

    # 채팅 초기화
    if st.button("🗑 채팅 초기화", key="clear_chat"):
        st.session_state["messages"] = [st.session_state["messages"][0]]
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — 클라우드 견적
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("#### ☁ Cloud Quick Quote — AWS / GCP 비교 견적")
    st.markdown("<small style='color:#8892b0'>5분 내 월 예상 비용 초안 생성 (공시가 기준 참고 견적)</small>",
                unsafe_allow_html=True)

    with st.form("quote_form"):
        col_q1, col_q2 = st.columns(2)

        with col_q1:
            st.markdown("**① CSP 선택**")
            csp = st.selectbox("CSP", ["AWS", "GCP", "AWS + GCP 비교"], label_visibility="collapsed")

            st.markdown("**② 컴퓨팅 (웹/앱 서버)**")
            c1, c2 = st.columns(2)
            with c1:
                aws_ec2 = st.selectbox("EC2 타입", ["t3.medium", "m6i.large", "m6i.xlarge", "m6i.2xlarge"])
            with c2:
                ec2_count = st.number_input("대수", min_value=1, max_value=20, value=2)

            st.markdown("**③ 데이터베이스 (RDS)**")
            c3, c4, c5 = st.columns(3)
            with c3:
                db_engine = st.selectbox("엔진", ["MySQL", "PostgreSQL", "Aurora", "SQL Server"])
            with c4:
                rds_type = st.selectbox("사이즈", ["db.t3.medium", "db.m6i.large", "db.m6i.xlarge"])
            with c5:
                multi_az = st.checkbox("Multi-AZ", value=True)

        with col_q2:
            st.markdown("**④ 스토리지**")
            c6, c7 = st.columns(2)
            with c6:
                ebs_gb = st.number_input("EBS (GB/서버)", min_value=20, max_value=2000, value=100, step=20)
            with c7:
                s3_tb = st.number_input("S3 (TB)", min_value=0.1, max_value=100.0, value=2.0, step=0.5)
            s3_transfer = st.selectbox("S3 아웃바운드 전송", ["1TB 미만", "1~5TB", "5TB 이상"])
            transfer_key = {"1TB 미만": "under_1tb", "1~5TB": "1_to_5tb", "5TB 이상": "over_5tb"}

            st.markdown("**⑤ 계약 조건**")
            c8, c9 = st.columns(2)
            with c8:
                region = st.selectbox("리전", ["서울 (ap-northeast-2)", "도쿄 (ap-northeast-1)", "싱가포르 (ap-southeast-1)"])
            with c9:
                apply_discount = st.checkbox(f"MZC 파트너 할인 ({int(settings.mzc_partner_discount_aws*100)}%)", value=False)

        submitted = st.form_submit_button("🧮 견적 생성", use_container_width=True, type="primary")

    if submitted:
        from features.cloud_quick_quote import CloudQuickQuote
        cqq = CloudQuickQuote()
        t_key = transfer_key[s3_transfer]

        gcp_ec2_map = {"t3.medium": "e2-medium", "m6i.large": "n2-standard-2",
                       "m6i.xlarge": "n2-standard-4", "m6i.2xlarge": "n2-standard-4"}
        gcp_sql_map = {"db.t3.medium": "db-n1-standard-2", "db.m6i.large": "db-n1-standard-2",
                       "db.m6i.xlarge": "db-n1-standard-4"}

        quotes = []
        if "AWS" in csp:
            aws_q = cqq.build_aws_quote(
                ec2_type=aws_ec2, ec2_count=int(ec2_count),
                rds_type=rds_type, rds_multi_az=multi_az, rds_engine=db_engine,
                ebs_gb_per_server=int(ebs_gb), s3_tb=float(s3_tb), s3_transfer=t_key,
                region=region, apply_partner_discount=apply_discount,
            )
            quotes.append(("AWS", aws_q))
        if "GCP" in csp:
            gcp_q = cqq.build_gcp_quote(
                gce_type=gcp_ec2_map.get(aws_ec2, "n2-standard-2"),
                gce_count=int(ec2_count),
                cloud_sql_type=gcp_sql_map.get(rds_type, "db-n1-standard-2"),
                cloud_sql_ha=multi_az, gcs_tb=float(s3_tb),
                pd_gb_per_server=int(ebs_gb), region="서울 (asia-northeast3)",
                apply_partner_discount=apply_discount,
            )
            quotes.append(("GCP", gcp_q))

        # 결과 출력
        quote_cols = st.columns(len(quotes))
        chart_data = []
        for col, (csp_name, q) in zip(quote_cols, quotes):
            with col:
                st.markdown(f"##### {csp_name} 견적")
                rows = []
                for item in q.line_items:
                    rows.append({
                        "서비스": item.service,
                        "스펙": item.spec,
                        "수량": item.quantity,
                        "On-Demand ($/월)": f"${item.on_demand_monthly_usd:,.0f}",
                        "예약 1Y ($/월)": f"${item.reserved_monthly_usd:,.0f}",
                    })
                st.dataframe(
                    pd.DataFrame(rows),
                    use_container_width=True,
                    hide_index=True,
                )
                od = q.total_on_demand_after_discount if apply_discount else q.subtotal_on_demand
                rv = q.total_reserved_after_discount if apply_discount else q.subtotal_reserved
                discount_note = f" (할인 후)" if apply_discount else ""
                st.metric(f"On-Demand{discount_note}", f"${od:,.0f}/월")
                st.metric(f"예약 1Y{discount_note}", f"${rv:,.0f}/월",
                          delta=f"-${od-rv:,.0f} 절감")

                for item in q.line_items:
                    chart_data.append({"CSP": csp_name, "서비스": item.service,
                                       "비용": item.reserved_monthly_usd})

        # 서비스별 비용 비교 차트
        if chart_data:
            st.markdown("##### 서비스별 비용 비교")
            chart_df = pd.DataFrame(chart_data)
            color_map = {"AWS": "#f5a623", "GCP": "#64ffda"}
            fig_quote = px.bar(
                chart_df, x="서비스", y="비용", color="CSP",
                barmode="group",
                color_discrete_map=color_map,
                labels={"비용": "월 비용 (USD, 예약 1Y)"},
            )
            fig_quote.update_layout(
                paper_bgcolor="#0f1117", plot_bgcolor="#1a1d2e",
                font=dict(color="#ccd6f6"), legend=dict(font=dict(color="#ccd6f6")),
                xaxis=dict(color="#8892b0", gridcolor="#0f1117"),
                yaxis=dict(color="#8892b0", gridcolor="#2d3561"),
                margin=dict(l=10, r=10, t=10, b=10), height=280,
            )
            st.plotly_chart(fig_quote, use_container_width=True)

        st.caption(
            "※ 상기 금액은 공시 가격 기준 참고 견적입니다. "
            "파트너 할인, 실제 사용량에 따라 최종 금액은 변동될 수 있습니다."
        )


# ─── 푸터 ──────────────────────────────────────────────────────────────────
st.divider()
st.markdown(
    "<div style='text-align:center; color:#4a5568; font-size:12px;'>"
    "MZC Aero AI Sales Agent &nbsp;|&nbsp; "
    "MEDDPICC 기반 영업 인텔리전스 &nbsp;|&nbsp; "
    "<i>Better Data In, Better Insight Out, Faster Sales Cycle</i>"
    "</div>",
    unsafe_allow_html=True,
)
