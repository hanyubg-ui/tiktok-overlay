#!/usr/bin/env python3
"""
TikTok Story Text Overlay Tool
================================
Pattern A: single-file CLI
  python tiktok_overlay.py input.mp4 "@userA" "たくさんのギフトありがとう！"

Pattern B: folder watch mode
  python tiktok_overlay.py --watch --config config.json

Run `python tiktok_overlay.py --help` for all options.
"""

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip

from overlay_core import create_overlay, find_font


# ---------------------------------------------------------------------------
# Video processing
# ---------------------------------------------------------------------------

def process_video(
    input_path: str | Path,
    output_path: str | Path,
    usernames: list[str],
    message: str,
    url: str = "",
    position: str = "top",
    bg_opacity: float = 0.65,
    font_path: str | None = None,
    bgm_path: str | None = None,
    bgm_volume: float = 0.30,
) -> None:
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[処理中] {input_path.name}")

    if font_path is None:
        font_path = find_font()
        if font_path:
            print(f"  フォント: {font_path}")
        else:
            print("  警告: 日本語フォントが見つかりません。英数字のみ正常表示されます。")

    clip = VideoFileClip(str(input_path))
    w, h = clip.size
    print(f"  解像度: {w}x{h}, 長さ: {clip.duration:.1f}秒")

    # Build RGBA overlay (static image)
    overlay_arr = create_overlay(
        width=w,
        height=h,
        usernames=usernames,
        message=message,
        url=url,
        font_path=font_path,
        position=position,
        bg_opacity=bg_opacity,
    )

    # Separate RGB and alpha mask
    overlay_rgb = overlay_arr[:, :, :3]
    overlay_alpha = overlay_arr[:, :, 3] / 255.0  # 0.0–1.0

    # Apply overlay per-frame via fl_image
    def apply_overlay(frame: np.ndarray) -> np.ndarray:
        """Alpha-composite the static overlay onto each video frame."""
        frame_f = frame.astype(np.float32)
        overlay_f = overlay_rgb.astype(np.float32)
        alpha = overlay_alpha[:, :, np.newaxis]
        composited = frame_f * (1 - alpha) + overlay_f * alpha
        return composited.clip(0, 255).astype(np.uint8)

    final_clip = clip.fl_image(apply_overlay)

    # BGM合成
    if bgm_path and Path(bgm_path).exists():
        from moviepy.editor import AudioFileClip, CompositeAudioClip, concatenate_audioclips
        bgm = AudioFileClip(str(bgm_path))
        if bgm.duration < clip.duration:
            n = int(clip.duration / bgm.duration) + 1
            bgm = concatenate_audioclips([bgm] * n).subclip(0, clip.duration)
        else:
            bgm = bgm.subclip(0, clip.duration)
        bgm = bgm.volumex(bgm_volume)
        if clip.audio is not None:
            final_clip = final_clip.set_audio(
                CompositeAudioClip([clip.audio, bgm]))
        else:
            final_clip = final_clip.set_audio(bgm)
        print(f"  BGM: {Path(bgm_path).name} (音量 {int(bgm_volume*100)}%)")

    print(f"  書き出し先: {output_path}")
    final_clip.write_videofile(
        str(output_path),
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=str(output_path.parent / "_temp_audio.m4a"),
        remove_temp=True,
        fps=clip.fps,
        preset="fast",
        ffmpeg_params=["-crf", "23"],
        logger=None,
    )

    clip.close()
    final_clip.close()
    print(f"  完了: {output_path.name}\n")


# ---------------------------------------------------------------------------
# Pattern A: CLI (single file)
# ---------------------------------------------------------------------------

def run_cli(args: argparse.Namespace) -> None:
    usernames = [u.strip() for u in args.usernames]
    # Ensure @ prefix
    usernames = [u if u.startswith("@") else f"@{u}" for u in usernames]

    output = args.output
    if output is None:
        p = Path(args.input)
        output = str(p.parent / f"{p.stem}_overlay{p.suffix}")

    process_video(
        input_path=args.input,
        output_path=output,
        usernames=usernames,
        message=args.message,
        position=args.position,
        bg_opacity=args.opacity,
        font_path=args.font,
    )


# ---------------------------------------------------------------------------
# Pattern B: Folder watch mode
# ---------------------------------------------------------------------------

def load_config(config_path: str) -> dict:
    with open(config_path, encoding="utf-8") as f:
        return json.load(f)


def run_watch(args: argparse.Namespace) -> None:
    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
    except ImportError:
        print("エラー: watchdog がインストールされていません。")
        print("  pip install watchdog")
        sys.exit(1)

    config_path = args.config or "config.json"
    if not Path(config_path).exists():
        print(f"エラー: 設定ファイルが見つかりません: {config_path}")
        print("  config.json のサンプルは同梱の config.json を参照してください。")
        sys.exit(1)

    config = load_config(config_path)
    input_dir = Path(config.get("input_dir", "input_videos"))
    output_dir = Path(config.get("output_dir", "output_videos"))
    usernames = config.get("usernames", [])
    message = config.get("message", "ギフトありがとう！")
    position = config.get("position", "top")
    bg_opacity = config.get("bg_opacity", 0.65)
    font_path = config.get("font_path", None)
    extensions = {".mp4", ".mov", ".m4v"}

    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"監視中: {input_dir.resolve()}")
    print(f"出力先: {output_dir.resolve()}")
    print(f"ユーザー名: {usernames}")
    print(f"メッセージ: {message}")
    print("Ctrl+C で終了\n")

    class VideoHandler(FileSystemEventHandler):
        def on_created(self, event):
            if event.is_directory:
                return
            src = Path(event.src_path)
            if src.suffix.lower() not in extensions:
                return
            # Brief wait to ensure file is fully written
            time.sleep(1.5)
            out = output_dir / src.name
            try:
                process_video(
                    input_path=src,
                    output_path=out,
                    usernames=usernames,
                    message=message,
                    position=position,
                    bg_opacity=bg_opacity,
                    font_path=font_path,
                )
            except Exception as e:
                print(f"  エラー ({src.name}): {e}")

    observer = Observer()
    observer.schedule(VideoHandler(), str(input_dir), recursive=False)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tiktok_overlay",
        description="TikTokストーリー用 テキスト自動合成ツール",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # Pattern A: 単発実行
  python tiktok_overlay.py input.mp4 "@userA" "ギフトありがとう！"
  python tiktok_overlay.py input.mp4 "@userA" "@userB" "たくさんのギフトありがとう！" -o output.mp4 --position center

  # Pattern B: フォルダ監視
  python tiktok_overlay.py --watch
  python tiktok_overlay.py --watch --config my_config.json
        """,
    )

    # Watch mode flag
    parser.add_argument("--watch", action="store_true", help="フォルダ監視モード (Pattern B)")
    parser.add_argument("--config", metavar="FILE", help="設定ファイルパス (--watch 時に使用, デフォルト: config.json)")

    # Single-file mode args
    parser.add_argument("input", nargs="?", metavar="INPUT_VIDEO", help="入力動画ファイル")
    parser.add_argument("usernames", nargs="*", metavar="USERNAME", help="メンションするユーザー名（@付き）")
    parser.add_argument("message", nargs="?", metavar="MESSAGE", help="お礼メッセージ")
    parser.add_argument("-o", "--output", metavar="FILE", help="出力ファイルパス (省略時は INPUT_overlay.mp4)")
    parser.add_argument(
        "--position",
        choices=["top", "center", "bottom"],
        default="top",
        help="テキスト表示位置 (デフォルト: top)",
    )
    parser.add_argument(
        "--opacity",
        type=float,
        default=0.65,
        metavar="0.0-1.0",
        help="背景帯の透明度 (デフォルト: 0.65)",
    )
    parser.add_argument("--font", metavar="PATH", help="フォントファイルパス (.ttf/.ttc, 省略時は自動検出)")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.watch:
        run_watch(args)
    else:
        # Validate Pattern A required args
        if not args.input:
            parser.error("単発実行には INPUT_VIDEO が必要です。または --watch を使用してください。")
        if not args.usernames:
            parser.error("ユーザー名を1つ以上指定してください。最後の引数はメッセージです。")

        # If only one positional after input: treat as message with no username
        # Convention: last "username" arg that doesn't start with @ is actually the message
        all_positional = args.usernames
        if args.message:
            # message parsed separately (shouldn't happen with nargs=*)
            usernames = all_positional
            message = args.message
        else:
            # Last positional = message, rest = usernames
            if len(all_positional) < 2:
                parser.error("ユーザー名とメッセージの両方を指定してください。")
            usernames = all_positional[:-1]
            message = all_positional[-1]

        args.usernames = usernames
        args.message = message
        run_cli(args)


if __name__ == "__main__":
    main()
