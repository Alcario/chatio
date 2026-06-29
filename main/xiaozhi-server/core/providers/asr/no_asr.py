from core.providers.asr.base import ASRProviderBase, logger


TAG = __name__


class ASRProvider(ASRProviderBase):
    def __init__(self, config, delete_audio_file):
        self.config = config
        self.delete_audio_file = delete_audio_file
        logger.bind(tag=TAG).info("NoASR activado para modo solo texto")

    def save_audio_to_file(self, opus_data, session_id):
        return ""

    async def speech_to_text(self, opus_data, session_id):
        logger.bind(tag=TAG).warning("Se recibio audio en modo solo texto; ASR ignorado")
        return "", None
