import asyncio

import websockets

from config.logger import setup_logging
from core.connection import ConnectionHandler
from core.utils import asr, intent, llm, memory, tts, vad
from core.utils.util import get_local_ip


TAG = __name__


class WebSocketServer:
    def __init__(self, config: dict):
        self.config = config
        self.logger = setup_logging()
        self._vad, self._asr, self._llm, self._tts, self._memory, self.intent = (
            self._create_processing_instances()
        )
        self.active_connections = set()

    def _create_processing_instances(self):
        memory_cls_name = self.config["selected_module"].get("Memory", "nomem")
        has_memory_cfg = (
            self.config.get("Memory") and memory_cls_name in self.config["Memory"]
        )
        memory_cfg = self.config["Memory"][memory_cls_name] if has_memory_cfg else {}

        return (
            vad.create_instance(
                self.config["selected_module"]["VAD"],
                self.config["VAD"][self.config["selected_module"]["VAD"]],
            ),
            asr.create_instance(
                (
                    self.config["selected_module"]["ASR"]
                    if "type"
                    not in self.config["ASR"][self.config["selected_module"]["ASR"]]
                    else self.config["ASR"][self.config["selected_module"]["ASR"]][
                        "type"
                    ]
                ),
                self.config["ASR"][self.config["selected_module"]["ASR"]],
                self.config["delete_audio"],
            ),
            llm.create_instance(
                (
                    self.config["selected_module"]["LLM"]
                    if "type"
                    not in self.config["LLM"][self.config["selected_module"]["LLM"]]
                    else self.config["LLM"][self.config["selected_module"]["LLM"]][
                        "type"
                    ]
                ),
                self.config["LLM"][self.config["selected_module"]["LLM"]],
            ),
            tts.create_instance(
                (
                    self.config["selected_module"]["TTS"]
                    if "type"
                    not in self.config["TTS"][self.config["selected_module"]["TTS"]]
                    else self.config["TTS"][self.config["selected_module"]["TTS"]][
                        "type"
                    ]
                ),
                self.config["TTS"][self.config["selected_module"]["TTS"]],
                self.config["delete_audio"],
            ),
            memory.create_instance(memory_cls_name, memory_cfg),
            intent.create_instance(
                (
                    self.config["selected_module"]["Intent"]
                    if "type"
                    not in self.config["Intent"][self.config["selected_module"]["Intent"]]
                    else self.config["Intent"][self.config["selected_module"]["Intent"]][
                        "type"
                    ]
                ),
                self.config["Intent"][self.config["selected_module"]["Intent"]],
            ),
        )

    async def start(self):
        server_config = self.config["server"]
        host = server_config["ip"]
        port = server_config["port"]

        self.logger.bind(tag=TAG).info(
            "Servidor WebSocket disponible en ws://{}:{}/xiaozhi/v1/",
            get_local_ip(),
            port,
        )
        self.logger.bind(tag=TAG).info(
            "======= La direccion de arriba es WebSocket. No la abras en el navegador. ======="
        )
        self.logger.bind(tag=TAG).info(
            "Si queres probar WebSocket desde el navegador, usa test/test_page.html."
        )
        self.logger.bind(tag=TAG).info(
            "=============================================================\n"
        )

        async with websockets.serve(self._handle_connection, host, port):
            await asyncio.Future()

    async def _handle_connection(self, websocket):
        handler = ConnectionHandler(
            self.config,
            self._vad,
            self._asr,
            self._llm,
            self._tts,
            self._memory,
            self.intent,
        )
        self.active_connections.add(handler)
        try:
            await handler.handle_connection(websocket)
        finally:
            self.active_connections.discard(handler)
