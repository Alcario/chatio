from core.providers.llm.base import LLMProviderBase


class LLMProvider(LLMProviderBase):
    def __init__(self, config):
        self.config = config

    def response(self, session_id, dialogue):
        yield "Estoy en modo texto simple. Decime si necesitas ayuda."
