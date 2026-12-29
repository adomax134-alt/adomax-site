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
    get_ram_usage,
    load_config,
    reset_dll_directory,
    save_config,
    weak_pc_guidance,
)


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

    def test_get_ram_usage(self) -> None:
        ram = get_ram_usage()
        self.assertIn("total_gb", ram)
        self.assertIn("used_gb", ram)
        self.assertIn("percent", ram)
        self.assertGreater(ram["total_gb"], 0.0)


if __name__ == "__main__":
    unittest.main()
