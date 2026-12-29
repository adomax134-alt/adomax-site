"""Unit tests for PES 2019 optimizer core."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from optimizer import (
    BoosterConfig,
    clean_temp_files,
    find_pes2019_exe,
    find_settings_exe,
    get_ram_usage,
    load_config,
    save_config,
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

    def test_get_ram_usage(self) -> None:
        ram = get_ram_usage()
        self.assertIn("total_gb", ram)
        self.assertIn("used_gb", ram)
        self.assertIn("percent", ram)
        self.assertGreater(ram["total_gb"], 0.0)


if __name__ == "__main__":
    unittest.main()
