"""
TikTok テキスト合成ツール — GUIアプリ
起動: python app_gui.py
"""

import sys
import threading
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# パス設定
_DIR = Path(__file__).parent
sys.path.insert(0, str(_DIR))

# drag & drop (オプション)
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    _HAS_DND = True
except Exception:
    _HAS_DND = False

# PIL
try:
    from PIL import Image, ImageTk
    _HAS_PIL = True
except Exception:
    _HAS_PIL = False

# ─── カラー ────────────────────────────────────────────────
BG     = "#111111"
BG2    = "#222222"
BG3    = "#2d2d2d"
ACCENT = "#fe2c55"
FG     = "#ffffff"
FG2    = "#aaaaaa"
FG3    = "#555555"
FONT   = "Meiryo UI"


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("TikTok テキスト合成ツール")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        # 変数
        self.video_path   = tk.StringVar()
        self.message_var  = tk.StringVar(value="ギフトありがとうございます！いつも応援嬉しいです🥰")
        self.url_var      = tk.StringVar(value="")
        self.position_var = tk.StringVar(value="top")
        self.opacity_var  = tk.DoubleVar(value=0.65)
        self.output_dir   = tk.StringVar(value=str(Path.home() / "Desktop"))
        self.bgm_var      = tk.StringVar(value="")   # "" = なし
        self.bgm_vol      = tk.DoubleVar(value=0.30)

        self._build()

        # ウィンドウサイズ・位置
        self.root.update_idletasks()
        w, h = 510, 800
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(460, 700)

        # 前面に出す
        self.root.lift()
        self.root.focus_force()
        self.root.attributes("-topmost", True)
        self.root.after(600, lambda: self.root.attributes("-topmost", False))

    # ── ウィジェット構築 ──────────────────────────────────────

    def _build(self):
        # スクロール可能なメインキャンバス
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        self._canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(outer, orient="vertical",
                          command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._inner = tk.Frame(self._canvas, bg=BG)
        self._win_id = self._canvas.create_window(
            (0, 0), window=self._inner, anchor="nw")

        self._canvas.bind("<Configure>", self._on_canvas_resize)
        self._inner.bind("<Configure>", self._on_inner_resize)
        self._canvas.bind_all("<MouseWheel>", self._on_scroll)

        # セクション
        self._sec_title()
        self._hsep()
        self._sec_video()
        self._hsep()
        self._sec_mentions()
        self._hsep()
        self._sec_message()
        self._hsep()
        self._sec_url()
        self._hsep()
        self._sec_settings()
        self._hsep()
        self._sec_bgm()
        self._hsep()
        self._sec_output()
        self._hsep()
        self._sec_action()

    def _on_canvas_resize(self, e):
        self._canvas.itemconfig(self._win_id, width=e.width)

    def _on_inner_resize(self, e):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_scroll(self, e):
        self._canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

    # ── セクションビルダー ───────────────────────────────────

    def _frame(self):
        f = tk.Frame(self._inner, bg=BG)
        f.pack(fill="x", padx=18, pady=6)
        return f

    def _hsep(self):
        tk.Frame(self._inner, bg=FG3, height=1).pack(fill="x", padx=18, pady=4)

    def _lbl(self, parent, text, size=10, fg=FG, bold=False):
        w = "bold" if bold else "normal"
        return tk.Label(parent, text=text, font=(FONT, size, w),
                        bg=BG, fg=fg)

    def _sec_title(self):
        f = self._frame()
        self._lbl(f, "🎬  TikTok テキスト合成ツール",
                  size=14, bold=True, fg=ACCENT).pack(pady=(10, 2))
        self._lbl(f, "ギフトのお礼メンション動画を自動生成",
                  size=9, fg=FG2).pack(pady=(0, 8))

    def _sec_video(self):
        f = self._frame()
        self._lbl(f, "📹  元動画ファイル", bold=True).pack(anchor="w")

        # ドロップゾーン
        self._dz_frame = tk.Frame(f, bg=BG3, cursor="hand2")
        self._dz_frame.pack(fill="x", pady=(6, 0))
        self._dz_icon = tk.Label(self._dz_frame, text="＋",
                                  font=(FONT, 20), bg=BG3, fg=FG2)
        self._dz_icon.pack(pady=(10, 2))
        self._dz_txt = tk.Label(self._dz_frame,
                                 text="クリック または 動画をドロップ",
                                 font=(FONT, 9), bg=BG3, fg=FG2)
        self._dz_txt.pack(pady=(0, 10))

        for w in (self._dz_frame, self._dz_icon, self._dz_txt):
            w.bind("<Button-1>", self._browse_video)

        if _HAS_DND:
            try:
                self._dz_frame.drop_target_register(DND_FILES)
                self._dz_frame.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

        self._file_lbl = tk.Label(f, textvariable=self.video_path,
                                   font=(FONT, 8), bg=BG, fg=FG2,
                                   wraplength=440, justify="left")
        self._file_lbl.pack(anchor="w", pady=(4, 0))

    def _sec_mentions(self):
        f = self._frame()
        row = tk.Frame(f, bg=BG)
        row.pack(fill="x")
        self._lbl(row, "👤  @メンション（1行に1人）",
                  bold=True).pack(side="left")
        self._lbl(row, "10人まで推奨", size=8, fg=FG3).pack(side="right")

        self.mentions_box = tk.Text(
            f, height=6,
            font=(FONT, 11), bg=BG3, fg=FG,
            insertbackground=FG, relief="flat",
            padx=10, pady=8, wrap="none",
        )
        self.mentions_box.pack(fill="x", pady=(6, 2))
        self.mentions_box.insert("1.0", "@ミスターyakiniku")

        self._lbl(f, "例:  @taro  →  改行  →  @hanako",
                  size=8, fg=FG3).pack(anchor="w")

    def _sec_message(self):
        f = self._frame()

        # ── ヘッダー ─────────────────────────────────────────
        self._lbl(f, "💬  お礼メッセージ", bold=True).pack(anchor="w")

        # ── カテゴリタブ ──────────────────────────────────────
        self._msg_cat = tk.StringVar(value="短文")
        cat_row = tk.Frame(f, bg=BG)
        cat_row.pack(fill="x", pady=(8, 0))

        self._cat_btns: dict[str, tk.Button] = {}
        for cat in ("短文", "中文", "長文"):
            b = tk.Button(cat_row, text=cat,
                          font=(FONT, 10), relief="flat",
                          cursor="hand2", padx=16, pady=6,
                          command=lambda c=cat: self._select_cat(c))
            b.pack(side="left", padx=(0, 4))
            self._cat_btns[cat] = b

        # ── プリセット一覧 ────────────────────────────────────
        self._preset_frame = tk.Frame(f, bg=BG)
        self._preset_frame.pack(fill="x", pady=(8, 0))
        self._preset_var = tk.StringVar(value="")
        self._select_cat("短文")   # 初期選択（_preset_frame 作成後）

        # ── 手動入力 ──────────────────────────────────────────
        self._lbl(f, "✏️  直接編集（プリセット選択後に変更可）",
                  size=8, fg=FG3).pack(anchor="w", pady=(10, 2))
        tk.Entry(f, textvariable=self.message_var,
                 font=(FONT, 11), bg=BG3, fg=FG,
                 insertbackground=FG, relief="flat"
                 ).pack(fill="x", ipady=9)

    # ── プリセットデータ ─────────────────────────────────────
    _PRESETS: dict[str, list[str]] = {
        "短文": [
            "ギフトありがとう！🎁",
            "いつもありがとう💕",
            "嬉しすぎる！ありがとう🥰",
            "サンキュー！また来てね✨",
        ],
        "中文": [
            "ギフトありがとうございます！いつも応援嬉しいです🥰",
            "たくさんのギフトありがとう！また来てね💕",
            "応援ありがとうございます！めちゃ嬉しいです🎁✨",
            "ギフトありがとう！一緒に盛り上がろう🔥",
        ],
        "長文": [
            "たくさんのギフトありがとうございます！いつも応援してくれて本当に嬉しいです。これからも一緒に盛り上がりましょう💕",
            "ギフトありがとうございます！皆さんの温かい応援があるから頑張れます！またライブで会いましょう🎉✨",
            "いつも来てくれてありがとうございます！ギフトがとても嬉しかったです。これからも応援よろしくお願いします🥰💕",
            "本当にありがとうございます！こんなに応援してもらえて幸せです。またライブで一緒に楽しみましょう🎁🔥",
        ],
    }

    def _select_cat(self, cat: str) -> None:
        self._msg_cat.set(cat)
        for c, btn in self._cat_btns.items():
            if c == cat:
                btn.config(bg=ACCENT, fg=FG)
            else:
                btn.config(bg=BG3, fg=FG2)
        self._build_presets(cat)

    def _build_presets(self, cat: str) -> None:
        for w in self._preset_frame.winfo_children():
            w.destroy()

        presets = self._PRESETS[cat]
        for i, text in enumerate(presets):
            row = tk.Frame(self._preset_frame, bg=BG3, cursor="hand2")
            row.pack(fill="x", pady=(0, 3))

            num = tk.Label(row, text=f"{i+1}", width=2,
                           font=(FONT, 9, "bold"),
                           bg=ACCENT, fg=FG)
            num.pack(side="left", ipady=6, ipadx=2)

            lbl = tk.Label(row, text=text,
                           font=(FONT, 9), bg=BG3, fg=FG,
                           anchor="w", padx=8, wraplength=360,
                           justify="left", cursor="hand2")
            lbl.pack(side="left", fill="x", expand=True, pady=5)

            for w in (row, num, lbl):
                w.bind("<Button-1>",
                       lambda e, t=text: self._pick_preset(t))

    def _pick_preset(self, text: str) -> None:
        self.message_var.set(text)

    def _sec_url(self):
        f = self._frame()
        row = tk.Frame(f, bg=BG)
        row.pack(fill="x")
        self._lbl(row, "🔗  URL（任意）", bold=True).pack(side="left")
        self._lbl(row, "省略可", size=8, fg=FG3).pack(side="right")
        tk.Entry(f, textvariable=self.url_var,
                 font=(FONT, 10), bg=BG3, fg="#a0dcff",
                 insertbackground=FG, relief="flat"
                 ).pack(fill="x", pady=(6, 2), ipady=8)
        self._lbl(f, "例:  https://tiktok.com/@yourname",
                  size=8, fg=FG3).pack(anchor="w")

    def _sec_settings(self):
        f = self._frame()
        self._lbl(f, "⚙️  表示設定", bold=True).pack(anchor="w", pady=(0, 6))

        # テキスト位置
        pr = tk.Frame(f, bg=BG)
        pr.pack(fill="x", pady=(0, 8))
        self._lbl(pr, "テキスト位置:", fg=FG2).pack(side="left")
        for lbl, val in [("上部（推奨）", "top"), ("中央", "center"), ("下部", "bottom")]:
            tk.Radiobutton(pr, text=lbl, variable=self.position_var,
                           value=val, font=(FONT, 10),
                           bg=BG, fg=FG, selectcolor=ACCENT,
                           activebackground=BG
                           ).pack(side="left", padx=6)

        # 不透明度
        or_ = tk.Frame(f, bg=BG)
        or_.pack(fill="x")
        self._lbl(or_, "背景の不透明度:", fg=FG2).pack(side="left")
        ttk.Scale(or_, from_=0.2, to=0.9,
                  variable=self.opacity_var, orient="horizontal",
                  length=180, command=self._upd_opacity
                  ).pack(side="left", padx=8)
        self._op_lbl = self._lbl(or_, "65%", fg=FG2)
        self._op_lbl.pack(side="left")

    def _sec_bgm(self):
        f = self._frame()
        hrow = tk.Frame(f, bg=BG)
        hrow.pack(fill="x")
        self._lbl(hrow, "🎵  BGM（背景音楽）", bold=True).pack(side="left")

        btn_row = tk.Frame(hrow, bg=BG)
        btn_row.pack(side="right")
        tk.Button(btn_row, text="📂 フォルダを開く", font=(FONT, 8),
                  bg=BG3, fg=FG2, relief="flat", cursor="hand2",
                  padx=8, pady=3,
                  command=self._open_bgm_folder
                  ).pack(side="left", padx=(0, 4))
        tk.Button(btn_row, text="↺ 更新", font=(FONT, 8),
                  bg=BG3, fg=FG2, relief="flat", cursor="hand2",
                  padx=8, pady=3,
                  command=self._refresh_bgm
                  ).pack(side="left")

        self._bgm_list_frame = tk.Frame(f, bg=BG)
        self._bgm_list_frame.pack(fill="x", pady=(6, 0))
        self._build_bgm_list()

        # 音量スライダー
        vol_row = tk.Frame(f, bg=BG)
        vol_row.pack(fill="x", pady=(8, 2))
        self._lbl(vol_row, "BGM音量:", fg=FG2).pack(side="left")
        ttk.Scale(vol_row, from_=0.0, to=1.0,
                  variable=self.bgm_vol, orient="horizontal",
                  length=160, command=self._upd_bgm_vol
                  ).pack(side="left", padx=8)
        self._bgm_vol_lbl = self._lbl(vol_row, "30%", fg=FG2)
        self._bgm_vol_lbl.pack(side="left")

    def _build_bgm_list(self):
        for w in self._bgm_list_frame.winfo_children():
            w.destroy()

        bgm_dir = _DIR / "bgm"
        bgm_dir.mkdir(exist_ok=True)
        exts = {".mp3", ".m4a", ".wav", ".aac", ".ogg"}
        files = sorted([p for p in bgm_dir.iterdir()
                        if p.suffix.lower() in exts])

        # なし
        none_row = tk.Frame(self._bgm_list_frame, bg=BG3)
        none_row.pack(fill="x", pady=(0, 2))
        tk.Radiobutton(none_row, text="  なし  （元動画の音声のみ）",
                       variable=self.bgm_var, value="",
                       font=(FONT, 10), bg=BG3, fg=FG,
                       selectcolor=ACCENT, activebackground=BG3
                       ).pack(side="left", padx=8, pady=6)

        if files:
            for bf in files:
                row = tk.Frame(self._bgm_list_frame, bg=BG3)
                row.pack(fill="x", pady=(0, 2))
                tk.Radiobutton(row, text=f"  🎵  {bf.stem}",
                               variable=self.bgm_var, value=str(bf),
                               font=(FONT, 10), bg=BG3, fg=FG,
                               selectcolor=ACCENT, activebackground=BG3
                               ).pack(side="left", padx=8, pady=6)
        else:
            self._lbl(self._bgm_list_frame,
                      "bgm フォルダにMP3・M4A・WAVを追加すると選択できます",
                      size=8, fg=FG3).pack(anchor="w", pady=(4, 2))

    def _refresh_bgm(self):
        self._build_bgm_list()

    def _open_bgm_folder(self):
        import subprocess
        bgm_dir = _DIR / "bgm"
        bgm_dir.mkdir(exist_ok=True)
        subprocess.Popen(["explorer", str(bgm_dir)])

    def _upd_bgm_vol(self, _=None):
        self._bgm_vol_lbl.config(text=f"{int(self.bgm_vol.get() * 100)}%")

    def _sec_output(self):
        f = self._frame()
        self._lbl(f, "📂  出力先フォルダ", bold=True).pack(anchor="w")
        row = tk.Frame(f, bg=BG)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(row, textvariable=self.output_dir,
                 font=(FONT, 9), bg=BG3, fg=FG2,
                 anchor="w", padx=8
                 ).pack(side="left", fill="x", expand=True, ipady=7)
        tk.Button(row, text="変更", font=(FONT, 9),
                  bg=BG3, fg=FG, relief="flat",
                  cursor="hand2", padx=14, pady=7,
                  command=self._browse_output
                  ).pack(side="right", padx=(6, 0))

    def _sec_action(self):
        f = self._frame()

        row = tk.Frame(f, bg=BG)
        row.pack(fill="x", pady=(4, 0))

        tk.Button(row, text="👁  プレビュー",
                  font=(FONT, 10), bg=BG3, fg=FG,
                  relief="flat", cursor="hand2",
                  pady=12, command=self._do_preview
                  ).pack(side="left", fill="x", expand=True)

        tk.Frame(row, bg=BG, width=8).pack(side="left")

        self.proc_btn = tk.Button(
            row, text="▶  合成開始",
            font=(FONT, 11, "bold"), bg=ACCENT, fg=FG,
            relief="flat", cursor="hand2",
            pady=12, command=self._start_process)
        self.proc_btn.pack(side="left", fill="x", expand=True)

        self.progress = ttk.Progressbar(f, mode="indeterminate")
        self.progress.pack(fill="x", pady=(10, 0))

        self.status_var = tk.StringVar(value="")
        tk.Label(f, textvariable=self.status_var,
                 font=(FONT, 9), bg=BG, fg=FG2,
                 anchor="w").pack(fill="x", pady=(4, 16))

    # ── イベント ──────────────────────────────────────────────

    def _browse_video(self, _=None):
        p = filedialog.askopenfilename(
            title="動画ファイルを選択",
            filetypes=[("動画ファイル", "*.mp4 *.mov *.m4v"),
                       ("すべて", "*.*")])
        if p:
            self._set_video(p)

    def _on_drop(self, event):
        raw = event.data.strip()
        if raw.startswith("{") and raw.endswith("}"):
            raw = raw[1:-1]
        if raw:
            self._set_video(raw)

    def _set_video(self, path: str):
        self.video_path.set(path)
        self._dz_icon.config(text="✅", fg="#44cc88")
        self._dz_txt.config(text=Path(path).name, fg=FG)

    def _browse_output(self):
        p = filedialog.askdirectory(title="出力先フォルダを選択")
        if p:
            self.output_dir.set(p)

    def _upd_opacity(self, _=None):
        self._op_lbl.config(text=f"{int(self.opacity_var.get() * 100)}%")

    def _get_usernames(self) -> list[str]:
        raw = self.mentions_box.get("1.0", "end").strip()
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        return [l if l.startswith("@") else f"@{l}" for l in lines]

    def _validate(self) -> bool:
        if not self.video_path.get():
            messagebox.showwarning("入力エラー", "動画ファイルを選択してください。")
            return False
        if not self._get_usernames():
            messagebox.showwarning("入力エラー", "@メンションを入力してください。")
            return False
        if not self.message_var.get().strip():
            messagebox.showwarning("入力エラー", "メッセージを入力してください。")
            return False
        return True

    # ── プレビュー ────────────────────────────────────────────

    def _do_preview(self):
        if not self.video_path.get():
            messagebox.showwarning("確認", "先に動画ファイルを選択してください。")
            return
        if not _HAS_PIL:
            messagebox.showinfo("確認", "Pillowが必要です: pip install Pillow")
            return

        try:
            from moviepy.editor import VideoFileClip
            clip = VideoFileClip(self.video_path.get())
            t = min(1.0, clip.duration / 2)
            frame = clip.get_frame(t)
            clip.close()
        except Exception as e:
            messagebox.showerror("エラー", f"動画読み込みエラー:\n{e}")
            return

        try:
            from overlay_core import create_overlay, find_font
            ov = create_overlay(
                frame.shape[1], frame.shape[0],
                self._get_usernames() or ["@ユーザー名"],
                self.message_var.get() or "メッセージ",
                url=self.url_var.get().strip(),
                font_path=find_font(),
                position=self.position_var.get(),
                bg_opacity=self.opacity_var.get(),
            )
        except Exception as e:
            messagebox.showerror("エラー", f"オーバーレイエラー:\n{e}")
            return

        # 合成してウィンドウ表示
        base = Image.fromarray(frame).convert("RGBA")
        merged = Image.alpha_composite(base, Image.fromarray(ov, "RGBA")).convert("RGB")

        MAX = 360
        w, h = merged.size
        scale = min(MAX / w, (MAX * 16 / 9) / h)
        disp = merged.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

        win = tk.Toplevel(self.root)
        win.title("プレビュー")
        win.configure(bg=BG)
        win.lift()

        photo = ImageTk.PhotoImage(disp)
        tk.Label(win, image=photo, bg=BG).pack(padx=10, pady=10)
        win._photo = photo  # GC防止

        tk.Button(win, text="閉じる", font=(FONT, 10),
                  bg=BG3, fg=FG, relief="flat",
                  padx=20, pady=8, command=win.destroy
                  ).pack(pady=(0, 10))

    # ── 動画処理 ──────────────────────────────────────────────

    def _start_process(self):
        if not self._validate():
            return

        src = Path(self.video_path.get())
        output = str(
            Path(self.output_dir.get()) / (src.stem + "_overlay" + src.suffix))

        self.proc_btn.config(state="disabled")
        self.progress.start(12)
        self.status_var.set("⏳ 処理中... しばらくお待ちください")

        def _run():
            try:
                from tiktok_overlay import process_video
                process_video(
                    input_path=self.video_path.get(),
                    output_path=output,
                    usernames=self._get_usernames(),
                    message=self.message_var.get(),
                    url=self.url_var.get().strip(),
                    position=self.position_var.get(),
                    bg_opacity=self.opacity_var.get(),
                    bgm_path=self.bgm_var.get() or None,
                    bgm_volume=self.bgm_vol.get(),
                )
                self.root.after(0, self._on_done, output)
            except Exception as e:
                self.root.after(0, self._on_error,
                                traceback.format_exc())

        threading.Thread(target=_run, daemon=True).start()

    def _on_done(self, output: str):
        self.progress.stop()
        self.proc_btn.config(state="normal")
        self.status_var.set(f"✅ 完了: {Path(output).name}")
        if messagebox.askyesno(
                "完了 🎉",
                f"動画が作成されました！\n\n{output}\n\n出力フォルダを開きますか？"):
            import subprocess
            subprocess.Popen(["explorer", str(Path(output).parent)])

    def _on_error(self, msg: str):
        self.progress.stop()
        self.proc_btn.config(state="normal")
        self.status_var.set("❌ エラーが発生しました")
        messagebox.showerror("エラー",
                             f"処理中にエラーが発生しました:\n\n{msg[:500]}")


# ── 起動 ────────────────────────────────────────────────────

def main():
    try:
        if _HAS_DND:
            root = TkinterDnD.Tk()
        else:
            root = tk.Tk()

        App(root)
        root.mainloop()

    except Exception:
        # 起動失敗時はエラーダイアログを表示
        err = traceback.format_exc()
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror("起動エラー", err[:800])
            r.destroy()
        except Exception:
            print(err)


if __name__ == "__main__":
    main()
