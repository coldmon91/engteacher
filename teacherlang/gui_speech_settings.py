"""Speech preferences for the settings window."""

import tkinter as tk
from collections.abc import Callable
from dataclasses import replace
from tkinter import ttk

from .languages import LANGUAGES
from .speech_macos import voices
from .speech_openai import MODEL
from .speech_settings import MACOS, OPENAI, PROVIDERS, SPEEDS, VOICES, SpeechSettings


class SpeechPanel(tk.Frame):
    def __init__(
        self,
        parent: tk.Toplevel,
        settings: SpeechSettings,
        language: str,
        on_change: Callable[[SpeechSettings], None],
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self.language = language
        self.on_change = on_change
        self.auto = tk.BooleanVar(self, value=settings.auto_play)
        self.key = tk.StringVar(self, value=settings.api_key)
        ttk.Separator(self).grid(row=0, columnspan=2, sticky="ew", pady=8)
        self.provider = self._choice(1, "음성 제공자", tuple(PROVIDERS.values()))
        self.provider.set(PROVIDERS[settings.provider])
        self.provider.bind("<<ComboboxSelected>>", self._change_provider)
        self.voice_label = tk.Label(self)
        self.voice_label.grid(row=2, column=0, sticky="w")
        self.voice = ttk.Combobox(self, state="readonly", width=26)
        self.voice.grid(row=2, column=1, sticky="w", pady=3)
        self.voice.bind("<<ComboboxSelected>>", lambda _: self.apply())
        self.speed = self._choice(3, "재생 속도", tuple(f"{s}x" for s in SPEEDS))
        self.speed.current(SPEEDS.index(settings.speed))
        self.speed_widgets = self.grid_slaves(row=3)
        self.speed.bind("<<ComboboxSelected>>", lambda _: self.apply())
        self.key_label = tk.Label(self, text="OpenAI API 키")
        self.key_label.grid(row=4, column=0, sticky="w")
        self.entry = tk.Entry(self, textvariable=self.key, show="•", width=26)
        self.entry.grid(row=4, column=1, sticky="w")
        self.entry.bind("<Return>", lambda _: self.apply())
        self.entry.bind("<FocusOut>", lambda _: self.apply())
        tk.Checkbutton(
            self, text="새 기록 자동 재생", variable=self.auto, command=self.apply
        ).grid(row=5, columnspan=2, sticky="w")
        self.note = tk.Label(self, fg="gray55", justify="left")
        self.note.grid(row=6, columnspan=2, sticky="w")
        self._refresh()

    def _choice(self, row: int, title: str, values: tuple[str, ...]) -> ttk.Combobox:
        tk.Label(self, text=title).grid(row=row, column=0, sticky="w", padx=(0, 16))
        box = ttk.Combobox(self, state="readonly", values=values, width=16)
        box.grid(row=row, column=1, sticky="w", pady=3)
        return box

    def set_language(self, language: str) -> None:
        self.language = language
        self._refresh()

    def _change_provider(self, _event: tk.Event) -> None:
        provider = tuple(PROVIDERS)[self.provider.current()]
        updated = replace(
            self.settings, provider=provider, api_key=self.key.get().strip()
        )
        self.settings = updated
        self._refresh()
        self.on_change(updated)

    def _refresh(self) -> None:
        local = self.settings.provider == MACOS
        for item in self.speed_widgets:
            if local:
                item.grid()
            else:
                item.grid_remove()
        if local:
            self.key_label.grid_remove()
            self.entry.grid_remove()
            options = voices(self.language)
            saved = self.settings.local_voices.get(self.language)
            self.voice_label.configure(text=f"{LANGUAGES[self.language].label} 음성")
            self.voice.configure(values=options)
            self.voice.set(saved if saved in options else options[0])
            self.note.configure(text="카드의 학습 언어에 맞춰 Mac에서 재생 · 무료")
        else:
            self.key_label.grid()
            self.entry.grid()
            self.voice_label.configure(text="음성")
            self.voice.configure(values=VOICES)
            self.voice.set(self.settings.voice)
            self.note.configure(
                text=f"AI 생성 음성 ({MODEL}) · 사용량에 따라 과금\n"
                "키는 speech.json 에 저장 (권한 0600)"
            )

    def apply(self) -> None:
        updated = replace(
            self.settings, api_key=self.key.get().strip(), auto_play=self.auto.get()
        )
        if updated.provider == OPENAI:
            updated = replace(updated, voice=self.voice.get())
        else:
            updated = replace(updated, speed=SPEEDS[self.speed.current()])
            if self.voice.get() != updated.local_voices.get(
                self.language, voices(self.language)[0]
            ):
                updated = replace(
                    updated,
                    local_voices={
                        **updated.local_voices,
                        self.language: self.voice.get(),
                    },
                )
        if updated != self.settings:
            self.settings = updated
            self.on_change(updated)
