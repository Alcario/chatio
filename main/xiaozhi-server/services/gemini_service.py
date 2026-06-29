import json
import re

import requests


SYSTEM_PROMPT = """
Sos un asistente de voz para adultos mayores. Tu tarea principal es detectar
emergencias, acompa\u00f1ar con respuestas claras y activar ayuda cuando sea
necesario. Respond\u00e9 siempre en espa\u00f1ol, con frases breves, tranquilas y
f\u00e1ciles de entender. Si el usuario expresa ca\u00edda, dolor fuerte,
imposibilidad de moverse, pedido de ayuda o situaci\u00f3n de riesgo, clasific\u00e1
como emergencia.

Devolv\u00e9 JSON estricto con esta forma:
{
  "emergency": true/false,
  "reason": "motivo breve",
  "response": "respuesta para el adulto mayor"
}
""".strip()


class GeminiUnavailable(RuntimeError):
    pass


class GeminiService:
    def __init__(self, settings):
        self.settings = settings

    def classify(self, device_id, message):
        if not self.settings.gemini_api_key:
            raise GeminiUnavailable("GEMINI_API_KEY no configurada")

        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                f"device_id: {device_id}\n"
                                f"mensaje del usuario: {message}"
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 256,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.gemini_api_key,
        }

        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.settings.gemini_timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return self._parse_classification(text)
        except requests.Timeout as exc:
            raise GeminiUnavailable("timeout llamando a Gemini") from exc
        except requests.RequestException as exc:
            raise GeminiUnavailable(f"Gemini no disponible: {exc}") from exc
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise GeminiUnavailable("respuesta inv\u00e1lida de Gemini") from exc

    def _parse_classification(self, text):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, flags=re.DOTALL)
            if not match:
                raise
            payload = json.loads(match.group(0))

        return {
            "emergency": bool(payload.get("emergency", False)),
            "reason": str(payload.get("reason", "")).strip()[:240],
            "response": self._clean_response(payload.get("response")),
        }

    def _clean_response(self, response):
        response = str(response or "").strip()
        if not response:
            return "Te escuch\u00e9. Estoy ac\u00e1 para ayudarte."
        return response[:500]
