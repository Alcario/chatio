import asyncio
import signal
import sys

from config.settings import check_config_file, load_config
from core.utils.util import check_ffmpeg_installed
from core.websocket_server import WebSocketServer


TAG = __name__


def should_skip_ffmpeg_check(config):
    selected = config.get("selected_module", {})
    return (
        selected.get("VAD") == "NullVAD"
        and selected.get("ASR") == "NoASR"
        and selected.get("TTS") == "NullTTS"
    )


async def wait_for_exit():
    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    if sys.platform == "win32":
        await loop.run_in_executor(None, sys.stdin.read)
    else:
        def stop():
            stop_event.set()

        loop.add_signal_handler(signal.SIGINT, stop)
        loop.add_signal_handler(signal.SIGTERM, stop)
        await stop_event.wait()


async def main():
    check_config_file()
    config = load_config()
    if not should_skip_ffmpeg_check(config):
        check_ffmpeg_installed()

    ws_server = WebSocketServer(config)
    ws_task = asyncio.create_task(ws_server.start())

    try:
        await wait_for_exit()
    except asyncio.CancelledError:
        print("Tarea cancelada. Cerrando recursos...")
    finally:
        ws_task.cancel()
        try:
            await ws_task
        except asyncio.CancelledError:
            pass
        print("Servidor detenido.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Interrumpido por el usuario.")
