"""Tell the user when a newer Fotohaus is out: once a day at start, and from Help ▸ Check for Updates….

Asks GitHub for the newest release (api.github.com); nothing about the user or the library is sent.
Store builds (Microsoft Store, Flathub) are updated by their store, so they never check.
"""
from __future__ import annotations

import json
import time

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QMessageBox

from .. import APP_NAME, __version__, macos

LATEST = "https://api.github.com/repos/aelnagish/fotohaus/releases/latest"
DAY = 24 * 3600


def store_managed() -> bool:
    return bool(macos.FLATPAK_ID) or macos.is_store_package()


def _version(text: str) -> tuple:
    try:
        return tuple(int(x) for x in text.lstrip("v").split("."))
    except ValueError:
        return ()


def check(win, manual: bool = False) -> None:
    st = win.lib.settings
    if not manual:
        if store_managed() or not st.get("check_updates", True) or \
                time.time() - (st.get("update_checked_at") or 0) < DAY:
            return
        st.set("update_checked_at", int(time.time()))
    nam = QNetworkAccessManager(win)
    req = QNetworkRequest(QUrl(LATEST))
    req.setRawHeader(b"User-Agent", f"{APP_NAME}/{__version__}".encode())
    req.setRawHeader(b"Accept", b"application/vnd.github+json")
    reply = nam.get(req)
    reply.finished.connect(lambda: _answer(win, nam, reply, manual))


def _answer(win, nam, reply, manual: bool) -> None:
    try:
        if reply.error() != QNetworkReply.NoError:
            raise ValueError(reply.errorString())
        release = json.loads(bytes(reply.readAll()))
        new, url = release["tag_name"].lstrip("v"), release["html_url"]
    except Exception as e:      # offline, GitHub down, unexpected reply
        if manual:
            QMessageBox.warning(win, "Check for Updates", f"Couldn't reach GitHub to check for updates.\n\n{e}")
        return
    finally:
        reply.deleteLater()
        nam.deleteLater()
    st = win.lib.settings
    if _version(new) <= _version(__version__) or (not manual and st.get("update_skipped") == new):
        if manual:
            QMessageBox.information(win, "Check for Updates", f"{APP_NAME} {__version__} is the newest version.")
        return
    box = QMessageBox(win)
    box.setWindowTitle("Update Available")
    box.setText(f"{APP_NAME} {new} is available.")
    box.setInformativeText(f"You have {__version__}. Download the new version and install it over this one; "
                           "your library and settings stay as they are.")
    download = box.addButton("Download…", QMessageBox.AcceptRole)
    skip = box.addButton("Skip This Version", QMessageBox.DestructiveRole)
    box.addButton("Later", QMessageBox.RejectRole)
    box.setDefaultButton(download)
    box.exec()
    if box.clickedButton() is download:
        QDesktopServices.openUrl(QUrl(url))
    elif box.clickedButton() is skip:
        st.set("update_skipped", new)
