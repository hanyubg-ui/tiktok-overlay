"""
TikTok overlay engine — redesigned for high visual quality.
Layout: pink pill badges (@mentions) + gradient card + message + URL.
"""

import os
import platform
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ---------------------------------------------------------------------------
# Font detection
# ---------------------------------------------------------------------------

def find_font() -> str | None:
    """Bold CJK font, falling back to regular."""
    system = platform.system()
    bold = {
        "Windows": [
            "C:/Windows/Fonts/YuGothB.ttc",
            "C:/Windows/Fonts/meiryob.ttc",
            "C:/Windows/Fonts/YuGothM.ttc",
            "C:/Windows/Fonts/meiryo.ttc",
            "C:/Windows/Fonts/msgothic.ttc",
        ],
        "Darwin": [
            "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
            "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
        ],
        "Linux": [
            "/usr/share/fonts/opentype/noto/NotoSansCJKjp-Bold.otf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ],
    }
    for p in bold.get(system, []):
        if os.path.exists(p):
            return p

    # Linux: fc-list でシステムの日本語フォントを検索
    if system == "Linux":
        try:
            import subprocess, glob as _glob
            r = subprocess.run(
                ["fc-list", ":lang=ja", "--format=%{file}\n"],
                capture_output=True, text=True, timeout=5,
            )
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    f = line.strip()
                    if f and os.path.exists(f):
                        return f
        except Exception:
            pass
        # グロブで広範囲に探す
        import glob as _glob
        for pat in [
            "/usr/share/fonts/**/*CJK*Bold*.ttc",
            "/usr/share/fonts/**/*CJK*Bold*.otf",
            "/usr/share/fonts/**/*Noto*Bold*.ttf",
            "/usr/share/fonts/**/*.ttc",
            "/usr/share/fonts/**/*.otf",
        ]:
            hits = _glob.glob(pat, recursive=True)
            if hits:
                return hits[0]

    # リポジトリ内 fonts/ フォルダ（バンドルフォント）
    local = Path(__file__).parent / "fonts"
    for ttf in sorted(local.glob("*.tt[fc]")):
        return str(ttf)
    return None


def find_emoji_font() -> str | None:
    system = platform.system()
    cands = {
        "Windows": ["C:/Windows/Fonts/seguiemj.ttf"],
        "Darwin":  ["/System/Library/Fonts/Apple Color Emoji.ttc"],
        "Linux":   ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"],
    }
    for p in cands.get(system, []):
        if os.path.exists(p):
            return p
    return None


# ---------------------------------------------------------------------------
# Emoji helpers
# ---------------------------------------------------------------------------

def _is_emoji(ch: str) -> bool:
    cp = ord(ch)
    return (0x1F300 <= cp <= 0x1FFFF or 0x2600 <= cp <= 0x27BF
            or 0xFE00 <= cp <= 0xFE0F or 0x1F1E0 <= cp <= 0x1F1FF
            or cp == 0x200D)


def _split_runs(text: str) -> list[tuple[bool, str]]:
    if not text:
        return []
    runs: list[tuple[bool, str]] = []
    cur_e = _is_emoji(text[0])
    buf = text[0]
    for ch in text[1:]:
        e = _is_emoji(ch)
        if e == cur_e:
            buf += ch
        else:
            runs.append((cur_e, buf))
            buf, cur_e = ch, e
    runs.append((cur_e, buf))
    return runs


# ---------------------------------------------------------------------------
# Font loading
# ---------------------------------------------------------------------------

def _load_font(path: str | None, size: int) -> ImageFont.FreeTypeFont:
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------

def _measure(draw: ImageDraw.ImageDraw, text: str,
             mf: ImageFont.FreeTypeFont,
             ef: ImageFont.FreeTypeFont | None) -> int:
    w = 0
    for is_em, run in _split_runs(text):
        font = ef if (is_em and ef) else mf
        bbox = draw.textbbox((0, 0), run, font=font)
        w += bbox[2] - bbox[0]
    return w


def _line_height(draw: ImageDraw.ImageDraw,
                 font: ImageFont.FreeTypeFont) -> int:
    bbox = draw.textbbox((0, 0), "あAg", font=font)
    return bbox[3] - bbox[1]


def _fit_size(path: str | None, emoji_path: str | None,
              size: int, sample: str, max_w: int) -> int:
    dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    while size > 10:
        mf = _load_font(path, size)
        ef = _load_font(emoji_path, size) if emoji_path else None
        if _measure(dummy, sample, mf, ef) <= max_w:
            return size
        size = int(size * 0.92)
    return size


def _wrap_px(draw: ImageDraw.ImageDraw, text: str,
             mf: ImageFont.FreeTypeFont,
             ef: ImageFont.FreeTypeFont | None,
             max_w: int) -> list[str]:
    """
    Wrap text to fit within max_w pixels.
    Handles Japanese (no spaces) by falling back to character-level splitting.
    """
    if not text:
        return [""]

    lines: list[str] = []
    cur = ""

    # Split by spaces if the text contains them; otherwise treat each char as a token
    has_spaces = " " in text
    tokens = text.split(" ") if has_spaces else list(text)
    sep = " " if has_spaces else ""

    for token in tokens:
        candidate = (cur + sep + token).lstrip(sep) if cur else token

        if _measure(draw, candidate, mf, ef) <= max_w:
            cur = candidate
        else:
            # The token itself might be wider than max_w (long Japanese word)
            # — flush current line, then try to break the token char by char
            if cur:
                lines.append(cur)
                cur = ""

            if _measure(draw, token, mf, ef) <= max_w:
                cur = token
            else:
                # Character-level break
                for ch in token:
                    probe = cur + ch
                    if _measure(draw, probe, mf, ef) <= max_w:
                        cur = probe
                    else:
                        if cur:
                            lines.append(cur)
                        cur = ch

    if cur:
        lines.append(cur)

    return lines or [text]


# ---------------------------------------------------------------------------
# Drawing primitives
# ---------------------------------------------------------------------------

def _draw_shadow(img: Image.Image, text: str, xy: tuple,
                 mf: ImageFont.FreeTypeFont,
                 ef: ImageFont.FreeTypeFont | None,
                 blur: int = 6, opacity: int = 180) -> None:
    """Render a blurred drop shadow for the given text onto img."""
    shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    x, y = xy
    for is_em, run in _split_runs(text):
        font = ef if (is_em and ef) else mf
        sd.text((x + blur // 2, y + blur // 2), run,
                font=font, fill=(0, 0, 0, opacity))
        bbox = sd.textbbox((x, y), run, font=font)
        x += bbox[2] - bbox[0]
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(shadow_layer)


def _draw_text(draw: ImageDraw.ImageDraw, xy: tuple, text: str,
               mf: ImageFont.FreeTypeFont,
               ef: ImageFont.FreeTypeFont | None,
               fill=(255, 255, 255, 255)) -> None:
    """Render text with dual-font support."""
    x, y = xy
    for is_em, run in _split_runs(text):
        font = ef if (is_em and ef) else mf
        draw.text((x, y), run, font=font, fill=fill)
        bbox = draw.textbbox((x, y), run, font=font)
        x += bbox[2] - bbox[0]


def _draw_stroked(draw: ImageDraw.ImageDraw, xy: tuple, text: str,
                  mf: ImageFont.FreeTypeFont,
                  ef: ImageFont.FreeTypeFont | None,
                  stroke: int = 2,
                  fill=(255, 255, 255, 255),
                  stroke_fill=(0, 0, 0, 200)) -> None:
    x, y = xy
    for is_em, run in _split_runs(text):
        font = ef if (is_em and ef) else mf
        for dx in range(-stroke, stroke + 1):
            for dy in range(-stroke, stroke + 1):
                if dx or dy:
                    draw.text((x + dx, y + dy), run,
                               font=font, fill=stroke_fill)
        draw.text((x, y), run, font=font, fill=fill)
        bbox = draw.textbbox((x, y), run, font=font)
        x += bbox[2] - bbox[0]


# ---------------------------------------------------------------------------
# Gradient background helper
# ---------------------------------------------------------------------------

def _gradient_rect(width: int, height: int,
                   color_top=(0, 0, 0),
                   color_bot=(20, 20, 30),
                   alpha_top: int = 210,
                   alpha_bot: int = 185) -> Image.Image:
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    for y in range(height):
        t = y / max(height - 1, 1)
        r = int(color_top[0] * (1 - t) + color_bot[0] * t)
        g = int(color_top[1] * (1 - t) + color_bot[1] * t)
        b = int(color_top[2] * (1 - t) + color_bot[2] * t)
        a = int(alpha_top * (1 - t) + alpha_bot * t)
        arr[y, :] = [r, g, b, a]
    return Image.fromarray(arr, "RGBA")


# ---------------------------------------------------------------------------
# Main overlay
# ---------------------------------------------------------------------------

# TikTok accent colors
_PINK       = (254,  44,  85)   # TikTok signature pink
_PINK_DARK  = (180,  20,  55)
_CYAN       = (100, 210, 255)
_CYAN_DARK  = (  0,  80, 140)


def create_overlay(
    width: int,
    height: int,
    usernames: list[str],
    message: str,
    url: str = "",
    font_path: str | None = None,
    position: str = "top",
    bg_opacity: float = 0.65,
) -> np.ndarray:
    """
    High-quality TikTok-style overlay.
    • @mentions  → pink rounded pill badges
    • message    → large bold white text with drop shadow
    • url        → cyan smaller text
    All on a gradient semi-transparent dark background card.
    """
    if font_path is None:
        font_path = find_font()
    emoji_path = find_emoji_font()

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw    = ImageDraw.Draw(overlay)

    n      = len(usernames)
    max_w  = int(width * 0.88)

    # ── font sizes (bold, bigger than before) ────────────────
    if n == 1:
        m_base = max(36, int(height * 0.072))
    elif n <= 3:
        m_base = max(30, int(height * 0.058))
    elif n <= 6:
        m_base = max(24, int(height * 0.046))
    else:
        m_base = max(20, int(height * 0.036))

    msg_base = max(26, int(height * 0.050))
    url_base = max(16, int(height * 0.030))

    longest  = max(usernames, key=len) if usernames else "@"
    badge_inner_w = int(max_w * 0.82)   # text area inside badge
    m_size   = _fit_size(font_path, emoji_path, m_base, longest, badge_inner_w)

    # メッセージは「1行に収まる目安の文字数」でサイズを決定し、残りは折り返す
    # 長文全体を1行に収めようとしてフォントが縮小するのを防ぐ
    msg_sample = message[:16] if len(message) > 16 else message
    msg_size = _fit_size(font_path, emoji_path, msg_base, msg_sample, max_w)

    url_size = _fit_size(font_path, None, url_base, url, max_w) if url else url_base

    m_font   = _load_font(font_path,  m_size)
    em_m     = _load_font(emoji_path, m_size)   if emoji_path else None
    msg_font = _load_font(font_path,  msg_size)
    em_msg   = _load_font(emoji_path, msg_size) if emoji_path else None
    url_font = _load_font(font_path,  url_size)

    lh_m   = _line_height(draw, m_font)
    lh_msg = _line_height(draw, msg_font)
    lh_url = _line_height(draw, url_font)

    msg_lines = _wrap_px(draw, message, msg_font, em_msg, max_w)
    url_lines = _wrap_px(draw, url, url_font, None, max_w) if url.strip() else []

    # ── layout metrics ────────────────────────────────────────
    pad_v          = max(18, int(height * 0.028))
    pad_h          = max(24, int(width  * 0.045))
    badge_pad_h    = max(20, int(width  * 0.038))
    badge_pad_v    = max(10, int(height * 0.012))
    badge_gap      = max( 8, int(height * 0.010))
    gap_after_m    = max(16, int(height * 0.022))
    gap_line       = max( 5, int(height * 0.009))
    gap_url        = max( 8, int(height * 0.012))

    # badge sizes
    badge_h  = lh_m + badge_pad_v * 2
    badge_ws = [min(_measure(draw, u, m_font, em_m) + badge_pad_h * 2,
                    max_w + badge_pad_h * 2)
                for u in usernames]

    total_badges_h = n * badge_h + max(0, n - 1) * badge_gap
    total_msg_h    = (len(msg_lines) * lh_msg
                      + max(0, len(msg_lines) - 1) * gap_line)
    total_url_h    = ((gap_url + len(url_lines) * lh_url
                       + max(0, len(url_lines) - 1) * gap_line)
                      if url_lines else 0)

    card_h = pad_v + total_badges_h + gap_after_m + total_msg_h + total_url_h + pad_v
    card_w = width

    # ── card y position ───────────────────────────────────────
    if position == "top":
        card_y = int(height * 0.048)
    elif position == "center":
        card_y = (height - card_h) // 2
    else:
        card_y = int(height * 0.70)
    card_y = max(0, min(card_y, height - card_h))

    # ── draw gradient card ────────────────────────────────────
    alpha_top = int(255 * min(bg_opacity + 0.10, 1.0))
    alpha_bot = int(255 * max(bg_opacity - 0.05, 0.0))
    grad = _gradient_rect(card_w, card_h,
                          color_top=(0, 0, 0),
                          color_bot=(10, 10, 20),
                          alpha_top=alpha_top,
                          alpha_bot=alpha_bot)
    overlay.alpha_composite(grad, dest=(0, card_y))

    # ── draw @mention pill badges ─────────────────────────────
    cy = card_y + pad_v
    draw2 = ImageDraw.Draw(overlay)   # draw on overlay directly

    for username, bw in zip(usernames, badge_ws):
        uw = _measure(draw, username, m_font, em_m)
        ux = (width - uw) // 2
        uy = cy + badge_pad_v

        # drop shadow
        text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        _draw_shadow(text_layer, username, (ux, uy), m_font, em_m,
                     blur=6, opacity=180)
        overlay.alpha_composite(text_layer)

        # white text
        draw2 = ImageDraw.Draw(overlay)
        _draw_text(draw2, (ux, uy), username, m_font, em_m,
                   fill=(255, 255, 255, 255))

        cy += badge_h + badge_gap

    cy -= badge_gap
    cy += gap_after_m

    # ── draw message lines ────────────────────────────────────
    for i, line in enumerate(msg_lines):
        lw = _measure(draw, line, msg_font, em_msg)
        lx = (width - lw) // 2

        # drop shadow
        text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        _draw_shadow(text_layer, line, (lx, cy), msg_font, em_msg,
                     blur=8, opacity=200)
        overlay.alpha_composite(text_layer)

        draw2 = ImageDraw.Draw(overlay)
        _draw_stroked(draw2, (lx, cy), line, msg_font, em_msg,
                      stroke=max(1, msg_size // 22),
                      fill=(255, 255, 255, 255),
                      stroke_fill=(0, 0, 0, 160))
        cy += lh_msg + (gap_line if i < len(msg_lines) - 1 else 0)

    # ── draw URL lines ────────────────────────────────────────
    if url_lines:
        cy += gap_url
        for i, line in enumerate(url_lines):
            lw = _measure(draw, line, url_font, None)
            lx = (width - lw) // 2

            text_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            _draw_shadow(text_layer, line, (lx, cy), url_font, None,
                         blur=4, opacity=150)
            overlay.alpha_composite(text_layer)

            draw2 = ImageDraw.Draw(overlay)
            _draw_stroked(draw2, (lx, cy), line, url_font, None,
                          stroke=1,
                          fill=_CYAN + (255,),
                          stroke_fill=_CYAN_DARK + (180,))
            cy += lh_url + (gap_line if i < len(url_lines) - 1 else 0)

    return np.array(overlay)
