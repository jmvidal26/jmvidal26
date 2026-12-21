from __future__ import annotations

import argparse
import base64
import html
import math
import random
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

USERNAME = "jmvidal26"
OUTPUT_PATH = Path("assets/jesvid-ascii.svg")

# Resolución Ultra-HD del retrato ASCII (140 x 86 = 12,040 caracteres, proporción ~1:1)
COLS = 140
ROWS = 86
FONT_SIZE = 6.4
ROW_H = 6.2

# Ajustes por defecto para el retrato
DEFAULT_INVERT = False
DEFAULT_CONTRAST = 1.38
DEFAULT_GAMMA = 0.94
DEFAULT_ZOOM = 0.90
DEFAULT_Y_BIAS = -0.04

ASCII_RAMP = " .,:;-~=+*vuxX0#MW8%@$"
MORPH_CHARS = "jesvid#@%*+=-~:"

AVATAR_URL = f"https://github.com/{USERNAME}.png?size=512"

# Garchomp (#445) - Gen 4 BACK sprite (jugador)
GARCHOMP_BACK_URLS = [
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/platinum/back/445.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/diamond-pearl/back/445.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/heartgold-soulsilver/back/445.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/back/445.png",
]

# Swampert (#260) - Gen 3 FRONT sprite (rival)
SWAMPERT_FRONT_URLS = [
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/emerald/260.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/ruby-sapphire/260.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/firered-leafgreen/260.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/260.png",
]

# Paleta PKM (Azul -> Naranja -> Blanco) para el retrato ASCII
PALETTE_STOPS = [
    (26, "#080E1A"),
    (52, "#172F6B"),
    (80, "#1D4ED8"),
    (108, "#2563EB"),
    (132, "#EA580C"),
    (158, "#FF7A00"),
    (184, "#FB923C"),
    (208, "#FDBA74"),
    (232, "#E0F2FE"),
    (256, "#FFFFFF"),
]

# Paletas para las 4 fases de Dragon Claw en pixel art
CLAW_PALETTES = {
    "og": {
        "outline": (6, 56, 52, 255),     # Verde-azul oscuro de contorno
        "outer": (16, 185, 129, 255),    # Aura esmeralda clásica
        "mid": (56, 224, 240, 255),      # Filo cian-turquesa
        "core": (255, 255, 255, 255),    # Núcleo blanco cortante
        "spark": (255, 178, 56, 255),    # Chispas cálidas de impacto
    },
    "pkm": {
        "outline": (15, 23, 42, 255),    # Contorno azul noche
        "outer": (29, 78, 216, 255),     # Aura azul rey
        "mid": (255, 122, 0, 255),       # Filo naranja PKM
        "core": (255, 255, 255, 255),    # Núcleo blanco
        "spark": (56, 189, 248, 255),    # Chispas celestes
    },
}

HP_PALETTES = {
    "classic": ("#22C55E", "#FACC15", "#EF4444"),
    "pkm": ("#38BDF8", "#FFFFFF", "#FF7A00"),
}


def fetch_image(urls: list[str], label: str) -> Image.Image:
    last_err: Exception | None = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "jesvid-pkm-ascii/4.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return Image.open(BytesIO(resp.read()))
        except Exception as exc:
            last_err = exc
    raise RuntimeError(
        f"No se pudo descargar {label}. Pasa el PNG local por CLI (--garchomp / --swampert). Error: {last_err}"
    )


def load_image(local_path: str | None, urls: list[str], label: str, mode: str) -> Image.Image:
    img = Image.open(local_path) if local_path else fetch_image(urls, label)
    return img.convert(mode)


def to_b64_png(img: Image.Image) -> str:
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def encode_sprite_base64(img: Image.Image, target_px: int = 272) -> str:
    """Recorta transparencias, alinea la base abajo y escala nearest-neighbor."""
    rgba = img.convert("RGBA")
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)

    w, h = rgba.size
    side = max(w, h)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(rgba, ((side - w) // 2, side - h))

    if side <= 128:
        factor = max(2, target_px // side)
        canvas = canvas.resize((side * factor, side * factor), Image.Resampling.NEAREST)
    elif side > target_px:
        canvas = canvas.resize((target_px, target_px), Image.Resampling.NEAREST)

    return to_b64_png(canvas)


def build_hall_of_fame_bg(custom_path: str | None) -> str:
    """Genera un fondo pixel-art estilo Hall de la Fama / Sala del Campeón (Platino)."""
    out_w, out_h = 1072, 516

    if custom_path:
        bg = Image.open(custom_path).convert("RGBA")
        # Recorte tipo cover preservando nitidez pixel art
        src_w, src_h = bg.size
        target_ratio = out_w / out_h
        src_ratio = src_w / src_h
        if src_ratio > target_ratio:
            new_w = int(src_h * target_ratio)
            left = (src_w - new_w) // 2
            bg = bg.crop((left, 0, left + new_w, src_h))
        else:
            new_h = int(src_w / target_ratio)
            top = (src_h - new_h) // 2
            bg = bg.crop((0, top, src_w, top + new_h))
        bg = bg.resize((out_w, out_h), Image.Resampling.NEAREST)
        return to_b64_png(bg)

    # Lienzo lógico 4x más pequeño (estilo pantalla DS ampliada 4x)
    w, h = 268, 129
    hy = 50            # Horizonte alineado detrás del pedestal de Swampert
    cx = w // 2
    img = Image.new("RGBA", (w, h), (8, 15, 34, 255))
    px = img.load()

    # 1. Fondo superior abovedado + haces de foco diagonal
    for y in range(hy):
        fy = y / float(hy)
        for x in range(w):
            dx = (x - cx) / 115.0
            dy = (y - 24.0) / 38.0
            arch_d = math.sqrt(dx * dx + dy * dy)
            r = int(8 + 14 * fy)
            g = int(16 + 24 * fy)
            b = int(38 + 48 * fy)

            # Resplandor radial del arco central del Hall de la Fama
            if arch_d < 1.0:
                glow = (1.0 - arch_d) ** 1.7
                r = int(min(255, r + 42 * glow))
                g = int(min(255, g + 88 * glow))
                b = int(min(255, b + 142 * glow))

            # Haces diagonales sutiles
            beam_l = abs((x - 98) + (y - 12) * 0.45)
            beam_r = abs((x - 170) - (y - 12) * 0.45)
            if beam_l < 11 or beam_r < 11:
                r = min(255, r + 14)
                g = min(255, g + 26)
                b = min(255, b + 40)

            px[x, y] = (r, g, b, 255)

    # 2. Piso de mármol ajedrezado en perspectiva (Sala del Campeón / Platino)
    for y in range(hy, h):
        v = (y - hy) / float(h - hy)
        z = 1.0 / (v + 0.14)
        for x in range(w):
            u = (x - cx) * z * 0.105
            tile_x = math.floor(u)
            tile_z = math.floor(z * 1.15)
            is_light = (tile_x + tile_z) % 2 == 0

            # Reflejo central del foco
            center_glow = max(0.0, 1.0 - abs(x - cx) / 118.0) ** 1.6
            dist_fade = 0.38 + 0.62 * v

            if is_light:
                r = int((34 + 30 * center_glow) * dist_fade)
                g = int((64 + 48 * center_glow) * dist_fade)
                b = int((114 + 62 * center_glow) * dist_fade)
            else:
                r = int((12 + 12 * center_glow) * dist_fade)
                g = int((26 + 20 * center_glow) * dist_fade)
                b = int((56 + 32 * center_glow) * dist_fade)

            # Líneas sutiles de juntas de mármol
            frac_u = u - tile_x
            frac_z = (z * 1.15) - tile_z
            if frac_u < 0.04 or frac_z < 0.05:
                r = max(0, r - 10)
                g = max(0, g - 16)
                b = max(0, b - 24)

            # Franjas ceremoniales naranja-blanco cerca de los lados
            if 3.25 < abs(u) < 3.45:
                r, g, b = 210, 108, 22
            elif 3.45 <= abs(u) < 3.55:
                r, g, b = 218, 232, 248

            px[x, y] = (min(255, r), min(255, g), min(255, b), 255)

    draw = ImageDraw.Draw(img)

    # 3. Arco luminoso superior del Hall de la Fama
    draw.arc([78, 4, 190, 86], start=180, end=360, fill=(147, 197, 253, 220), width=3)
    draw.arc([84, 8, 184, 84], start=180, end=360, fill=(255, 255, 255, 190), width=1)
    draw.rectangle([74, hy - 3, 194, hy + 1], fill=(56, 189, 248, 255))
    draw.rectangle([82, hy - 1, 186, hy], fill=(255, 255, 255, 255))

    # 4. Columnas ceremoniales izquierda y derecha (arquitectura Platino)
    pillars = [(12, 30), (46, 58), (210, 222), (238, 256)]
    for x0, x1 in pillars:
        draw.rectangle([x0, 0, x1, hy + 4], fill=(17, 30, 58, 255))
        draw.rectangle([x0 + 2, 0, x0 + 5, hy + 3], fill=(42, 72, 128, 255))
        draw.rectangle([x1 - 3, 0, x1 - 1, hy + 3], fill=(10, 18, 38, 255))
        # Aros luminosos naranja / blanco
        draw.rectangle([x0 - 1, 14, x1 + 1, 16], fill=(255, 122, 0, 255))
        draw.rectangle([x0 - 1, 16, x1 + 1, 17], fill=(248, 250, 252, 230))
        draw.rectangle([x0 - 1, hy - 6, x1 + 1, hy - 4], fill=(56, 189, 248, 255))
        # Pedestal de columna
        draw.rectangle([x0 - 2, hy + 1, x1 + 2, hy + 5], fill=(30, 56, 102, 255))
        draw.rectangle([x0 - 2, hy + 1, x1 + 2, hy + 2], fill=(148, 197, 253, 255))

    # 5. Línea de horizonte + luces flotantes del Hall de la Fama
    draw.line([0, hy, w, hy], fill=(14, 28, 56, 255), width=1)
    rng = random.Random(445)
    for _ in range(38):
        sx = rng.randint(10, w - 10)
        sy = rng.randint(4, h - 18)
        col = rng.choice([(255, 255, 255, 210), (56, 189, 248, 195), (255, 122, 0, 190)])
        px[sx, sy] = col
        if rng.random() > 0.78 and sx + 1 < w:
            px[sx + 1, sy] = (col[0], col[1], col[2], 140)

    # Escalado nearest-neighbor 4x para nitidez DS real en cualquier visor
    img = img.resize((out_w, out_h), Image.Resampling.NEAREST)
    return to_b64_png(img)


def quad_pt(p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], t: float) -> tuple[float, float]:
    mt = 1.0 - t
    return (
        mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0],
        mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1],
    )


def draw_spark(draw: ImageDraw.ImageDraw, x: float, y: float, size: int, color: tuple[int, int, int, int]) -> None:
    ix, iy = int(round(x)), int(round(y))
    draw.line([(ix - size, iy), (ix + size, iy)], fill=color, width=1)
    draw.line([(ix, iy - size), (ix, iy + size)], fill=color, width=1)
    draw.point((ix, iy), fill=(255, 255, 255, 255))


def build_dragon_claw_frames(claw_style: str, custom_claw_path: str | None) -> list[str]:
    """Genera 4 frames pixel-art discretos de Dragon Claw (o adapta un PNG propio)."""
    logical = 96
    final_px = 288
    pal = CLAW_PALETTES[claw_style]

    if custom_claw_path:
        src = Image.open(custom_claw_path).convert("RGBA")
        bbox = src.getbbox()
        if bbox:
            src = src.crop(bbox)
        sw, sh = src.size
        side = max(sw, sh)
        base = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        base.paste(src, ((side - sw) // 2, (side - sh) // 2))
        base = base.resize((logical, logical), Image.Resampling.NEAREST)

        thresholds = [0.78, 1.28, 1.95, 2.0]
        frames: list[str] = []
        for idx, thr in enumerate(thresholds):
            f = base.copy()
            fpx = f.load()
            for y in range(logical):
                for x in range(logical):
                    prog = ((logical - 1 - x) + y) / float(logical - 1)
                    r, g, b, a = fpx[x, y]
                    if idx < 3 and prog > thr:
                        fpx[x, y] = (0, 0, 0, 0)
                    elif idx == 3:
                        fpx[x, y] = (r, g, b, int(a * 0.48))
            f = f.resize((final_px, final_px), Image.Resampling.NEAREST)
            frames.append(to_b64_png(f))
        return frames

    # 3 garras curvas en diagonal (de arriba-derecha a abajo-izquierda)
    arcs = [
        ((72, 10), (34, 34), (10, 74)),   # Garra superior
        ((82, 18), (46, 48), (20, 86)),   # Garra central (más gruesa)
        ((90, 32), (58, 60), (34, 88)),   # Garra inferior
    ]

    # (inicio_t, fin_t, factor_grosor, mostrar_chispas, opacidad)
    specs = [
        (0.00, 0.44, 0.90, True, 1.00),   # Frame 0: aparición afilada de las 3 puntas
        (0.06, 0.86, 1.15, True, 1.00),   # Frame 1: desgarre completo
        (0.24, 1.00, 1.32, True, 1.00),   # Frame 2: impacto total + estallido de chispas
        (0.56, 1.00, 0.68, False, 0.65),  # Frame 3: rastro final disipándose
    ]

    rng = random.Random(260)
    frames_b64: list[str] = []

    for f_idx, (t0, t1, thick_mult, with_sparks, alpha_scale) in enumerate(specs):
        canvas = Image.new("RGBA", (logical, logical), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)

        layers = [
            (pal["outline"], 2.3),
            (pal["outer"], 1.3),
            (pal["mid"], 0.4),
            (pal["core"], -0.7),
        ]

        steps = 88
        for color, radius_off in layers:
            for a_idx, (p0, p1, p2) in enumerate(arcs):
                base_r = 3.2 if a_idx == 1 else 2.5
                for i in range(steps + 1):
                    local = i / float(steps)
                    t = t0 + (t1 - t0) * local
                    x, y = quad_pt(p0, p1, p2, t)
                    # Grosor en forma de garra: fino en extremos, ancho en el centro
                    taper = math.sin(local * math.pi) ** 0.72
                    rad = max(0.0, base_r * thick_mult * taper + radius_off)
                    if rad < 0.6:
                        continue
                    draw.ellipse([x - rad, y - rad, x + rad, y + rad], fill=color)

        # Punta triangular afilada en la cabeza de cada garra (frame 0 y 1)
        if f_idx in (0, 1):
            for p0, p1, p2 in arcs:
                hx, hy = quad_pt(p0, p1, p2, t1)
                draw_spark(draw, hx, hy, 4, pal["core"])

        # Estallido pixel-art de impacto (frame 1 y 2)
        if with_sparks:
            spark_count = 6 if f_idx == 0 else (12 if f_idx == 1 else 18)
            for _ in range(spark_count):
                sx = rng.randint(14, 82)
                sy = rng.randint(14, 82)
                # Concentrar chispas cerca de la diagonal de impacto
                if abs((sx + sy) - 96) > 30:
                    continue
                scol = pal["spark"] if rng.random() > 0.42 else pal["mid"]
                draw_spark(draw, sx, sy, rng.randint(2, 4), scol)

        # Escamas/píxeles residuales en frame 3
        if f_idx == 3:
            for _ in range(18):
                sx = rng.randint(14, 70)
                sy = rng.randint(36, 86)
                sz = rng.choice([1, 2])
                col = pal["outer"] if rng.random() > 0.5 else pal["spark"]
                draw.rectangle([sx, sy, sx + sz, sy + sz], fill=col)

        if alpha_scale < 1.0:
            ap = canvas.load()
            for y in range(logical):
                for x in range(logical):
                    r, g, b, a = ap[x, y]
                    if a:
                        ap[x, y] = (r, g, b, int(a * alpha_scale))

        canvas = canvas.resize((final_px, final_px), Image.Resampling.NEAREST)
        frames_b64.append(to_b64_png(canvas))

    return frames_b64


def preprocess_avatar(
    img: Image.Image,
    invert: bool,
    contrast: float,
    gamma: float,
    zoom: float,
    y_bias: float,
) -> Image.Image:
    rgb = img.convert("RGB")
    w, h = rgb.size
    base_side = min(w, h)
    crop_side = max(48, int(base_side * min(1.0, max(0.5, zoom))))

    left = (w - crop_side) // 2
    center_y = h // 2 + int(h * y_bias)
    top = max(0, min(h - crop_side, center_y - crop_side // 2))
    rgb = rgb.crop((left, top, left + crop_side, top + crop_side))

    gray = rgb.convert("L")
    if invert:
        gray = ImageOps.invert(gray)

    gray = ImageOps.autocontrast(gray, cutoff=1.2)
    lut = [min(255, max(0, int(((i / 255.0) ** gamma) * 255))) for i in range(256)]
    gray = gray.point(lut)
    gray = gray.filter(ImageFilter.UnsharpMask(radius=1.3, percent=155, threshold=2))
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    return gray.resize((COLS, ROWS), Image.Resampling.LANCZOS)


def pixel_to_char_and_color(val: int) -> tuple[str, str]:
    idx = int((val / 255) * (len(ASCII_RAMP) - 1))
    ch = ASCII_RAMP[idx]
    for threshold, color in PALETTE_STOPS:
        if val < threshold:
            return (" " if threshold == 26 else ch), color
    return ch, "#FFFFFF"


def y_start() -> float:
    return -((ROWS - 1) * ROW_H) / 2 + FONT_SIZE * 0.35


def build_portrait_rows(gray: Image.Image) -> str:
    pixels = gray.load()
    base_y = y_start()
    lines: list[str] = []
    for r in range(ROWS):
        spans: list[str] = []
        curr_color: str | None = None
        buf: list[str] = []
        for c in range(COLS):
            ch, color = pixel_to_char_and_color(pixels[c, r])
            if ch == " ":
                color = curr_color or "#172F6B"
            if color != curr_color:
                if buf:
                    spans.append(f'<tspan fill="{curr_color}">{html.escape("".join(buf))}</tspan>')
                curr_color = color
                buf = [ch]
            else:
                buf.append(ch)
        if buf:
            spans.append(f'<tspan fill="{curr_color}">{html.escape("".join(buf))}</tspan>')
        y = base_y + r * ROW_H
        lines.append(
            f'<text x="0" y="{y:.1f}" text-anchor="middle" xml:space="preserve">{"".join(spans)}</text>'
        )
    return "\n".join(lines)


def build_jesvid_grid() -> str:
    base_y = y_start()
    pattern = "jesvid"
    palette = ["#FF7A00", "#F8FAFC", "#38BDF8"]
    lines: list[str] = []
    for r in range(ROWS):
        shift = (r * 2) % len(pattern)
        raw = ((pattern[shift:] + pattern[:shift]) * ((COLS // len(pattern)) + 2))[:COLS]
        color = palette[r % len(palette)]
        y = base_y + r * ROW_H
        lines.append(
            f'<text x="0" y="{y:.1f}" text-anchor="middle" fill="{color}" xml:space="preserve">{html.escape(raw)}</text>'
        )
    return "\n".join(lines)


def build_morph_grid(seed: int, palette: list[str]) -> str:
    rng = random.Random(seed)
    base_y = y_start()
    lines: list[str] = []
    for r in range(ROWS):
        spans: list[str] = []
        rem = COLS
        while rem > 0:
            run_len = min(rem, rng.randint(4, 6))
            chunk = "".join(rng.choice(MORPH_CHARS) for _ in range(run_len))
            color = rng.choice(palette)
            spans.append(f'<tspan fill="{color}">{html.escape(chunk)}</tspan>')
            rem -= run_len
        y = base_y + r * ROW_H
        lines.append(
            f'<text x="0" y="{y:.1f}" text-anchor="middle" xml:space="preserve">{"".join(spans)}</text>'
        )
    return "\n".join(lines)


SVG_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 660" width="1120" height="660" xml:space="preserve">
  <defs>
    <linearGradient id="borderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FF7A00"/>
      <stop offset="50%" stop-color="#F8FAFC"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>

    <radialGradient id="padEnemy" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#E0F2FE" stop-opacity="0.58"/>
      <stop offset="55%" stop-color="#38BDF8" stop-opacity="0.42"/>
      <stop offset="100%" stop-color="#0B152B" stop-opacity="0.10"/>
    </radialGradient>

    <radialGradient id="padPlayer" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FF7A00" stop-opacity="0.48"/>
      <stop offset="65%" stop-color="#1D4ED8" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#0B152B" stop-opacity="0.10"/>
    </radialGradient>

    <linearGradient id="scanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#1D4ED8" stop-opacity="0"/>
      <stop offset="22%" stop-color="#38BDF8" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="78%" stop-color="#FF7A00" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#FF7A00" stop-opacity="0"/>
    </linearGradient>

    <clipPath id="screenClip">
      <rect x="24" y="48" width="1072" height="564" rx="12"/>
    </clipPath>

    <clipPath id="arenaViewport">
      <rect x="24" y="48" width="1072" height="444"/>
    </clipPath>

    <style>
      text, tspan {
        font-family: 'Courier New', 'JetBrains Mono', 'Liberation Mono', 'DejaVu Sans Mono', monospace;
        white-space: pre;
      }
      .ascii-layer text {
        font-size: __FONT_SIZE__px;
        font-weight: 700;
      }
      .hero-letter {
        font-size: 96px;
        font-weight: 800;
        text-anchor: middle;
      }
      .hud-label {
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1.4px;
      }
      .battle-name {
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 1px;
      }
      .battle-lvl {
        font-size: 17px;
        font-weight: 800;
      }
      .hp-badge-txt {
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.8px;
      }
      .hp-num {
        font-size: 17px;
        font-weight: 800;
        letter-spacing: 1px;
      }
      .battle-msg {
        font-size: 23px;
        font-weight: 700;
        letter-spacing: 0.5px;
      }

      .led-pulse { animation: pulseLed 1.6s ease-in-out infinite; }
      @keyframes pulseLed {
        0%, 100% { opacity: 1; }
        50%      { opacity: 0.35; }
      }

      /* ===== FASE 1: BATALLA PLATINO HALL DE LA FAMA (0% - 25.8%) ===== */
      .battle-scene { animation: battleVisibility 16s linear infinite; }
      @keyframes battleVisibility {
        0%, 24.2%   { opacity: 1; }
        25.8%, 100% { opacity: 0; }
      }

      /* Temblor de pantalla estilo Nintendo DS al impactar Dragon Claw */
      .battle-shake { animation: screenShake 16s linear infinite; }
      @keyframes screenShake {
        0%, 11.1%   { transform: translate(0px, 0px); }
        11.5%       { transform: translate(-9px, 5px); }
        11.9%       { transform: translate(9px, -5px); }
        12.4%       { transform: translate(-7px, -4px); }
        12.9%       { transform: translate(7px, 4px); }
        13.4%       { transform: translate(-5px, 2px); }
        14.0%       { transform: translate(4px, -2px); }
        14.6%, 100% { transform: translate(0px, 0px); }
      }

      /* Oscurecimiento dramático durante el movimiento */
      .arena-dim { animation: moveDim 16s linear infinite; }
      @keyframes moveDim {
        0%, 9.0%    { opacity: 0; }
        9.6%, 14.8% { opacity: 0.50; }
        15.8%, 100% { opacity: 0; }
      }

      .garchomp-unit { animation: garchompMotion 16s ease-out infinite; }
      @keyframes garchompMotion {
        0%          { transform: translate(-250px, 0px); opacity: 0; }
        4.4%, 8.6%  { transform: translate(0px, 0px); opacity: 1; }
        9.8%        { transform: translate(-18px, 6px); opacity: 1; }
        10.9%       { transform: translate(58px, -28px); opacity: 1; }
        13.2%, 25%  { transform: translate(0px, 0px); opacity: 1; }
        26.0%, 100% { transform: translate(0px, 0px); opacity: 0; }
      }

      .swampert-unit { animation: swampertMotion 16s ease-out infinite; }
      @keyframes swampertMotion {
        0%          { transform: translate(250px, 0px); opacity: 0; }
        4.4%, 11.2% { transform: translate(0px, 0px); opacity: 1; }
        11.8%       { transform: translate(16px, -6px); opacity: 0.25; }
        12.4%       { transform: translate(-14px, 4px); opacity: 1; }
        13.1%       { transform: translate(12px, -3px); opacity: 0.30; }
        13.8%       { transform: translate(-9px, 2px); opacity: 1; }
        14.6%       { transform: translate(5px, 0px); opacity: 0.55; }
        15.4%, 25%  { transform: translate(0px, 0px); opacity: 1; }
        26.0%, 100% { transform: translate(0px, 0px); opacity: 0; }
      }

      /* 4 Frames discretos OG pixel-art de Dragon Claw */
      .claw-f0 { animation: claw0 16s steps(1, end) infinite; }
      .claw-f1 { animation: claw1 16s steps(1, end) infinite; }
      .claw-f2 { animation: claw2 16s steps(1, end) infinite; }
      .claw-f3 { animation: claw3 16s steps(1, end) infinite; }
      @keyframes claw0 { 0%, 9.7% { opacity: 0; } 9.8%, 11.0% { opacity: 1; } 11.1%, 100% { opacity: 0; } }
      @keyframes claw1 { 0%, 11.0% { opacity: 0; } 11.1%, 12.3% { opacity: 1; } 12.4%, 100% { opacity: 0; } }
      @keyframes claw2 { 0%, 12.3% { opacity: 0; } 12.4%, 13.7% { opacity: 1; } 13.8%, 100% { opacity: 0; } }
      @keyframes claw3 { 0%, 13.7% { opacity: 0; } 13.8%, 15.2% { opacity: 1; } 15.3%, 100% { opacity: 0; } }

      .enemy-hp-fill {
        transform-origin: 0px 0px;
        animation: hpDrain 16s ease-out infinite;
      }
      @keyframes hpDrain {
        0%, 12.1%   { transform: scaleX(1); fill: __HP_HIGH__; }
        14.8%       { transform: scaleX(0.49); fill: __HP_MID__; }
        18.2%, 100% { transform: scaleX(0.21); fill: __HP_LOW__; }
      }

      .msg-1 { animation: msgOne 16s linear infinite; }
      @keyframes msgOne {
        0%, 1.8%    { opacity: 0; }
        2.5%, 12.2% { opacity: 1; }
        12.5%, 100% { opacity: 0; }
      }
      .msg-2 { animation: msgTwo 16s linear infinite; }
      @keyframes msgTwo {
        0%, 12.4%   { opacity: 0; }
        12.8%, 24.2%{ opacity: 1; }
        25.6%, 100% { opacity: 0; }
      }
      .msg-arrow { animation: blinkArrow 16s steps(2, end) infinite; }
      @keyframes blinkArrow {
        0%, 14.0%   { opacity: 0; transform: translateY(0px); }
        15.0%, 24.0%{ opacity: 1; transform: translateY(4px); }
        24.5%, 100% { opacity: 0; transform: translateY(0px); }
      }

      .fx-flash { animation: screenFlash 16s linear infinite; }
      @keyframes screenFlash {
        0%          { opacity: 0.95; }
        2.4%, 11.2% { opacity: 0; }
        11.6%       { opacity: 0.56; }
        12.5%, 23.2%{ opacity: 0; }
        24.6%       { opacity: 0.95; }
        26.4%, 100% { opacity: 0; }
      }

      /* ===== FASE 2: 'jesvid' ESCRIBIÉNDOSE (26.2% - 38.8%) ===== */
      .tc0 { animation: type0 16s linear infinite; }
      .tc1 { animation: type1 16s linear infinite; }
      .tc2 { animation: type2 16s linear infinite; }
      .tc3 { animation: type3 16s linear infinite; }
      .tc4 { animation: type4 16s linear infinite; }
      .tc5 { animation: type5 16s linear infinite; }
      @keyframes type0 { 0%, 26.9% { opacity: 0; } 27.0%, 100% { opacity: 1; } }
      @keyframes type1 { 0%, 28.5% { opacity: 0; } 28.6%, 100% { opacity: 1; } }
      @keyframes type2 { 0%, 30.1% { opacity: 0; } 30.2%, 100% { opacity: 1; } }
      @keyframes type3 { 0%, 31.7% { opacity: 0; } 31.8%, 100% { opacity: 1; } }
      @keyframes type4 { 0%, 33.3% { opacity: 0; } 33.4%, 100% { opacity: 1; } }
      @keyframes type5 { 0%, 34.9% { opacity: 0; } 35.0%, 100% { opacity: 1; } }

      .cursor { animation: cursorMove 16s linear infinite; }
      @keyframes cursorMove {
        0%, 26.1%   { opacity: 0; transform: translateX(-172.8px); }
        26.3%, 26.9%{ opacity: 1; transform: translateX(-172.8px); }
        27.0%, 28.5%{ opacity: 1; transform: translateX(-115.2px); }
        28.6%, 30.1%{ opacity: 1; transform: translateX(-57.6px); }
        30.2%, 31.7%{ opacity: 1; transform: translateX(0px); }
        31.8%, 33.3%{ opacity: 1; transform: translateX(57.6px); }
        33.4%, 34.9%{ opacity: 1; transform: translateX(115.2px); }
        35.0%, 36.2%{ opacity: 1; transform: translateX(172.8px); }
        36.3%, 37.3%{ opacity: 0; transform: translateX(172.8px); }
        37.4%, 38.4%{ opacity: 1; transform: translateX(172.8px); }
        38.5%, 100% { opacity: 0; transform: translateX(172.8px); }
      }

      /* ===== FASE 3: ENCOGER + MULTIPLICAR (38.8% - 48.0%) ===== */
      .hero-wrap {
        transform-origin: 0px 0px;
        animation: heroShrink 16s ease-in-out infinite;
      }
      @keyframes heroShrink {
        0%, 26.1%   { opacity: 0; transform: scale(1); }
        26.3%, 38.8%{ opacity: 1; transform: scale(1); }
        43.8%, 100% { opacity: 0; transform: scale(0.06); }
      }

      .grid-jesvid {
        transform-origin: 0px 0px;
        animation: gridSpawn 16s ease-out infinite;
      }
      @keyframes gridSpawn {
        0%, 39.0%   { opacity: 0; transform: scale(1.55); }
        44.0%, 46.8%{ opacity: 0.96; transform: scale(1); }
        48.8%, 100% { opacity: 0; transform: scale(0.97); }
      }

      /* ===== FASE 4: MORPH + ESCÁNER POKÉDEX (46.5% - 60.8%) ===== */
      .morph-a { animation: morphA 16s steps(2, end) infinite; }
      @keyframes morphA {
        0%, 46.5%   { opacity: 0; }
        47.2%, 53.0%{ opacity: 0.96; }
        54.6%, 100% { opacity: 0; }
      }
      .morph-b { animation: morphB 16s steps(2, end) infinite; }
      @keyframes morphB {
        0%, 51.2%   { opacity: 0; }
        51.8%, 58.2%{ opacity: 0.96; }
        60.0%, 100% { opacity: 0; }
      }

      .scanline { animation: scanSweep 16s linear infinite; }
      @keyframes scanSweep {
        0%, 46.0%   { opacity: 0; transform: translateY(0px); }
        46.6%       { opacity: 0.95; transform: translateY(0px); }
        60.8%       { opacity: 0.95; transform: translateY(558px); }
        61.8%, 100% { opacity: 0; transform: translateY(558px); }
      }

      /* ===== FASE 5: RETRATO ASCII ULTRA-HD (56.5% - 99.2%) ===== */
      .portrait-final {
        transform-origin: 0px 0px;
        animation: faceReveal 16s ease-out infinite;
      }
      @keyframes faceReveal {
        0%, 56.5%   { opacity: 0; transform: scale(0.97); }
        62.0%, 95.8%{ opacity: 1; transform: scale(1); }
        99.2%, 100% { opacity: 0; transform: scale(1); }
      }

      .side-rings { animation: ringsShow 16s ease-in-out infinite; }
      @keyframes ringsShow {
        0%, 54.0%   { opacity: 0; }
        61.5%, 95.8%{ opacity: 0.24; }
        99.2%, 100% { opacity: 0; }
      }
    </style>
  </defs>

  <!-- Marco exterior PKM -->
  <rect x="2.5" y="2.5" width="1115" height="655" rx="18" fill="#0B1220" stroke="url(#borderGrad)" stroke-width="3.5"/>

  <!-- Barra superior -->
  <g transform="translate(30, 25)">
    <circle cx="0" cy="0" r="11" fill="#F8FAFC" stroke="#0B1220" stroke-width="1.5"/>
    <path d="M -11 0 A 11 11 0 0 1 11 0 Z" fill="#FF7A00"/>
    <line x1="-11" y1="0" x2="11" y2="0" stroke="#0B1220" stroke-width="2.4"/>
    <circle cx="0" cy="0" r="4" fill="#F8FAFC" stroke="#0B1220" stroke-width="2"/>
    <circle cx="0" cy="0" r="1.6" fill="#38BDF8" class="led-pulse"/>
    <text x="22" y="4.5" fill="#F8FAFC" class="hud-label">PKM PLATINUM // <tspan fill="#FF7A00">HALL OF FAME</tspan> <tspan fill="#38BDF8">• JESVID</tspan></text>
  </g>

  <g transform="translate(1090, 25)">
    <circle cx="-44" cy="0" r="5" fill="#FF7A00"/>
    <circle cx="-26" cy="0" r="5" fill="#F8FAFC"/>
    <circle cx="-8" cy="0" r="5" fill="#38BDF8" class="led-pulse"/>
  </g>

  <!-- Pantalla interior -->
  <rect x="24" y="48" width="1072" height="564" rx="12" fill="#070E1E" stroke="#1E3A8A" stroke-width="1.8"/>

  <g clip-path="url(#screenClip)">

    <!-- ========== FASE 1: BATALLA PLATINO HALL DE LA FAMA ========== -->
    <g class="battle-scene">
      <!-- Área de combate recortada justo arriba del cuadro de diálogo para ocultar el corte base del back sprite -->
      <g clip-path="url(#arenaViewport)">
        <g class="battle-shake">
          <!-- Fondo pixel-art Hall de la Fama / Sala del Campeón -->
          <image x="24" y="48" width="1072" height="516" href="data:image/png;base64,__HALL_BG_B64__"/>

          <!-- Oscurecimiento dramático cuando ataca Dragon Claw -->
          <rect x="24" y="48" width="1072" height="450" fill="#030712" class="arena-dim"/>

          <!-- Pedestales de combate -->
          <ellipse cx="820" cy="308" rx="158" ry="33" fill="url(#padEnemy)" stroke="#E0F2FE" stroke-width="2" stroke-opacity="0.72"/>
          <ellipse cx="820" cy="308" rx="122" ry="22" fill="none" stroke="#38BDF8" stroke-width="1.5" stroke-opacity="0.55"/>

          <ellipse cx="275" cy="488" rx="198" ry="38" fill="url(#padPlayer)" stroke="#FF7A00" stroke-width="2.2" stroke-opacity="0.72"/>

          <!-- Rival: Swampert (Gen 3 frente) apoyado sobre el pedestal -->
          <g transform="translate(820, 312)">
            <g class="swampert-unit">
              <image x="-114" y="-228" width="228" height="228" href="data:image/png;base64,__SWAMPERT_B64__"/>
            </g>
          </g>

          <!-- Jugador: Garchomp (Gen 4 espalda) encajado justo detrás del borde del cuadro de texto -->
          <g transform="translate(275, 496)">
            <g class="garchomp-unit">
              <image x="-136" y="-272" width="272" height="272" href="data:image/png;base64,__GARCHOMP_B64__"/>
            </g>
          </g>

          <!-- 4 Frames OG pixel-art de Dragon Claw sobre Swampert -->
          <g transform="translate(820, 198)">
            <image x="-144" y="-144" width="288" height="288" class="claw-f0" href="data:image/png;base64,__CLAW_0_B64__"/>
            <image x="-144" y="-144" width="288" height="288" class="claw-f1" href="data:image/png;base64,__CLAW_1_B64__"/>
            <image x="-144" y="-144" width="288" height="288" class="claw-f2" href="data:image/png;base64,__CLAW_2_B64__"/>
            <image x="-144" y="-144" width="288" height="288" class="claw-f3" href="data:image/png;base64,__CLAW_3_B64__"/>
          </g>
        </g>
      </g>

      <!-- HUD Rival estilo Platino (top-left) -->
      <g transform="translate(46, 86)">
        <path d="M 0,8 L 8,0 L 372,0 L 380,8 L 380,62 L 364,78 L 0,78 Z" fill="#070E1E" stroke="#E2E8F0" stroke-width="2.5"/>
        <path d="M 4,10 L 10,4 L 368,4 L 376,10 L 376,59 L 362,74 L 4,74 Z" fill="#0F1B33" stroke="#38BDF8" stroke-width="1.5"/>
        <text x="20" y="32" fill="#F8FAFC" class="battle-name">SWAMPERT <tspan fill="#38BDF8">♂</tspan></text>
        <text x="358" y="32" fill="#F8FAFC" class="battle-lvl" text-anchor="end"><tspan fill="#38BDF8">Lv</tspan>78</text>
        <!-- Badge HP -->
        <rect x="20" y="45" width="40" height="16" rx="4" fill="#FF7A00"/>
        <text x="40" y="57" fill="#070E1E" class="hp-badge-txt" text-anchor="middle">HP</text>
        <!-- Barra HP -->
        <rect x="66" y="45" width="286" height="16" rx="4" fill="#1E293B" stroke="#E2E8F0" stroke-width="1.5"/>
        <g transform="translate(69, 48)">
          <rect x="0" y="0" width="280" height="10" rx="2" class="enemy-hp-fill"/>
        </g>
        <line x1="8" y1="74" x2="360" y2="74" stroke="#38BDF8" stroke-width="2" stroke-opacity="0.7"/>
      </g>

      <!-- HUD Jugador estilo Platino (bottom-right) -->
      <g transform="translate(674, 366)">
        <path d="M 16,0 L 392,0 L 400,8 L 400,98 L 392,106 L 0,106 L 0,16 Z" fill="#070E1E" stroke="#E2E8F0" stroke-width="2.5"/>
        <path d="M 18,4 L 390,4 L 396,10 L 396,95 L 390,102 L 4,102 L 4,18 Z" fill="#0F1B33" stroke="#FF7A00" stroke-width="1.5"/>
        <text x="24" y="32" fill="#F8FAFC" class="battle-name">GARCHOMP <tspan fill="#38BDF8">♂</tspan></text>
        <text x="376" y="32" fill="#F8FAFC" class="battle-lvl" text-anchor="end"><tspan fill="#FF7A00">Lv</tspan>78</text>
        <!-- Badge HP -->
        <rect x="24" y="44" width="40" height="16" rx="4" fill="#FF7A00"/>
        <text x="44" y="56" fill="#070E1E" class="hp-badge-txt" text-anchor="middle">HP</text>
        <!-- Barra HP -->
        <rect x="70" y="44" width="306" height="16" rx="4" fill="#1E293B" stroke="#E2E8F0" stroke-width="1.5"/>
        <rect x="73" y="47" width="300" height="10" rx="2" fill="__HP_HIGH__"/>
        <!-- HP numérico exacto de Garchomp Lv.78 (31 IV, 0 EV) -->
        <text x="376" y="80" fill="#F8FAFC" class="hp-num" text-anchor="end">280 / 280</text>
        <!-- Barra EXP típica de Gen 4 -->
        <text x="24" y="96" fill="#94A3B8" class="hp-badge-txt">EXP</text>
        <rect x="60" y="89" width="316" height="6" rx="2" fill="#1E293B" stroke="#475569" stroke-width="0.8"/>
        <rect x="61" y="90" width="228" height="4" rx="1" fill="#38BDF8"/>
      </g>

      <!-- Caja de diálogo inferior estilo DS Platino (tapa la base plana de Garchomp) -->
      <g transform="translate(30, 490)">
        <rect x="0" y="0" width="1060" height="114" rx="10" fill="#070E1E" stroke="#F8FAFC" stroke-width="3"/>
        <rect x="7" y="7" width="1046" height="100" rx="6" fill="#0B162C" stroke="#1D4ED8" stroke-width="2.5"/>
        <rect x="13" y="13" width="1034" height="88" rx="4" fill="none" stroke="#FF7A00" stroke-width="1.2" stroke-opacity="0.72"/>
        <text x="42" y="65" fill="#F8FAFC" class="battle-msg msg-1">GARCHOMP used <tspan fill="#38BDF8">DRAGON CLAW</tspan>!</text>
        <text x="42" y="65" fill="#F8FAFC" class="battle-msg msg-2">A <tspan fill="#FF7A00">critical hit!</tspan></text>
        <!-- Flecha parpadeante clásica -->
        <polygon points="1014,76 1034,76 1024,90" fill="#FF7A00" class="msg-arrow"/>
      </g>
    </g>

    <!-- Anillos laterales durante el retrato ASCII -->
    <g class="side-rings">
      <circle cx="145" cy="330" r="74" fill="none" stroke="#38BDF8" stroke-width="2.5"/>
      <line x1="71" y1="330" x2="219" y2="330" stroke="#38BDF8" stroke-width="2.5"/>
      <circle cx="145" cy="330" r="18" fill="#08111F" stroke="#FF7A00" stroke-width="2.5"/>

      <circle cx="975" cy="330" r="74" fill="none" stroke="#FF7A00" stroke-width="2.5"/>
      <line x1="901" y1="330" x2="1049" y2="330" stroke="#FF7A00" stroke-width="2.5"/>
      <circle cx="975" cy="330" r="18" fill="#08111F" stroke="#F8FAFC" stroke-width="2.5"/>
    </g>

    <!-- ========== FASES 2, 3, 4 Y 5: CENTRADAS EN (560, 330) ========== -->
    <g transform="translate(560, 330)">
      <g class="hero-wrap">
        <text x="-144.0" y="30" fill="#F8FAFC" class="hero-letter tc0">j</text>
        <text x="-86.4"  y="30" fill="#F8FAFC" class="hero-letter tc1">e</text>
        <text x="-28.8"  y="30" fill="#38BDF8" class="hero-letter tc2">s</text>
        <text x="28.8"   y="30" fill="#FF7A00" class="hero-letter tc3">v</text>
        <text x="86.4"   y="30" fill="#FF7A00" class="hero-letter tc4">i</text>
        <text x="144.0"  y="30" fill="#F8FAFC" class="hero-letter tc5">d</text>
        <rect x="-4" y="-46" width="8" height="88" rx="2" fill="#38BDF8" class="cursor"/>
      </g>

      <g class="ascii-layer grid-jesvid">
__GRID_JESVID__
      </g>

      <g class="ascii-layer morph-a">
__MORPH_A__
      </g>

      <g class="ascii-layer morph-b">
__MORPH_B__
      </g>

      <g class="ascii-layer portrait-final">
__PORTRAIT__
      </g>
    </g>

    <!-- Línea de escaneo -->
    <rect x="24" y="48" width="1072" height="6" fill="url(#scanGrad)" class="scanline"/>

    <!-- Destello de transición -->
    <rect x="24" y="48" width="1072" height="564" fill="#FFFFFF" class="fx-flash"/>
  </g>

  <!-- Barra inferior -->
  <text x="32" y="639" fill="#38BDF8" class="hud-label">@__USERNAME__</text>
  <text x="1088" y="639" fill="#FF7A00" class="hud-label" text-anchor="end">GARCHOMP [G4] VS SWAMPERT [G3]  •  __COLS__x__ROWS__ (__CHARS_TOTAL__ CHARS)</text>
</svg>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera assets/jesvid-ascii.svg con arena Hall de la Fama (Platino), Dragon Claw OG pixel art y retrato ASCII 140x86"
    )
    parser.add_argument("--avatar", help="Ruta local a tu foto (por defecto descarga la de GitHub)")
    parser.add_argument("--garchomp", help="Ruta local al PNG de espalda de Garchomp (Gen 4)")
    parser.add_argument("--swampert", help="Ruta local al PNG de frente de Swampert (Gen 3)")
    parser.add_argument("--bg", help="Ruta local a un PNG original del Hall de la Fama / Sala del Campeón")
    parser.add_argument("--claw", help="Ruta local a un PNG original de Dragon Claw para animarlo por barrido")
    parser.add_argument("--claw-style", choices=["og", "pkm"], default="og", help="og (esmeralda/cian/blanco) o pkm (azul/naranja/blanco)")
    parser.add_argument("--hp-style", choices=["classic", "pkm"], default="classic", help="classic (verde/amarillo/rojo) o pkm (celeste/blanco/naranja)")
    parser.add_argument("--invert", action="store_true", default=DEFAULT_INVERT, help="Invierte luces y sombras del retrato")
    parser.add_argument("--contrast", type=float, default=DEFAULT_CONTRAST, help="Contraste del retrato (ej. 1.38)")
    parser.add_argument("--gamma", type=float, default=DEFAULT_GAMMA, help="Gamma del retrato (<1 levanta sombras)")
    parser.add_argument("--zoom", type=float, default=DEFAULT_ZOOM, help="Zoom al rostro (0.6 a 1.0)")
    parser.add_argument("--y-bias", type=float, default=DEFAULT_Y_BIAS, help="Desplazamiento vertical (-0.15 sube, +0.15 baja)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print("1/5 Cargando tu foto de perfil...")
    avatar_img = load_image(args.avatar, [AVATAR_URL], "avatar de GitHub", "RGB")
    gray = preprocess_avatar(
        avatar_img, args.invert, args.contrast, args.gamma, args.zoom, args.y_bias
    )

    print("2/5 Cargando y embebiendo sprites (Garchomp G4 espalda / Swampert G3 frente)...")
    garchomp_img = load_image(args.garchomp, GARCHOMP_BACK_URLS, "Garchomp (Gen 4 back)", "RGBA")
    swampert_img = load_image(args.swampert, SWAMPERT_FRONT_URLS, "Swampert (Gen 3 front)", "RGBA")
    garchomp_b64 = encode_sprite_base64(garchomp_img)
    swampert_b64 = encode_sprite_base64(swampert_img)

    print("3/5 Construyendo fondo Hall de la Fama y 4 frames de Dragon Claw pixel-art...")
    hall_bg_b64 = build_hall_of_fame_bg(args.bg)
    claw_frames = build_dragon_claw_frames(args.claw_style, args.claw)
    hp_high, hp_mid, hp_low = HP_PALETTES[args.hp_style]

    print(f"4/5 Ensamblando SVG ({COLS}x{ROWS} = {COLS * ROWS:,} caracteres)...")
    svg = (
        SVG_TEMPLATE
        .replace("__HALL_BG_B64__", hall_bg_b64)
        .replace("__GARCHOMP_B64__", garchomp_b64)
        .replace("__SWAMPERT_B64__", swampert_b64)
        .replace("__CLAW_0_B64__", claw_frames[0])
        .replace("__CLAW_1_B64__", claw_frames[1])
        .replace("__CLAW_2_B64__", claw_frames[2])
        .replace("__CLAW_3_B64__", claw_frames[3])
        .replace("__HP_HIGH__", hp_high)
        .replace("__HP_MID__", hp_mid)
        .replace("__HP_LOW__", hp_low)
        .replace("__GRID_JESVID__", build_jesvid_grid())
        .replace("__MORPH_A__", build_morph_grid(7, ["#FF7A00", "#FFFFFF", "#FB923C"]))
        .replace("__MORPH_B__", build_morph_grid(23, ["#38BDF8", "#2563EB", "#FFFFFF", "#FF7A00"]))
        .replace("__PORTRAIT__", build_portrait_rows(gray))
        .replace("__USERNAME__", USERNAME)
        .replace("__COLS__", str(COLS))
        .replace("__ROWS__", str(ROWS))
        .replace("__FONT_SIZE__", f"{FONT_SIZE:.1f}")
        .replace("__CHARS_TOTAL__", f"{COLS * ROWS:,}")
    )

    print("5/5 Guardando archivo...")
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Listo: {OUTPUT_PATH} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()