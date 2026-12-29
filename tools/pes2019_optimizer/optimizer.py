"""Core Windows optimization utilities for PES 2019 on low-end PCs."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple


IS_WINDOWS = platform.system() == "Windows"

HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"

COMMON_PES2019_PATHS = [
    r"C:\Program Files (x86)\Steam\steamapps\common\PRO EVOLUTION SOCCER 2019\PES2019.exe",
    r"C:\Program Files\Steam\steamapps\common\PRO EVOLUTION SOCCER 2019\PES2019.exe",
    r"D:\SteamLibrary\steamapps\common\PRO EVOLUTION SOCCER 2019\PES2019.exe",
    r"E:\SteamLibrary\steamapps\common\PRO EVOLUTION SOCCER 2019\PES2019.exe",
    r"D:\Games\PRO EVOLUTION SOCCER 2019\PES2019.exe",
    r"C:\Games\PRO EVOLUTION SOCCER 2019\PES2019.exe",
]


@dataclass
class BoosterConfig:
    pes_exe_path: str = ""
    high_priority: bool = True
    high_perf_power: bool = True
    disable_fullscreen_opt: bool = True
    disable_game_dvr: bool = True
    # Optional and off by default: aggressive temp cleaning can slow the
    # first launch and must never touch PyInstaller's own _MEI folder.
    clean_temp_on_launch: bool = False
    weak_pc_mode: bool = True
    target_fps: int = 30
    # Anti-lag: force discrete GPU + Windows Game Mode (HKCU, reversible).
    anti_lag_mode: bool = True


@dataclass
class StepResult:
    name: str
    ok: bool
    message: str


# Recommended in-game profile for weak PCs / in-match lag. These are
# guidance for Settings.exe; the tool does not edit game files.
WEAK_PC_PROFILE = {
    "resolution": "1280x720",
    "quality": "Low",
    "fps_options": (30, 60),
    "display_mode": "Fullscreen",
}


def weak_pc_guidance(target_fps: int = 30) -> List[str]:
    fps = target_fps if target_fps in WEAK_PC_PROFILE["fps_options"] else 30
    return [
        f"من Settings.exe: الدقة {WEAK_PC_PROFILE['resolution']}، الجودة Low، "
        f"و{fps} FPS، ووضع العرض Fullscreen.",
        "لو اللاج لسه موجود جوه الماتش جرّب 30 FPS؛ أخف على الأجهزة الضعيفة من 60.",
        "من Windows: الإعدادات > النظام > الشاشة > الرسومات (Graphics)، "
        "ضيف PES2019.exe واختر High performance عشان اللعبة تستخدم كرت الشاشة الحقيقي.",
        "الشاشة: لو معدل تحديثها أعلى من 60Hz نزّله 60Hz من إعدادات العرض؛ "
        "PES 2019 بيتلخبط فوق 60Hz وده يعمل تقطيع مش من الجهاز.",
        "اقفل البرامج التقيلة في الخلفية قبل الماتش (متصفح/تسجيل/تحديثات)، "
        "ولو بتلعب أونلاين وصّل كابل بدل الواي فاي عشان لاج الشبكة.",
        "الجماهير: مفيش إعداد رسمي مؤكد في PES 2019 لحذفها؛ حذفها بيحتاج "
        "تعديل ملفات اللعبة (patch/cpk) فالأداة مش بتعمله حاليًا.",
    ]


def reset_dll_directory(meipass: Optional[str] = None, setter=None) -> bool:
    """Stop the game inheriting PyInstaller's DLL search path (_MEI).

    When frozen with --onefile, clear the DLL directory then restore it to
    our own extraction folder, so PES2019.exe does not keep _MEI locked
    (the cleanup error Abdo saw). No-op when not frozen / not Windows.
    """
    base = meipass if meipass is not None else getattr(sys, "_MEIPASS", None)
    if not base:
        return False
    try:
        if setter is None:
            if not IS_WINDOWS:
                return False
            import ctypes

            setter = ctypes.windll.kernel32.SetDllDirectoryW  # type: ignore[attr-defined]
        setter(None)
        setter(base)
        return True
    except Exception:
        return False


def get_display_refresh_hz(enum_settings=None) -> Optional[int]:
    """Current primary-display refresh rate in Hz, or None if unknown.

    Detection only: the tool never changes display settings itself.
    ``enum_settings`` is injectable for tests; on Windows it defaults to
    EnumDisplaySettingsW with ENUM_CURRENT_SETTINGS.
    """
    try:
        if enum_settings is not None:
            hz = enum_settings()
            return int(hz) if hz else None
        if not IS_WINDOWS:
            return None
        import ctypes

        class DEVMODEW(ctypes.Structure):
            _fields_ = [
                ("dmDeviceName", ctypes.c_wchar * 32),
                ("dmSpecVersion", ctypes.c_ushort),
                ("dmDriverVersion", ctypes.c_ushort),
                ("dmSize", ctypes.c_ushort),
                ("dmDriverExtra", ctypes.c_ushort),
                ("dmFields", ctypes.c_ulong),
                ("dmPositionX", ctypes.c_long),
                ("dmPositionY", ctypes.c_long),
                ("dmDisplayOrientation", ctypes.c_ulong),
                ("dmDisplayFixedOutput", ctypes.c_ulong),
                ("dmColor", ctypes.c_short),
                ("dmDuplex", ctypes.c_short),
                ("dmYResolution", ctypes.c_short),
                ("dmTTOption", ctypes.c_short),
                ("dmCollate", ctypes.c_short),
                ("dmFormName", ctypes.c_wchar * 32),
                ("dmLogPixels", ctypes.c_ushort),
                ("dmBitsPerPel", ctypes.c_ulong),
                ("dmPelsWidth", ctypes.c_ulong),
                ("dmPelsHeight", ctypes.c_ulong),
                ("dmDisplayFlags", ctypes.c_ulong),
                ("dmDisplayFrequency", ctypes.c_ulong),
            ]

        devmode = DEVMODEW()
        devmode.dmSize = ctypes.sizeof(DEVMODEW)
        ENUM_CURRENT_SETTINGS = -1
        ok = ctypes.windll.user32.EnumDisplaySettingsW(  # type: ignore[attr-defined]
            None, ENUM_CURRENT_SETTINGS, ctypes.byref(devmode)
        )
        if not ok or not devmode.dmDisplayFrequency:
            return None
        return int(devmode.dmDisplayFrequency)
    except Exception:
        return None


def refresh_rate_guidance(hz: Optional[int]) -> Tuple[bool, str]:
    """(ok, message) for the detected refresh rate; guidance only."""
    if hz is None:
        return False, (
            "معدل تحديث الشاشة غير معروف؛ لو شاشتك أعلى من 60Hz نزّلها "
            "60Hz من الإعدادات > النظام > الشاشة > العرض المتقدم قبل الماتش."
        )
    if hz > 60:
        return False, (
            f"الشاشة على {hz}Hz؛ PES 2019 بيتلخبط فوق 60Hz. نزّلها 60Hz من "
            "الإعدادات > النظام > الشاشة > العرض المتقدم > معدل التحديث قبل الماتش."
        )
    return True, f"الشاشة على {hz}Hz، مناسب لـPES 2019."


def build_report(
    pes_exe_path: str,
    ram: Dict[str, float],
    steps: List[StepResult],
    target_fps: int = 30,
    anti_lag_mode: bool = False,
    display_refresh_hz: Optional[int] = None,
) -> str:
    lines = ["تقرير adomax — مُسرّع بيس 2019"]
    if ram.get("total_gb"):
        lines.append(
            f"الرام: {ram['used_gb']} / {ram['total_gb']} GB ({ram['percent']:.0f}%)"
        )
    else:
        lines.append("الرام: غير معروفة")
    lines.append(f"مسار اللعبة: {pes_exe_path or 'غير محدد'}")
    lines.append(f"وضع الجهاز الضعيف: 1280x720 / Low / {target_fps} FPS / Fullscreen")
    lines.append(f"وضع ضد اللاج: {'مفعّل' if anti_lag_mode else 'غير مفعّل'}")
    if display_refresh_hz:
        lines.append(f"معدل تحديث الشاشة: {display_refresh_hz}Hz")
    for step in steps:
        mark = "نجح" if step.ok else "فشل"
        lines.append(f"- {step.name}: {mark} — {step.message}")
    return "\n".join(lines)


def load_config(config_path: Path) -> BoosterConfig:
    if config_path.exists():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
            return BoosterConfig(**{k: v for k, v in data.items() if k in BoosterConfig.__dataclass_fields__})
        except Exception:
            pass
    return BoosterConfig(pes_exe_path=find_pes2019_exe() or "")


def save_config(config: BoosterConfig, config_path: Path) -> None:
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(asdict(config), ensure_ascii=False, indent=2), encoding="utf-8")


def find_pes2019_exe(search_paths: Optional[List[str]] = None) -> Optional[str]:
    for candidate in (search_paths or COMMON_PES2019_PATHS):
        if os.path.isfile(candidate):
            return candidate
    return None


def find_settings_exe(pes_exe_path: str) -> Optional[str]:
    if not pes_exe_path:
        return None
    settings_path = os.path.join(os.path.dirname(pes_exe_path), "Settings.exe")
    return settings_path if os.path.isfile(settings_path) else None


def clean_temp_files(target_dir: Optional[str] = None) -> Tuple[int, int]:
    """Remove temporary files safely, skipping any locked files.

    Returns (deleted_count, freed_bytes).
    """
    temp_dir = target_dir or tempfile.gettempdir()
    deleted = 0
    freed = 0
    if not os.path.isdir(temp_dir):
        return 0, 0

    own_meipass = getattr(sys, "_MEIPASS", None)
    for entry in os.scandir(temp_dir):
        # Never delete PyInstaller's extraction folder (_MEI...) while the
        # frozen tool is running from it; skip locked entries silently.
        if entry.name.startswith("_MEI"):
            continue
        if own_meipass and os.path.abspath(entry.path) == os.path.abspath(own_meipass):
            continue
        try:
            if entry.is_file(follow_symlinks=False):
                size = entry.stat().st_size
                os.unlink(entry.path)
                deleted += 1
                freed += size
            elif entry.is_dir(follow_symlinks=False):
                dir_size = sum(
                    f.stat().st_size for f in Path(entry.path).rglob("*") if f.is_file()
                )
                shutil.rmtree(entry.path, ignore_errors=False)
                deleted += 1
                freed += dir_size
        except OSError:
            continue
    return deleted, freed


def is_admin() -> bool:
    """True when running elevated on Windows; False elsewhere/on error."""
    if not IS_WINDOWS:
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception:
        return False


def set_power_plan(guid: str) -> Tuple[bool, str]:
    """Switch Windows power plan using powercfg."""
    if not IS_WINDOWS:
        return False, "تغيير خطة الطاقة متاح على نظام Windows فقط."
    try:
        res = subprocess.run(
            ["powercfg", "/setactive", guid],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode == 0:
            return True, "تم تفعيل خطة الطاقة بنجاح."
        msg = res.stderr.strip() or "تعذر تغيير خطة الطاقة."
        if not is_admin():
            msg += " جرّب تشغيل الأداة كمسؤول (Run as administrator) لو عايز تغيير خطة الطاقة."
        return False, msg
    except Exception as exc:
        return False, str(exc)


def set_fullscreen_optimizations(exe_path: str, disable: bool = True) -> Tuple[bool, str]:
    """Disable or restore Windows Fullscreen Optimizations for PES2019.exe."""
    if not exe_path:
        return False, "لم يتم تحديد مسار PES2019.exe."
    if not IS_WINDOWS:
        return False, "إعداد Fullscreen Optimizations متاح على Windows فقط."
    try:
        import winreg  # type: ignore[import-not-found]

        subkey = r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            if disable:
                winreg.SetValueEx(key, exe_path, 0, winreg.REG_SZ, "~ DISABLEDXMAXIMIZEDWINDOWEDMODE")
                return True, "تم تعطيل Fullscreen Optimizations للعبة."
            try:
                winreg.DeleteValue(key, exe_path)
            except FileNotFoundError:
                pass
            return True, "تمت استعادة Fullscreen Optimizations الافتراضية."
    except Exception as exc:
        return False, str(exc)


def set_game_dvr(enabled: bool = False) -> Tuple[bool, str]:
    """Disable or enable Windows Game DVR background recording."""
    if not IS_WINDOWS:
        return False, "إعداد Game DVR متاح على Windows فقط."
    try:
        import winreg  # type: ignore[import-not-found]

        val = 1 if enabled else 0
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore") as key:
            winreg.SetValueEx(key, "GameDVR_Enabled", 0, winreg.REG_DWORD, val)
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\GameDVR",
        ) as key:
            winreg.SetValueEx(key, "AppCaptureEnabled", 0, winreg.REG_DWORD, val)
        return True, "تم تعطيل Game DVR لتقليل التقطيع." if not enabled else "تم تفعيل Game DVR."
    except Exception as exc:
        return False, str(exc)


def _load_winreg(winreg_module=None):
    if winreg_module is not None:
        return winreg_module
    import winreg  # type: ignore[import-not-found]

    return winreg


def set_gpu_preference(
    exe_path: str, high_performance: bool = True, winreg_module=None
) -> Tuple[bool, str]:
    """Force Windows to run PES2019.exe on the discrete GPU (anti-lag).

    Writes HKCU DirectX UserGpuPreferences, the same store the Windows
    Graphics settings page uses. GpuPreference=2 is High performance.
    Other tokens already stored for the exe are preserved. Removing the
    GpuPreference token restores the Windows default choice.
    """
    if not exe_path:
        return False, "لم يتم تحديد مسار PES2019.exe."
    if not IS_WINDOWS and winreg_module is None:
        return False, "اختيار كرت الشاشة متاح على Windows فقط."
    try:
        winreg = _load_winreg(winreg_module)

        subkey = r"Software\Microsoft\DirectX\UserGpuPreferences"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            try:
                existing, _ = winreg.QueryValueEx(key, exe_path)
            except FileNotFoundError:
                existing = ""
            tokens = [
                t.strip()
                for t in str(existing or "").split(";")
                if t.strip() and not t.strip().lower().startswith("gpupreference=")
            ]
            if high_performance:
                tokens.insert(0, "GpuPreference=2")
                winreg.SetValueEx(key, exe_path, 0, winreg.REG_SZ, ";".join(tokens) + ";")
                return True, "تم تثبيت كرت الشاشة الحقيقي (High performance) للعبة."
            if tokens:
                winreg.SetValueEx(key, exe_path, 0, winreg.REG_SZ, ";".join(tokens) + ";")
            else:
                try:
                    winreg.DeleteValue(key, exe_path)
                except FileNotFoundError:
                    pass
            return True, "تمت استعادة اختيار كرت الشاشة الافتراضي."
    except Exception as exc:
        return False, str(exc)


def set_game_mode(enabled: bool = True, winreg_module=None) -> Tuple[bool, str]:
    """Enable/disable Windows Game Mode (HKCU GameBar keys, reversible).

    Distinct from Game DVR background recording, which the tool disables
    separately in set_game_dvr.
    """
    if not IS_WINDOWS and winreg_module is None:
        return False, "Game Mode متاح على Windows فقط."
    try:
        winreg = _load_winreg(winreg_module)

        val = 1 if enabled else 0
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar") as key:
            winreg.SetValueEx(key, "AllowAutoGameMode", 0, winreg.REG_DWORD, val)
            winreg.SetValueEx(key, "AutoGameModeEnabled", 0, winreg.REG_DWORD, val)
        return True, "تم تفعيل Game Mode لتقليل اللاج." if enabled else "تم تعطيل Game Mode."
    except Exception as exc:
        return False, str(exc)


def launch_pes2019(exe_path: str, high_priority: bool = True) -> Tuple[bool, str]:
    """Launch PES2019.exe, optionally with HIGH_PRIORITY_CLASS on Windows."""
    if not exe_path or not os.path.isfile(exe_path):
        return False, "ملف PES2019.exe غير موجود في المسار المحدد."
    if not IS_WINDOWS:
        return False, "تشغيل اللعبة متاح على نظام Windows فقط."
    try:
        reset_dll_directory()
        creation_flags = 0x00000080 if high_priority else 0  # HIGH_PRIORITY_CLASS
        subprocess.Popen(
            [exe_path],
            cwd=os.path.dirname(exe_path),
            creationflags=creation_flags,
        )
        msg = "تم تشغيل PES 2019 بأولوية عالية (High Priority)!" if high_priority else "تم تشغيل PES 2019."
        return True, msg
    except Exception as exc:
        return False, str(exc)


def get_ram_usage() -> Dict[str, float]:
    """Return total and used RAM in GB (cross-platform without external packages)."""
    if IS_WINDOWS:
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))  # type: ignore[attr-defined]
            total_gb = stat.ullTotalPhys / (1024 ** 3)
            used_gb = (stat.ullTotalPhys - stat.ullAvailPhys) / (1024 ** 3)
            return {"total_gb": round(total_gb, 1), "used_gb": round(used_gb, 1), "percent": float(stat.dwMemoryLoad)}
        except Exception:
            pass
    else:
        try:
            meminfo: Dict[str, int] = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split(":")
                    if len(parts) == 2:
                        meminfo[parts[0].strip()] = int(parts[1].strip().split()[0])
            total_kb = meminfo.get("MemTotal", 0)
            avail_kb = meminfo.get("MemAvailable", 0)
            if total_kb > 0:
                used_kb = total_kb - avail_kb
                return {
                    "total_gb": round(total_kb / (1024 ** 2), 1),
                    "used_gb": round(used_kb / (1024 ** 2), 1),
                    "percent": round((used_kb / total_kb) * 100, 1),
                }
        except Exception:
            pass
    return {"total_gb": 0.0, "used_gb": 0.0, "percent": 0.0}


def apply_optimizations(config: BoosterConfig) -> List[StepResult]:
    """Run the enabled optimization steps and report each result."""
    steps: List[StepResult] = []
    if config.clean_temp_on_launch:
        count, freed = clean_temp_files()
        steps.append(
            StepResult(
                "تنظيف المؤقت",
                True,
                f"تم حذف {count} عنصر ({freed / (1024 * 1024):.1f} MB)، مع تخطي مجلدات _MEI.",
            )
        )
    if config.high_perf_power:
        ok, msg = set_power_plan(HIGH_PERF_GUID)
        steps.append(StepResult("خطة الطاقة", ok, msg))
    if config.disable_fullscreen_opt and config.pes_exe_path:
        ok, msg = set_fullscreen_optimizations(config.pes_exe_path, disable=True)
        steps.append(StepResult("Fullscreen Optimizations", ok, msg))
    if config.disable_game_dvr:
        ok, msg = set_game_dvr(enabled=False)
        steps.append(StepResult("Game DVR", ok, msg))
    if config.anti_lag_mode:
        if config.pes_exe_path:
            ok, msg = set_gpu_preference(config.pes_exe_path, high_performance=True)
            steps.append(StepResult("كرت الشاشة الحقيقي", ok, msg))
        ok, msg = set_game_mode(enabled=True)
        steps.append(StepResult("Game Mode", ok, msg))
        # Detection + guidance only; never change display settings here.
        ok, msg = refresh_rate_guidance(get_display_refresh_hz())
        steps.append(StepResult("معدل تحديث الشاشة", ok, msg))
    return steps
