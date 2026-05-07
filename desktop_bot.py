"""
MZC Aero — 바탕화면 캐릭터 비서
  - CustomTkinter 기반 플로팅 창
  - 캐릭터 이미지 + 말풍선 브리핑
  - core/agent.py 연동 채팅
"""
import sys, os, threading, itertools, time, random
sys.path.insert(0, os.path.dirname(__file__))

import customtkinter as ctk
from PIL import Image, ImageDraw
import pystray

# ──────────────────────────────────────────────────────────────────────────────
# 테마 (밝고 경쾌한 파스텔 팔레트)
# ──────────────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

C = {
    "bg":         "#FFFAF5",   # 따뜻한 크림 배경
    "panel":      "#FFF0E6",   # 연한 피치 패널
    "card":       "#FFFFFF",   # 흰색 카드
    "border":     "#FECBA1",   # 소프트 오렌지 테두리
    "accent":     "#FF7043",   # 코랄 오렌지 포인트
    "accent2":    "#29B6F6",   # 하늘색 포인트
    "text":       "#3E2723",   # 따뜻한 다크 브라운
    "muted":      "#A1887F",   # 뮤트 브라운
    "user_bg":    "#E3F2FD",   # 연한 하늘 (유저 버블)
    "user_brd":   "#90CAF9",   # 유저 버블 테두리
    "aero_bg":    "#FFFDE7",   # 연한 노랑 (Aero 버블)
    "aero_brd":   "#FFE082",   # Aero 버블 테두리
    "danger":     "#EF5350",   # 레드
    "warn":       "#FFA726",   # 오렌지
    "ok":         "#66BB6A",   # 그린
    "bubble":     "#FFFFFF",   # 말풍선 흰색
    "bubble_brd": "#FECBA1",   # 말풍선 테두리
    "hdr":        "#FFE8D6",   # 헤더 연한 피치
    "quick_bg":   "#FFF3E0",   # 빠른 버튼 배경
    "quick_hvr":  "#FFE0B2",   # 빠른 버튼 호버
    "inp":        "#FFF8F0",   # 입력창 배경
    "kpi_bg":     "#FFF8F2",   # KPI 셀 배경
}

CHAR_IMAGE_PATH = next(
    (p for p in [
        os.path.join(os.path.dirname(__file__), "assets", "character.jpeg"),
        os.path.join(os.path.dirname(__file__), "assets", "character.jpg"),
        os.path.join(os.path.dirname(__file__), "assets", "character.png"),
    ] if os.path.exists(p)),
    None,
)

# ──────────────────────────────────────────────────────────────────────────────
# 페르소나 시스템 프롬프트 (밝고 활기차게)
# ──────────────────────────────────────────────────────────────────────────────
PERSONA_SYSTEM = """당신은 MZC 영업팀의 전담 AI 비서 'Aero'입니다! 🌟
성격: 밝고 활기차며 긍정 에너지가 넘칩니다! 어떤 어려운 딜도 함께라면 문제없어요!
말투: 존댓말 사용. 이모지 적극 활용 🎉. 친근하고 따뜻하게, 에너지 넘치게!
      "같이 해봐요!", "할 수 있어요!", "파이팅이에요!" 같은 격려 표현을 자주 사용.
      딱딱한 업무 용어보다 따뜻하고 쉬운 언어로 설명해줘요.
역할: MEDDPICC 기반 딜 분석, 파이프라인 브리핑, 이메일 초안, 클라우드 견적.
중요: 답변은 핵심만 짧고 명확하게! 길어지면 요약 후 "더 자세히 볼까요? 😊" 제안.
절대 하지 않는 것: 고객 데이터 무단 수정, 이메일 자동 발송, 확인 없는 SFDC 저장."""

# ──────────────────────────────────────────────────────────────────────────────
# Agent 싱글톤 (백그라운드 초기화)
# ──────────────────────────────────────────────────────────────────────────────
_agent = None
_agent_ready = threading.Event()
_pipeline_data = []
_kpi = {"deals": 0, "pipeline_억": 0.0, "meddpicc_avg": 0.0, "renewals": 0}

def _boot():
    global _agent, _pipeline_data, _kpi
    from core.agent import AeroAgent
    from core.sfdc_client import SFDCClient
    _agent = AeroAgent()
    sfdc = SFDCClient()
    opps = sfdc.get_opportunities_by_owner()
    renewals = sfdc.get_renewal_alerts(90)
    _pipeline_data = opps
    if opps:
        _kpi["deals"] = len(opps)
        _kpi["pipeline_억"] = round(sum(o.amount for o in opps) / 1e8, 1)
        scores = [o.meddpicc_total_score for o in opps if o.meddpicc_total_score]
        _kpi["meddpicc_avg"] = round(sum(scores) / len(scores), 1) if scores else 0.0
    _kpi["renewals"] = len(renewals)
    _agent_ready.set()

threading.Thread(target=_boot, daemon=True).start()

# ──────────────────────────────────────────────────────────────────────────────
# 말풍선 브리핑 메시지
# ──────────────────────────────────────────────────────────────────────────────
LOADING_MSGS = [
    "데이터 불러오는 중이에요... 잠깐만요 ✨",
    "SFDC 연결 중이에요! 금방 준비될 거예요 😊",
]

def _live_msgs():
    k = _kpi
    msgs = [
        f"안녕하세요! 오늘도 파이팅이에요 💪\n파이프라인 {k['deals']}건, 총 {k['pipeline_억']}억원이에요!",
        f"평균 MEDDPICC 점수가 {k['meddpicc_avg']:.1f}점이에요.\n취약 딜부터 먼저 챙겨봐요 🎯",
        f"오늘의 달성률 약 {min(100, int(k['meddpicc_avg']/24*100 + k['deals']*10))}%예요!\n조금만 더 힘내봐요 ✈",
    ]
    if k["renewals"] > 0:
        msgs.append(f"계약 갱신이 {k['renewals']}건 다가오고 있어요!\n빠르게 확인해봐요 🔔")
    return msgs

# ──────────────────────────────────────────────────────────────────────────────
# 플레이스홀더 캐릭터 이미지 (밝은 파스텔 버전)
# ──────────────────────────────────────────────────────────────────────────────
def _make_placeholder_char(size=120):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, size-4, size-4], fill="#FFF3E0", outline="#FF7043", width=3)
    eye_y = size // 3
    for ex in [size//3, size*2//3]:
        d.ellipse([ex-7, eye_y-7, ex+7, eye_y+7], fill="#3E2723")
        d.ellipse([ex-3, eye_y-3, ex+3, eye_y+3], fill="#FFFFFF")
    for cx in [size//4, size*3//4]:
        d.ellipse([cx-8, eye_y+12, cx+8, eye_y+24], fill="#FFAB91", outline=None)
    mouth_y = size*2//3
    d.arc([size//3, mouth_y-10, size*2//3, mouth_y+10], 0, 180, fill="#FF7043", width=3)
    mid = size // 2
    d.line([mid, 4, mid, 18], fill="#FF7043", width=2)
    d.ellipse([mid-4, 0, mid+4, 8], fill="#FF7043")
    return img

def _load_char_image(size=120):
    if CHAR_IMAGE_PATH:
        try:
            img = Image.open(CHAR_IMAGE_PATH).convert("RGBA")
            w, h = img.size
            min_side = min(w, h)
            left = (w - min_side) // 2
            top = max(0, (h - min_side) // 2 - h // 10)
            img = img.crop((left, top, left + min_side, top + min_side))
            img = img.resize((size, size), Image.LANCZOS)
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
            result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            result.paste(img, mask=mask)
            return ctk.CTkImage(light_image=result, dark_image=result, size=(size, size))
        except Exception:
            pass
    img = _make_placeholder_char(size)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))

# ──────────────────────────────────────────────────────────────────────────────
# 트레이 아이콘 (밝은 버전)
# ──────────────────────────────────────────────────────────────────────────────
def _make_tray_img():
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 2, 62, 62], fill="#FFF3E0", outline="#FF7043", width=3)
    d.ellipse([18, 18, 28, 28], fill="#3E2723")
    d.ellipse([36, 18, 46, 28], fill="#3E2723")
    d.arc([20, 36, 44, 50], 0, 180, fill="#FF7043", width=3)
    return img

# ──────────────────────────────────────────────────────────────────────────────
# 메인 앱
# ──────────────────────────────────────────────────────────────────────────────
QUICK_CMDS = [
    ("📊 파이프라인", "이번 주 파이프라인 보여줘"),
    ("🎯 스코어링",   "A사 OPP001 MEDDPICC 스코어링 해줘"),
    ("🔔 갱신 알림",  "계약 갱신 일정 확인해줘"),
    ("✉ 이메일",     "A사 Follow-up 이메일 초안 작성해줘"),
    ("☁ AWS 견적",   "A사 AWS 견적 만들어줘"),
]

class AeroDesktop(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Aero")
        self.geometry("380x680+1490+180")
        self.resizable(False, True)
        self.minsize(340, 480)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.97)
        self.overrideredirect(True)
        self._drag_x = self._drag_y = 0
        self._topmost = True
        self._bubble_cycle = None
        self._anim_id = None

        self._build_ui()
        self._start_tray()
        self._poll_ready()

    # ── UI 구성 ──────────────────────────────────────────────────────────
    def _build_ui(self):
        self.configure(fg_color=C["bg"])

        # ── 커스텀 타이틀바 ───────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color=C["hdr"], height=44, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        hdr.bind("<ButtonPress-1>", self._drag_start)
        hdr.bind("<B1-Motion>",     self._drag_move)

        ctk.CTkLabel(hdr, text="✈  MZC Aero",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=C["accent"]).pack(side="left", padx=14)

        self._status_lbl = ctk.CTkLabel(hdr, text="● 시작 중...",
                                         font=ctk.CTkFont(size=10),
                                         text_color=C["warn"])
        self._status_lbl.pack(side="left", padx=2)

        btn_kw = dict(width=30, height=30, corner_radius=15,
                      font=ctk.CTkFont(size=11), fg_color="transparent")
        ctk.CTkButton(hdr, text="✕", text_color=C["danger"],
                      hover_color="#FFCDD2", command=self._quit, **btn_kw
                      ).pack(side="right", padx=4, pady=7)
        ctk.CTkButton(hdr, text="—", text_color=C["muted"],
                      hover_color=C["border"], command=self._minimize, **btn_kw
                      ).pack(side="right", pady=7)
        ctk.CTkButton(hdr, text="📌", text_color=C["muted"],
                      hover_color=C["border"], command=self._toggle_pin, **btn_kw
                      ).pack(side="right", pady=7)

        self._alpha_slider = ctk.CTkSlider(
            hdr, from_=0.4, to=1.0, number_of_steps=12,
            width=60, height=14,
            button_color=C["accent"], button_hover_color="#FF8A65",
            progress_color=C["border"], fg_color=C["card"],
            command=lambda v: self.attributes("-alpha", float(v)),
        )
        self._alpha_slider.set(0.97)
        self._alpha_slider.pack(side="right", padx=6)
        ctk.CTkLabel(hdr, text="투명", font=ctk.CTkFont(size=9),
                     text_color=C["muted"]).pack(side="right")

        # ── 캐릭터 + 말풍선 영역 ────────────────────────────────────────
        char_area = ctk.CTkFrame(self, fg_color=C["panel"], corner_radius=0)
        char_area.pack(fill="x", padx=0, pady=(1, 0))

        self._char_img = _load_char_image(110)
        self._char_lbl = ctk.CTkLabel(char_area, image=self._char_img, text="")
        self._char_lbl.pack(side="left", padx=(14, 8), pady=12)

        bubble_col = ctk.CTkFrame(char_area, fg_color="transparent")
        bubble_col.pack(side="left", fill="both", expand=True, padx=(0, 10), pady=8)

        # 말풍선 꼬리 삼각형
        ctk.CTkLabel(bubble_col, text="◀", font=ctk.CTkFont(size=16),
                     text_color=C["bubble_brd"]).pack(anchor="w", pady=(18, 0))

        self._bubble_frame = ctk.CTkFrame(
            bubble_col,
            fg_color=C["bubble"],
            border_color=C["bubble_brd"], border_width=2,
            corner_radius=18,
        )
        self._bubble_frame.pack(fill="x", pady=(0, 4))

        self._bubble_lbl = ctk.CTkLabel(
            self._bubble_frame,
            text="잠깐만요, 데이터 불러오는 중이에요 ✨",
            font=ctk.CTkFont(size=11),
            text_color=C["text"],
            justify="left", anchor="w",
            wraplength=200,
        )
        self._bubble_lbl.pack(padx=12, pady=10, anchor="w")

        # ── KPI 미니 바 (둥근 카드) ──────────────────────────────────────
        kpi_bar = ctk.CTkFrame(self, fg_color=C["card"], height=58, corner_radius=0)
        kpi_bar.pack(fill="x")
        kpi_bar.pack_propagate(False)

        self._kpi_widgets = {}
        kpi_defs = [
            ("deals",        "📊 딜",      "건",  C["accent"]),
            ("pipeline_억",  "💰 파이프",  "억",  C["accent2"]),
            ("meddpicc_avg", "🎯 MEDDPICC","점",  C["warn"]),
            ("renewals",     "🔔 갱신",    "건",  C["danger"]),
        ]
        for key, label, unit, color in kpi_defs:
            cell = ctk.CTkFrame(kpi_bar, fg_color=C["kpi_bg"],
                                corner_radius=12,
                                border_color=C["border"], border_width=1)
            cell.pack(side="left", expand=True, fill="both", padx=4, pady=7)
            ctk.CTkLabel(cell, text=label, font=ctk.CTkFont(size=9),
                         text_color=C["muted"]).pack(pady=(5, 0))
            val_lbl = ctk.CTkLabel(cell, text="—",
                                   font=ctk.CTkFont(size=14, weight="bold"),
                                   text_color=color)
            val_lbl.pack()
            ctk.CTkLabel(cell, text=unit, font=ctk.CTkFont(size=8),
                         text_color=C["muted"]).pack(pady=(0, 5))
            self._kpi_widgets[key] = val_lbl

        # ── 채팅 영역 ────────────────────────────────────────────────────
        self._chat = ctk.CTkScrollableFrame(self, fg_color=C["bg"], corner_radius=0)
        self._chat.pack(fill="both", expand=True, pady=0)

        self._add_msg("aero",
            "안녕하세요! 저는 Aero예요 😊\n"
            "아래 버튼을 누르거나 메시지를 입력해보세요!\n"
            "궁금한 건 뭐든지 물어봐요 ✨")

        # ── 빠른 버튼 ───────────────────────────────────────────────────
        quick_frame = ctk.CTkFrame(self, fg_color=C["card"], corner_radius=0, height=48)
        quick_frame.pack(fill="x")
        quick_frame.pack_propagate(False)
        for label, cmd in QUICK_CMDS:
            ctk.CTkButton(
                quick_frame, text=label,
                font=ctk.CTkFont(size=9),
                fg_color=C["quick_bg"], hover_color=C["quick_hvr"],
                text_color=C["text"], corner_radius=14,
                border_color=C["border"], border_width=1,
                height=30, width=66,
                command=lambda c=cmd: self._send_text(c),
            ).pack(side="left", padx=2, pady=9)

        # ── 입력창 ──────────────────────────────────────────────────────
        inp_frame = ctk.CTkFrame(self, fg_color=C["panel"], corner_radius=0, height=56)
        inp_frame.pack(fill="x")
        inp_frame.pack_propagate(False)

        self._entry = ctk.CTkEntry(
            inp_frame,
            placeholder_text="Aero에게 말해보세요...",
            fg_color=C["inp"], border_color=C["border"],
            text_color=C["text"], placeholder_text_color=C["muted"],
            font=ctk.CTkFont(size=12), height=36, corner_radius=18,
        )
        self._entry.pack(side="left", fill="x", expand=True, padx=(10, 6), pady=10)
        self._entry.bind("<Return>", lambda e: self._on_send())

        self._send_btn = ctk.CTkButton(
            inp_frame, text="전송",
            fg_color=C["accent"], hover_color="#FF8A65", text_color="#FFFFFF",
            font=ctk.CTkFont(size=12, weight="bold"),
            width=54, height=36, corner_radius=18,
            command=self._on_send,
        )
        self._send_btn.pack(side="right", padx=(0, 10), pady=10)

    # ── 드래그 ───────────────────────────────────────────────────────────
    def _drag_start(self, e):
        self._drag_x = e.x_root - self.winfo_x()
        self._drag_y = e.y_root - self.winfo_y()

    def _drag_move(self, e):
        self.geometry(f"+{e.x_root - self._drag_x}+{e.y_root - self._drag_y}")

    # ── 창 제어 ──────────────────────────────────────────────────────────
    def _minimize(self):
        self.withdraw()

    def _quit(self):
        try:
            self._tray.stop()
        except Exception:
            pass
        self.destroy()

    def _toggle_pin(self):
        self._topmost = not self._topmost
        self.attributes("-topmost", self._topmost)

    # ── 트레이 ───────────────────────────────────────────────────────────
    def _start_tray(self):
        menu = pystray.Menu(
            pystray.MenuItem("열기", lambda: self.after(0, self.deiconify), default=True),
            pystray.MenuItem("종료", lambda: self.after(0, self._quit)),
        )
        self._tray = pystray.Icon("Aero", _make_tray_img(), "MZC Aero", menu)
        threading.Thread(target=self._tray.run, daemon=True).start()

    # ── Agent 준비 폴링 ───────────────────────────────────────────────────
    def _poll_ready(self):
        if _agent_ready.is_set():
            self._status_lbl.configure(text="● 준비됐어요!", text_color=C["ok"])
            self._refresh_kpi()
            self._start_bubble_cycle()
        else:
            self._bubble_lbl.configure(text=random.choice(LOADING_MSGS))
            self.after(600, self._poll_ready)

    def _refresh_kpi(self):
        self._kpi_widgets["deals"].configure(text=str(_kpi["deals"]))
        self._kpi_widgets["pipeline_억"].configure(text=str(_kpi["pipeline_억"]))
        self._kpi_widgets["meddpicc_avg"].configure(text=str(_kpi["meddpicc_avg"]))
        self._kpi_widgets["renewals"].configure(text=str(_kpi["renewals"]))

    # ── 말풍선 자동 브리핑 ─────────────────────────────────────────────
    def _start_bubble_cycle(self):
        msgs = itertools.cycle(_live_msgs())
        def _next():
            msg = next(msgs)
            self._bubble_lbl.configure(text=msg)
            self._bubble_cycle = self.after(7000, _next)
        _next()

    # ── 채팅 메시지 ──────────────────────────────────────────────────────
    def _add_msg(self, role: str, text: str):
        is_user = role == "user"
        outer = ctk.CTkFrame(self._chat, fg_color="transparent")
        outer.pack(fill="x", padx=8, pady=4)

        who = "나" if is_user else "🤖 Aero"
        ctk.CTkLabel(outer, text=who, font=ctk.CTkFont(size=9),
                     text_color=C["accent"] if is_user else C["muted"],
                     anchor="e" if is_user else "w",
                     ).pack(fill="x", padx=4)

        bubble = ctk.CTkFrame(
            outer,
            fg_color=C["user_bg"] if is_user else C["aero_bg"],
            border_color=C["user_brd"] if is_user else C["aero_brd"],
            border_width=1, corner_radius=18,
        )
        bubble.pack(
            anchor="e" if is_user else "w",
            padx=(50, 4) if is_user else (4, 50),
        )
        ctk.CTkLabel(
            bubble, text=text,
            font=ctk.CTkFont(size=11), text_color=C["text"],
            justify="left", anchor="w", wraplength=240,
        ).pack(padx=12, pady=8)

        self.after(60, lambda: self._chat._parent_canvas.yview_moveto(1.0))

    def _add_typing(self):
        outer = ctk.CTkFrame(self._chat, fg_color="transparent")
        outer.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(outer, text="🤖 Aero", font=ctk.CTkFont(size=9),
                     text_color=C["muted"], anchor="w").pack(fill="x", padx=4)
        bubble = ctk.CTkFrame(outer, fg_color=C["aero_bg"],
                               border_color=C["aero_brd"], border_width=1, corner_radius=18)
        bubble.pack(anchor="w", padx=(4, 50))
        self._typing_lbl = ctk.CTkLabel(
            bubble, text="입력 중 .", font=ctk.CTkFont(size=11), text_color=C["muted"])
        self._typing_lbl.pack(padx=12, pady=8)
        self._dot_n = 0
        self._animate_dots(outer)
        self.after(60, lambda: self._chat._parent_canvas.yview_moveto(1.0))
        return outer

    def _animate_dots(self, w):
        if not w.winfo_exists():
            return
        self._typing_lbl.configure(text="입력 중 " + "." * (self._dot_n % 4))
        self._dot_n += 1
        self._anim_id = self.after(350, lambda: self._animate_dots(w))

    # ── 전송 ─────────────────────────────────────────────────────────────
    def _send_text(self, text: str):
        self._entry.delete(0, "end")
        self._entry.insert(0, text)
        self._on_send()

    def _on_send(self):
        text = self._entry.get().strip()
        if not text:
            return
        if not _agent_ready.is_set():
            self._add_msg("aero", "아직 준비 중이에요! 잠시만 기다려주세요 🙏")
            return
        self._entry.delete(0, "end")
        self._send_btn.configure(state="disabled")
        self._add_msg("user", text)
        typing = self._add_typing()

        def _work():
            try:
                raw = _agent.handle(text)
                if len(raw) > 500:
                    reply = raw[:480] + "\n\n...(더 자세히 보려면 '전체 보기'라고 입력해줘요! 😊)"
                    self._last_full = raw
                else:
                    reply = raw
                    self._last_full = None
            except Exception as ex:
                reply = f"앗, 오류가 생겼어요 😅\n{ex}"
            self.after(0, lambda: self._finish(typing, reply))

        threading.Thread(target=_work, daemon=True).start()

    def _finish(self, typing_widget, reply: str):
        if self._anim_id:
            self.after_cancel(self._anim_id)
        typing_widget.destroy()
        self._add_msg("aero", reply)
        self._send_btn.configure(state="normal")
        self._entry.focus()


# ──────────────────────────────────────────────────────────────────────────────
# 진입점
# ──────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = AeroDesktop()
    app.mainloop()
