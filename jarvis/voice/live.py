"""One cancellable speech queue for each model turn, owned by the Qt thread."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from queue import Queue, Empty
import re
import threading
import time
from jarvis.runtime.spoken import speech_text
from . import local_tts
from .sentence_divider import boundary


def clean(text):
    text = re.sub(r"\[(?:neutral|joy|smirk|sadness|surprise|anger|\d+)\]", "", text)
    return speech_text(re.sub(r"(?m)^#+\s*|\*\*|__", "", text)).strip()


class LiveSpeech:
    def __init__(self, speaker, full=False):
        self.speaker = speaker
        self.token = speaker.generation
        self.sid = speaker.sid
        self.online = speaker.online
        self.parts = Queue()
        self.prefix = self.buffer = self.final = ""
        self.started = self.closed = self.blocked = False
        self.finished = threading.Event()
        self.full = full

    def cancelled(self):
        return self.token != self.speaker.generation

    def cancel(self):
        if self.started and not self.cancelled():
            self.speaker.stop()
        self.closed = True
        self.finished.set()

    def push(self, delta):
        if self.closed or self.cancelled():
            return
        if delta is None:  # A tool round must use the checked local result.
            self.cancel()
            return
        if self.blocked or not delta or (not self.full and len(self.prefix) >= 100):
            return
        self.buffer += delta
        if not self.prefix:
            self.buffer = self.buffer.lstrip()
        while self.buffer:
            cut = boundary(self.buffer, not self.prefix)
            if not cut:
                self.blocked = len(self.buffer)>500
                return
            raw = self.buffer[:cut]
            if re.search(r"<|[{}]|\x60{3}|(?:^|\s)jarvis_\w+",raw) or (
                    not self.full and len(self.prefix)+cut > 180):
                self.blocked = True
                return
            self.prefix += raw
            self.buffer = self.buffer[cut:]
            self.enqueue(raw)
            if not self.full and len(self.prefix) >= 100:
                return

    def enqueue(self, raw):
        text = clean(raw)
        if not text or not re.search(r"\w",text):
            return
        self.parts.put(text)
        if not self.started:
            self.started = True
            self.speaker.waiting = True
            threading.Thread(target=self.play, daemon=True).start()

    def finish(self, spoken):
        """Only speak the remainder of the authoritative final version."""
        if self.closed or not self.started:
            return False
        if self.cancelled():
            return True
        spoken = spoken.strip()
        if spoken.startswith(self.prefix):
            tail = spoken[len(self.prefix):]
        elif clean(spoken).startswith(clean(self.prefix)):
            tail = clean(spoken)[len(clean(self.prefix)):]
        elif spoken.endswith("完整内容可以在对话里查看。"):
            tail = "完整内容可以在对话里查看。"
        else:
            self.cancel()
            return False
        self.final = clean(spoken)
        self.enqueue(tail)
        self.parts.put(None)
        self.closed = True
        self.finished.set()
        return True

    def chunks(self, stopped):
        if not self.online:
            while not stopped():
                try:
                    item = self.parts.get(timeout=.05)
                except Empty:
                    continue
                if item is None:
                    return
                yield from local_tts.audio(item, self.sid, stopped)
            return
        # Like VTuber's TTSManager, synthesize ahead but deliver strictly in sequence.
        from .speech import synthesize
        def request(text):
            async def fetch():
                return await asyncio.wait_for(synthesize(text), timeout=12)
            return asyncio.run(fetch())
        pool = ThreadPoolExecutor(max_workers=2)
        pending = []
        done = False
        try:
            while not stopped():
                if not done and len(pending)<2:
                    try:
                        text = self.parts.get(timeout=.025)
                    except Empty:
                        pass
                    else:
                        if text is None:
                            done = True
                        else:
                            pending.append(pool.submit(request, text))
                elif pending:
                    time.sleep(.025)
                if pending and pending[0].done():
                    yield pending.pop(0).result()
                if done and not pending:
                    return
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def play(self):
        made_audio = False
        def source(stopped):
            nonlocal made_audio
            for chunk in self.chunks(stopped):
                yield chunk
                made_audio = True
        failed = ""
        try:
            local_tts.play_chunks(source, self.cancelled)
        except Exception:
            while not self.cancelled() and not self.finished.wait(.05):
                pass
            if not made_audio:
                failed = self.final
            elif not self.cancelled():
                self.speaker.fallback.emit("语音播放中断，完整回复可在对话中查看。")
        if not self.cancelled():
            self.speaker.local_done.emit(self.token, failed)

