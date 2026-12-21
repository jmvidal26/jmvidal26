from __future__ import annotations

import argparse
import base64
import html
import random
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

USERNAME = "jmvidal26"
OUTPUT_PATH = Path("assets/jesvid-ascii.svg")

# Resolución Ultra-HD (140 x 86 = 12,040 caracteres, proporción ~1:1 exacta)
COLS = 140
ROWS = 86
FONT_SIZE = 6.4   # Ancho Courier/DejaVu Mono ≈ 0.60 * 6.4 = 3.84px -> 140 * 3.84 = 537.6px
ROW_H = 6.2       # Alto total = 86 * 6.2 = 533.2px

# Ajustes por defecto para el retrato
DEFAULT_INVERT = False
DEFAULT_CONTRAST = 1.38
DEFAULT_GAMMA = 0.94     # < 1.0 levanta sombras en la cara; > 1.0 oscurece tonos medios
DEFAULT_ZOOM = 0.90      # 0.60 - 1.0 (menor = recorte más cercano al rostro)
DEFAULT_Y_BIAS = -0.04   # Negativo sube el encuadre hacia la cara

# Rampa suave de 22 niveles ordenada por densidad visual en fondo oscuro
ASCII_RAMP = " .,:;-~=+*vuxX0#MW8%@$"
MORPH_CHARS = "jesvid#@%*+=-~:"

AVATAR_URL = f"https://github.com/{USERNAME}.png?size=512"

# Garchomp (#445) - Gen 4 BACK sprite (jugador, abajo a la izquierda)
GARCHOMP_BACK_URLS = [
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/platinum/back/445.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/diamond-pearl/back/445.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iv/heartgold-soulsilver/back/445.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/back/445.png",
]

# Swampert (#260) - Gen 3 FRONT sprite (rival, arriba a la derecha)
SWAMPERT_FRONT_URLS = [
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/emerald/260.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/ruby-sapphire/260.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-iii/firered-leafgreen/260.png",
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/260.png",
]

# Paleta PKM (Azul -> Naranja -> Blanco) ordenada de menor a mayor luminosidad real
PALETTE_STOPS = [
    (26, "#080E1A"),   # Fondo oscuro
    (52, "#172F6B"),   # Azul sombra profunda
    (80, "#1D4ED8"),   # Azul rey
    (108, "#2563EB"),  # Azul vibrante
    (132, "#EA580C"),  # Naranja intenso (transición media)
    (158, "#FF7A00"),  # Naranja PKM principal
    (184, "#FB923C"),  # Naranja luminoso
    (208, "#FDBA74"),  # Naranja cálido claro
    (232, "#E0F2FE"),  # Blanco hielo (toque azulado)
    (256, "#FFFFFF"),  # Blanco puro (altas luces)
]


def fetch_image(urls: list[str], label: str) -> Image.Image:
    last_err: Exception | None = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "jesvid-pkm-ascii/3.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return Image.open(BytesIO(resp.read()))
        except Exception as exc:
            last_err = exc
    raise RuntimeError(
        f"No se pudo descargar {label}. Pasa el PNG local con CLI (--garchomp / --swampert). Error: {last_err}"
    )


def load_image(local_path: str | None, urls: list[str], label: str, mode: str) -> Image.Image:
    img = Image.open(local_path) if local_path else fetch_image(urls, label)
    return img.convert(mode)


def encode_sprite_base64(img: Image.Image, target_px: int = 256) -> str:
    """Recorta márgenes transparentes, alinea la base abajo y escala pixel-perfect."""
    rgba = img.convert("RGBA")
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)

    w, h = rgba.size
    side = max(w, h)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    # Alineado abajo para que las patas queden justo sobre la plataforma de combate
    canvas.paste(rgba, ((side - w) // 2, side - h))

    if side <= 128:
        factor = max(2, target_px // side)
        canvas = canvas.resize((side * factor, side * factor), Image.Resampling.NEAREST)
    elif side > target_px:
        canvas = canvas.resize((target_px, target_px), Image.Resampling.NEAREST)

    buf = BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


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

    # Conversión perceptual estándar (resalta mejor tonos de piel y ojos)
    gray = rgb.convert("L")
    if invert:
        gray = ImageOps.invert(gray)

    # Ajuste de contraste y nitidez antes de redimensionar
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
    """Agrupa caracteres en bloques de 4 a 6 para efecto glitch fluido y bajo peso."""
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

    <linearGradient id="arenaBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#061124"/>
      <stop offset="55%" stop-color="#0D2248"/>
      <stop offset="100%" stop-color="#08111F"/>
    </linearGradient>

    <radialGradient id="padEnemy" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.50"/>
      <stop offset="68%" stop-color="#1D4ED8" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#0B152B" stop-opacity="0.08"/>
    </radialGradient>

    <radialGradient id="padPlayer" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FF7A00" stop-opacity="0.52"/>
      <stop offset="68%" stop-color="#C2410C" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="#0B152B" stop-opacity="0.08"/>
    </radialGradient>

    <linearGradient id="slashGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38BDF8"/>
      <stop offset="50%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="#FF7A00"/>
    </linearGradient>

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
        letter-spacing: 1.5px;
      }
      .battle-name {
        font-size: 19px;
        font-weight: 800;
        letter-spacing: 1px;
      }
      .battle-lvl {
        font-size: 15px;
        font-weight: 700;
      }
      .battle-msg {
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.6px;
      }

      .led-pulse { animation: pulseLed 1.6s ease-in-out infinite; }
      @keyframes pulseLed {
        0%, 100% { opacity: 1; }
        50%      { opacity: 0.35; }
      }

      /* ===== FASE 1: BATALLA GARCHOMP (G4 back) VS SWAMPERT (G3 front) (0% - 25.5%) ===== */
      .battle-scene { animation: battleVisibility 16s linear infinite; }
      @keyframes battleVisibility {
        0%, 24.0%   { opacity: 1; }
        25.8%, 100% { opacity: 0; }
      }

      .garchomp-unit { animation: garchompMotion 16s ease-out infinite; }
      @keyframes garchompMotion {
        0%          { transform: translate(-240px, 0px); opacity: 0; }
        4.6%, 8.6%  { transform: translate(0px, 0px); opacity: 1; }
        10.2%       { transform: translate(42px, -22px); opacity: 1; }
        12.8%, 25%  { transform: translate(0px, 0px); opacity: 1; }
        26.0%, 100% { transform: translate(0px, 0px); opacity: 0; }
      }

      .swampert-unit { animation: swampertMotion 16s ease-out infinite; }
      @keyframes swampertMotion {
        0%          { transform: translate(240px, 0px); opacity: 0; }
        4.6%, 11.4% { transform: translate(0px, 0px); opacity: 1; }
        12.1%       { transform: translate(-16px, 5px); opacity: 0.32; }
        12.8%       { transform: translate(16px, -4px); opacity: 1; }
        13.5%       { transform: translate(-11px, 3px); opacity: 0.38; }
        14.2%       { transform: translate(11px, -2px); opacity: 1; }
        15.0%       { transform: translate(-5px, 0px); opacity: 0.72; }
        15.8%, 25%  { transform: translate(0px, 0px); opacity: 1; }
        26.0%, 100% { transform: translate(0px, 0px); opacity: 0; }
      }

      /* 3 Tajos de Dragon Claw */
      .claw-1 { stroke-dasharray: 100; stroke-dashoffset: 100; animation: slash1 16s linear infinite; }
      .claw-2 { stroke-dasharray: 100; stroke-dashoffset: 100; animation: slash2 16s linear infinite; }
      .claw-3 { stroke-dasharray: 100; stroke-dashoffset: 100; animation: slash3 16s linear infinite; }
      @keyframes slash1 {
        0%, 9.6%    { stroke-dashoffset: 100; opacity: 0; }
        9.9%        { stroke-dashoffset: 100; opacity: 1; }
        11.6%, 14.2%{ stroke-dashoffset: 0; opacity: 1; }
        15.4%, 100% { stroke-dashoffset: 0; opacity: 0; }
      }
      @keyframes slash2 {
        0%, 10.4%   { stroke-dashoffset: 100; opacity: 0; }
        10.7%       { stroke-dashoffset: 100; opacity: 1; }
        12.4%, 14.8%{ stroke-dashoffset: 0; opacity: 1; }
        16.0%, 100% { stroke-dashoffset: 0; opacity: 0; }
      }
      @keyframes slash3 {
        0%, 11.2%   { stroke-dashoffset: 100; opacity: 0; }
        11.5%       { stroke-dashoffset: 100; opacity: 1; }
        13.2%, 15.4%{ stroke-dashoffset: 0; opacity: 1; }
        16.6%, 100% { stroke-dashoffset: 0; opacity: 0; }
      }

      .impact-burst {
        transform-origin: 0px 0px;
        animation: hitBurst 16s ease-out infinite;
      }
      @keyframes hitBurst {
        0%, 11.0%   { opacity: 0; transform: scale(0.2) rotate(0deg); }
        11.8%       { opacity: 1; transform: scale(1.25) rotate(18deg); }
        13.8%       { opacity: 0.9; transform: scale(0.85) rotate(36deg); }
        15.8%       { opacity: 0.45; transform: scale(1.45) rotate(56deg); }
        17.2%, 100% { opacity: 0; transform: scale(0.2) rotate(56deg); }
      }

      .enemy-hp-fill {
        transform-origin: 0px 0px;
        animation: hpDrain 16s ease-out infinite;
      }
      @keyframes hpDrain {
        0%, 12.0%   { transform: scaleX(1); fill: #38BDF8; }
        14.6%       { transform: scaleX(0.56); fill: #F8FAFC; }
        18.0%, 100% { transform: scaleX(0.22); fill: #FF7A00; }
      }

      .msg-1 { animation: msgOne 16s linear infinite; }
      @keyframes msgOne {
        0%, 1.8%    { opacity: 0; }
        2.6%, 12.2% { opacity: 1; }
        12.5%, 100% { opacity: 0; }
      }
      .msg-2 { animation: msgTwo 16s linear infinite; }
      @keyframes msgTwo {
        0%, 12.4%   { opacity: 0; }
        12.8%, 24.0%{ opacity: 1; }
        25.4%, 100% { opacity: 0; }
      }

      .fx-flash { animation: screenFlash 16s linear infinite; }
      @keyframes screenFlash {
        0%          { opacity: 0.95; }
        2.4%, 11.0% { opacity: 0; }
        11.5%       { opacity: 0.58; }
        12.7%, 23.0%{ opacity: 0; }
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

      /* ===== FASE 5: RETRATO ASCII ULTRA-HD (56.5% - 99.0%) ===== */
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
    <text x="22" y="4.5" fill="#F8FAFC" class="hud-label">PKM // <tspan fill="#FF7A00">JESVID</tspan> <tspan fill="#38BDF8">• ULTRA ASCII</tspan></text>
  </g>

  <g transform="translate(1090, 25)">
    <circle cx="-44" cy="0" r="5" fill="#FF7A00"/>
    <circle cx="-26" cy="0" r="5" fill="#F8FAFC"/>
    <circle cx="-8" cy="0" r="5" fill="#38BDF8" class="led-pulse"/>
  </g>

  <!-- Pantalla interior -->
  <rect x="24" y="48" width="1072" height="564" rx="12" fill="url(#arenaBg)" stroke="#1E3A8A" stroke-width="1.8"/>

  <g clip-path="url(#screenClip)">

    <!-- ========== FASE 1: BATALLA GARCHOMP (G4 espalda) VS SWAMPERT (G3 frente) ========== -->
    <g class="battle-scene">
      <!-- Plataformas de combate -->
      <ellipse cx="850" cy="272" rx="152" ry="34" fill="url(#padEnemy)" stroke="#38BDF8" stroke-width="2.2" stroke-opacity="0.58"/>
      <ellipse cx="265" cy="466" rx="164" ry="36" fill="url(#padPlayer)" stroke="#FF7A00" stroke-width="2.2" stroke-opacity="0.62"/>

      <!-- Sprite rival: Swampert (Gen 3 frente), apoyado sobre y=272 -->
      <g transform="translate(850, 272)">
        <g class="swampert-unit">
          <image x="-105" y="-210" width="210" height="210" href="data:image/png;base64,__SWAMPERT_B64__"/>
        </g>
      </g>

      <!-- Sprite jugador: Garchomp (Gen 4 espalda), apoyado sobre y=466 -->
      <g transform="translate(265, 468)">
        <g class="garchomp-unit">
          <image x="-124" y="-248" width="248" height="248" href="data:image/png;base64,__GARCHOMP_B64__"/>
        </g>
      </g>

      <!-- 3 Tajos de Dragon Claw sobre Swampert -->
      <path d="M 768 102 Q 848 162 932 234" pathLength="100" fill="none" stroke="url(#slashGrad)" stroke-width="14" stroke-linecap="round" class="claw-1"/>
      <path d="M 786 84  Q 866 146 950 220" pathLength="100" fill="none" stroke="url(#slashGrad)" stroke-width="12" stroke-linecap="round" class="claw-2"/>
      <path d="M 750 120 Q 832 180 912 252" pathLength="100" fill="none" stroke="url(#slashGrad)" stroke-width="12" stroke-linecap="round" class="claw-3"/>

      <!-- Destello de impacto sobre Swampert -->
      <g transform="translate(850, 174)">
        <g class="impact-burst">
          <polygon points="0,-64 15,-15 64,0 15,15 0,64 -15,15 -64,0 -15,-15" fill="#FF7A00"/>
          <polygon points="0,-42 11,-11 42,0 11,11 0,42 -11,11 -42,0 -11,-11" fill="#38BDF8" transform="rotate(45)"/>
          <circle cx="0" cy="0" r="15" fill="#FFFFFF"/>
        </g>
      </g>

      <!-- HUD Rival: Swampert -->
      <g transform="translate(60, 78)">
        <rect x="0" y="0" width="336" height="84" rx="10" fill="#0B152B" fill-opacity="0.93" stroke="#38BDF8" stroke-width="2.2"/>
        <text x="18" y="31" fill="#F8FAFC" class="battle-name">SWAMPERT</text>
        <text x="318" y="31" fill="#38BDF8" class="battle-lvl" text-anchor="end">Lv.78 [G3]</text>
        <text x="18" y="59" fill="#FF7A00" class="hud-label">HP</text>
        <rect x="58" y="47" width="258" height="14" rx="7" fill="#1E293B" stroke="#F8FAFC" stroke-width="1.2"/>
        <g transform="translate(60, 49)">
          <rect x="0" y="0" width="254" height="10" rx="5" class="enemy-hp-fill"/>
        </g>
      </g>

      <!-- HUD Jugador: Garchomp -->
      <g transform="translate(718, 412)">
        <rect x="0" y="0" width="342" height="84" rx="10" fill="#0B152B" fill-opacity="0.93" stroke="#FF7A00" stroke-width="2.2"/>
        <text x="18" y="31" fill="#F8FAFC" class="battle-name">GARCHOMP</text>
        <text x="324" y="31" fill="#FF7A00" class="battle-lvl" text-anchor="end">Lv.78 [G4]</text>
        <text x="18" y="59" fill="#38BDF8" class="hud-label">HP</text>
        <rect x="58" y="47" width="264" height="14" rx="7" fill="#1E293B" stroke="#F8FAFC" stroke-width="1.2"/>
        <rect x="60" y="49" width="260" height="10" rx="5" fill="#38BDF8"/>
      </g>

      <!-- Caja de diálogo inferior -->
      <g transform="translate(60, 520)">
        <rect x="0" y="0" width="1000" height="72" rx="10" fill="#091326" stroke="#F8FAFC" stroke-width="2.5"/>
        <rect x="6" y="6" width="988" height="60" rx="7" fill="none" stroke="#1D4ED8" stroke-width="2"/>
        <text x="34" y="44" fill="#F8FAFC" class="battle-msg msg-1">GARCHOMP used <tspan fill="#FF7A00">DRAGON CLAW</tspan>!</text>
        <text x="34" y="44" fill="#F8FAFC" class="battle-msg msg-2">A <tspan fill="#38BDF8">critical hit!</tspan></text>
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
        description="Genera assets/jesvid-ascii.svg con Garchomp (espalda G4) vs Swampert (frente G3) + retrato ASCII 140x86"
    )
    parser.add_argument("--avatar", help="Ruta local a tu foto (por defecto descarga la de GitHub)")
    parser.add_argument("--garchomp", help="Ruta local al PNG de espalda de Garchomp (Gen 4)")
    parser.add_argument("--swampert", help="Ruta local al PNG de frente de Swampert (Gen 3)")
    parser.add_argument("--invert", action="store_true", default=DEFAULT_INVERT, help="Invierte luces y sombras")
    parser.add_argument("--contrast", type=float, default=DEFAULT_CONTRAST, help="Contraste (ej. 1.38)")
    parser.add_argument("--gamma", type=float, default=DEFAULT_GAMMA, help="Gamma (<1 levanta sombras, >1 oscurece)")
    parser.add_argument("--zoom", type=float, default=DEFAULT_ZOOM, help="Zoom al rostro (0.6 a 1.0)")
    parser.add_argument("--y-bias", type=float, default=DEFAULT_Y_BIAS, help="Desplazamiento vertical (-0.15 sube, +0.15 baja)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print("1/4 Cargando tu foto de perfil...")
    avatar_img = load_image(args.avatar, [AVATAR_URL], "avatar de GitHub", "RGB")
    gray = preprocess_avatar(
        avatar_img, args.invert, args.contrast, args.gamma, args.zoom, args.y_bias
    )

    print("2/4 Cargando y embebiendo sprites (Garchomp G4 espalda / Swampert G3 frente)...")
    garchomp_img = load_image(args.garchomp, GARCHOMP_BACK_URLS, "Garchomp (Gen 4 back)", "RGBA")
    swampert_img = load_image(args.swampert, SWAMPERT_FRONT_URLS, "Swampert (Gen 3 front)", "RGBA")
    garchomp_b64 = encode_sprite_base64(garchomp_img)
    swampert_b64 = encode_sprite_base64(swampert_img)

    print(f"3/4 Construyendo SVG ({COLS}x{ROWS} = {COLS * ROWS:,} caracteres)...")
    svg = (
        SVG_TEMPLATE
        .replace("__GARCHOMP_B64__", garchomp_b64)
        .replace("__SWAMPERT_B64__", swampert_b64)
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

    print("4/4 Guardando archivo...")
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Listo: {OUTPUT_PATH} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()