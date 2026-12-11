from __future__ import annotations

import ctypes
import logging
import sys
import threading
from typing import Callable, Iterable

logger = logging.getLogger(__name__)

# Virtual-Key codes for Windows
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_MENU = 0x12
VK_F8 = 0x77

ALT_VKS = frozenset({VK_LMENU, VK_RMENU, VK_MENU})


class SingleTapKeyStateMachine:
    """
    Detects a clean single tap of a modifier key (e.g. Alt) without triggering on
    combos like Alt+Tab or Alt+Q.
    """

    def __init__(self, target_vks: Iterable[int] = ALT_VKS) -> None:
        self._target_vks = frozenset(target_vks)
        self._target_down = False
        self._dirty = False

    def handle_event(self, vk_code: int, is_key_down: bool) -> bool:
        """
        Process one key event. Returns True on the exact key-up that completes
        a clean single tap.
        """
        if vk_code in self._target_vks:
            if is_key_down:
                if not self._target_down:
                    self._target_down = True
                    self._dirty = False
                return False
            else:
                was_clean = self._target_down and not self._dirty
                self._target_down = False
                self._dirty = False
                return was_clean

        if self._target_down and is_key_down:
            # Another key was pressed while holding target key -> combo (e.g. Alt+Tab)
            self._dirty = True
        return False


class GlobalHotkeyListener:
    """
    Windows low-level keyboard hook (WH_KEYBOARD_LL) listening for:
      - Single-tap Alt -> toggle overlay visibility
      - F8 -> trigger Hextech augment OCR scan
    On non-Windows platforms, runs as a safe no-op.
    """

    def __init__(
        self,
        on_toggle_overlay: Callable[[], None],
        on_trigger_ocr: Callable[[], None],
    ) -> None:
        self._on_toggle_overlay = on_toggle_overlay
        self._on_trigger_ocr = on_trigger_ocr
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._hook_handle = None
        self._hook_proc = None
        self._alt_sm = SingleTapKeyStateMachine()

    def start(self) -> None:
        if sys.platform != "win32":
            logger.info("GlobalHotkeyListener is a no-op outside Windows.")
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_win32_loop, name="Win32Hotkey", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if sys.platform != "win32":
            return
        if self._thread_id is not None:
            try:
                user32 = ctypes.windll.user32
                user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT
            except Exception:
                pass
        if self._thread:
            self._thread.join(timeout=1.5)

    def _run_win32_loop(self) -> None:  # pragma: no cover - Windows-only Win32 hook
        from ctypes import wintypes

        WH_KEYBOARD_LL = 13
        WM_KEYDOWN = 0x0100
        WM_KEYUP = 0x0101
        WM_SYSKEYDOWN = 0x0104
        WM_SYSKEYUP = 0x0105

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ("vkCode", wintypes.DWORD),
                ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()

        HOOKPROC = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )

        def callback(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0 and l_param:
                kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = int(kb.vkCode)
                is_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
                if is_down or is_up:
                    if self._alt_sm.handle_event(vk, is_down):
                        self._safe_invoke(self._on_toggle_overlay)
                    elif vk == VK_F8 and is_down:
                        self._safe_invoke(self._on_trigger_ocr)
            return user32.CallNextHookEx(self._hook_handle, n_code, w_param, l_param)

        self._hook_proc = HOOKPROC(callback)
        self._hook_handle = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc, 0, 0)
        if not self._hook_handle:
            logger.warning("Failed to register WH_KEYBOARD_LL hook (try running as Administrator).")
            return

        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self._hook_handle:
                user32.UnhookWindowsHookEx(self._hook_handle)
                self._hook_handle = None

    @staticmethod
    def _safe_invoke(fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception as exc:
            logger.debug("Hotkey callback failed: %s", exc)
