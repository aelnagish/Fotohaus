"""Tell the user when a newer Fotohaus is out: once a day at start, and from Help ▸ Check for Updates….

Asks GitHub for the newest release (api.github.com); nothing about the user or the library is sent.
Store builds (Microsoft Store, Flathub) are updated by their store, so they never check.
"""
from __future__ import annotations

import json
import time

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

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
    except Exception:           # offline, GitHub down, unexpected reply
        if manual:
            _ask(win, "Can't check for updates", f"{APP_NAME} couldn't reach GitHub. Check that this computer is "
                 "online and try again.", ["OK"])
        return
    finally:
        reply.deleteLater()
        nam.deleteLater()
    st = win.lib.settings
    if _version(new) <= _version(__version__) or (not manual and st.get("update_skipped") == new):
        if manual:
            _ask(win, f"{APP_NAME} is up to date", f"You have the newest version, {__version__}.", ["OK"])
        return
    answer = _ask(win, f"{APP_NAME} {new} is available",
                  f"You have {__version__}. Download the new version and install it over this one; your "
                  "library and settings stay as they are.", ["Skip This Version", "Later", "Download…"])
    if answer == "Download…":
        QDesktopServices.openUrl(QUrl(url))
    elif answer == "Skip This Version":
        st.set("update_skipped", new)


def _ask(win, title: str, text: str, buttons: list[str]) -> str | None:
    """Centred, like current macOS alerts: app icon, bold title, grey text, then equal-width buttons
    (the last one is the default). Returns the clicked button's text, or None when the window is closed."""
    dlg = QDialog(win)
    dlg.setWindowTitle("Software Update")
    icon = QLabel()
    icon.setPixmap(QApplication.windowIcon().pixmap(64, 64))
    head = QLabel(title)
    font = head.font()
    font.setBold(True)
    head.setFont(font)
    body = QLabel(text)
    body.setObjectName("Muted")
    body.setWordWrap(True)
    row = QHBoxLayout()
    row.addStretch()
    answer = []
    btns = []
    for label in buttons:
        b = QPushButton(label)
        b.setAutoDefault(False)
        b.setFocusPolicy(Qt.NoFocus)     # no focus ring around the default button; Return still presses it
        b.clicked.connect(lambda _=False, t=label: (answer.append(t), dlg.accept()))
        row.addWidget(b)
        btns.append(b)
    row.addStretch()
    width = max(b.sizeHint().width() for b in btns)
    for b in btns:
        b.setFixedWidth(width)
    btns[-1].setDefault(True)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(24, 22, 24, 16)
    lay.setSpacing(6)
    for w in (icon, head, body):
        w.setAlignment(Qt.AlignHCenter)
        lay.addWidget(w)
    lay.addSpacing(12)
    lay.addLayout(row)
    dlg.setFixedWidth(max(340, len(buttons) * (width + 12) + 36))
    dlg.exec()
    return answer[0] if answer else None
