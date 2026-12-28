import asyncio, io, re, threading
from jarvis.runtime.spoken import speech_text
from PySide6.QtCore import QObject, Signal

async def synthesize(text):
    import edge_tts
    import soundfile as sf
    audio = io.BytesIO()
    speech = edge_tts.Communicate(text, "zh-CN-XiaoxiaoNeural")
    async for packet in speech.stream():
        if packet["type"]=="audio":
            audio.write(packet["data"])
    audio.seek(0)
    return sf.read(audio,dtype="float32")


class Speaker(QObject):
    ready = Signal(int,str,object)
    local_done = Signal(int,str)
    fallback = Signal(str)
    receipt = Signal(int,str)

    def __init__(self):
        super().__init__()
        self.voice = None
        self.online = False
        self.generation = 0
        self.alert_id = None
        self.waiting = False
        self.playing = None
        self.local = False
        self.ready.connect(self._play)
        self.sid = None
        self.local_done.connect(self._local_finished)
        try:
            import win32com.client
            self.voice = win32com.client.Dispatch("SAPI.SpVoice")
            voices = self.voice.GetVoices("Language=804")
            if voices.Count:
                self.voice.Voice = voices.Item(0)
        except Exception:
            self.voice = None

    def select(self, index):
        self.stop()
        self.sid = (None, None, 0, 59, 3)[index]
        self.online = index == 1

    def warm(self):
        if self.sid is not None:
            from .local_tts import warm
            warm(self.sid)

    def can_speak(self):
        return self.voice is not None or self.sid is not None or self.online

    def _local_finished(self, token, failed):
        if token != self.generation:
            return
        self.waiting = False
        if failed:
            self.fallback.emit("语音合成暂时不可用，切换到 Windows 朗读。")
            self._sapi(failed)
        else:
            self._receipt("played")

    def _receipt(self,result):
        alert_id,self.alert_id=self.alert_id,None
        if alert_id is not None:
            self.receipt.emit(alert_id,result)

    def active(self):
        if self.local:
            try:
                self.local = not self.voice.WaitUntilDone(0)
                if not self.local:
                    self._receipt("played")
            except Exception:
                self.local=False
                self._receipt("failed")
        return self.waiting or self.local or (self.playing is not None and self.playing.active)

    def say(self, text, private=False, *, alert_id=None):
        self.stop()
        self.alert_id=alert_id
        if alert_id is not None:
            private=True
        text = speech_text(text)
        text = re.sub(r"\[(?:neutral|joy|smirk|sadness|surprise|anger)\]", "", text).strip()
        if not text:
            self._receipt("failed")
            return
        if self.sid is not None or (private and self.online):
            from .local_tts import play
            self.waiting = True
            token, sid = self.generation, self.sid or 0
            def render():
                failed = ""
                try:
                    play(text, sid, lambda: token != self.generation)
                except Exception:
                    failed = text
                if token == self.generation:
                    self.local_done.emit(token, failed)
            threading.Thread(target=render, daemon=True).start()
            return
        if not self.online or private:
            return self._sapi(text)
        self.waiting = True
        token = self.generation
        def worker():
            try:
                async def request():
                    return await asyncio.wait_for(synthesize(text),timeout=15)
                audio = asyncio.run(request())
            except Exception:
                audio = None
            if token==self.generation:
                self.ready.emit(token,text,audio)
        threading.Thread(target=worker,daemon=True).start()

    def _sapi(self,text):
        if self.voice is not None:
            try:
                self.voice.Speak(text,19)
                self.local=True
                return
            except Exception:
                pass
        self._receipt("failed")
        self.fallback.emit("无法朗读，请检查 Windows 语音包。")

    def _play(self,token,text,audio):
        if token!=self.generation:
            return
        self.waiting=False
        if audio is not None:
            try:
                import sounddevice as sd
                import soxr
                data,rate=audio
                native=int(sd.query_devices(kind="output")["default_samplerate"])
                sd.play(soxr.resample(data,rate,native),native)
                self.playing=sd.get_stream()
                return
            except Exception:
                pass
        self.fallback.emit("晓晓暂时不可用，切换到本地朗读。")
        self._sapi(text)

    def stop(self):
        if self.local and self.alert_id is not None:
            self.active()
        self._receipt("stopped")
        self.generation+=1
        self.waiting=False
        if self.playing is not None:
            import sounddevice as sd
            sd.stop()
            self.playing=None
        if self.local:
            self.local=False
            try:
                self.voice.Speak("",19)
            except Exception:
                pass
