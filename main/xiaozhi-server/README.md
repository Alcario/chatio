# Asistente para Adultos Mayores con XiaoZhi Cloud

El flujo principal de esta versión es:

```text
Dispositivo XiaoZhi
        ↓
XiaoZhi Cloud
        ↓ WSS MCP
mcp_pipe.py
        ↓ stdio MCP
elderly_tools.py
        ↓ eventos locales
Panel http://127.0.0.1:8766
```

El WebSocket local de `app.py` y `test/test_page.html` continúa disponible para
compatibilidad, pero no forma parte del flujo MCP Cloud.

## Ejecución MCP Cloud en Windows PowerShell

```powershell
cd "D:\INSV\robot more\xiaozhi-esp32-python\main\xiaozhi-server"
.\.venv\Scripts\Activate.ps1
pip install -r requirements-minimal.txt
$env:XIAOZHI_MCP_ENDPOINT="wss://api.xiaozhi.me/mcp/?token=..."
python mcp_pipe.py elderly_tools.py
```

También puede definirse `XIAOZHI_MCP_ENDPOINT` en `.env`. El endpoint y su token
no se imprimen en consola.

Al iniciar:

- El puente se conecta directamente al endpoint WSS de XiaoZhi Cloud.
- El servidor MCP local se ejecuta como un proceso independiente por `stdio`.
- El panel queda disponible en <http://127.0.0.1:8766>.
- Si la conexión se corta, el panel permanece activo y muestra
  `Desconectado` mientras el puente intenta reconectarse.

## Tools publicadas

- `emergency_alert`
- `register_medication_taken`
- `register_medication_not_taken`
- `ask_medication_status`
- `send_medication_reminder`

`emergency_alert` recibe `message`, `device_id` opcional y `patient_name`
opcional. Registra la alerta en memoria y la muestra en el panel. El botón
`Marcar como atendida` cambia el estado de la última emergencia.

Para que la frase “me caí” invoque la tool, la configuración del agente en
XiaoZhi Cloud debe permitir tools MCP y asociar expresiones de emergencia con
`emergency_alert`.

## Verificación

1. Ejecutar `python mcp_pipe.py elderly_tools.py`.
2. Confirmar los logs `MCP conectado` y `Tools registradas`.
3. Confirmar que XiaoZhi Cloud muestre el MCP como `Online`.
4. Abrir <http://127.0.0.1:8766>.
5. Decir “me caí” al dispositivo.
6. Confirmar el log `Tool ejecutada: emergency_alert`.
7. Confirmar que la emergencia aparezca en el panel.

## Configuración

Variables principales:

```env
XIAOZHI_MCP_ENDPOINT=
EMERGENCY_CONTACT_NAME=
EMERGENCY_CONTACT_PHONE=
ALERT_CHANNEL=web
```

El puente aún acepta `MCP_URL` como compatibilidad temporal, pero la variable
correcta para este flujo es `XIAOZHI_MCP_ENDPOINT`.

## Panel familiar y Telegram

El panel incluye perfil del adulto mayor, medicaciones, actividad, signos
vitales, contactos y un historial de eventos. Los datos se guardan en memoria:
se reinician al detener `mcp_pipe.py`.

Telegram se configura con:

```env
TELEGRAM_BOT_TOKEN=token_entregado_por_BotFather
TELEGRAM_DEFAULT_CHAT_ID=chat_id_de_respaldo
```

Desde el panel se puede asignar un `telegram_chat_id` a cada contacto y marcar
uno como principal. Ante una emergencia se usa primero el Chat ID del contacto
principal y, si está vacío, `TELEGRAM_DEFAULT_CHAT_ID`.

Si Telegram no está configurado o falla, la emergencia se conserva en la web y
en consola. Los tokens no se muestran en el panel ni se escriben en logs.

### Prueba manual de `emergency_alert`

Con el panel MCP ejecutándose, abrir otra terminal PowerShell:

```powershell
@'
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    params = StdioServerParameters(
        command=r".\.venv\Scripts\python.exe",
        args=["elderly_tools.py"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "emergency_alert",
                {"message": "me caí", "device_id": "prueba-manual"},
            )
            print(result.content[0].text)

asyncio.run(main())
'@ | python -
```

La alerta debe aparecer en <http://127.0.0.1:8766> y, si está configurado,
también debe llegar por Telegram.

También existe una prueba directa más corta:

```powershell
python elderly_tools.py --test emergency_alert
```

Requiere que `mcp_pipe.py` esté ejecutándose para que el panel local reciba el
evento.

## Rol recomendado para el agente de XiaoZhi Cloud

Copiar este texto en la descripción, rol o prompt del agente asociado al
endpoint MCP:

```text
Sos un asistente para adultos mayores. Si el usuario dice “me caí”, “ayuda”,
“no puedo levantarme”, “me duele el pecho”, “me falta el aire”, “necesito ayuda
urgente” o cualquier frase relacionada con una emergencia, tenés que llamar
inmediatamente a la herramienta emergency_alert. No sólo respondas con texto.
Primero ejecutá emergency_alert y luego respondé con calma.

También debés usar:
- register_medication_taken cuando el usuario confirme que tomó medicación.
- register_medication_not_taken cuando diga que no la tomó.
- ask_medication_status cuando consulte por su medicación.
- send_medication_reminder cuando corresponda recordar una medicación.
```

## Diagnóstico MCP Cloud

El puente escribe en consola y en `tmp/mcp_cloud.log`, sin incluir el endpoint
ni tokens. Una conexión funcional debe mostrar:

```text
MCP conectado correctamente
XiaoZhi solicitó lista de tools
Tools enviadas: emergency_alert, ...
```

Cuando el agente decida ejecutar una emergencia debe aparecer:

```text
CallTool recibido: emergency_alert
Nombre de tool invocada: emergency_alert
Argumentos recibidos: {"message": "me caí", ...}
CallTool completado: emergency_alert
```

Si se ve `Tools enviadas` pero nunca `CallTool recibido`, el problema está en
la decisión del agente XiaoZhi y debe revisarse su rol/prompt y la asociación
del MCP con el agente.

## Frontend React + Vite

El panel principal nuevo se encuentra en `monitor-web-react`. El HTML servido
por `monitor_web.py` se conserva como respaldo.

Terminal 1, backend y MCP:

```powershell
cd "D:\INSV\robot more\xiaozhi-esp32-python\main\xiaozhi-server"
.\.venv\Scripts\Activate.ps1
python mcp_pipe.py elderly_tools.py
```

Terminal 2, frontend:

```powershell
cd "D:\INSV\robot more\xiaozhi-esp32-python\main\xiaozhi-server\monitor-web-react"
npm install
npm run dev
```

Abrir <http://localhost:5173>.

La URL del backend es configurable creando `.env` dentro de
`monitor-web-react`:

```env
VITE_API_URL=http://127.0.0.1:8766
```

El frontend consulta el estado remoto cada dos segundos, pero los formularios
mantienen estado React local. El polling no reemplaza los valores mientras el
usuario escribe.

---

# Prototipo anterior por WebSocket local

Esta version agrega una capa minima al servidor WebSocket de XiaoZhi para detectar emergencias en espanol con Gemini y reglas locales.

## Estructura agregada

- `config/env_config.py`: carga `.env` y expone variables de configuracion.
- `services/gemini_service.py`: llama a Gemini `generateContent` y pide JSON estricto.
- `services/emergency_detector.py`: combina Gemini con reglas locales criticas.
- `services/alert_service.py`: envia alertas por consola o email.
- `services/emergency_handler.py`: integra deteccion, alerta y respuesta.
- `core/handle/textHandle.py`: acepta el JSON simple `{ "device_id": "...", "message": "..." }`.
- `core/handle/receiveAudioHandle.py`: revisa emergencias antes del chat normal cuando el texto viene de ASR.
- `config.text_only.yaml`: perfil minimo para correr solo texto.
- `requirements-minimal.txt`: dependencias minimas para evitar `torch` y audio.

## Configuracion de entorno

```powershell
Copy-Item .env.example .env
```

Variables principales:

```env
GEMINI_API_KEY=tu_api_key_de_gemini
GEMINI_MODEL=gemini-2.5-flash
EMERGENCY_CONTACT_NAME=Nombre del contacto
EMERGENCY_CONTACT_PHONE=+5491112345678
EMERGENCY_CONTACT_EMAIL=contacto@example.com
ALERT_CHANNEL=web
XIAOZHI_MCP_ENDPOINT=wss://api.xiaozhi.me/mcp/?token=tu_token_de_xiaozhi
```

Para email:

```env
ALERT_CHANNEL=email
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=tu_usuario_smtp
SMTP_PASSWORD=tu_password_o_app_password
SMTP_USE_TLS=true
ALERT_FROM_EMAIL=alertas@example.com
```

## Instalacion

Camino completo del repo:

```powershell
pip install -r requirements.txt
```

Camino minimo para este prototipo en `Python 3.13`:

```powershell
pip install -r requirements-minimal.txt
```

## Configuracion del WebSocket

El servidor escucha en la seccion `server` del YAML:

```yaml
server:
  ip: 0.0.0.0
  port: 8000
  auth:
    enabled: false
```

Para tu prueba actual, el archivo recomendado es `config.text_only.yaml`.

La URL final queda asi:

```text
ws://IP_DEL_SERVIDOR:8000/xiaozhi/v1/
```

Ejemplo en la misma PC:

```text
ws://127.0.0.1:8000/xiaozhi/v1/
```

Si quieres agregar autenticacion por token:

```yaml
server:
  auth:
    enabled: true
    tokens:
      - token: "mi-token-seguro"
        name: "xiaozhi_01"
```

En ese caso el cliente debe conectarse enviando estos headers:

- `device-id: xiaozhi_01`
- `authorization: Bearer mi-token-seguro`

## Configuración MCP local heredada

El archivo `core/mcp/manager.py` pertenece al flujo del servidor WebSocket
local. No se usa para la conexión principal con XiaoZhi Cloud. La conexión WSS
Cloud se realiza mediante `mcp_pipe.py`.

Tambien puedes agregar servidores MCP locales en:

```text
data/.mcp_server_settings.json
```

Puedes copiar la plantilla incluida:

```powershell
New-Item -ItemType Directory -Force data
Copy-Item mcp_server_settings.json data\\.mcp_server_settings.json
```

Ejemplo minimo:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": [
        "-y",
        "@modelcontextprotocol/server-filesystem",
        "D:/INSV/robot more/xiaozhi-esp32-python/main/xiaozhi-server/data"
      ]
    }
  }
}
```

Requisitos para MCP:

- Tener `node` y `npx` instalados.
- Instalar la dependencia Python `mcp` con `pip install -r requirements-minimal.txt` o `pip install -r requirements.txt`.
- Si usas `playwright`, ejecutar antes `npx playwright install`.
- Reiniciar el servidor Python despues de cambiar `.env` o `data/.mcp_server_settings.json`.

## Ejecucion

Perfil completo:

```powershell
python app.py
```

Perfil minimo sin audio:

```powershell
python app.py --config_path config.text_only.yaml
```

## JSON de prueba

```json
{
  "device_id": "xiaozhi_01",
  "message": "me cai"
}
```

Respuesta esperada:

```json
{
  "response": "Ya avise a tu contacto de emergencia. Quedate tranquilo, la ayuda esta en camino.",
  "emergency": true,
  "reason": "frase critica detectada: me cai",
  "source": "local_rule_fallback",
  "alert_sent": true,
  "alert_error": ""
}
```

## Notas de compatibilidad

- `torch==2.2.2` no tiene wheel para `Python 3.13`, por eso falla `requirements.txt`.
- Si mas adelante quieres usar audio real del repo, lo mas estable es recrear el entorno con `Python 3.11` o `3.12`.
- Para esta prueba funcional de emergencia por JSON, el perfil `text-only` evita `torch`, `funasr` y `ffmpeg`.

## Seguridad minima

- No subir `.env` a Git.
- Activar `server.auth.enabled: true` si el WebSocket sale de la red local.
- Usar app password para SMTP.
- Evitar logs con datos personales o medicos completos.
