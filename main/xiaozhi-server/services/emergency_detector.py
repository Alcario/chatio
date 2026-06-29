import unicodedata
from dataclasses import dataclass

from services.gemini_service import GeminiService, GeminiUnavailable


LOCAL_EMERGENCY_PHRASES = (
    "me cai",
    "me he caido",
    "ayuda",
    "socorro",
    "no puedo levantarme",
    "me duele el pecho",
    "me falta el aire",
    "estoy mareado",
    "estoy mareada",
    "llamalo a mi hijo",
    "llama a mi hijo",
    "llamala a mi hija",
    "necesito ayuda urgente",
)

EMERGENCY_RESPONSE = (
    "Ya avis\u00e9 a tu contacto de emergencia. Quedate tranquilo, "
    "la ayuda est\u00e1 en camino."
)

NON_EMERGENCY_FALLBACK_RESPONSE = (
    "Te escuch\u00e9. Si necesit\u00e1s ayuda, decime ayuda."
)


@dataclass
class EmergencyResult:
    emergency: bool
    reason: str
    response: str
    source: str


class EmergencyDetector:
    def __init__(self, settings):
        self.settings = settings
        self.gemini = GeminiService(settings)

    def classify(self, device_id, message):
        local_reason = self._local_rule_reason(message)
        try:
            gemini_result = self.gemini.classify(device_id, message)
            if local_reason and not gemini_result["emergency"]:
                return EmergencyResult(
                    emergency=True,
                    reason=local_reason,
                    response=EMERGENCY_RESPONSE,
                    source="local_rule_override",
                )
            return EmergencyResult(
                emergency=gemini_result["emergency"],
                reason=gemini_result["reason"] or local_reason or "sin emergencia",
                response=gemini_result["response"],
                source="gemini",
            )
        except GeminiUnavailable as exc:
            if local_reason:
                return EmergencyResult(
                    emergency=True,
                    reason=f"{local_reason}; Gemini fall\u00f3: {exc}",
                    response=EMERGENCY_RESPONSE,
                    source="local_rule_fallback",
                )
            return EmergencyResult(
                emergency=False,
                reason=f"Gemini fall\u00f3: {exc}",
                response=NON_EMERGENCY_FALLBACK_RESPONSE,
                source="fallback_no_gemini",
            )

    def _local_rule_reason(self, message):
        normalized = self._normalize(message)
        for phrase in LOCAL_EMERGENCY_PHRASES:
            if phrase in normalized:
                return f"frase cr\u00edtica detectada: {phrase}"
        return ""

    def _normalize(self, text):
        text = unicodedata.normalize("NFD", str(text).lower())
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
        return " ".join(text.split())
