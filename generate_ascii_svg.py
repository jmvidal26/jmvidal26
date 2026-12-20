import html
import sys
import urllib.request
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageEnhance, ImageOps

USERNAME = "jmvidal26"
OUTPUT_PATH = Path("assets/jesvid-ascii.svg")

# Ajusta si tu foto tiene fondo muy blanco (pon INVERT = True) o cambia contraste
INVERT = False
CONTRAST_BOOST = 1.35

# Resolución de la cuadrícula ASCII (proporción cuadrada para no deformar la cara)
COLS = 58
ROWS = 34
ROW_H = 10.0

# Caracteres ordenados de menor a mayor densidad visual
ASCII_RAMP = " .:-=+*#%@"
MORPH_CHARS = "jesvid#@%*+=:"


def load_avatar(source: str | None = None) -> Image.Image:
    if source:
        return Image.open(source).convert("RGB")
    url = f"https://github.com/{USERNAME}.png?size=400"
    req = urllib.request.Request(url, headers={"User-Agent": "jesvid-ascii-generator"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return Image.open(BytesIO(resp.read())).convert("RGB")


def preprocess_gray(img: Image.Image) -> Image.Image:
    # Recorte cuadrado centrado
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side))

    gray = img.convert("L")
    if INVERT:
        gray = ImageOps.invert(gray)
    gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = ImageEnhance.Contrast(gray).enhance(CONTRAST_BOOST)
    return gray.resize((COLS, ROWS), Image.Resampling.LANCZOS)


def pixel_to_char_and_color(val: int) -> tuple[str, str]:
    idx = int((val / 255) * (len(ASCII_RAMP) - 1))
    ch = ASCII_RAMP[idx]
    # Paleta PKM: blanco (luces), naranja (medios altos), celeste y azul rey (sombras)
    if val >= 205:
        return ch, "#F8FAFC"
    if val >= 145:
        return ch, "#FF7A00"
    if val >= 85:
        return ch, "#38BDF8"
    if val >= 35:
        return ch, "#1D4ED8"
    return " ", "#0B1220"


def y_start() -> float:
    return -((ROWS - 1) * ROW_H) / 2 + 3.5


def build_portrait_rows(gray: Image.Image) -> str:
    pixels = gray.load()
    base_y = y_start()
    lines = []
    for r in range(ROWS):
        spans = []
        curr_color = None
        buf = []
        for c in range(COLS):
            ch, color = pixel_to_char_and_color(pixels[c, r])
            if ch == " ":
                color = curr_color or "#F8FAFC"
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
    lines = []
    pattern = "jesvid"
    for r in range(ROWS):
        shift = (r * 2) % len(pattern)
        raw = ((pattern[shift:] + pattern[:shift]) * ((COLS // len(pattern)) + 2))[:COLS]
        color = "#FF7A00" if r % 2 == 0 else "#F8FAFC"
        y = base_y + r * ROW_H
        lines.append(
            f'<text x="0" y="{y:.1f}" text-anchor="middle" fill="{color}" xml:space="preserve">{html.escape(raw)}</text>'
        )
    return "\n".join(lines)


def build_morph_grid(seed_offset: int, palette: list[str]) -> str:
    base_y = y_start()
    lines = []
    for r in range(ROWS):
        spans = []
        for c in range(COLS):
            ch = MORPH_CHARS[(r * 13 + c * 7 + seed_offset) % len(MORPH_CHARS)]
            color = palette[(r + c * 3 + seed_offset) % len(palette)]
            spans.append(f'<tspan fill="{color}">{html.escape(ch)}</tspan>')
        y = base_y + r * ROW_H
        lines.append(
            f'<text x="0" y="{y:.1f}" text-anchor="middle" xml:space="preserve">{"".join(spans)}</text>'
        )
    return "\n".join(lines)


SVG_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 420" width="800" height="420" xml:space="preserve">
  <defs>
    <linearGradient id="borderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FF7A00"/>
      <stop offset="50%" stop-color="#F8FAFC"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>
    <linearGradient id="scanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0077B5" stop-opacity="0"/>
      <stop offset="20%" stop-color="#38BDF8" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="80%" stop-color="#FF7A00" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#FF7A00" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="screenClip">
      <rect x="20" y="42" width="760" height="340" rx="10"/>
    </clipPath>
    <style>
      text, tspan {
        font-family: 'Courier New', 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
        white-space: pre;
      }
      .ascii-layer text {
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0px;
      }
      .hero-letter {
        font-size: 72px;
        font-weight: 800;
        text-anchor: middle;
      }
      .hud-label {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1.5px;
      }

      /* 1. Escritura de 'jesvid' */
      .tc0 { animation: type0 10s infinite; }
      .tc1 { animation: type1 10s infinite; }
      .tc2 { animation: type2 10s infinite; }
      .tc3 { animation: type3 10s infinite; }
      .tc4 { animation: type4 10s infinite; }
      .tc5 { animation: type5 10s infinite; }
      @keyframes type0 { 0%, 1.9% { opacity: 0; } 2%, 100% { opacity: 1; } }
      @keyframes type1 { 0%, 4.9% { opacity: 0; } 5%, 100% { opacity: 1; } }
      @keyframes type2 { 0%, 7.9% { opacity: 0; } 8%, 100% { opacity: 1; } }
      @keyframes type3 { 0%, 10.9% { opacity: 0; } 11%, 100% { opacity: 1; } }
      @keyframes type4 { 0%, 13.9% { opacity: 0; } 14%, 100% { opacity: 1; } }
      @keyframes type5 { 0%, 16.9% { opacity: 0; } 17%, 100% { opacity: 1; } }

      .cursor {
        animation: cursorMove 10s infinite;
      }
      @keyframes cursorMove {
        0%, 1.9%   { opacity: 1; transform: translateX(-129.6px); }
        2%, 4.9%   { opacity: 0; transform: translateX(-86.4px); }
        5%, 7.9%   { opacity: 1; transform: translateX(-43.2px); }
        8%, 10.9%  { opacity: 0; transform: translateX(0px); }
        11%, 13.9% { opacity: 1; transform: translateX(43.2px); }
        14%, 16.9% { opacity: 0; transform: translateX(86.4px); }
        17%, 19%   { opacity: 1; transform: translateX(129.6px); }
        20%, 21.5% { opacity: 0; transform: translateX(129.6px); }
        22%        { opacity: 1; transform: translateX(129.6px); }
        23%, 100%  { opacity: 0; transform: translateX(129.6px); }
      }

      /* 2. 'jesvid' se encoge */
      .hero-wrap {
        animation: heroShrink 10s ease-in-out infinite;
      }
      @keyframes heroShrink {
        0%, 22%   { opacity: 1; transform: scale(1); }
        32%, 99%  { opacity: 0; transform: scale(0.14); }
        100%      { opacity: 0; transform: scale(1); }
      }

      /* 3. Se multiplica en cuadrícula 'jesvid' */
      .grid-jesvid {
        animation: gridSpawn 10s ease-out infinite;
      }
      @keyframes gridSpawn {
        0%, 21%   { opacity: 0; transform: scale(1.7); }
        29%, 36%  { opacity: 0.96; transform: scale(1); }
        41%, 100% { opacity: 0; transform: scale(0.95); }
      }

      /* 4. Cambia letras y colores (Naranja/Blanco -> Azul/Blanco) */
      .morph-a {
        animation: morphA 10s steps(2, end) infinite;
      }
      @keyframes morphA {
        0%, 35%   { opacity: 0; }
        39%, 46%  { opacity: 0.95; }
        50%, 100% { opacity: 0; }
      }
      .morph-b {
        animation: morphB 10s steps(2, end) infinite;
      }
      @keyframes morphB {
        0%, 44%   { opacity: 0; }
        48%, 55%  { opacity: 0.95; }
        60%, 100% { opacity: 0; }
      }

      /* Escáner tipo Pokédex */
      .scanline {
        animation: scanSweep 10s linear infinite;
      }
      @keyframes scanSweep {
        0%, 34%   { opacity: 0; transform: translateY(0px); }
        36%       { opacity: 0.9; transform: translateY(0px); }
        56%       { opacity: 0.9; transform: translateY(336px); }
        59%, 100% { opacity: 0; transform: translateY(336px); }
      }

      /* 5. Revelado final de tu cara en ASCII */
      .portrait-final {
        animation: faceReveal 10s ease-out infinite;
      }
      @keyframes faceReveal {
        0%, 51%   { opacity: 0; transform: scale(0.96); }
        59%, 91%  { opacity: 1; transform: scale(1); }
        97%, 100% { opacity: 0; transform: scale(1); }
      }

      .led-pulse {
        animation: pulseLed 1.8s ease-in-out infinite;
      }
      @keyframes pulseLed {
        0%, 100% { opacity: 1; }
        50%      { opacity: 0.35; }
      }
    </style>
  </defs>

  <!-- Marco PKM -->
  <rect x="2" y="2" width="796" height="416" rx="16" fill="#0B1220" stroke="url(#borderGrad)" stroke-width="3"/>

  <!-- Barra superior -->
  <g transform="translate(26, 22)">
    <!-- Mini Pokéball (naranja / blanco / azul) -->
    <circle cx="0" cy="0" r="10" fill="#F8FAFC" stroke="#0B1220" stroke-width="1.5"/>
    <path d="M -10 0 A 10 10 0 0 1 10 0 Z" fill="#FF7A00"/>
    <line x1="-10" y1="0" x2="10" y2="0" stroke="#0B1220" stroke-width="2.2"/>
    <circle cx="0" cy="0" r="3.6" fill="#F8FAFC" stroke="#0B1220" stroke-width="1.8"/>
    <circle cx="0" cy="0" r="1.4" fill="#38BDF8" class="led-pulse"/>
    <text x="20" y="4" fill="#F8FAFC" class="hud-label">PKM // <tspan fill="#FF7A00">JESVID</tspan></text>
  </g>

  <g transform="translate(774, 22)">
    <circle cx="-38" cy="0" r="4" fill="#FF7A00"/>
    <circle cx="-22" cy="0" r="4" fill="#F8FAFC"/>
    <circle cx="-6" cy="0" r="4" fill="#38BDF8" class="led-pulse"/>
  </g>

  <!-- Pantalla interior -->
  <rect x="20" y="42" width="760" height="340" rx="10" fill="#080E1A" stroke="#1E3A8A" stroke-width="1.5"/>

  <!-- Detalles decorativos laterales PKM -->
  <g opacity="0.22">
    <circle cx="90" cy="212" r="56" fill="none" stroke="#38BDF8" stroke-width="2"/>
    <line x1="34" y1="212" x2="146" y2="212" stroke="#38BDF8" stroke-width="2"/>
    <circle cx="90" cy="212" r="14" fill="#080E1A" stroke="#FF7A00" stroke-width="2"/>

    <circle cx="710" cy="212" r="56" fill="none" stroke="#FF7A00" stroke-width="2"/>
    <line x1="654" y1="212" x2="766" y2="212" stroke="#FF7A00" stroke-width="2"/>
    <circle cx="710" cy="212" r="14" fill="#080E1A" stroke="#F8FAFC" stroke-width="2"/>
  </g>

  <!-- Área animada centrada -->
  <g clip-path="url(#screenClip)">
    <g transform="translate(400, 212)">
      <!-- Fase 1 y 2a: 'jesvid' escribiéndose y encogiéndose -->
      <g class="hero-wrap">
        <text x="-108.0" y="22" fill="#F8FAFC" class="hero-letter tc0">j</text>
        <text x="-64.8"  y="22" fill="#F8FAFC" class="hero-letter tc1">e</text>
        <text x="-21.6"  y="22" fill="#38BDF8" class="hero-letter tc2">s</text>
        <text x="21.6"   y="22" fill="#FF7A00" class="hero-letter tc3">v</text>
        <text x="64.8"   y="22" fill="#FF7A00" class="hero-letter tc4">i</text>
        <text x="108.0"  y="22" fill="#F8FAFC" class="hero-letter tc5">d</text>
        <rect x="0" y="-34" width="6" height="68" rx="2" fill="#38BDF8" class="cursor"/>
      </g>

      <!-- Fase 2b: cuadrícula multiplicada 'jesvid' -->
      <g class="ascii-layer grid-jesvid">
        __GRID_JESVID__
      </g>

      <!-- Fase 3a: letras cambiantes (naranja / blanco) -->
      <g class="ascii-layer morph-a">
        __MORPH_A__
      </g>

      <!-- Fase 3b: letras cambiantes (azul / blanco / naranja) -->
      <g class="ascii-layer morph-b">
        __MORPH_B__
      </g>

      <!-- Fase 4: tu cara real en ASCII -->
      <g class="ascii-layer portrait-final">
        __PORTRAIT__
      </g>
    </g>

    <!-- Línea de escaneo -->
    <rect x="20" y="42" width="760" height="5" fill="url(#scanGrad)" class="scanline"/>
  </g>

  <!-- Barra inferior -->
  <text x="28" y="403" fill="#38BDF8" class="hud-label">@__USERNAME__</text>
  <text x="772" y="403" fill="#FF7A00" class="hud-label" text-anchor="end">ASCII EVOLUTION</text>
</svg>
"""


def main() -> None:
    source = sys.argv[1] if len(sys.argv) > 1 else None
    img = load_avatar(source)
    gray = preprocess_gray(img)

    svg = (
        SVG_TEMPLATE
        .replace("__GRID_JESVID__", build_jesvid_grid())
        .replace("__MORPH_A__", build_morph_grid(3, ["#FF7A00", "#F8FAFC", "#FB923C"]))
        .replace("__MORPH_B__", build_morph_grid(11, ["#38BDF8", "#1D4ED8", "#F8FAFC", "#FF7A00"]))
        .replace("__PORTRAIT__", build_portrait_rows(gray))
        .replace("__USERNAME__", USERNAME)
    )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Generado correctamente: {OUTPUT_PATH} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()
