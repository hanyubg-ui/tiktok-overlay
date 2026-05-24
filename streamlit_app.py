"""
TikTok テキスト合成ツール — Streamlit web版
ローカル:  streamlit run streamlit_app.py
クラウド:  Streamlit Community Cloud にデプロイ
"""

import sys
import tempfile
import os
from pathlib import Path
import streamlit as st

_DIR = Path(__file__).parent
sys.path.insert(0, str(_DIR))

# ─── ページ設定 ────────────────────────────────────────────
st.set_page_config(
    page_title="TikTok テキスト合成",
    page_icon="🎬",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
/* ダークテーマ */
[data-testid="stAppViewContainer"] { background: #111; }
[data-testid="stHeader"] { background: #111; }
section[data-testid="stSidebar"] { background: #1a1a1a; }
.block-container { padding-top: 1.5rem; max-width: 620px; }
h1, h2, h3, label, p, span { color: #fff !important; }
.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    background: #2d2d2d; color: #fff; border: none;
}
.stSelectbox > div > div { background: #2d2d2d; color: #fff; }
div[data-testid="stRadio"] label { color: #fff !important; }
.preset-btn {
    background: #2d2d2d; border: none; border-radius: 8px;
    color: #fff; padding: 10px 14px; margin: 3px 0;
    width: 100%; text-align: left; cursor: pointer; font-size: 14px;
}
.preset-btn:hover { background: #3d3d3d; }
.stButton > button {
    border-radius: 10px; font-weight: bold;
}
</style>
""", unsafe_allow_html=True)

# ─── プリセット ────────────────────────────────────────────
_PRESETS = {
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

# ─── タイトル ──────────────────────────────────────────────
st.markdown("## 🎬 TikTok テキスト合成ツール")
st.caption("ギフトのお礼メンション動画を自動生成")
st.divider()

# ─── 動画アップロード ──────────────────────────────────────
st.markdown("### 📹 元動画ファイル")
video_file = st.file_uploader(
    "動画をアップロード",
    type=["mp4", "mov", "m4v"],
    label_visibility="collapsed",
)
if video_file:
    st.success(f"✅ {video_file.name}")

st.divider()

# ─── @メンション ───────────────────────────────────────────
st.markdown("### 👤 @メンション（1行に1人）")
mentions_text = st.text_area(
    "メンション",
    value="@ミスターyakiniku",
    height=120,
    placeholder="@userA\n@userB",
    label_visibility="collapsed",
)

st.divider()

# ─── メッセージ ────────────────────────────────────────────
st.markdown("### 💬 お礼メッセージ")

# カテゴリタブ
cat = st.radio("カテゴリ", list(_PRESETS.keys()),
               horizontal=True, label_visibility="collapsed")

# プリセット選択
if "message" not in st.session_state:
    st.session_state.message = _PRESETS["短文"][0]

st.markdown("**プリセットを選択：**")
for i, text in enumerate(_PRESETS[cat]):
    col1, col2 = st.columns([1, 12])
    with col1:
        st.markdown(
            f"<div style='background:#fe2c55;color:#fff;border-radius:4px;"
            f"text-align:center;padding:4px 6px;font-weight:bold;margin-top:4px'>"
            f"{i+1}</div>",
            unsafe_allow_html=True,
        )
    with col2:
        if st.button(text, key=f"preset_{cat}_{i}", use_container_width=True):
            st.session_state.message = text
            st.session_state.msg_input = text

message = st.text_input(
    "メッセージ（直接編集可）",
    value=st.session_state.message,
    key="msg_input",
)
st.session_state.message = message

st.divider()

# ─── URL ──────────────────────────────────────────────────
st.markdown("### 🔗 URL（任意）")
url = st.text_input("URL", value="", placeholder="https://tiktok.com/@yourname",
                    label_visibility="collapsed")

st.divider()

# ─── BGM ──────────────────────────────────────────────────
st.markdown("### 🎵 BGM（任意）")
bgm_file = st.file_uploader(
    "BGMファイルをアップロード（MP3/M4A/WAV）",
    type=["mp3", "m4a", "wav", "aac"],
    label_visibility="collapsed",
)
bgm_volume = st.slider("BGM音量", 0, 100, 30, format="%d%%") / 100.0

st.divider()

# ─── 設定 ──────────────────────────────────────────────────
st.markdown("### ⚙️ 表示設定")
col_pos, col_op = st.columns(2)
with col_pos:
    position = st.radio(
        "テキスト位置",
        ["上部（推奨）", "中央", "下部"],
        label_visibility="visible",
    )
    pos_map = {"上部（推奨）": "top", "中央": "center", "下部": "bottom"}
    position_val = pos_map[position]

with col_op:
    opacity = st.slider("背景の不透明度", 20, 90, 65, format="%d%%") / 100.0

st.divider()

# ─── 処理ボタン ────────────────────────────────────────────
col_prev, col_proc = st.columns(2)

with col_prev:
    preview_btn = st.button("👁 プレビュー", use_container_width=True)

with col_proc:
    process_btn = st.button("▶ 合成開始", type="primary", use_container_width=True)

# ── ユーザー名パース ────────────────────────────────────
def parse_usernames(text: str) -> list[str]:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return [l if l.startswith("@") else f"@{l}" for l in lines]

# ── プレビュー ─────────────────────────────────────────
if preview_btn:
    if not video_file:
        st.warning("先に動画をアップロードしてください。")
    else:
        try:
            from overlay_core import create_overlay, find_font
            from moviepy.editor import VideoFileClip
            from PIL import Image
            import numpy as np

            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
                tmp.write(video_file.read())
                tmp_path = tmp.name
            video_file.seek(0)

            with st.spinner("プレビュー生成中..."):
                clip = VideoFileClip(tmp_path)
                t = min(1.0, clip.duration / 2)
                frame = clip.get_frame(t)
                clip.close()

                usernames = parse_usernames(mentions_text)
                ov = create_overlay(
                    frame.shape[1], frame.shape[0],
                    usernames or ["@ユーザー名"],
                    message or "メッセージ",
                    url=url.strip(),
                    font_path=find_font(),
                    position=position_val,
                    bg_opacity=opacity,
                )
                base = Image.fromarray(frame).convert("RGBA")
                merged = Image.alpha_composite(
                    base, Image.fromarray(ov, "RGBA")).convert("RGB")
                # 縦長を縦長のまま表示（最大幅360）
                w, h = merged.size
                scale = 360 / w
                disp = merged.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

            os.unlink(tmp_path)
            st.image(disp, caption="プレビュー", use_container_width=False)

        except Exception as e:
            st.error(f"エラー: {e}")

# ── 合成処理 ───────────────────────────────────────────
if process_btn:
    if not video_file:
        st.warning("先に動画をアップロードしてください。")
    elif not parse_usernames(mentions_text):
        st.warning("@メンションを入力してください。")
    elif not message.strip():
        st.warning("メッセージを入力してください。")
    else:
        try:
            from tiktok_overlay import process_video

            with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_in:
                tmp_in.write(video_file.read())
                in_path = tmp_in.name
            video_file.seek(0)

            out_path = in_path.replace(".mp4", "_overlay.mp4")

            bgm_path = None
            if bgm_file:
                ext = Path(bgm_file.name).suffix
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp_bgm:
                    tmp_bgm.write(bgm_file.read())
                    bgm_path = tmp_bgm.name

            with st.spinner("動画を合成中... しばらくお待ちください"):
                process_video(
                    input_path=in_path,
                    output_path=out_path,
                    usernames=parse_usernames(mentions_text),
                    message=message,
                    url=url.strip(),
                    position=position_val,
                    bg_opacity=opacity,
                    bgm_path=bgm_path,
                    bgm_volume=bgm_volume,
                )

            with open(out_path, "rb") as f:
                video_bytes = f.read()

            os.unlink(in_path)
            os.unlink(out_path)
            if bgm_path:
                os.unlink(bgm_path)

            st.success("✅ 完了！")
            st.download_button(
                label="⬇️ 動画をダウンロード",
                data=video_bytes,
                file_name=f"{Path(video_file.name).stem}_overlay.mp4",
                mime="video/mp4",
                use_container_width=True,
            )

        except Exception as e:
            st.error(f"エラー: {e}")
