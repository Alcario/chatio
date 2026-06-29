class TTSProvider:
    def __init__(self, config, delete_audio_file):
        self.config = config
        self.delete_audio_file = False

    def generate_filename(self):
        return ""

    def to_tts(self, text):
        return None

    def audio_to_opus_data(self, audio_file_path):
        return [], 0
