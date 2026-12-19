# -*- coding: utf-8 -*-
"""Entry point for AtmoStudio."""

from __future__ import annotations

import ctypes
import tkinter as tk

from atmostudio import APP_VERSION
from atmostudio.app_config import ensure_runtime_dirs
from atmostudio.gui.main_window import AtmoStudioApp
from atmostudio.gui.theme import enable_windows_dpi_awareness


def main() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"AtmoStudio.App.{APP_VERSION}")
    except Exception:
        pass
    enable_windows_dpi_awareness()
    ensure_runtime_dirs()
    root = tk.Tk()
    AtmoStudioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
