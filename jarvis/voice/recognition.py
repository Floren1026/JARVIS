import re
import threading
from jarvis.paths import MODELS, speech_path
recognizer = None
_load_lock = threading.Lock()


def _load():
    global recognizer
    if recognizer is None:
        import sherpa_onnx as sherpa
        recognizer = sherpa.OfflineRecognizer.from_sense_voice(
            model=speech_path(MODELS/"model.int8.onnx"), tokens=speech_path(MODELS/"tokens.txt"),
            num_threads=3, use_itn=True, provider="cpu")
    return recognizer


def prepare():
    # Construct only the recognizer. Never open a microphone in the background.
    def load():
        try:
            with _load_lock:
                _load()
        except Exception:
            pass  # The normal transcription path reports unavailable models.
    threading.Thread(target=load, daemon=True).start()


def transcribe(audio, rate):
    with _load_lock:
        engine = _load()
    stream = engine.create_stream()
    stream.accept_waveform(rate, audio)
    engine.decode_streams([stream])
    return re.sub(r"<\|[^|]+\|>", "", stream.result.text).strip()


class Utterances:
    """Use the same Silero v5 weights as the VTuber microphone frontend."""
    def __init__(self, rate):
        import sherpa_onnx as sherpa
        import soxr
        cfg = sherpa.VadModelConfig()
        cfg.silero_vad.model = speech_path(MODELS/"silero_vad_v5.onnx")
        cfg.silero_vad.threshold = .5
        cfg.silero_vad.min_silence_duration = .65
        cfg.silero_vad.min_speech_duration = .25
        cfg.silero_vad.max_speech_duration = 28
        if not cfg.validate():
            raise ValueError("Silero model not found")
        self.vad = sherpa.VoiceActivityDetector(cfg,buffer_size_in_seconds=45)
        self.resample = soxr.ResampleStream(rate,16000,1,dtype="float32")
        self.rest = None
        self.samples = 0
        from collections import deque
        self.recent=deque(maxlen=1000)

    def feed(self, samples):
        import numpy as np
        chunk = self.resample.resample_chunk(samples.reshape(-1))
        if self.rest is not None:
            chunk = np.concatenate((self.rest,chunk))
        size = len(chunk)//512*512
        self.rest = chunk[size:].copy()
        for i in range(0,size,512):
            self.recent.append(chunk[i:i+512].copy())
            self.samples+=512
            self.vad.accept_waveform(chunk[i:i+512])
        if not self.vad.empty():
            segment=self.vad.front
            # Preserve up to 20 Silero frames before detection, like vad-web.
            history=np.concatenate(self.recent)
            offset=segment.start-(self.samples-len(history))
            audio=history[max(0,offset-10240):offset+len(segment.samples)].copy()
            self.vad.pop()
            return audio
