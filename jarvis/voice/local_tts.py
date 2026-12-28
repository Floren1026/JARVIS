"""Local Chinese/English TTS. Only one model shared between utterances."""
from contextlib import closing
from threading import Lock, Thread
from queue import Queue, Empty, Full
from jarvis.paths import MODELS, speech_path

MELO = MODELS / "vits-melo-tts-zh_en"
MELO_FILES = ("model.onnx", "tokens.txt", "lexicon.txt", "date.fst", "number.fst", "phone.fst")
ROOT = MODELS / "kokoro-int8-multi-lang-v1_1"
FILES = ("model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt",
         "lexicon-zh.txt", "date-zh.fst", "number-zh.fst", "phone-zh.fst")
_lock = Lock()
_engines = {}


def available(sid=0):
    root, names = (MELO,MELO_FILES) if sid==0 else (ROOT,FILES)
    return all((root/name).exists() for name in names)


def model(sid=0):
    fast = sid==0
    if fast not in _engines:
        import sherpa_onnx as s
        if not available(sid):
            raise FileNotFoundError("Local speech model unavailable")
        if fast:
            paths = [speech_path(MELO/name) for name in MELO_FILES]
            voice = dict(vits=s.OfflineTtsVitsModelConfig(
                model=paths[0], tokens=paths[1], lexicon=paths[2]))
        else:
            paths = [speech_path(ROOT/name) for name in FILES]
            voice = dict(kokoro=s.OfflineTtsKokoroModelConfig(
                model=paths[0], voices=paths[1], tokens=paths[2], lexicon=",".join(paths[3:5])))
        config = s.OfflineTtsConfig(
            model=s.OfflineTtsModelConfig(**voice, num_threads=3, provider="cpu"),
            rule_fsts=",".join(paths[-3:]))
        if not config.validate():
            raise ValueError("Invalid local speech model")
        _engines[fast] = s.OfflineTts(config)
    return _engines[fast]


def warm(sid):
    def load():
        try:
            with _lock:
                model(sid)
        except Exception:
            pass  # A failed load is reported with fallback on actual speech.
    Thread(target=load, daemon=True).start()


def phrases(text):
    start = 0
    for i, char in enumerate(text, 1):
        size = i-start
        if (char in "。！？!?\n；;" or (char in "，,：" and size >= (6 if not start else 18))
                or (size >= 30 and (char.isspace() or char in "、：，,"))
                or (size >= 65 and '\u4e00' <= char <= '\u9fff')
                or size >= 100):
            if text[start:i].strip():
                yield text[start:i].strip()
            start = i
    if text[start:].strip():
        yield text[start:].strip()


def audio(text, sid, cancelled):
    for part in phrases(text):
        with _lock:
            if cancelled():
                return
            result = model(sid).generate(part, sid=sid, speed=1.04)
        if result.samples and not cancelled():
            yield result.samples, result.sample_rate


def play(text, sid, cancelled):
    play_chunks(lambda stopped: audio(text, sid, stopped), cancelled)


def play_chunks(source, cancelled):
    """Bound synthesis lead and stop feeding the sound card immediately on barge-in."""
    import sounddevice as sd
    import soxr
    import numpy as np
    from threading import Event
    ended = Event()
    chunks = Queue(maxsize=2)
    def stopped():
        return ended.is_set() or cancelled()

    def put(item):
        while not stopped():
            try:
                chunks.put(item, timeout=.04)
                return
            except Full:
                continue

    def render():
        try:
            for chunk in source(stopped):
                put(chunk)
            put(None)
        except Exception as error:
            put(error)

    native = int(sd.query_devices(kind="output")["default_samplerate"])
    Thread(target=render, daemon=True).start()
    try:
        with closing(sd.OutputStream(samplerate=native, channels=1, dtype="float32", latency="low")) as stream:
            started = False
            step = native // 40
            while not stopped():
                try:
                    item = chunks.get(timeout=.04)
                except Empty:
                    continue
                if isinstance(item, Exception):
                    raise item
                if item is None:
                    if not started:
                        raise ValueError("No speech generated")
                    stream.stop()
                    return
                samples, rate = item
                data = soxr.resample(np.asarray(samples, dtype="float32"), rate, native)
                if not started:
                    stream.start()
                    started = True
                for offset in range(0, len(data), step):
                    if stopped():
                        break
                    stream.write(data[offset:offset+step])
            stream.abort()
    finally:
        ended.set()
