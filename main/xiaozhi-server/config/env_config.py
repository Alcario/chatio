import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv_if_available():
    env_path = Path(__file__).resolve().parents[1] / ".env"
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(env_path, override=False)


def _get_int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_float(name, default):
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class EmergencySettings:
    gemini_api_key: str
    gemini_model: str
    gemini_timeout_seconds: float
    contact_name: str
    contact_phone: str
    contact_email: str
    alert_channel: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_use_tls: bool
    alert_from_email: str


def get_emergency_settings():
    _load_dotenv_if_available()
    return EmergencySettings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        gemini_timeout_seconds=_get_float("GEMINI_TIMEOUT_SECONDS", 8.0),
        contact_name=os.getenv("EMERGENCY_CONTACT_NAME", "Contacto de emergencia").strip(),
        contact_phone=os.getenv("EMERGENCY_CONTACT_PHONE", "").strip(),
        contact_email=os.getenv("EMERGENCY_CONTACT_EMAIL", "").strip(),
        alert_channel=os.getenv("ALERT_CHANNEL", "console").strip().lower(),
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_port=_get_int("SMTP_PORT", 587),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", "").strip(),
        smtp_use_tls=os.getenv("SMTP_USE_TLS", "true").strip().lower()
        not in {"0", "false", "no"},
        alert_from_email=os.getenv("ALERT_FROM_EMAIL", "").strip(),
    )
