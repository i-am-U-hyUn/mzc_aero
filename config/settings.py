from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal
import os
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    llm_provider: Literal["gemini", "claude"] = "gemini"
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_model: str = "gemini-1.5-pro"
    claude_model: str = "claude-sonnet-4-6"

    # SFDC
    sfdc_username: str = ""
    sfdc_password: str = ""
    sfdc_security_token: str = ""
    sfdc_domain: str = "login"

    # Google
    google_credentials_file: str = "credentials.json"
    google_token_file: str = "token.json"
    google_calendar_id: str = "primary"
    gmail_sender: str = "aero@mzc.com"

    # Slack
    slack_bot_token: str = ""
    slack_app_token: str = ""
    slack_signing_secret: str = ""

    # 앱
    demo_mode: bool = True
    log_level: str = "INFO"
    mzc_partner_discount_aws: float = 0.15
    mzc_partner_discount_gcp: float = 0.12

    # MEDDPICC 등급 임계값
    meddpicc_grade_s_min: int = 20
    meddpicc_grade_a_min: int = 15
    meddpicc_grade_b_min: int = 10
    meddpicc_grade_c_min: int = 5


settings = Settings()
