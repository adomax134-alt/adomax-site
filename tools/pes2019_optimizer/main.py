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

# adomax brand logo (96x96 PNG, embedded so the exe needs no extra files).
LOGO_PNG_B64 = (
    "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"
)



class Pes2019BoosterApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("adomax | مُسرّع بيس 2019 للأجهزة الضعيفة")
        self.root.configure(bg="#0F172A")
        self.root.geometry("680x730")
        try:
            self._logo_image = tk.PhotoImage(data=LOGO_PNG_B64)
            self.root.iconphoto(True, self._logo_image)
        except tk.TclError:
            self._logo_image = None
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
        # Header: adomax logo + title
        header = tk.Frame(self.root, bg="#0B1220", padx=16, pady=10)
        header.pack(fill=tk.X)
        tk.Frame(self.root, bg="#22C55E", height=3).pack(fill=tk.X)

        if self._logo_image is not None:
            tk.Label(header, image=self._logo_image, bg="#0B1220").pack(side=tk.RIGHT, padx=(12, 0))

        title_box = tk.Frame(header, bg="#0B1220")
        title_box.pack(side=tk.RIGHT, fill=tk.X, expand=True)

        tk.Label(
            title_box,
            text="مُسرّع بيس 2019 للأجهزة الضعيفة",
            bg="#0B1220",
            fg="#F8FAFC",
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="e")

        tk.Label(
            title_box,
            text="adomax — تقليل اللاج والتقطيع وتشغيل أسرع للماتش",
            bg="#0B1220",
            fg="#4ADE80",
            font=("Segoe UI", 10),
        ).pack(anchor="e", pady=(2, 0))

        self.ram_label = tk.Label(
            title_box,
            text="الرام: جاري القراءة...",
            bg="#0B1220",
            fg="#94A3B8",
            font=("Segoe UI", 9),
        )
        self.ram_label.pack(anchor="e", pady=(4, 0))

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
                activeforeground="#4ADE80",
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
