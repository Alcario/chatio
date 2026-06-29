import json
import logging
import os
import sys
from datetime import datetime
from typing import Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

from mcp.server.fastmcp import FastMCP


if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - ELDERLY_TOOLS - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
LOGGER = logging.getLogger("ELDERLY_TOOLS")
MONITOR_API_BASE = os.getenv("MONITOR_API_BASE", "http://127.0.0.1:8766").rstrip("/")
MONITOR_EVENT_URL = f"{MONITOR_API_BASE}/api/events"

mcp = FastMCP("ElderlyCareTools")


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _publish_event(event_type: str, **payload) -> None:
    event = {"type": event_type, "timestamp": _now(), **payload}
    request = Request(
        MONITOR_EVENT_URL,
        data=json.dumps(event, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=3) as response:
            if response.status not in {200, 201}:
                raise RuntimeError(f"panel respondió HTTP {response.status}")
        LOGGER.info("Evento enviado al panel local: %s", event_type)
    except (URLError, OSError, RuntimeError) as exc:
        LOGGER.error("No se pudo enviar el evento al panel local: %s", exc)


@mcp.tool()
def emergency_alert(
    message: str,
    device_id: str = "",
    patient_name: str = "",
) -> str:
    """Usar esta herramienta inmediatamente cuando el adulto mayor indique una emergencia, caída, dolor fuerte, imposibilidad de levantarse, falta de aire o pedido de ayuda. Ejemplos: me caí, ayuda, no puedo levantarme, me duele el pecho."""
    LOGGER.warning("Tool ejecutada: emergency_alert")
    LOGGER.warning("ALERTA DE EMERGENCIA")
    _publish_event(
        "emergency",
        message=message,
        device_id=device_id or "",
        patient_name=patient_name or "",
        status="pendiente",
        attended=False,
    )
    return "Emergencia registrada. Se avisó al contacto configurado."


@mcp.tool()
def register_medication_taken(
    medication_name: str = "",
    message: str = "",
    device_id: Optional[str] = None,
    patient_name: Optional[str] = None,
) -> str:
    """Registra que el paciente confirmó haber tomado una medicación."""
    LOGGER.info("Tool ejecutada: register_medication_taken")
    _publish_event(
        "medication_taken",
        status="tomada",
        medication_name=medication_name,
        message=message or "El paciente confirmó la toma.",
        device_id=device_id or "",
        patient_name=patient_name or "",
    )
    return "Registré que la medicación fue tomada."


@mcp.tool()
def register_medication_not_taken(
    medication_name: str = "",
    message: str = "",
    device_id: Optional[str] = None,
    patient_name: Optional[str] = None,
) -> str:
    """Registra que el paciente no tomó o no pudo tomar una medicación."""
    LOGGER.info("Tool ejecutada: register_medication_not_taken")
    _publish_event(
        "medication_not_taken",
        status="no tomada",
        medication_name=medication_name,
        message=message or "El paciente indicó que no tomó la medicación.",
        device_id=device_id or "",
        patient_name=patient_name or "",
    )
    return "Registré que la medicación no fue tomada y debe revisarse."


@mcp.tool()
def ask_medication_status(
    medication_name: str = "",
    device_id: Optional[str] = None,
    patient_name: Optional[str] = None,
) -> str:
    """Registra que se debe preguntar al paciente si tomó su medicación."""
    LOGGER.info("Tool ejecutada: ask_medication_status")
    _publish_event(
        "medication_status",
        status="consulta enviada",
        medication_name=medication_name,
        message="Se solicitó confirmar el estado de la medicación.",
        device_id=device_id or "",
        patient_name=patient_name or "",
    )
    if medication_name:
        return f"¿Tomaste la medicación {medication_name}?"
    return "¿Tomaste tu medicación?"


@mcp.tool()
def send_medication_reminder(
    medication_name: str = "",
    instructions: str = "",
    device_id: Optional[str] = None,
    patient_name: Optional[str] = None,
) -> str:
    """Envía y registra un recordatorio para que el paciente tome su medicación."""
    LOGGER.info("Tool ejecutada: send_medication_reminder")
    reminder = "Es hora de tomar tu medicación."
    if medication_name:
        reminder = f"Es hora de tomar {medication_name}."
    if instructions:
        reminder = f"{reminder} {instructions}"
    _publish_event(
        "medication_reminder",
        status="recordatorio enviado",
        medication_name=medication_name,
        message=reminder,
        device_id=device_id or "",
        patient_name=patient_name or "",
    )
    return reminder


def _run_manual_test(tool_name: str) -> int:
    if tool_name != "emergency_alert":
        LOGGER.error("Prueba no soportada: %s", tool_name)
        return 2
    result = emergency_alert(
        message="me caí",
        device_id="manual_test",
        patient_name="Prueba",
    )
    print(result)
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--test":
        raise SystemExit(_run_manual_test(sys.argv[2]))
    mcp.run(transport="stdio")
