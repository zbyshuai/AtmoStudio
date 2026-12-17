# -*- coding: utf-8 -*-
"""Entry point for AtmoStudio."""

from __future__ import annotations

import ctypes
import tkinter as tk

from atmostudio.app_config import ensure_runtime_dirs
from atmostudio.gui.main_window import AtmoStudioApp
from atmostudio.gui.theme import enable_windows_dpi_awareness


def main() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AtmoStudio.App.0.2")
    except Exception:
        pass
    enable_windows_dpi_awareness()
    ensure_runtime_dirs()
    root = tk.Tk()
    AtmoStudioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
