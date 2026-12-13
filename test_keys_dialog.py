"""Builds the real key dialog (a window flashes briefly) and presses Save."""

import tkinter as tk

import pytest

import gui_root
import keys_dialog


def _widgets(widget):
    for child in widget.winfo_children():
        yield child
        yield from _widgets(child)


def test_dialog_has_one_key_field_and_save_returns_it(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"no desktop session: {exc}")
    root.withdraw()
    monkeypatch.setattr(gui_root, "get_root", lambda: root)
    seen = {}

    def press_save():
        widgets = list(_widgets(root))
        seen["entries"] = sum(isinstance(w, tk.Entry) for w in widgets)
        next(w for w in widgets if isinstance(w, tk.Button) and w.cget("text") == "Save").invoke()

    root.after(200, press_save)
    try:
        assert keys_dialog._show({"GROQ_API_KEY": " abc "}) == {"GROQ_API_KEY": "abc"}
    finally:
        root.destroy()
    assert seen["entries"] == 1
