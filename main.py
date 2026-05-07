"""MZC Aero — AI Sales Agent CLI 진입점."""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from loguru import logger

from config.settings import settings
from core.agent import AeroAgent

app = typer.Typer(name="aero", help="MZC Aero — AI Sales Agent")
console = Console()


def _print_aero(text: str):
    console.print(Panel(Markdown(text), title="🤖 Aero", border_style="blue"))


def _setup_logging():
    logger.remove()
    logger.add(sys.stderr, level=settings.log_level, format="{time:HH:mm:ss} | {level} | {message}")


@app.command()
def chat():
    """대화형 채팅 모드 — Aero와 자연어로 대화합니다."""
    _setup_logging()
    demo_banner = " [DEMO MODE — 실제 API 없이 동작]" if settings.demo_mode else ""
    console.print(
        Panel(
            f"[bold blue]MZC Aero AI Sales Agent[/bold blue]{demo_banner}\n"
            "Slack 대신 CLI에서 Aero와 대화하세요. 종료: /quit 또는 Ctrl+C\n"
            "도움말: '도움말' 또는 'help'",
            border_style="blue",
        )
    )

    agent = AeroAgent()

    while True:
        try:
            user_input = console.input("\n[bold green]You>[/bold green] ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Aero를 종료합니다. 좋은 하루 되세요!  [/dim]")
            break

        if not user_input:
            continue
        if user_input.lower() in ("/quit", "/exit", "종료"):
            console.print("[dim]Aero를 종료합니다.[/dim]")
            break

        with console.status("[bold blue]Aero가 분석 중...[/bold blue]", spinner="dots"):
            try:
                response = agent.handle(user_input)
            except Exception as e:
                response = f"오류가 발생했습니다: {e}"
                logger.exception(e)

        _print_aero(response)


@app.command()
def pipeline():
    """내 파이프라인 대시보드를 출력합니다."""
    _setup_logging()
    agent = AeroAgent()
    with console.status("파이프라인 조회 중...", spinner="dots"):
        result = agent.meddpicc.pipeline_dashboard()
    _print_aero(result)


@app.command()
def score(opp_id: str = typer.Argument("OPP001", help="SFDC Opportunity ID")):
    """특정 딜의 MEDDPICC 스코어링을 실행합니다."""
    _setup_logging()
    agent = AeroAgent()
    with console.status(f"{opp_id} MEDDPICC 스코어링 중...", spinner="dots"):
        _, report = agent.meddpicc.score_deal(opp_id)
    _print_aero(report)


@app.command()
def quote():
    """대화형 클라우드 견적 생성 세션을 시작합니다."""
    _setup_logging()
    from features.cloud_quick_quote import CloudQuickQuote
    q = CloudQuickQuote()
    result = q.interactive_quote_session()
    _print_aero(result)


@app.command()
def briefing(
    account: str = typer.Argument(..., help="고객사명 (예: A사)"),
    opp_id: str = typer.Option("OPP001", "--opp", help="Opportunity ID"),
):
    """고객 미팅 브리핑 시트를 생성합니다."""
    _setup_logging()
    agent = AeroAgent()
    with console.status(f"{account} 미팅 브리핑 생성 중...", spinner="dots"):
        result = agent.pre_meeting.generate(account, opp_id)
    _print_aero(result)


@app.command()
def alerts():
    """계약 갱신 및 영업 이벤트 알림을 확인합니다."""
    _setup_logging()
    agent = AeroAgent()
    with console.status("영업 이벤트 스캔 중...", spinner="dots"):
        result = agent.sales_alert.generate_alert_report()
    _print_aero(result)


@app.command()
def demo():
    """Aero 전체 기능 데모 시나리오를 순서대로 실행합니다."""
    _setup_logging()
    agent = AeroAgent()
    scenarios = [
        ("파이프라인 대시보드", lambda: agent.meddpicc.pipeline_dashboard()),
        ("A사 미팅 브리핑", lambda: agent.pre_meeting.generate("A사", "OPP001")),
        ("OPP001 MEDDPICC 스코어링", lambda: agent.meddpicc.score_deal("OPP001")[1]),
        ("이메일 초안 생성", lambda: agent.smart_email.format_preview(
            agent.smart_email.draft_email("OPP001", "제안서 검토 후 후속 미팅 요청")
        )),
        ("영업 이벤트 알림", lambda: agent.sales_alert.generate_alert_report()),
        ("AWS 견적 (기본 구성)", lambda: agent.cloud_quote.build_aws_quote().format_table()),
        ("Win Wire 초안", lambda: agent.win_loss.generate_win_wire("OPP002")),
    ]

    for title, fn in scenarios:
        console.rule(f"[bold yellow]{title}[/bold yellow]")
        with console.status(f"실행 중: {title}", spinner="dots"):
            try:
                result = fn()
            except Exception as e:
                result = f"오류: {e}"
        _print_aero(result)
        console.input("[dim]Enter로 다음 시나리오...[/dim]")


if __name__ == "__main__":
    app()
