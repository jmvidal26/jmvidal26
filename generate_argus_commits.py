from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import random
import urllib.request
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

USERNAME = "jmvidal26"
OUTPUT_PATH = Path("assets/argus-commits.svg")
DEFAULT_HELMET_PATH = Path("assets/argus_source.png")

# Lienzo general
VIEW_W = 1080
VIEW_H = 290

# Zona izquierda: retrato ASCII de Argus
HELM_COLS = 72
HELM_ROWS = 45
HELM_FONT = 5.0          # Ancho monospace ~0.60 * 5.0 = 3.0px -> ~216px ancho
HELM_ROW_H = 4.6         # 45 * 4.6 = 207px alto (proporción casi 1:1)
HELM_CX = 136.0
HELM_CY = 160.0
HELM_W = HELM_COLS * HELM_FONT * 0.60
HELM_H = HELM_ROWS * HELM_ROW_H
HELM_X0 = HELM_CX - HELM_W / 2.0
HELM_Y0 = HELM_CY - HELM_H / 2.0

# Zona derecha: cuadrícula de 53 semanas x 7 días
GRID_X = 278.0
GRID_Y = 108.0
CELL = 11.5
GAP = 3.0
STEP = CELL + GAP

# Rampa ASCII limpia (sin caracteres que requieran entidades XML largas)
HELM_RAMP = " .,:;-~=+*oxX#%W@"

MONTH_NAMES = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

THEMES = {
    "argus": {
        "bg_outer": "#060B0D",
        "bg_inner": "#040808",
        "frame_a": "#00E676",
        "frame_b": "#B9F6CA",
        "frame_c": "#10B981",
        "visor_core": "#F2FFF9",
        "visor_glow": "#00E676",
        "beam_start": "#69F0AE",
        "beam_mid": "#00E676",
        "beam_end": "#059669",
        "wave_core": "#E6FFF4",
        "accent_text": "#4ADE80",
        "muted_text": "#6EE7B7",
        "empty_fill": "#0D1714",
        "empty_stroke": "#162B23",
        "levels": {
            1: "#0B4F32",
            2: "#10B981",
            3: "#34D399",
            4: "#D1FAE5",
        },
        "helm_stops": [
            (40, "#101A1D"),
            (72, "#1C2E33"),
            (108, "#2C474C"),
            (145, "#426869"),
            (182, "#5E968A"),
            (218, "#86C9AF"),
            (256, "#CFFAE8"),
        ],
        "legend_label": "ARGUS // ASCII VISOR CHARGE",
    },
    "pkm": {
        "bg_outer": "#0B1220",
        "bg_inner": "#070E1C",
        "frame_a": "#FF7A00",
        "frame_b": "#FFFFFF",
        "frame_c": "#38BDF8",
        "visor_core": "#FFFFFF",
        "visor_glow": "#FF7A00",
        "beam_start": "#FFFFFF",
        "beam_mid": "#FF7A00",
        "beam_end": "#38BDF8",
        "wave_core": "#FFFFFF",
        "accent_text": "#FF7A00",
        "muted_text": "#38BDF8",
        "empty_fill": "#101B33",
        "empty_stroke": "#1E3A8A",
        "levels": {
            1: "#1D4ED8",
            2: "#38BDF8",
            3: "#FF7A00",
            4: "#FFFFFF",
        },
        "helm_stops": [
            (40, "#111D38"),
            (76, "#1E3A8A"),
            (114, "#2563EB"),
            (150, "#EA580C"),
            (184, "#FF7A00"),
            (218, "#FDBA74"),
            (256, "#FFFFFF"),
        ],
        "legend_label": "PKM // ASCII VISOR CHARGE",
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""


def require_pillow():
    try:
        from PIL import Image, ImageEnhance, ImageFilter, ImageOps
        return Image, ImageEnhance, ImageFilter, ImageOps
    except ImportError as exc:
        raise SystemExit(
            "Para convertir tu imagen real de Argus a ASCII instala Pillow primero: pip install pillow"
        ) from exc


def fetch_contributions(username: str, token: str) -> tuple[int, list[list[dict]]]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "argus-commits-svg/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"Error de GitHub GraphQL: {data['errors']}")

    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(calendar["totalContributions"])
    weeks: list[list[dict]] = []
    for week in calendar["weeks"]:
        days = []
        for day in week["contributionDays"]:
            lvl = LEVEL_MAP.get(day["contributionLevel"], 0)
            days.append(
                {
                    "date": day["date"],
                    "count": int(day["contributionCount"]),
                    "level": lvl,
                }
            )
        weeks.append(days)
    return total, weeks


def generate_demo_contributions(seed: int = 26) -> tuple[int, list[list[dict]]]:
    rng = random.Random(seed)
    today = date.today()
    start = today - timedelta(days=52 * 7 + (today.weekday() + 1) % 7)
    weeks: list[list[dict]] = []
    total = 0
    for w in range(53):
        days = []
        for d in range(7):
            cur = start + timedelta(days=w * 7 + d)
            if cur > today:
                break
            roll = rng.random()
            if roll < 0.36:
                lvl, cnt = 0, 0
            elif roll < 0.62:
                lvl, cnt = 1, rng.randint(1, 2)
            elif roll < 0.82:
                lvl, cnt = 2, rng.randint(3, 5)
            elif roll < 0.94:
                lvl, cnt = 3, rng.randint(6, 9)
            else:
                lvl, cnt = 4, rng.randint(10, 18)
            total += cnt
            days.append({"date": cur.isoformat(), "count": cnt, "level": lvl})
        if days:
            weeks.append(days)
    return total, weeks


def crop_helmet_rgba(
    path: Path, zoom: float, x_bias: float, y_bias: float, flip: bool
):
    Image, _, _, ImageOps = require_pillow()
    rgba = Image.open(path).convert("RGBA")
    w, h = rgba.size
    base_side = min(w, h)
    crop_side = max(48, int(base_side * min(1.0, max(0.35, zoom))))

    cx = w // 2 + int(w * x_bias)
    cy = h // 2 + int(h * y_bias)
    left = max(0, min(w - crop_side, cx - crop_side // 2))
    top = max(0, min(h - crop_side, cy - crop_side // 2))
    rgba = rgba.crop((left, top, left + crop_side, top + crop_side))

    if flip:
        rgba = ImageOps.mirror(rgba)
    return rgba


def vignette_factor(nx: float, ny: float) -> float:
    """Difumina los bordes del recorte para fundir el casco en el fondo oscuro."""
    dist = math.sqrt(nx * nx + ny * ny)
    if dist <= 0.72:
        return 1.0
    if dist >= 1.15:
        return 0.0
    t = (1.15 - dist) / (1.15 - 0.72)
    return t * t


def detect_visor_pixels(
    rgb_pixels,
    alpha_pixels,
    gray_pixels,
    cols: int,
    rows: int,
    visor_mode: str,
) -> tuple[list[list[bool]], float, float]:
    """Localiza los píxeles luminosos del visor para animarlos y originar el haz."""
    mask = [[False] * cols for _ in range(rows)]
    green_candidates: list[tuple[int, int, float]] = []
    bright_candidates: list[tuple[int, int, float]] = []

    for r in range(rows):
        ny = (r + 0.5) / rows * 2.0 - 1.0
        v_y = (r + 0.5) / rows
        for c in range(cols):
            if alpha_pixels[c, r] < 80:
                continue
            nx = (c + 0.5) / cols * 2.0 - 1.0
            v_x = (c + 0.5) / cols
            if vignette_factor(nx, ny) < 0.35:
                continue

            red, green, blue = rgb_pixels[c, r]
            lum = gray_pixels[c, r]

            # Brillo verde esmeralda característico del visor de Argus
            if green >= 105 and green > red * 1.18 and green > blue * 1.05:
                score = (green - max(red, blue) * 0.72) * (green / 255.0)
                if 0.16 <= v_x <= 0.90 and 0.18 <= v_y <= 0.78:
                    green_candidates.append((c, r, score))

            # Alternativa para skins sin verde o imágenes en blanco y negro
            if lum >= 205 and 0.22 <= v_x <= 0.88 and 0.22 <= v_y <= 0.74:
                bright_candidates.append((c, r, float(lum)))

    total_cells = cols * rows
    use_green = visor_mode == "green" or (
        visor_mode == "auto" and 6 <= len(green_candidates) <= total_cells * 0.14
    )

    chosen = green_candidates if use_green else bright_candidates
    if len(chosen) > total_cells * 0.12:
        chosen = sorted(chosen, key=lambda item: item[2], reverse=True)[: int(total_cells * 0.08)]

    w_sum = 0.0
    x_sum = 0.0
    y_sum = 0.0
    for c, r, weight in chosen:
        mask[r][c] = True
        w_sum += weight
        x_sum += ((c + 0.5) / cols) * weight
        y_sum += ((r + 0.5) / rows) * weight

    if w_sum > 0:
        vx = x_sum / w_sum
        vy = y_sum / w_sum
    else:
        vx, vy = 0.60, 0.46

    return mask, vx, vy


def pick_helmet_color(val: int, stops: list[tuple[int, str]]) -> str:
    for limit, color in stops:
        if val < limit:
            return color
    return stops[-1][1]


def build_helmet_ascii(
    path: Path,
    theme: dict,
    zoom: float,
    x_bias: float,
    y_bias: float,
    flip: bool,
    contrast: float,
    gamma: float,
    edge_boost: float,
    bg_threshold: int,
    visor_mode: str,
    visor_override: tuple[float | None, float | None],
) -> tuple[str, str, float, float]:
    Image, ImageEnhance, ImageFilter, ImageOps = require_pillow()

    rgba = crop_helmet_rgba(path, zoom, x_bias, y_bias, flip)
    alpha_full = rgba.split()[-1]

    # Componer transparencias sobre negro puro
    rgb_full = Image.new("RGB", rgba.size, (0, 0, 0))
    rgb_full.paste(rgba, mask=alpha_full)

    # Preparar escala de grises + bordes para resaltar cuernos y placas oscuras
    work_w, work_h = HELM_COLS * 4, HELM_ROWS * 4
    rgb_work = rgb_full.resize((work_w, work_h), Image.Resampling.LANCZOS)
    gray_work = rgb_work.convert("L")
    gray_work = ImageOps.autocontrast(gray_work, cutoff=1.0)
    lut = [min(255, max(0, int(((i / 255.0) ** gamma) * 255))) for i in range(256)]
    gray_work = gray_work.point(lut)
    gray_work = gray_work.filter(ImageFilter.UnsharpMask(radius=1.4, percent=150, threshold=2))
    gray_work = ImageEnhance.Contrast(gray_work).enhance(contrast)

    edges_work = gray_work.filter(ImageFilter.FIND_EDGES)

    # Muestrear a resolución final ASCII
    rgb_s = rgb_work.resize((HELM_COLS, HELM_ROWS), Image.Resampling.LANCZOS)
    alpha_s = alpha_full.resize((HELM_COLS, HELM_ROWS), Image.Resampling.LANCZOS)
    gray_s = gray_work.resize((HELM_COLS, HELM_ROWS), Image.Resampling.LANCZOS)
    edges_s = edges_work.resize((HELM_COLS, HELM_ROWS), Image.Resampling.LANCZOS)

    rgb_px = rgb_s.load()
    alpha_px = alpha_s.load()
    gray_px = gray_s.load()
    edges_px = edges_s.load()

    visor_mask, auto_vx, auto_vy = detect_visor_pixels(
        rgb_px, alpha_px, gray_px, HELM_COLS, HELM_ROWS, visor_mode
    )

    vx = visor_override[0] if visor_override[0] is not None else auto_vx
    vy = visor_override[1] if visor_override[1] is not None else auto_vy
    vx = max(0.20, min(0.92, vx))
    vy = max(0.18, min(0.80, vy))

    vx_svg = HELM_X0 + vx * HELM_W
    vy_svg = HELM_Y0 + vy * HELM_H

    base_y_start = HELM_CY - ((HELM_ROWS - 1) * HELM_ROW_H) / 2.0 + HELM_FONT * 0.35
    stops = theme["helm_stops"]
    base_lines: list[str] = []
    visor_lines: list[str] = []

    for r in range(HELM_ROWS):
        ny = (r + 0.5) / HELM_ROWS * 2.0 - 1.0
        y = base_y_start + r * HELM_ROW_H

        b_spans: list[str] = []
        b_color: str | None = None
        b_buf: list[str] = []

        v_spans: list[str] = []
        v_color: str | None = None
        v_buf: list[str] = []
        has_visor = False

        for c in range(HELM_COLS):
            nx = (c + 0.5) / HELM_COLS * 2.0 - 1.0
            vig = vignette_factor(nx, ny)
            a_val = alpha_px[c, r] / 255.0

            base_val = gray_px[c, r] + edges_px[c, r] * edge_boost
            val = int(min(255.0, base_val * vig * a_val))

            if val < bg_threshold:
                ch = " "
                col = b_color or stops[0][1]
            else:
                idx = int((val / 255.0) * (len(HELM_RAMP) - 1))
                ch = HELM_RAMP[max(1, idx)]
                col = pick_helmet_color(val, stops)

            if col != b_color:
                if b_buf:
                    b_spans.append(f'<tspan fill="{b_color}">{html.escape("".join(b_buf))}</tspan>')
                b_color = col
                b_buf = [ch]
            else:
                b_buf.append(ch)

            # Capa emisiva separada únicamente con los píxeles del visor
            if visor_mask[r][c] and ch != " ":
                has_visor = True
                v_ch = "@" if val >= 200 else "#" if val >= 150 else "*"
                v_col = theme["visor_core"] if val >= 195 else theme["visor_glow"]
            else:
                v_ch = " "
                v_col = v_color or theme["visor_glow"]

            if v_col != v_color:
                if v_buf:
                    v_spans.append(f'<tspan fill="{v_color}">{html.escape("".join(v_buf))}</tspan>')
                v_color = v_col
                v_buf = [v_ch]
            else:
                v_buf.append(v_ch)

        if b_buf:
            b_spans.append(f'<tspan fill="{b_color}">{html.escape("".join(b_buf))}</tspan>')
        base_lines.append(
            f'<text x="{HELM_CX:.1f}" y="{y:.1f}" text-anchor="middle" xml:space="preserve">{"".join(b_spans)}</text>'
        )

        if has_visor and v_buf:
            v_spans.append(f'<tspan fill="{v_color}">{html.escape("".join(v_buf))}</tspan>')
            visor_lines.append(
                f'<text x="{HELM_CX:.1f}" y="{y:.1f}" text-anchor="middle" xml:space="preserve">{"".join(v_spans)}</text>'
            )

    base_svg = f'<g class="helm-ascii">{"".join(base_lines)}</g>'
    visor_svg = f'<g class="helm-ascii visor-lit">{"".join(visor_lines)}</g>'
    return base_svg, visor_svg, vx_svg, vy_svg


def build_helmet_image(
    path: Path,
    zoom: float,
    x_bias: float,
    y_bias: float,
    flip: bool,
    visor_override: tuple[float | None, float | None],
) -> tuple[str, str, float, float]:
    """Modo opcional: embebe la imagen real con difuminado radial en Base64."""
    Image, _, _, _ = require_pillow()
    rgba = crop_helmet_rgba(path, zoom, x_bias, y_bias, flip)
    target = 300
    rgba = rgba.resize((target, target), Image.Resampling.LANCZOS)

    # Máscara alfa radial para fundir bordes con el fondo
    r_px = rgba.load()
    for y in range(target):
        ny = (y + 0.5) / target * 2.0 - 1.0
        for x in range(target):
            nx = (x + 0.5) / target * 2.0 - 1.0
            vig = vignette_factor(nx, ny)
            red, green, blue, alpha = r_px[x, y]
            r_px[x, y] = (red, green, blue, int(alpha * vig))

    buf = BytesIO()
    rgba.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    vx = visor_override[0] if visor_override[0] is not None else 0.62
    vy = visor_override[1] if visor_override[1] is not None else 0.46
    size = 212.0
    vx_svg = (HELM_CX - size / 2.0) + vx * size
    vy_svg = (HELM_CY - size / 2.0) + vy * size

    base_svg = (
        f'<image x="{HELM_CX - size / 2.0:.1f}" y="{HELM_CY - size / 2.0:.1f}" '
        f'width="{size:.1f}" height="{size:.1f}" href="data:image/png;base64,{b64}"/>'
    )
    return base_svg, "", vx_svg, vy_svg


def build_minimal_core(theme: dict) -> tuple[str, str, float, float]:
    """Respaldo minimalista si todavía no pasaste --helmet (sin polígonos feos)."""
    vx_svg = 148.0
    vy_svg = 157.0
    base_svg = (
        f'<text x="{HELM_CX:.1f}" y="{HELM_CY - 8:.1f}" text-anchor="middle" '
        f'fill="{theme["muted_text"]}" class="hud-sm" opacity="0.65">PASA --helmet argus.png</text>'
        f'<text x="{HELM_CX:.1f}" y="{HELM_CY + 10:.1f}" text-anchor="middle" '
        f'fill="{theme["accent_text"]}" class="hud-sm" opacity="0.80">PARA EL CASCO EN ASCII</text>'
    )
    visor_svg = (
        f'<g class="visor-lit">'
        f'<rect x="{vx_svg - 3:.1f}" y="{vy_svg - 26:.1f}" width="6" height="52" rx="3" fill="{theme["visor_glow"]}"/>'
        f'<rect x="{vx_svg - 1.5:.1f}" y="{vy_svg - 18:.1f}" width="3" height="36" rx="1.5" fill="{theme["visor_core"]}"/>'
        f'</g>'
    )
    return base_svg, visor_svg, vx_svg, vy_svg


def build_svg(
    username: str,
    total: int,
    weeks: list[list[dict]],
    theme_name: str,
    helmet_base_svg: str,
    helmet_visor_svg: str,
    vx_svg: float,
    vy_svg: float,
) -> str:
    t = THEMES[theme_name]
    num_weeks = max(1, len(weeks))
    grid_w = num_weeks * STEP - GAP
    grid_h = 7 * STEP - GAP
    beam_end_x = GRID_X + grid_w + 14.0
    beam_origin_x = max(60.0, min(GRID_X - 24.0, vx_svg))
    beam_origin_y = max(92.0, min(222.0, vy_svg))
    beam_span = beam_end_x - beam_origin_x

    t_sweep_start = 16.4
    t_sweep_end = 58.0

    css_cols: list[str] = []
    base_tiles: list[str] = []
    lit_groups: list[str] = []
    month_labels: list[str] = []
    prev_month: int | None = None
    last_label_x = -40.0

    for w, days in enumerate(weeks):
        x = GRID_X + w * STEP
        cx = x + CELL / 2.0

        if days:
            month_num = int(days[0]["date"].split("-")[1])
            if month_num != prev_month and (x - last_label_x) >= 34.0:
                month_labels.append(
                    f'<text x="{x:.1f}" y="{GRID_Y - 12:.1f}" fill="{t["muted_text"]}" class="month-txt">{MONTH_NAMES[month_num]}</text>'
                )
                prev_month = month_num
                last_label_x = x

        frac = max(0.02, min(0.98, (cx - beam_origin_x) / beam_span))
        t_hit = t_sweep_start + frac * (t_sweep_end - t_sweep_start)
        t_pre = max(0.0, t_hit - 0.9)
        t_peak = min(82.0, t_hit + 1.0)
        t_settle = min(83.5, t_hit + 3.2)

        css_cols.append(
            f".c{w}{{animation:chg{w} 9s ease-out infinite;}}"
            f"@keyframes chg{w}{{0%,{t_pre:.2f}%{{opacity:0;}}"
            f"{t_peak:.2f}%{{opacity:1;}}"
            f"{t_settle:.2f}%,84%{{opacity:0.95;}}"
            f"92.5%,100%{{opacity:0;}}}}"
        )

        active_rects: list[str] = []
        for d, day in enumerate(days):
            y = GRID_Y + d * STEP
            lvl = day["level"]
            base_tiles.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2.5" '
                f'fill="{t["empty_fill"]}" stroke="{t["empty_stroke"]}" stroke-width="0.6"/>'
            )
            if lvl > 0:
                color = t["levels"][lvl]
                if lvl == 4:
                    active_rects.append(
                        f'<rect x="{x - 1:.1f}" y="{y - 1:.1f}" width="{CELL + 2}" height="{CELL + 2}" rx="3" '
                        f'fill="{t["visor_glow"]}" opacity="0.45"/>'
                    )
                active_rects.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="2.5" fill="{color}"/>'
                )

        if active_rects:
            lit_groups.append(f'<g class="c{w}">{"".join(active_rects)}</g>')

    legend_x = GRID_X + grid_w - 88.0
    legend_y = GRID_Y + grid_h + 18.0
    legend_items = [
        f'<text x="{legend_x - 32:.1f}" y="{legend_y + 8.5:.1f}" fill="{t["muted_text"]}" class="hud-sm">Less</text>',
        f'<rect x="{legend_x:.1f}" y="{legend_y:.1f}" width="10" height="10" rx="2" fill="{t["empty_fill"]}" stroke="{t["empty_stroke"]}" stroke-width="0.8"/>',
    ]
    for i in range(1, 5):
        legend_items.append(
            f'<rect x="{legend_x + i * 14:.1f}" y="{legend_y:.1f}" width="10" height="10" rx="2" fill="{t["levels"][i]}"/>'
        )
    legend_items.append(
        f'<text x="{legend_x + 74:.1f}" y="{legend_y + 8.5:.1f}" fill="{t["muted_text"]}" class="hud-sm">More</text>'
    )

    safe_user = html.escape(username)
    total_str = f"{total:,}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW_W} {VIEW_H}" width="{VIEW_W}" height="{VIEW_H}" xml:space="preserve">
  <defs>
    <linearGradient id="frameGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['frame_a']}"/>
      <stop offset="50%" stop-color="{t['frame_b']}"/>
      <stop offset="100%" stop-color="{t['frame_c']}"/>
    </linearGradient>

    <radialGradient id="visorAura" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['visor_core']}" stop-opacity="0.92"/>
      <stop offset="30%" stop-color="{t['visor_glow']}" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="{t['visor_glow']}" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="beamFill" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['beam_start']}" stop-opacity="0.55"/>
      <stop offset="28%" stop-color="{t['beam_mid']}" stop-opacity="0.25"/>
      <stop offset="86%" stop-color="{t['beam_end']}" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="{t['beam_end']}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="waveLine" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['visor_glow']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['wave_core']}" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="{t['visor_glow']}" stop-opacity="0"/>
    </linearGradient>

    <clipPath id="coneClip">
      <polygon points="{beam_origin_x:.1f},{beam_origin_y - 6:.1f} {beam_end_x:.1f},{GRID_Y - 14:.1f} {beam_end_x:.1f},{GRID_Y + grid_h + 14:.1f} {beam_origin_x:.1f},{beam_origin_y + 6:.1f}"/>
    </clipPath>

    <clipPath id="gridClip">
      <rect x="{GRID_X - 4:.1f}" y="{GRID_Y - 6:.1f}" width="{grid_w + 8:.1f}" height="{grid_h + 12:.1f}" rx="6"/>
    </clipPath>

    <clipPath id="helmClip">
      <rect x="20" y="50" width="236" height="220" rx="10"/>
    </clipPath>

    <style>
      text, tspan {{
        font-family: 'Courier New', 'JetBrains Mono', 'Liberation Mono', 'DejaVu Sans Mono', monospace;
        white-space: pre;
      }}
      .helm-ascii text {{
        font-size: {HELM_FONT:.1f}px;
        font-weight: 700;
      }}
      .hud-title {{
        font-size: 12.5px;
        font-weight: 700;
        letter-spacing: 1.5px;
      }}
      .hud-sm {{
        font-size: 9.5px;
        font-weight: 700;
        letter-spacing: 0.4px;
      }}
      .month-txt {{
        font-size: 10px;
        font-weight: 700;
        opacity: 0.85;
      }}

      .visor-lit {{
        animation: visorIgnite 9s ease-in-out infinite;
      }}
      @keyframes visorIgnite {{
        0%, 2%      {{ opacity: 0.25; }}
        4.5%        {{ opacity: 0.72; }}
        6.8%        {{ opacity: 0.30; }}
        10.5%, 15%  {{ opacity: 0.96; }}
        16%, 62%    {{ opacity: 1; }}
        73%         {{ opacity: 0.82; }}
        84%         {{ opacity: 1; }}
        92.5%, 100% {{ opacity: 0.25; }}
      }}

      .visor-flare {{
        transform-origin: 0px 0px;
        animation: flareBurst 9s ease-out infinite;
      }}
      @keyframes flareBurst {{
        0%, 8%      {{ opacity: 0; transform: scale(0.35); }}
        14%         {{ opacity: 0.85; transform: scale(1.18); }}
        18%, 58%    {{ opacity: 0.65; transform: scale(1.0); }}
        84%         {{ opacity: 0.55; transform: scale(0.92); }}
        92.5%, 100% {{ opacity: 0; transform: scale(0.35); }}
      }}

      .beam-grow {{
        transform-origin: 0px 0px;
        animation: beamSweep 9s linear infinite;
      }}
      @keyframes beamSweep {{
        0%, 15.8%   {{ opacity: 0; transform: scaleX(0); }}
        16.4%       {{ opacity: 1; transform: scaleX(0.02); }}
        58.0%       {{ opacity: 0.90; transform: scaleX(1); }}
        70.0%       {{ opacity: 0.40; transform: scaleX(1); }}
        84.0%       {{ opacity: 0.52; transform: scaleX(1); }}
        92.5%, 100% {{ opacity: 0; transform: scaleX(1); }}
      }}

      .wave-bar {{
        animation: waveMove 9s linear infinite;
      }}
      @keyframes waveMove {{
        0%, 15.8%   {{ opacity: 0; transform: translateX(0px); }}
        16.4%       {{ opacity: 0.95; transform: translateX(0px); }}
        58.0%       {{ opacity: 0.95; transform: translateX({beam_span:.1f}px); }}
        60.2%, 100% {{ opacity: 0; transform: translateX({beam_span:.1f}px); }}
      }}

      .counter-badge {{
        animation: counterGlow 9s ease-out infinite;
      }}
      @keyframes counterGlow {{
        0%, 54%     {{ opacity: 0.42; }}
        61%, 84%    {{ opacity: 1; }}
        92.5%, 100% {{ opacity: 0.42; }}
      }}

      {"".join(css_cols)}
    </style>
  </defs>

  <!-- Marco exterior -->
  <rect x="2" y="2" width="{VIEW_W - 4}" height="{VIEW_H - 4}" rx="16" fill="{t['bg_outer']}" stroke="url(#frameGrad)" stroke-width="2.5"/>

  <!-- Barra superior -->
  <text x="26" y="28" fill="{t['accent_text']}" class="hud-title">{t['legend_label']}</text>
  <text x="{VIEW_W - 26}" y="28" fill="{t['frame_b']}" class="hud-title counter-badge" text-anchor="end">@{safe_user}  •  <tspan fill="{t['accent_text']}">{total_str}</tspan> COMMITS</text>
  <line x1="20" y1="39" x2="{VIEW_W - 20}" y2="39" stroke="url(#frameGrad)" stroke-opacity="0.32" stroke-width="1.2"/>

  <!-- Fondo interno -->
  <rect x="18" y="48" width="{VIEW_W - 36}" height="{VIEW_H - 66}" rx="10" fill="{t['bg_inner']}" stroke="{t['empty_stroke']}" stroke-width="1.2"/>

  <!-- Retrato / casco de Argus + aura detrás del visor -->
  <g clip-path="url(#helmClip)">
    <g transform="translate({beam_origin_x:.1f}, {beam_origin_y:.1f})">
      <ellipse cx="0" cy="0" rx="52" ry="30" fill="url(#visorAura)" class="visor-flare"/>
    </g>
    {helmet_base_svg}
    {helmet_visor_svg}
  </g>

  <!-- Cono de luz disparado hacia la cuadrícula -->
  <g clip-path="url(#coneClip)">
    <g transform="translate({beam_origin_x:.1f}, 0)">
      <rect x="0" y="{GRID_Y - 26:.1f}" width="{beam_span:.1f}" height="{grid_h + 52:.1f}" fill="url(#beamFill)" class="beam-grow"/>
      <line x1="0" y1="{beam_origin_y - 6:.1f}" x2="{beam_span:.1f}" y2="{GRID_Y - 12:.1f}" stroke="{t['visor_glow']}" stroke-width="1.4" stroke-opacity="0.48" class="beam-grow"/>
      <line x1="0" y1="{beam_origin_y + 6:.1f}" x2="{beam_span:.1f}" y2="{GRID_Y + grid_h + 12:.1f}" stroke="{t['visor_glow']}" stroke-width="1.4" stroke-opacity="0.48" class="beam-grow"/>
    </g>
    <rect x="{beam_origin_x - 3.5:.1f}" y="{GRID_Y - 18:.1f}" width="7" height="{grid_h + 36:.1f}" rx="3" fill="url(#waveLine)" class="wave-bar"/>
  </g>

  <!-- Etiquetas de mes + cuadrícula de commits -->
  <g>{"".join(month_labels)}</g>
  <g clip-path="url(#gridClip)">
    {"".join(base_tiles)}
    {"".join(lit_groups)}
  </g>

  <!-- Leyenda y pie -->
  <g>{"".join(legend_items)}</g>
  <text x="{GRID_X:.1f}" y="{legend_y + 8.5:.1f}" fill="{t['muted_text']}" class="hud-sm" opacity="0.72">LAST 53 WEEKS</text>
</svg>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera assets/argus-commits.svg usando una imagen real de Argus convertida a ASCII"
    )
    parser.add_argument("--user", default=USERNAME, help="Usuario de GitHub")
    parser.add_argument("--theme", choices=["argus", "pkm"], default="argus", help="argus (verde) o pkm (naranja/blanco/azul)")
    parser.add_argument("--helmet", help="Ruta a tu imagen real de Argus (PNG/JPG). Por defecto busca assets/argus_source.png")
    parser.add_argument("--mode", choices=["ascii", "image"], default="ascii", help="ascii (por defecto) o image (Base64)")
    parser.add_argument("--zoom", type=float, default=0.88, help="Zoom al casco (0.35 a 1.0)")
    parser.add_argument("--x-bias", type=float, default=0.0, help="Desplazamiento horizontal (-0.3 izq, +0.3 der)")
    parser.add_argument("--y-bias", type=float, default=-0.05, help="Desplazamiento vertical (-0.3 sube, +0.3 baja)")
    parser.add_argument("--flip", action="store_true", help="Voltea la imagen horizontalmente si Argus mira a la izquierda")
    parser.add_argument("--contrast", type=float, default=1.35, help="Contraste de la imagen ASCII")
    parser.add_argument("--gamma", type=float, default=0.90, help="Gamma (<1 levanta armadura oscura)")
    parser.add_argument("--edge-boost", type=float, default=0.32, help="Realce de bordes de cuernos y armadura (0.0 a 0.8)")
    parser.add_argument("--bg-threshold", type=int, default=22, help="Umbral de negro para recortar el fondo")
    parser.add_argument("--visor-mode", choices=["auto", "green", "bright"], default="auto", help="Detección del visor")
    parser.add_argument("--visor-x", type=float, help="Origen X manual del haz (0.20 a 0.92)")
    parser.add_argument("--visor-y", type=float, help="Origen Y manual del haz (0.18 a 0.80)")
    parser.add_argument("--demo", action="store_true", help="Usa commits simulados para previsualizar sin token")
    parser.add_argument("--output", default=str(OUTPUT_PATH), help="Ruta de salida del SVG")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    if args.demo:
        total, weeks = generate_demo_contributions()
        run_mode = "DEMO"
    elif token:
        total, weeks = fetch_contributions(args.user, token)
        run_mode = "REAL"
    else:
        raise SystemExit(
            "Falta GITHUB_TOKEN para leer commits reales. Para probar ahora usa --demo."
        )

    helmet_path = Path(args.helmet) if args.helmet else DEFAULT_HELMET_PATH
    theme = THEMES[args.theme]
    visor_override = (args.visor_x, args.visor_y)

    if helmet_path.exists():
        if args.mode == "ascii":
            h_base, h_visor, vx, vy = build_helmet_ascii(
                helmet_path,
                theme,
                args.zoom,
                args.x_bias,
                args.y_bias,
                args.flip,
                args.contrast,
                args.gamma,
                args.edge_boost,
                args.bg_threshold,
                args.visor_mode,
                visor_override,
            )
        else:
            h_base, h_visor, vx, vy = build_helmet_image(
                helmet_path,
                args.zoom,
                args.x_bias,
                args.y_bias,
                args.flip,
                visor_override,
            )
        helmet_label = f"{args.mode.upper()} ({helmet_path.name})"
    else:
        print(f"[AVISO] No se encontró '{helmet_path}'. Guarda ahí una imagen de Argus o usa --helmet ruta.png")
        h_base, h_visor, vx, vy = build_minimal_core(theme)
        helmet_label = "SIN IMAGEN"

    svg = build_svg(args.user, total, weeks, args.theme, h_base, h_visor, vx, vy)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    print(f"[{run_mode} / {args.theme} / {helmet_label}] Listo: {out} ({total} commits, {len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()