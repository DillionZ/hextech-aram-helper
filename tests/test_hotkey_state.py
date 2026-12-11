from __future__ import annotations

import unittest

from hextech_aram.win32.hotkey import SingleTapKeyStateMachine, VK_LMENU


class TestHotkeyStateMachine(unittest.TestCase):
    def test_clean_single_tap_alt_triggers_on_release(self) -> None:
        sm = SingleTapKeyStateMachine()
        self.assertFalse(sm.handle_event(VK_LMENU, True))
        self.assertTrue(sm.handle_event(VK_LMENU, False))

    def test_alt_tab_combo_does_not_trigger(self) -> None:
        sm = SingleTapKeyStateMachine()
        vk_tab = 0x09
        self.assertFalse(sm.handle_event(VK_LMENU, True))
        self.assertFalse(sm.handle_event(vk_tab, True))
        self.assertFalse(sm.handle_event(vk_tab, False))
        self.assertFalse(sm.handle_event(VK_LMENU, False))

    def test_repeated_keydown_then_clean_release(self) -> None:
        sm = SingleTapKeyStateMachine()
        self.assertFalse(sm.handle_event(VK_LMENU, True))
        self.assertFalse(sm.handle_event(VK_LMENU, True))
        self.assertTrue(sm.handle_event(VK_LMENU, False))


if __name__ == "__main__":
    unittest.main()
