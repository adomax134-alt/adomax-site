"""PES 2019 Low-End PC Optimizer & Launcher (Arabic Tkinter UI)."""

from __future__ import annotations

import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from optimizer import (
    BALANCED_GUID,
    BoosterConfig,
    StepResult,
    apply_optimizations,
    build_report,
    find_pes2019_exe,
    find_settings_exe,
    get_display_refresh_hz,
    get_ram_usage,
    launch_pes2019,
    load_config,
    save_config,
    set_fullscreen_optimizations,
    set_game_dvr,
    set_game_mode,
    set_gpu_preference,
    set_power_plan,
    weak_pc_guidance,
)


def _config_file() -> Path:
    # Settings live in %LOCALAPPDATA%\Adomax so they survive the exe being
    # moved (and work from read-only folders); fall back beside the script.
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "Adomax" / "config.json"
    return Path(__file__).resolve().parent / "config.json"


CONFIG_FILE = _config_file()


class Pes2019BoosterApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("adomax | مُسرّع بيس 2019 للأجهزة الضعيفة")
        self.root.configure(bg="#0F172A")
        self.root.geometry("680x700")
        self.root.resizable(False, False)

        self.config = load_config(CONFIG_FILE)

        self.path_var = tk.StringVar(value=self.config.pes_exe_path)
        self.high_priority_var = tk.BooleanVar(value=self.config.high_priority)
        self.high_perf_var = tk.BooleanVar(value=self.config.high_perf_power)
        self.fullscreen_opt_var = tk.BooleanVar(value=self.config.disable_fullscreen_opt)
        self.game_dvr_var = tk.BooleanVar(value=self.config.disable_game_dvr)
        self.clean_temp_var = tk.BooleanVar(value=self.config.clean_temp_on_launch)
        self.weak_pc_var = tk.BooleanVar(value=self.config.weak_pc_mode)
        self.anti_lag_var = tk.BooleanVar(value=self.config.anti_lag_mode)
        self.fps_var = tk.IntVar(value=self.config.target_fps if self.config.target_fps in (30, 60) else 30)
        self.last_steps: list[StepResult] = []

        self._build_ui()
        self._refresh_ram()

    def _build_ui(self) -> None:
        # Header
        header = tk.Frame(self.root, bg="#1E293B", padx=16, pady=12)
        header.pack(fill=tk.X)

        tk.Label(
            header,
            text="⚽ adomax — مُسرّع بيس 2019 للأجهزة الضعيفة",
            bg="#1E293B",
            fg="#38BDF8",
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="e")

        self.ram_label = tk.Label(
            header,
            text="الرام: جاري القراءة...",
            bg="#1E293B",
            fg="#94A3B8",
            font=("Segoe UI", 9),
        )
        self.ram_label.pack(anchor="e", pady=(2, 0))

        # Game Path Section
        path_frame = tk.LabelFrame(
            self.root,
            text=" مسار اللعبة (PES2019.exe) ",
            bg="#0F172A",
            fg="#E2E8F0",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=10,
        )
        path_frame.pack(fill=tk.X, padx=16, pady=(12, 8))

        entry = tk.Entry(
            path_frame,
            textvariable=self.path_var,
            bg="#1E293B",
            fg="#F8FAFC",
            insertbackground="white",
            relief=tk.FLAT,
            font=("Consolas", 9),
        )
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6, padx=(0, 8))

        tk.Button(
            path_frame,
            text="📂 تصفح",
            command=self._browse_exe,
            bg="#334155",
            fg="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(0, 6))

        tk.Button(
            path_frame,
            text="🔍 بحث تلقائي",
            command=self._auto_find_exe,
            bg="#334155",
            fg="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side=tk.LEFT)

        # Optimization Options
        opts_frame = tk.LabelFrame(
            self.root,
            text=" خيارات تسريع الأداء وتقليل التقطيع ",
            bg="#0F172A",
            fg="#E2E8F0",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=8,
        )
        opts_frame.pack(fill=tk.X, padx=16, pady=8)

        options = [
            (self.high_priority_var, "تشغيل اللعبة بأولوية معالج عالية (High Priority)"),
            (self.high_perf_var, "تفعيل خطة الطاقة القصوى (High Performance Power Plan)"),
            (self.fullscreen_opt_var, "تعطيل Fullscreen Optimizations (يمنع التقطيع في ويندوز 10/11)"),
            (self.game_dvr_var, "تعطيل Game DVR وتسجيل الخلفية لتحسين الفريمات"),
            (self.clean_temp_var, "تنظيف الملفات المؤقتة (%TEMP%) قبل التشغيل (اختياري)"),
            (self.weak_pc_var, "وضع جهاز ضعيف / Match Low: 1280x720 + Low + Fullscreen من Settings.exe"),
            (self.anti_lag_var, "ضد اللاج: تثبيت كرت الشاشة الحقيقي + تفعيل Game Mode"),
        ]
        for var, label in options:
            tk.Checkbutton(
                opts_frame,
                text=label,
                variable=var,
                bg="#0F172A",
                fg="#E2E8F0",
                selectcolor="#1E293B",
                activebackground="#0F172A",
                activeforeground="#38BDF8",
                font=("Segoe UI", 10),
                anchor="e",
                justify=tk.RIGHT,
            ).pack(fill=tk.X, pady=2)

        fps_frame = tk.Frame(opts_frame, bg="#0F172A")
        fps_frame.pack(fill=tk.X, pady=(4, 2))
        tk.Label(fps_frame, text="هدف الفريمات في وضع الجهاز الضعيف:", bg="#0F172A",
                 fg="#E2E8F0", font=("Segoe UI", 10)).pack(side=tk.RIGHT)
        for fps in (30, 60):
            tk.Radiobutton(fps_frame, text=f"{fps} FPS", variable=self.fps_var, value=fps,
                           bg="#0F172A", fg="#E2E8F0", selectcolor="#1E293B",
                           activebackground="#0F172A", font=("Segoe UI", 10)).pack(side=tk.RIGHT, padx=6)

        # Action Buttons
        btn_frame = tk.Frame(self.root, bg="#0F172A", padx=16, pady=8)
        btn_frame.pack(fill=tk.X)

        tk.Button(
            btn_frame,
            text="🚀 تسريع وتشغيل PES 2019",
            command=self.boost_and_launch,
            bg="#16A34A",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief=tk.FLAT,
            padx=16,
            pady=10,
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(8, 0))

        tk.Button(
            btn_frame,
            text="⚡ تطبيق التحسينات فقط",
            command=self.apply_only,
            bg="#2563EB",
            fg="white",
            font=("Segoe UI", 10),
            relief=tk.FLAT,
            padx=12,
            pady=10,
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(8, 0))

        tk.Button(
            btn_frame,
            text="⚙ فتح Settings.exe",
            command=self.open_game_settings,
            bg="#334155",
            fg="white",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=10,
            pady=10,
            cursor="hand2",
        ).pack(side=tk.LEFT)

        tk.Button(
            btn_frame,
            text="📋 نسخ التقرير",
            command=self.copy_report,
            bg="#334155",
            fg="white",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=10,
            pady=10,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(6, 0))

        tk.Button(
            btn_frame,
            text="♻️ استعادة الافتراضي",
            command=self.restore_defaults,
            bg="#475569",
            fg="white",
            font=("Segoe UI", 9),
            relief=tk.FLAT,
            padx=10,
            pady=10,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(6, 0))

        # Tips Box
        tips = tk.Label(
            self.root,
            text="💡 جهاز ضعيف/لاج الماتش: من Settings.exe اختر 1280x720 وLow و30 FPS وFullscreen، ومن Windows Graphics اختر High performance للعبة.",
            bg="#1E293B",
            fg="#FACC15",
            font=("Segoe UI", 9),
            pady=6,
        )
        tips.pack(fill=tk.X, padx=16, pady=(4, 8))

        # Log Box
        log_frame = tk.LabelFrame(
            self.root,
            text=" سجل العمليات ",
            bg="#0F172A",
            fg="#94A3B8",
            font=("Segoe UI", 9),
            padx=8,
            pady=6,
        )
        log_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 12))

        self.log_text = tk.Text(
            log_frame,
            height=8,
            bg="#020617",
            fg="#CBD5E1",
            font=("Consolas", 9),
            relief=tk.FLAT,
            state=tk.DISABLED,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self._log("أهلاً بك! حدد مسار PES2019.exe ثم اضغط 'تسريع وتشغيل'.")

    def _log(self, msg: str) -> None:
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"• {msg}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _save_current_config(self) -> None:
        self.config = BoosterConfig(
            pes_exe_path=self.path_var.get().strip(),
            high_priority=self.high_priority_var.get(),
            high_perf_power=self.high_perf_var.get(),
            disable_fullscreen_opt=self.fullscreen_opt_var.get(),
            disable_game_dvr=self.game_dvr_var.get(),
            clean_temp_on_launch=self.clean_temp_var.get(),
            weak_pc_mode=self.weak_pc_var.get(),
            target_fps=self.fps_var.get(),
            anti_lag_mode=self.anti_lag_var.get(),
        )
        save_config(self.config, CONFIG_FILE)

    def _browse_exe(self) -> None:
        path = filedialog.askopenfilename(
            title="اختر ملف PES2019.exe",
            filetypes=[("PES 2019 Executable", "PES2019.exe *.exe"), ("All Files", "*.*")],
        )
        if path:
            self.path_var.set(path)
            self._save_current_config()
            self._log(f"تم تحديد المسار: {path}")

    def _auto_find_exe(self) -> None:
        found = find_pes2019_exe()
        if found:
            self.path_var.set(found)
            self._save_current_config()
            self._log(f"تم العثور على اللعبة: {found}")
        else:
            messagebox.showinfo("بحث تلقائي", "لم يتم العثور على PES2019.exe تلقائياً. يرجى تحديده يدوياً.")

    def _apply_optimizations(self) -> None:
        self._save_current_config()
        self.last_steps = apply_optimizations(self.config)
        for step in self.last_steps:
            self._log(f"{step.name}: {step.message}")
        if self.weak_pc_var.get():
            for line in weak_pc_guidance(self.fps_var.get()):
                self._log(line)

    def copy_report(self) -> None:
        self._save_current_config()
        report = build_report(
            self.path_var.get().strip(),
            get_ram_usage(),
            self.last_steps,
            target_fps=self.fps_var.get(),
            anti_lag_mode=self.anti_lag_var.get(),
            display_refresh_hz=get_display_refresh_hz(),
        )
        self.root.clipboard_clear()
        self.root.clipboard_append(report)
        self.root.update()
        self._log("تم نسخ التقرير؛ الصقه في الجروب لو اللاج لسه موجود.")

    def apply_only(self) -> None:
        self._apply_optimizations()
        self._log("اكتمل تطبيق التحسينات.")

    def boost_and_launch(self) -> None:
        self._apply_optimizations()
        exe = self.path_var.get().strip()
        ok, msg = launch_pes2019(exe, high_priority=self.high_priority_var.get())
        self.last_steps.append(StepResult("تشغيل اللعبة", ok, msg))
        self._log(msg)
        if not ok:
            messagebox.showwarning("تنبيه", msg)

    def open_game_settings(self) -> None:
        settings_exe = find_settings_exe(self.path_var.get().strip())
        if not settings_exe:
            messagebox.showinfo("Settings.exe", "لم يتم العثور على Settings.exe بجانب PES2019.exe.")
            return
        try:
            subprocess.Popen([settings_exe], cwd=os.path.dirname(settings_exe))
            self._log("تم فتح Settings.exe.")
        except Exception as exc:
            messagebox.showerror("خطأ", str(exc))

    def restore_defaults(self) -> None:
        exe = self.path_var.get().strip()
        _, msg1 = set_power_plan(BALANCED_GUID)
        self._log(f"خطة الطاقة: {msg1}")
        if exe:
            _, msg2 = set_fullscreen_optimizations(exe, disable=False)
            self._log(msg2)
        _, msg3 = set_game_dvr(enabled=True)
        self._log(msg3)
        if exe:
            _, msg4 = set_gpu_preference(exe, high_performance=False)
            self._log(msg4)
        _, msg5 = set_game_mode(enabled=False)
        self._log(msg5)

    def _refresh_ram(self) -> None:
        ram = get_ram_usage()
        if ram["total_gb"] > 0:
            self.ram_label.config(
                text=f"الرام المستخدمة: {ram['used_gb']} / {ram['total_gb']} GB ({ram['percent']:.0f}%)"
            )
        self.root.after(3000, self._refresh_ram)


def main() -> None:
    root = tk.Tk()
    Pes2019BoosterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
