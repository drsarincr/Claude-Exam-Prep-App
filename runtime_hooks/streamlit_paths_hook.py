"""Runtime hook (runs after bootstrapping, before the app) for the PyInstaller build.

When frozen into a one-file EXE, streamlit's pure-python modules live in the
compressed PYZ archive, so ``streamlit.file_util.__file__`` no longer points to
a real directory. streamlit derives its static (web UI) asset directory from
``__file__`` via ``get_static_dir()``. This hook redirects that function to the
physically-extracted copy under ``sys._MEIPASS/streamlit/static``.
"""

import os
import sys


def _apply():
    if not getattr(sys, "frozen", False):
        return
    bundle = getattr(sys, "_MEIPASS", None)
    if not bundle:
        return
    static_dir = os.path.join(bundle, "streamlit", "static")
    if not os.path.isdir(static_dir):
        return

    try:
        import streamlit.file_util as file_util

        def _get_static_dir():
            return static_dir

        file_util.get_static_dir = _get_static_dir
    except Exception:
        pass


_apply()
