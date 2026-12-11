"""Qt <-> engine bridge: engine events (any thread) become Qt signals (delivered on the GUI thread)."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class Bridge(QObject):
    cancelled = Signal()
    done = Signal()
    state = Signal(str)
    transcript = Signal(str, str)
    contract = Signal(dict)
    plan = Signal(list)
    step = Signal(int, int, str)
    result = Signal(bool, str, str)
    confirm = Signal(str, str)
    countdown = Signal(float, float)
    level = Signal(float)
    history = Signal(dict)
    notify = Signal(str, str)
    show_commands = Signal()
    wake = Signal()
    wake_status = Signal(str)
    question = Signal(str, list, str, object)
    browse = Signal(str, str)
    file_ready = Signal(str, str)
    recording = Signal(bool)
    show_page = Signal(str)
    quit_request = Signal()
    settings_changed = Signal()
    translation = Signal(list, str, list)
    translation_clear = Signal()
    file_attached = Signal(str, str, str, list)
    teaching = Signal(bool)

    def __init__(self, bus):
        super().__init__()
        bus.on("*", self._dispatch)

    def _dispatch(self, name: str, d: dict):
        if name == "state":
            self.state.emit(d["state"])
        elif name == "transcript":
            self.transcript.emit(d["text"], d["source"])
        elif name == "contract":
            self.contract.emit(d)
        elif name == "plan":
            self.plan.emit(d["steps"])
        elif name == "cancelled":
            self.cancelled.emit()
        elif name == "done":
            self.done.emit()
        elif name == "step":
            self.step.emit(d["i"], d["n"], d["status"])
        elif name == "result":
            self.result.emit(bool(d["ok"]), d["message"], d.get("lang", "en"))
        elif name == "confirm":
            self.confirm.emit(d["message"], d["risk"])
        elif name == "countdown":
            self.countdown.emit(d["remaining"], d["total"])
        elif name == "level":
            self.level.emit(float(d["value"]))
        elif name == "history":
            self.history.emit(d["entry"])
        elif name == "notify":
            self.notify.emit(d["title"], d["message"])
        elif name == "show_commands":
            self.show_commands.emit()
        elif name == "wake":
            self.wake.emit()
        elif name == "wake_status":
            self.wake_status.emit(d["status"])
        elif name == "question":
            self.question.emit(d["prompt"], d["choices"], d["kind"], d.get("browse"))
        elif name == "browse":
            self.browse.emit(d["kind"], d["title"])
        elif name == "file_ready":
            self.file_ready.emit(d["path"], d.get("thumb", ""))
        elif name == "recording":
            self.recording.emit(bool(d["active"]))
        elif name == "show_page":
            self.show_page.emit(d["page"])
        elif name == "quit_request":
            self.quit_request.emit()
        elif name == "translation":
            self.translation.emit(d["boxes"], d["lang"], d["size"])
        elif name == "translation_clear":
            self.translation_clear.emit()
        elif name == "file_attached":
            self.file_attached.emit(d["path"], d["name"], d["kind"], d["options"])
        elif name == "teaching":
            self.teaching.emit(bool(d["active"]))
        elif name == "settings_changed":
            self.settings_changed.emit()
