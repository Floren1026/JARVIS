import queue, time, threading
from PySide6.QtCore import QObject, QTimer, Signal
from .recognition import Utterances, transcribe

class Conversation(QObject):
    """Keep the mic gated during model calls, confirmations and speaker playback."""
    def __init__(self,panel):
        super().__init__(panel)
        self.p=panel
        self.stream=None
        self.detector=None
        self.timer=QTimer(self,interval=50)
        self.timer.timeout.connect(self.poll)
        self.after=0
        self.block_echo=False
        self.heard=False
        self.deferred=None

    def start(self):
        self.timer.start()
        self.poll()

    def pause(self):
        if self.stream is not None:
            self.stream.abort()
            self.stream.close()
            self.stream=None
            self.detector=None
            self.heard=False

    def end(self):
        self.deferred=None
        self.timer.stop()
        self.pause()

    def resume_after_interrupt(self):
        p=self.p
        if self.deferred is None:
            p.status.setText("已打断 · 请继续说")
            return
        utterance, self.deferred = self.deferred, None
        p.status.setText("正在本地识别…")
        p.work("conversation",lambda:transcribe(utterance,16000))

    def poll(self):
        p=self.p
        if not p.call.isChecked():
            return
        # During a streamed reply, listen only for explicit or headset barge-in.
        live = p.live
        can_break = (live and live.started and not p.stopping and
                     (p.engine.interrupt.is_set() or (p.barge.isChecked() and not live.closed)))
        if self.deferred is not None:
            return
        if (p.center is True or (p.center and p.center.isActiveWindow())) or (p.busy and not can_break) or p.overlay is not None or p.engine.pending or p.entry.text().strip() or p.entry.composing or p.form.isVisible():
            self.pause()
            if not p.busy and p.entry.text().strip():
                p.status.setText("输入中 · 暂停监听")
            return
        try:
            if p.tts.active():
                if self.block_echo or not p.barge.isChecked():
                    self.pause()
                    self.after=time.monotonic()+.2
                    p.status.setText("正在朗读 · 按 Ctrl+M 打断并继续说")
                    return
            elif self.block_echo:
                self.block_echo=False
                self.after=time.monotonic()+.35
            if time.monotonic()<self.after:
                return
            if self.stream is None:
                import sounddevice as sd
                rate=int(sd.query_devices(kind="input")["default_samplerate"])
                self.detector=Utterances(rate)
                self.q=queue.SimpleQueue()
                self.stream=sd.InputStream(samplerate=rate,channels=1,dtype="float32",
                    blocksize=rate//25,callback=lambda data,*_:self.q.put(data.copy()))
                self.stream.start()
                p.status.setText("连续对话 · 正在听，说完自动发送")
            if not self.stream.active:
                raise RuntimeError("input stopped")
            for _ in range(10):
                try:
                    samples=self.q.get_nowait()
                except queue.Empty:
                    break
                utterance=self.detector.feed(samples)
                if self.detector.vad.is_speech_detected() and not self.heard:
                    self.heard=True
                    p.interrupt_voice()
                    p.status.setText("听到你了 · 停顿约 0.65 秒结束这句话")
                if utterance is not None:
                    self.pause()
                    self.deferred=utterance
                    if p.busy:
                        p.interrupt_voice()
                        p.status.setText("正在结束上一轮…")
                    else:
                        self.resume_after_interrupt()
                    return
        except Exception:
            p.end_call()
            p.status.setText("连续对话启动失败，请检查麦克风权限和 Silero 模型。")
