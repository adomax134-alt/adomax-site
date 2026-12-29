"""Unit tests for PES 2019 optimizer core."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from optimizer import (
    BoosterConfig,
    StepResult,
    build_report,
    clean_temp_files,
    find_pes2019_exe,
    find_settings_exe,
    get_display_refresh_hz,
    get_ram_usage,
    load_config,
    refresh_rate_guidance,
    reset_dll_directory,
    save_config,
    set_game_mode,
    set_gpu_preference,
    weak_pc_guidance,
)


class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    REG_SZ = 1
    REG_DWORD = 4

    def __init__(self, values=None):
        self.store = dict(values or {})  # (subkey, name) -> value
        self._subkey = None

    def CreateKey(self, hive, subkey):
        self._subkey = subkey
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def QueryValueEx(self, key, name):
        if (self._subkey, name) not in self.store:
            raise FileNotFoundError(name)
        return self.store[(self._subkey, name)], self.REG_SZ

    def SetValueEx(self, key, name, reserved, reg_type, value):
        self.store[(self._subkey, name)] = value

    def DeleteValue(self, key, name):
        if (self._subkey, name) not in self.store:
            raise FileNotFoundError(name)
        del self.store[(self._subkey, name)]


class TestPes2019Optimizer(unittest.TestCase):
    def test_config_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = BoosterConfig(pes_exe_path="D:/Games/PES2019.exe", high_priority=True, clean_temp_on_launch=False)
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.pes_exe_path, "D:/Games/PES2019.exe")
            self.assertTrue(loaded.high_priority)
            self.assertFalse(loaded.clean_temp_on_launch)

    def test_find_pes2019_and_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pes = Path(tmp) / "PES2019.exe"
            settings = Path(tmp) / "Settings.exe"
            pes.write_text("dummy", encoding="utf-8")
            settings.write_text("dummy", encoding="utf-8")

            found_pes = find_pes2019_exe([str(pes)])
            self.assertEqual(found_pes, str(pes))
            self.assertEqual(find_settings_exe(str(pes)), str(settings))

    def test_clean_temp_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f1 = Path(tmp) / "a.tmp"
            sub = Path(tmp) / "sub"
            sub.mkdir()
            f2 = sub / "b.tmp"
            f1.write_bytes(b"12345")
            f2.write_bytes(b"1234567890")

            deleted, freed = clean_temp_files(tmp)
            self.assertEqual(deleted, 2)
            self.assertEqual(freed, 15)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_weak_pc_defaults_and_guidance(self) -> None:
        cfg = BoosterConfig()
        self.assertTrue(cfg.weak_pc_mode)
        self.assertEqual(cfg.target_fps, 30)
        self.assertFalse(cfg.clean_temp_on_launch)
        text = " ".join(weak_pc_guidance(30))
        self.assertIn("1280x720", text)
        self.assertIn("High performance", text)
        self.assertIn("الجماهير", text)
        self.assertIn("60Hz", text)
        self.assertTrue(cfg.anti_lag_mode)

    def test_reset_dll_directory(self) -> None:
        calls = []
        self.assertTrue(reset_dll_directory(r"C:\\Temp\\_MEI123", setter=calls.append))
        self.assertEqual(calls, [None, r"C:\\Temp\\_MEI123"])
        self.assertFalse(reset_dll_directory("", setter=calls.append))

    def test_clean_temp_skips_mei(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mei = Path(tmp) / "_MEI999"
            mei.mkdir()
            (mei / "keep.dll").write_bytes(b"x")
            (Path(tmp) / "a.tmp").write_bytes(b"123")
            deleted, freed = clean_temp_files(tmp)
            self.assertEqual((deleted, freed), (1, 3))
            self.assertTrue((mei / "keep.dll").exists())

    def test_build_report(self) -> None:
        report = build_report(
            "D:/Games/PES2019.exe",
            {"total_gb": 8.0, "used_gb": 5.0, "percent": 62.5},
            [StepResult("Game DVR", True, "تم التعطيل"), StepResult("خطة الطاقة", False, "شغّل كمسؤول")],
            target_fps=30,
        )
        self.assertIn("8.0", report)
        self.assertIn("PES2019.exe", report)
        self.assertIn("نجح", report)
        self.assertIn("فشل", report)

    def test_gpu_preference_preserves_other_tokens(self) -> None:
        subkey = r"Software\Microsoft\DirectX\UserGpuPreferences"
        exe = r"D:\Games\PES2019.exe"
        fake = FakeWinreg({(subkey, exe): "GpuPreference=1;OtherSetting=7;"})
        ok, _ = set_gpu_preference(exe, True, winreg_module=fake)
        self.assertTrue(ok)
        self.assertEqual(fake.store[(subkey, exe)], "GpuPreference=2;OtherSetting=7;")
        ok, _ = set_gpu_preference(exe, False, winreg_module=fake)
        self.assertTrue(ok)
        self.assertEqual(fake.store[(subkey, exe)], "OtherSetting=7;")
        self.assertFalse(set_gpu_preference("", True, winreg_module=fake)[0])

    def test_game_mode_registry(self) -> None:
        fake = FakeWinreg()
        ok, _ = set_game_mode(True, winreg_module=fake)
        self.assertTrue(ok)
        subkey = r"Software\Microsoft\GameBar"
        self.assertEqual(fake.store[(subkey, "AutoGameModeEnabled")], 1)
        self.assertEqual(fake.store[(subkey, "AllowAutoGameMode")], 1)

    def test_refresh_rate_detection_and_guidance(self) -> None:
        self.assertEqual(get_display_refresh_hz(enum_settings=lambda: 144), 144)
        self.assertIsNone(get_display_refresh_hz(enum_settings=lambda: 0))
        ok, msg = refresh_rate_guidance(144)
        self.assertFalse(ok)
        self.assertIn("60Hz", msg)
        self.assertTrue(refresh_rate_guidance(60)[0])
        self.assertFalse(refresh_rate_guidance(None)[0])

    def test_report_anti_lag_and_refresh(self) -> None:
        report = build_report(
            "D:/Games/PES2019.exe",
            {"total_gb": 8.0, "used_gb": 5.0, "percent": 62.5},
            [StepResult("كرت الشاشة الحقيقي", True, "تم التثبيت")],
            anti_lag_mode=True,
            display_refresh_hz=144,
        )
        self.assertIn("ضد اللاج: مفعّل", report)
        self.assertIn("144Hz", report)

    def test_get_ram_usage(self) -> None:
        ram = get_ram_usage()
        self.assertIn("total_gb", ram)
        self.assertIn("used_gb", ram)
        self.assertIn("percent", ram)
        self.assertGreater(ram["total_gb"], 0.0)


if __name__ == "__main__":
    unittest.main()
