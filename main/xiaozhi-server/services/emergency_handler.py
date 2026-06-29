import asyncio
import json

from config.env_config import get_emergency_settings
from core.handle.sendAudioHandle import send_stt_message
from core.utils.dialogue import Message
from services.alert_service import AlertSendError, AlertService
from services.emergency_detector import EmergencyDetector


def process_emergency_message(device_id, message, logger=None):
    settings = get_emergency_settings()
    detector = EmergencyDetector(settings)
    result = detector.classify(device_id, message)
    alert_sent = False
    alert_error = ""

    if result.emergency:
        try:
            AlertService(settings, logger=logger).send_alert(
                device_id=device_id,
                original_message=message,
                reason=result.reason,
            )
            alert_sent = True
        except AlertSendError as exc:
            alert_error = str(exc)
            if logger:
                logger.error(f"Error enviando alerta: {alert_error}")

    response = result.response
    if result.emergency and not alert_sent:
        response = (
            "Detect\u00e9 una emergencia, pero no pude enviar el aviso. "
            "Intent\u00e1 llamar a tu contacto si pod\u00e9s."
        )

    return {
        "response": response,
        "emergency": result.emergency,
        "reason": result.reason,
        "source": result.source,
        "alert_sent": alert_sent,
        "alert_error": alert_error,
    }


async def classify_direct_json_message(conn, payload):
    device_id = str(payload.get("device_id") or conn.headers.get("device-id") or "unknown")
    message = str(payload.get("message") or "").strip()
    if not message:
        return {
            "response": "No recib\u00ed ning\u00fan mensaje para analizar.",
            "emergency": False,
            "error": "message vac\u00edo",
        }

    logger = conn.logger.bind(tag=__name__)
    logger.info(f"Clasificando mensaje de emergencia device_id={device_id}: {message}")
    return await asyncio.to_thread(process_emergency_message, device_id, message, logger)


async def handle_emergency_before_chat(conn, text):
    device_id = str(conn.headers.get("device-id") or "unknown")
    logger = conn.logger.bind(tag=__name__)
    result = await asyncio.to_thread(process_emergency_message, device_id, text, logger)

    if not result["emergency"]:
        logger.info(
            "Mensaje sin emergencia "
            f"device_id={device_id} source={result.get('source')}"
        )
        return False

    logger.info(
        "Emergencia detectada "
        f"device_id={device_id} source={result.get('source')} "
        f"alert_sent={result.get('alert_sent')}"
    )
    await send_stt_message(conn, text)
    conn.dialogue.put(Message(role="user", content=text))
    conn.dialogue.put(Message(role="assistant", content=result["response"]))
    conn.llm_finish_task = True
    conn.recode_first_last_text(result["response"], 1)
    future = conn.executor.submit(conn.speak_and_play, result["response"], 1)
    conn.tts_queue.put(future)
    return True


def dumps_spanish_payload(payload):
    return json.dumps(payload, ensure_ascii=False)
