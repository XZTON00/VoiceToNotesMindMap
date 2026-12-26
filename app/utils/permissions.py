from __future__ import annotations

from typing import Callable, Optional

from app.utils.paths import is_android


def ensure_microphone_permission(on_result: Callable[[bool], None]) -> None:
    """Ask for RECORD_AUDIO on Android; desktop always succeeds."""
    if not is_android():
        on_result(True)
        return
    try:
        from android.permissions import Permission, check_permission, request_permissions  # type: ignore

        if check_permission(Permission.RECORD_AUDIO):
            on_result(True)
            return
        request_permissions([Permission.RECORD_AUDIO],
                            lambda _perms, grants: on_result(bool(grants) and all(grants)))
    except Exception:
        on_result(False)
