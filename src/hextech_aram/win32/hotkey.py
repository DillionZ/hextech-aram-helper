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
    Non-intrusive Windows hotkey listener using read-only GetAsyncKeyState polling:
      - Single-tap Alt -> toggle overlay visibility
      - F8 -> trigger Hextech augment OCR scan
    Never installs WH_KEYBOARD_LL hooks, so it can never block or drop keyboard input.
    On non-Windows platforms, runs as a safe no-op.
    """

    def __init__(
        self,
        on_toggle_overlay: Callable[[], None],
        on_trigger_ocr: Callable[[], None],
    ) -> None:
        self._on_toggle_overlay = on_toggle_overlay
        self._on_trigger_ocr = on_trigger_ocr
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._alt_sm = SingleTapKeyStateMachine()

    def start(self) -> None:
        if sys.platform != "win32":
            logger.info("GlobalHotkeyListener is a no-op outside Windows.")
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_win32_loop, name="Win32Hotkey", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if sys.platform != "win32":
            return
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=1.5)

    def _run_win32_loop(self) -> None:  # pragma: no cover - Windows-only polling loop
        try:
            is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            is_admin = False
        logger.info("Win32Hotkey listener started (admin=%s).", is_admin)

        user32 = ctypes.windll.user32
        get_async_key_state = user32.GetAsyncKeyState
        get_async_key_state.argtypes = [ctypes.c_int]
        get_async_key_state.restype = ctypes.c_short

        prev_alt_down = False
        prev_f8_down = False
        other_vks = [vk for vk in range(0x08, 0xFF) if vk not in ALT_VKS]

        while not self._stop_event.is_set():
            try:
                alt_down = bool(get_async_key_state(VK_LMENU) & 0x8000) or bool(
                    get_async_key_state(VK_RMENU) & 0x8000
                )

                if alt_down and not prev_alt_down:
                    self._alt_sm.handle_event(VK_LMENU, True)
                elif alt_down:
                    # While Alt is held, check if any other key is pressed -> combo
                    for vk in other_vks:
                        if get_async_key_state(vk) & 0x8000:
                            self._alt_sm.handle_event(vk, True)
                            break
                elif not alt_down and prev_alt_down:
                    if self._alt_sm.handle_event(VK_LMENU, False):
                        logger.info("Hotkey triggered: single-tap Alt")
                        self._safe_invoke(self._on_toggle_overlay)

                prev_alt_down = alt_down

                f8_down = bool(get_async_key_state(VK_F8) & 0x8000)
                if f8_down and not prev_f8_down:
                    logger.info("Hotkey triggered: F8")
                    self._safe_invoke(self._on_trigger_ocr)
                prev_f8_down = f8_down
            except Exception as exc:
                logger.debug("Hotkey polling iteration failed: %s", exc)

            self._stop_event.wait(0.02)

    @staticmethod
    def _safe_invoke(fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception as exc:
            logger.debug("Hotkey callback failed: %s", exc)
