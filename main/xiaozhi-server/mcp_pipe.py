"""Puente XiaoZhi Cloud WebSocket <-> servidor MCP local por stdio."""

import asyncio
import json
import logging
import os
import signal
import sys
from pathlib import Path
from typing import Optional

import websockets
from dotenv import load_dotenv

from monitor_web import STATE, start_monitor_server


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env", override=False)
(PROJECT_DIR / "tmp").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - MCP_CLOUD - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(PROJECT_DIR / "tmp" / "mcp_cloud.log", encoding="utf-8"),
    ],
)
LOGGER = logging.getLogger("MCP_CLOUD")

INITIAL_BACKOFF_SECONDS = 1
MAX_BACKOFF_SECONDS = 60
TOOLS = (
    "emergency_alert",
    "register_medication_taken",
    "register_medication_not_taken",
    "ask_medication_status",
    "send_medication_reminder",
)
REQUESTS_BY_ID: dict[str, dict] = {}


def _safe_arguments(arguments) -> dict:
    if not isinstance(arguments, dict):
        return {}
    hidden = {"token", "authorization", "api_key", "secret", "password"}
    return {
        key: ("<oculto>" if key.casefold() in hidden else value)
        for key, value in arguments.items()
    }


def _log_cloud_message(message: str) -> None:
    LOGGER.info("Solicitud recibida desde XiaoZhi Cloud")
    try:
        payload = json.loads(message)
    except (TypeError, json.JSONDecodeError):
        LOGGER.info("Tipo de mensaje MCP recibido: mensaje no JSON")
        return

    method = payload.get("method")
    request_id = payload.get("id")
    if method:
        LOGGER.info("Tipo de mensaje MCP recibido: %s", method)
        if request_id is not None:
            REQUESTS_BY_ID[str(request_id)] = {
                "method": method,
                "params": payload.get("params") or {},
            }
        if method == "tools/list":
            LOGGER.info("ListTools recibido")
            LOGGER.info("XiaoZhi solicitó lista de tools")
        elif method == "tools/call":
            params = payload.get("params") or {}
            tool_name = params.get("name", "")
            arguments = _safe_arguments(params.get("arguments"))
            LOGGER.info("CallTool recibido: %s", tool_name or "<sin nombre>")
            LOGGER.info("Nombre de tool invocada: %s", tool_name or "<sin nombre>")
            LOGGER.info(
                "Argumentos recibidos: %s",
                json.dumps(arguments, ensure_ascii=False),
            )
        return

    LOGGER.info("Tipo de mensaje MCP recibido: respuesta o notificación")


def _log_local_response(data: str) -> None:
    try:
        payload = json.loads(data)
    except (TypeError, json.JSONDecodeError):
        return
    response_id = payload.get("id")
    if response_id is None:
        return
    request = REQUESTS_BY_ID.pop(str(response_id), None)
    if not request:
        return
    if request["method"] == "tools/list":
        tools = (payload.get("result") or {}).get("tools") or []
        tool_names = [tool.get("name", "") for tool in tools if isinstance(tool, dict)]
        LOGGER.info("Tools enviadas: %s", ", ".join(tool_names) or "<ninguna>")
    elif request["method"] == "tools/call":
        tool_name = (request.get("params") or {}).get("name", "")
        if "error" in payload:
            LOGGER.error("CallTool falló: %s", tool_name or "<sin nombre>")
        else:
            LOGGER.info("CallTool completado: %s", tool_name or "<sin nombre>")


def _endpoint_from_environment() -> str:
    endpoint = os.getenv("XIAOZHI_MCP_ENDPOINT", "").strip()
    if endpoint:
        return endpoint

    legacy_endpoint = os.getenv("MCP_URL", "").strip()
    if legacy_endpoint:
        LOGGER.warning(
            "MCP_URL es obsoleta; configurá XIAOZHI_MCP_ENDPOINT. "
            "Se usará el valor existente sin mostrarlo."
        )
        return legacy_endpoint
    return ""


async def _pipe_websocket_to_process(websocket, process: asyncio.subprocess.Process) -> None:
    if process.stdin is None:
        raise RuntimeError("No se pudo abrir stdin del servidor MCP")
    async for message in websocket:
        if isinstance(message, bytes):
            message = message.decode("utf-8")
        _log_cloud_message(message)
        process.stdin.write(message.rstrip("\r\n").encode("utf-8") + b"\n")
        await process.stdin.drain()


async def _pipe_process_to_websocket(
    process: asyncio.subprocess.Process, websocket
) -> None:
    if process.stdout is None:
        raise RuntimeError("No se pudo abrir stdout del servidor MCP")
    while True:
        data = await process.stdout.readline()
        if not data:
            raise RuntimeError("El servidor MCP local finalizó")
        decoded = data.decode("utf-8")
        _log_local_response(decoded)
        await websocket.send(decoded)


async def _pipe_stderr(process: asyncio.subprocess.Process) -> None:
    if process.stderr is None:
        return
    while True:
        data = await process.stderr.readline()
        if not data:
            return
        sys.stderr.write(data.decode("utf-8", errors="backslashreplace"))
        sys.stderr.flush()


async def _terminate_process(process: Optional[asyncio.subprocess.Process]) -> None:
    if process is None or process.returncode is not None:
        return
    process.terminate()
    try:
        await asyncio.wait_for(process.wait(), timeout=5)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()


async def connect_once(endpoint: str, tool_script: Path) -> None:
    process: Optional[asyncio.subprocess.Process] = None
    tasks: list[asyncio.Task] = []
    STATE.set_mcp_connected(False)
    LOGGER.info("Conectando a XiaoZhi MCP...")

    try:
        async with websockets.connect(
            endpoint,
            open_timeout=15,
            ping_interval=20,
            ping_timeout=20,
            max_size=4 * 1024 * 1024,
        ) as websocket:
            STATE.set_mcp_connected(True)
            LOGGER.info("MCP conectado correctamente")

            process = await asyncio.create_subprocess_exec(
                sys.executable,
                str(tool_script),
                cwd=str(PROJECT_DIR),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=os.environ.copy(),
            )
            LOGGER.info("Tools disponibles:")
            for tool_name in TOOLS:
                LOGGER.info("- %s", tool_name)

            tasks = [
                asyncio.create_task(_pipe_websocket_to_process(websocket, process)),
                asyncio.create_task(_pipe_process_to_websocket(process, websocket)),
                asyncio.create_task(_pipe_stderr(process)),
            ]
            done, pending = await asyncio.wait(
                tasks, return_when=asyncio.FIRST_EXCEPTION
            )
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                exception = task.exception()
                if exception:
                    raise exception
    except Exception as exc:
        LOGGER.error("Error de conexión MCP: %s", exc)
        raise
    finally:
        STATE.set_mcp_connected(False)
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await _terminate_process(process)


async def run_forever(endpoint: str, tool_script: Path) -> None:
    backoff = INITIAL_BACKOFF_SECONDS
    while True:
        try:
            await connect_once(endpoint, tool_script)
            backoff = INITIAL_BACKOFF_SECONDS
        except asyncio.CancelledError:
            raise
        except Exception:
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, MAX_BACKOFF_SECONDS)


def main() -> int:
    endpoint = _endpoint_from_environment()
    if not endpoint:
        LOGGER.error(
            "Falta XIAOZHI_MCP_ENDPOINT. Configurala en .env o en PowerShell."
        )
        return 2
    if not endpoint.startswith(("ws://", "wss://")):
        LOGGER.error("XIAOZHI_MCP_ENDPOINT debe comenzar con ws:// o wss://")
        return 2

    tool_script = (
        Path(sys.argv[1]).resolve()
        if len(sys.argv) > 1
        else PROJECT_DIR / "elderly_tools.py"
    )
    if not tool_script.is_file():
        LOGGER.error("No existe el servidor MCP indicado: %s", tool_script)
        return 2

    monitor_server = start_monitor_server()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    def stop() -> None:
        for task in asyncio.all_tasks(loop):
            task.cancel()

    if sys.platform != "win32":
        loop.add_signal_handler(signal.SIGINT, stop)
        loop.add_signal_handler(signal.SIGTERM, stop)

    try:
        loop.run_until_complete(run_forever(endpoint, tool_script))
    except (KeyboardInterrupt, asyncio.CancelledError):
        LOGGER.info("Proceso MCP detenido")
    finally:
        monitor_server.shutdown()
        monitor_server.server_close()
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
