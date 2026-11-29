#!/usr/bin/env python3
"""Buduje slajdy prezentacji Marabuty (PPTX) i źródło treści (Markdown).

Uruchomienie::

    python scripts/build_slides.py

Skrypt czyta wyłącznie zapisane wyniki z ``results/`` i dokumentację z ``docs/``.
Wykresy są generowane z tych plików, a nie wpisywane ręcznie. Wynikiem są
``slides.pptx``, ``docs/slides.md`` oraz assety w ``docs/slides-assets/``.
"""

from __future__ import annotations

import csv
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "slides-assets"
RESULTS = ROOT / "results"
FEATURE_DIR = (
    RESULTS
    / "feature-importance"
    / "otomoto-2026-11-01"
    / "20261129T191402Z-4bfd5281"
)

# Paleta spójna z formularzem React.
BG = RGBColor(0xF4, 0xF1, 0xEA)
SURFACE = RGBColor(0xFF, 0xFD, 0xF8)
INK = RGBColor(0x17, 0x20, 0x1C)
MUTED = RGBColor(0x5B, 0x66, 0x5F)
GREEN = RGBColor(0x0E, 0x6F, 0x5C)
GREEN_DARK = RGBColor(0x09, 0x54, 0x47)
GREEN_SOFT = RGBColor(0xD9, 0xEF, 0xE8)
GOLD = RGBColor(0xC4, 0x9A, 0x42)
GOLD_SOFT = RGBColor(0xFA, 0xEA, 0xD2)
LINE = RGBColor(0xD9, 0xD4, 0xC8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DANGER = RGBColor(0x9D, 0x2F, 0x2F)
DANGER_SOFT = RGBColor(0xF8, 0xDD, 0xDD)

FONT = "Segoe UI"
MONO = "Consolas"
DATE = "2026-11-29"
VERSION = "v1.0.0"

FEATURE_LABELS = {
    "year": "rok produkcji",
    "engine_power_km": "moc [KM]",
    "mileage_km": "przebieg [km]",
    "engine_cc": "pojemność [cm³]",
    "make": "marka",
    "model": "model",
    "body_type": "nadwozie",
    "gearbox": "skrzynia",
    "transmission": "napęd",
    "fuel_type": "paliwo",
    "region": "region",
    "new_used": "stan",
}


def _read_model_comparison() -> list[dict[str, str]]:
    path = FEATURE_DIR / "model_comparison.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_feature_importance() -> list[dict[str, str]]:
    path = FEATURE_DIR / "feature_importance.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _style_chart(ax: plt.Axes) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#B8B1A3")
    ax.tick_params(colors="#3F4A44", labelsize=9)
    ax.grid(axis="x", color="#E3DED2", linewidth=0.8)
    ax.set_axisbelow(True)


def build_charts() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#B8B1A3",
            "axes.labelcolor": "#3F4A44",
            "text.color": "#17201C",
            "xtick.color": "#3F4A44",
            "ytick.color": "#3F4A44",
        }
    )

    # 1. MAE czterech metod na tym samym teście 80/20.
    rows = _read_model_comparison()
    labels = {
        "baseline": "baseline mediany",
        "ridge": "Ridge",
        "random_forest": "las losowy",
        "hist_gradient_boosting": "HistGradientBoosting",
    }
    order = ["baseline", "ridge", "random_forest", "hist_gradient_boosting"]
    by_method = {row["method"]: row for row in rows}
    values = [float(by_method[m]["mae_pln"]) for m in order]
    colors = ["#C9C2B2", "#0E6F5C", "#6FAF9F", "#9AC7BB"]

    fig, ax = plt.subplots(figsize=(7.4, 3.9), dpi=230)
    fig.patch.set_facecolor("#FFFDF8")
    ax.set_facecolor("#FFFDF8")
    bars = ax.barh(
        [labels[m] for m in order],
        values,
        color=colors,
        height=0.55,
        edgecolor="none",
    )
    ax.invert_yaxis()
    for bar, value in zip(bars, values):
        ax.text(
            value + 700,
            bar.get_y() + bar.get_height() / 2,
            f"{value:,.0f}".replace(",", " "),
            va="center",
            ha="left",
            fontsize=10,
            fontweight="bold",
            color="#17201C",
        )
    ax.set_xlim(0, 38000)
    ax.set_xlabel("MAE [PLN] — pełny zbiór Używane, podział 80/20, n_test = 40 740", fontsize=9)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}".replace(",", " ")))
    _style_chart(ax)
    fig.tight_layout()
    fig.savefig(ASSETS / "chart-model-mae.png", facecolor=fig.get_facecolor())
    plt.close(fig)

    # 2. Podział danych artefaktu: 70 / 15 / 15.
    counts = [("trening", 142_588, "#0E6F5C"), ("kalibracja", 30_555, "#C49A42"), ("test", 30_555, "#7FA99E")]
    total = sum(value for _, value, _ in counts)
    fig, ax = plt.subplots(figsize=(6.5, 1.75), dpi=230)
    fig.patch.set_facecolor("#FFFDF8")
    ax.set_facecolor("#FFFDF8")
    left = 0.0
    for name, value, color in counts:
        share = value / total
        ax.barh([0], [share], left=left, color=color, height=0.52, edgecolor="#FFFDF8", linewidth=2)
        ax.text(
            left + share / 2,
            0,
            f"{name}\n{value:,}".replace(",", " ") + f"\n{share:.0%}",
            ha="center",
            va="center",
            color="white",
            fontsize=8.2,
            fontweight="bold",
            linespacing=1.05,
        )
        left += share
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.55, 0.55)
    ax.axis("off")
    fig.tight_layout(pad=0.1)
    fig.savefig(ASSETS / "chart-data-split.png", facecolor=fig.get_facecolor())
    plt.close(fig)

    # 3. Ranking cech: pięć najważniejszych cech w każdej metodzie.
    feature_rows = _read_feature_importance()
    methods = [
        ("ridge", "Ridge", "#0E6F5C"),
        ("random_forest", "Las losowy", "#C49A42"),
        ("hist_gradient_boosting", "HistGradient\nBoosting", "#5B8F84"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(7.8, 3.55), dpi=230, sharex=False)
    fig.patch.set_facecolor("#FFFDF8")
    for ax, (method, title, color) in zip(axes, methods):
        subset = [r for r in feature_rows if r["method"] == method]
        subset.sort(key=lambda r: int(r["rank"]))
        subset = subset[:5][::-1]
        names = [FEATURE_LABELS.get(r["feature"], r["feature"]) for r in subset]
        vals = [float(r["importance_pct"]) for r in subset]
        ax.set_facecolor("#FFFDF8")
        bars = ax.barh(names, vals, color=color, height=0.55)
        for bar, value in zip(bars, vals):
            ax.text(
                value + 0.8,
                bar.get_y() + bar.get_height() / 2,
                f"{value:.1f}%",
                va="center",
                fontsize=7.6,
                color="#17201C",
            )
        ax.set_title(title, fontsize=10, fontweight="bold", pad=7, color="#17201C")
        ax.set_xlim(0, 70)
        ax.tick_params(axis="y", labelsize=8)
        ax.tick_params(axis="x", labelsize=7.2)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#B8B1A3")
        ax.grid(axis="x", color="#E3DED2", linewidth=0.7)
        ax.set_axisbelow(True)
    fig.tight_layout(w_pad=1.4)
    fig.savefig(ASSETS / "chart-feature-importance.png", facecolor=fig.get_facecolor())
    plt.close(fig)


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    size: float = 14,
    bold: bool = False,
    color: RGBColor = INK,
    font: str = FONT,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing: float = 1.0,
    margins: tuple[float, float, float, float] = (0, 0, 0, 0),
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = Inches(margins[0])
    frame.margin_right = Inches(margins[1])
    frame.margin_top = Inches(margins[2])
    frame.margin_bottom = Inches(margins[3])
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    for run in paragraph.runs:
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return box


def add_bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: list[str],
    *,
    size: float = 12,
    color: RGBColor = INK,
    bullet_color: RGBColor = GREEN,
    spacing: float = 7,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = ""
        paragraph.level = 0
        paragraph.space_after = Pt(spacing)
        paragraph.line_spacing = 1.0
        paragraph.alignment = PP_ALIGN.LEFT
        bullet_run = paragraph.add_run()
        bullet_run.text = "•  "
        bullet_run.font.name = FONT
        bullet_run.font.size = Pt(size)
        bullet_run.font.bold = True
        bullet_run.font.color.rgb = bullet_color
        text_run = paragraph.add_run()
        text_run.text = item
        text_run.font.name = FONT
        text_run.font.size = Pt(size)
        text_run.font.color.rgb = color
    return box


def add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor = SURFACE,
    line: RGBColor | None = LINE,
    radius: float = 0.08,
    shadow: bool = False,
):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.adjustments[0] = radius
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(0.8)
    if shadow:
        # Delikatny cień tylko przez przezroczystość; PowerPoint go nie rysuje
        # w eksporcie PDF, więc nie jest nośnikiem treści.
        shape.shadow.inherit = False
    return shape


def add_kicker(slide, text: str) -> None:
    add_text(slide, 0.66, 0.38, 9.8, 0.25, text.upper(), size=9.5, bold=True, color=GREEN)
    add_text(slide, 11.2, 0.38, 1.5, 0.25, VERSION, size=9, bold=True, color=MUTED, align=PP_ALIGN.RIGHT)


def add_title(slide, title: str, *, size: float = 29.5, y: float = 0.72, w: float = 12.0, h: float = 0.95) -> None:
    add_text(slide, 0.66, y, w, h, title, size=size, bold=True, color=INK, line_spacing=0.98)


def add_subtitle(slide, text: str, *, y: float = 1.62, w: float = 11.7, h: float = 0.55) -> None:
    add_text(slide, 0.66, y, w, h, text, size=13.5, color=MUTED, line_spacing=1.05)


def add_footer(slide, number: int, source: str) -> None:
    add_text(slide, 0.66, 7.14, 11.1, 0.22, source, size=7.8, color=MUTED)
    add_text(slide, 12.1, 7.12, 0.55, 0.25, f"{number:02d}", size=9, bold=True, color=GREEN, align=PP_ALIGN.RIGHT)


def add_stat(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    value: str,
    detail: str,
    *,
    accent: RGBColor = GREEN,
    fill: RGBColor = SURFACE,
) -> None:
    add_rect(slide, x, y, w, h, fill=fill, line=LINE, radius=0.06)
    add_rect(slide, x, y + 0.12, 0.055, h - 0.24, fill=accent, line=None, radius=0.5)
    add_text(slide, x + 0.18, y + 0.11, w - 0.28, 0.22, label.upper(), size=7.8, bold=True, color=MUTED)
    add_text(slide, x + 0.18, y + 0.33, w - 0.28, 0.36, value, size=19, bold=True, color=INK)
    add_text(slide, x + 0.18, y + 0.68, w - 0.28, h - 0.72, detail, size=8.4, color=MUTED, line_spacing=0.95)


def add_source_chip(slide, x: float, y: float, w: float, text: str, *, fill: RGBColor = GREEN_SOFT) -> None:
    add_rect(slide, x, y, w, 0.34, fill=fill, line=None, radius=0.3)
    add_text(slide, x + 0.14, y + 0.075, w - 0.28, 0.2, text, size=8.5, bold=True, color=GREEN_DARK)


def add_picture_frame(slide, path: Path, x: float, y: float, w: float, h: float, *, border: RGBColor = LINE) -> None:
    add_rect(slide, x - 0.06, y - 0.06, w + 0.12, h + 0.12, fill=WHITE, line=border, radius=0.02)
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def new_slide(prs: Presentation, number: int, kicker: str, title: str, subtitle: str | None, source: str, *, title_size: float = 29.5):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = BG
    add_kicker(slide, kicker)
    add_title(slide, title, size=title_size)
    if subtitle:
        add_subtitle(slide, subtitle)
    add_footer(slide, number, source)
    return slide


def build_pptx() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    assert blank is not None

    # ------------------------------------------------------------------ 1
    slide = new_slide(
        prs,
        1,
        "01 · problem",
        "Cena auta to nie jedna liczba",
        "Kupujący potrzebuje orientacyjnego zakresu i oceny oferty, a nie pozornej precyzji.",
        "Źródło: docs/problem.md (R1–R3), docs/architecture.md (UC-01).",
    )
    requirements = [
        ("R1", "Cena w PLN w kilka sekund", "T-10: mediana 1,501 s"),
        ("R2", "Przedział niepewności", "dolna i górna granica"),
        ("R3", "Ocena ceny oferty", "poniżej / w granicach / powyżej"),
    ]
    for index, (req, headline, detail) in enumerate(requirements):
        y = 2.55 + index * 0.93
        add_rect(slide, 0.66, y, 6.75, 0.76, fill=SURFACE, line=LINE, radius=0.08)
        add_text(slide, 0.86, y + 0.12, 0.55, 0.28, req, size=11, bold=True, color=GREEN)
        add_text(slide, 1.44, y + 0.10, 2.55, 0.3, headline, size=12.5, bold=True, color=INK)
        add_text(slide, 4.15, y + 0.13, 3.0, 0.3, detail, size=9.5, color=MUTED)

    add_rect(slide, 7.85, 2.2, 4.75, 3.55, fill=GREEN_DARK, line=None, radius=0.05)
    add_text(slide, 8.15, 2.42, 4.1, 0.25, "PYTANIE DEMO", size=9, bold=True, color=GREEN_SOFT)
    add_text(slide, 8.15, 2.78, 4.1, 0.8, "Toyota Corolla", size=27, bold=True, color=WHITE)
    add_text(slide, 8.15, 3.52, 4.1, 0.35, "2020 · 65 000 km · hybryda", size=11.5, color=GREEN_SOFT)
    add_text(slide, 8.15, 4.18, 4.1, 0.28, "Cena ofertowa", size=9, bold=True, color=GREEN_SOFT)
    add_text(slide, 8.15, 4.45, 4.1, 0.55, "64 000 PLN", size=25, bold=True, color=WHITE)
    add_text(slide, 8.15, 5.12, 4.1, 0.35, "Czy to dużo? Odpowiedź: przedział, nie jedna liczba.", size=9.5, color=GREEN_SOFT)

    add_text(slide, 0.66, 6.25, 7.4, 0.28, "Zespół Marabuty", size=9, bold=True, color=GREEN)
    add_text(slide, 0.66, 6.52, 9.0, 0.32, "Adrian Świeca · Kacper Stopa · Bartłomiej Taper", size=13, bold=True, color=INK)
    add_text(slide, 0.66, 6.86, 11.5, 0.22, "Prototyp akademicki · ceny ofertowe · jedna migawka · wynik orientacyjny", size=8.2, color=MUTED)
    slide.notes_slide.notes_text_frame.text = (
        "Otwarcie: pytanie o konkretną ofertę. Podkreślić, że produkt nie udaje precyzji: "
        "zwraca prognozę, przedział i etykietę. Wskazać R1–R3 i przejść do danych."
    )

    # ------------------------------------------------------------------ 2
    slide = new_slide(
        prs,
        2,
        "02 · dane",
        "203 698 aut z jednej migawki",
        "Model uczy się na cenach ofertowych, nie transakcyjnych.",
        "Źródło: docs/data.md, docs/processing.md, results/lab6/training-metrics.json.",
    )
    rows = [
        ("Eksport źródłowy", "233 040 rekordów", "103 kolumny"),
        ("Po czyszczeniu", "228 318 rekordów", "81 kolumn; komplet cech modelu"),
        ("Zakres modelu", "203 698 aut", "wyłącznie new_used = Używane"),
        ("Podział 70/15/15", "142 588 / 30 555 / 30 555", "train / kalibracja / test"),
        ("Próbka techniczna", "25 rekordów", "sample-clean.csv, testy i demo"),
    ]
    add_text(slide, 0.66, 2.2, 5.4, 0.25, "CO WCHODZI DO MODELU", size=9, bold=True, color=GREEN)
    for index, (label, value, detail) in enumerate(rows):
        y = 2.55 + index * 0.72
        add_text(slide, 0.66, y, 1.65, 0.24, label, size=8.7, bold=True, color=MUTED)
        add_text(slide, 2.30, y - 0.02, 2.0, 0.3, value, size=11.5, bold=True, color=INK)
        add_text(slide, 2.30, y + 0.27, 3.4, 0.22, detail, size=8.2, color=MUTED)
        if index < len(rows) - 1:
            line = slide.shapes.add_connector(1, Inches(0.66), Inches(y + 0.62), Inches(5.55), Inches(y + 0.62))
            line.line.color.rgb = LINE
            line.line.width = Pt(0.6)

    add_picture_frame(slide, ASSETS / "chart-data-split.png", 6.55, 2.38, 6.0, 1.62)
    add_text(slide, 6.55, 4.12, 6.0, 0.5, "Podział pełnego zbioru Używane użyty do treningu artefaktu.", size=9, color=MUTED)

    add_rect(slide, 6.55, 4.82, 5.95, 1.48, fill=GOLD_SOFT, line=None, radius=0.06)
    add_text(slide, 6.75, 4.99, 5.55, 0.25, "OGRANICZENIE, KTÓRE TRZEBA POWIEDZIEĆ GŁOŚNO", size=8.2, bold=True, color=RGBColor(0x8A, 0x50, 0x0E))
    add_text(
        slide,
        6.75,
        5.28,
        5.55,
        0.9,
        "Jedna migawka z 2026-11-01, ceny ofertowe i brak historii cen. "
        "Wynik nie opisuje zmian w czasie ani cen transakcyjnych.",
        size=11,
        color=INK,
        line_spacing=1.05,
    )
    add_text(slide, 0.66, 6.52, 5.4, 0.3, "Liczebność próby i warunki są częścią wyniku, nie przypisem.", size=9.5, color=GREEN)
    slide.notes_slide.notes_text_frame.text = (
        "Dane: nacisk na liczebność i zakres. 203 698 to nie 233 040 — po czyszczeniu i filtrze Używane. "
        "Podkreślić jedną migawkę i ceny ofertowe; to ogranicza każdy wniosek."
    )

    # ------------------------------------------------------------------ 3
    slide = new_slide(
        prs,
        3,
        "03 · metoda i baseline",
        "Ridge bije baseline, ale próg 15% MAPE nie jest spełniony",
        "Nie jest najdokładniejszy: las losowy i HGB mają niższe MAE, ale MAPE 21,7–22,1% nadal przekracza próg.",
        "Źródło: results/feature-importance/.../model_comparison.csv; results/lab6/training-metrics.json; docs/experiment.md.",
    )
    add_picture_frame(slide, ASSETS / "chart-model-mae.png", 0.66, 2.18, 7.1, 3.74)
    add_text(slide, 0.72, 6.0, 7.0, 0.28, "MAE [PLN] — im niżej, tym lepiej. Wszystkie modele biją baseline.", size=8.7, color=MUTED)

    add_stat(slide, 8.05, 2.18, 2.2, 1.25, "Ridge", "14 049 PLN", "MAE; baseline 31 392 PLN", accent=GREEN)
    add_stat(slide, 10.43, 2.18, 2.2, 1.25, "MAPE", "24,5%", "próg R6: ≤ 15%", accent=DANGER, fill=DANGER_SOFT)
    add_stat(slide, 8.05, 3.62, 2.2, 1.25, "Przedział 80%", "0,802", "artefakt 70/15/15; 30 555 testów", accent=GOLD)
    add_stat(slide, 10.43, 3.62, 2.2, 1.25, "Wybór", "Ridge", "interpretowalny, stabilny", accent=GREEN)

    add_rect(slide, 8.05, 5.12, 4.58, 1.22, fill=SURFACE, line=LINE, radius=0.06)
    add_text(slide, 8.22, 5.26, 4.25, 0.25, "JAK CZYTAĆ TE LICZBY", size=8, bold=True, color=GREEN)
    add_text(
        slide,
        8.22,
        5.52,
        4.2,
        0.7,
        "Las losowy i HistGradientBoosting mają MAE 12,8–12,9 tys. PLN, ale MAPE 21,7–22,1%. "
        "Ridge wybrano za prostotę i interpretowalność, nie za najniższe MAE.",
        size=8.5,
        color=INK,
        line_spacing=1.0,
    )
    slide.notes_slide.notes_text_frame.text = (
        "Mówić wyraźnie: model wygrywa z baseline, ale NIE spełnia progu 15% MAPE. "
        "Nie chwalić się R² bez pokazania błędu w PLN. Wybór Ridge uzasadnić interpretowalnością."
    )

    # ------------------------------------------------------------------ 4
    slide = new_slide(
        prs,
        4,
        "04 · architektura",
        "Jedna ścieżka, jawne błędy i brak ukrytego fallbacku",
        "Skrócona ścieżka sukcesu z diagramu sekwencji Lab 5. Każdy krok ma własny kontrakt.",
        "Źródło: docs/diagrams/sequence.mmd (Lab 5), docs/architecture.md (UC-01), ADR-001.",
    )
    boxes = [
        ("Formularz React", "parametry auta\n+ cena ofertowa"),
        ("FastAPI /predict", "Pydantic:\n400 / 422"),
        ("PredictionRuntime", "manifest\n+ joblib"),
        ("Ridge + kalibrator", "prognoza\n+ przedział"),
        ("Porównanie ceny", "below / around\n/ above"),
    ]
    x0, y0, box_w, box_h, gap = 0.66, 2.38, 2.18, 1.08, 0.30
    for index, (headline, detail) in enumerate(boxes):
        x = x0 + index * (box_w + gap)
        add_rect(slide, x, y0, box_w, box_h, fill=SURFACE, line=LINE, radius=0.08)
        add_text(slide, x + 0.12, y0 + 0.14, box_w - 0.24, 0.27, headline, size=9.4, bold=True, color=INK, align=PP_ALIGN.CENTER)
        add_text(slide, x + 0.10, y0 + 0.46, box_w - 0.20, 0.5, detail, size=7.8, color=MUTED, align=PP_ALIGN.CENTER, line_spacing=0.95)
        if index < len(boxes) - 1:
            arrow = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW,
                Inches(x + box_w + 0.045),
                Inches(y0 + 0.42),
                Inches(0.20),
                Inches(0.24),
            )
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = GREEN
            arrow.line.fill.background()

    # Artefakt pod runtime.
    add_rect(slide, 3.24, 4.12, 3.05, 0.95, fill=GREEN_SOFT, line=None, radius=0.07)
    add_text(slide, 3.40, 4.24, 2.75, 0.22, "ARTEFAKT MODELU", size=7.6, bold=True, color=GREEN_DARK)
    add_text(slide, 3.40, 4.47, 2.75, 0.48, "ridge-used-v1\nprice-ridge.joblib + manifest.json", size=8.2, color=INK, line_spacing=0.95)
    up = slide.shapes.add_shape(MSO_SHAPE.UP_ARROW, Inches(4.60), Inches(3.53), Inches(0.22), Inches(0.50))
    up.fill.solid(); up.fill.fore_color.rgb = GREEN; up.line.fill.background()

    # Wynik pod porównaniem.
    add_rect(slide, 9.58, 4.12, 2.95, 0.95, fill=SURFACE, line=LINE, radius=0.07)
    add_text(slide, 9.74, 4.24, 2.65, 0.22, "ODPOWIEDŹ", size=7.6, bold=True, color=GREEN)
    add_text(slide, 9.74, 4.47, 2.65, 0.48, "JSON: cena, przedział,\netykieta, wersje", size=8.2, color=INK, line_spacing=0.95)
    down = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(10.94), Inches(3.53), Inches(0.22), Inches(0.50))
    down.fill.solid(); down.fill.fore_color.rgb = GREEN; down.line.fill.background()

    add_rect(slide, 0.66, 5.42, 7.8, 0.5, fill=GOLD_SOFT, line=None, radius=0.2)
    add_text(slide, 0.84, 5.54, 7.45, 0.25, "503 model_not_ready  ·  500 prediction_failed  ·  brak zapisu wyceny (ADR-001)", size=8.4, bold=True, color=RGBColor(0x8A, 0x50, 0x0E))
    add_text(slide, 8.63, 5.44, 3.9, 0.48, "Brak ceny zastępczej: błąd kończy żądanie, nie tworzy pozornej wyceny.", size=8.6, color=MUTED, line_spacing=0.95)
    slide.notes_slide.notes_text_frame.text = (
        "Diagram to skrócona ścieżka sukcesu z sequence.mmd z Lab 5. Wskazać trzy kontrakty: "
        "walidacja wejścia, gotowość artefaktu, poprawność prognozy i przedziału. "
        "Podkreślić brak ukrytego fallbacku."
    )

    # ------------------------------------------------------------------ 5
    slide = new_slide(
        prs,
        5,
        "05 · działanie i testy",
        "Demo działa end-to-end i bezpiecznie odrzuca błąd",
        "Toyota Corolla 2020: 70 112,82 PLN; przedział 53 302,70–86 922,94 PLN; around_estimate.",
        "Źródło: results/lab8/demo-02.json, results/lab8/pytest.xml, results/lab7/timing.csv, results/lab6/training-metrics.json.",
        title_size=28,
    )
    add_picture_frame(slide, ASSETS / "frontend-result.png", 0.66, 2.22, 7.15, 3.67)
    add_text(slide, 0.72, 5.97, 7.05, 0.25, "Rzeczywisty formularz React; wynik z artefaktu ridge-used-v1. Dane demo, bez danych osobowych.", size=7.8, color=MUTED)

    add_stat(slide, 8.12, 2.22, 2.18, 0.92, "Testy", "89 passed", "pytest, 15,31 s", accent=GREEN)
    add_stat(slide, 10.50, 2.22, 2.18, 0.92, "Czas CLI", "1,501 s", "mediana, 5 powtórzeń", accent=GOLD)
    add_stat(slide, 8.12, 3.32, 2.18, 0.92, "Pokrycie", "0,802", "nominalne 0,8", accent=GREEN)
    add_stat(slide, 10.50, 3.32, 2.18, 0.92, "Błąd wejścia", "kod 1", "brak pliku wyniku", accent=DANGER, fill=DANGER_SOFT)

    add_rect(slide, 8.12, 4.48, 4.56, 1.42, fill=SURFACE, line=LINE, radius=0.06)
    add_text(slide, 8.28, 4.60, 4.2, 0.22, "CO POKAZUJE DEMO", size=7.8, bold=True, color=GREEN)
    add_bullets(
        slide,
        8.28,
        4.86,
        4.2,
        0.9,
        [
            "JSON: 70 112,82 PLN, przedział i wersje.",
            "UI zaokrągla do 70 113 zł; to ten sam wynik.",
            "Błędne wejście: kod 1, brak ceny i pliku.",
        ],
        size=8.5,
        spacing=3,
    )
    add_text(
        slide,
        0.66,
        6.38,
        12.0,
        0.34,
        "python -m src.main --input data/test/forecast-request.json --output results/lab8/demo-02.json",
        size=8.6,
        font=MONO,
        color=GREEN_DARK,
    )
    add_text(slide, 0.66, 6.72, 12.0, 0.25, "Plik demo: results/lab8/demo-02.json; UI formatuje tę samą odpowiedź z API/CLI.", size=7.8, color=MUTED)
    slide.notes_slide.notes_text_frame.text = (
        "Przejście do demo: uruchomić CLI, pokazać wynik, potem przypadek błędny. "
        "Powiedzieć, że 89 testów to stan main, a 1,501 s to pomiar T-10 z jednej maszyny. "
        "Nie mówić, że czas jest gwarancją produkcyjną."
    )

    # ------------------------------------------------------------------ 6
    slide = new_slide(
        prs,
        6,
        "06 · wnioski i ograniczenia",
        "Model porządkuje oferty, ale nie zastępuje wyceny eksperta",
        "Największy sygnał to rok produkcji. Ranking pokazuje wykorzystanie cech, nie wpływ przyczynowy.",
        "Źródło: results/feature-importance/.../feature_importance.csv; docs/feature-importance.md; docs/interval.md; docs/tests.md.",
    )
    add_picture_frame(slide, ASSETS / "chart-feature-importance.png", 0.66, 2.18, 7.25, 3.55)
    add_text(slide, 0.72, 5.83, 7.1, 0.25, "Udział cechy w rankingu [%]; pełny zbiór Używane, 80/20. Rok produkcji dominuje w każdej metodzie.", size=8.2, color=MUTED)

    add_text(slide, 8.25, 2.18, 4.4, 0.25, "CO WIEMY", size=8.5, bold=True, color=GREEN)
    add_bullets(
        slide,
        8.25,
        2.48,
        4.35,
        1.2,
        [
            "Rok produkcji: 39–62% ważności.",
            "Wszystkie modele biją baseline.",
            "Przedział: pokrycie 0,802 przy 0,8.",
        ],
        size=9.2,
        spacing=5,
    )
    add_text(slide, 8.25, 3.86, 4.4, 0.25, "GRANICE WNIOSKU", size=8.5, bold=True, color=DANGER)
    add_bullets(
        slide,
        8.25,
        4.16,
        4.35,
        1.7,
        [
            "MAPE 24,3–24,5% > 15%; MAE ok. 14 tys. PLN.",
            "Jedna migawka, ceny ofertowe, brak transakcji.",
            "Ranking nie dowodzi przyczynowości.",
            "Przedział globalny; skrajne auta mogą wypaść poza zakres.",
        ],
        size=8.6,
        color=INK,
        bullet_color=DANGER,
        spacing=4,
    )
    add_rect(slide, 8.25, 6.02, 4.35, 0.48, fill=GREEN_SOFT, line=None, radius=0.2)
    add_text(slide, 8.42, 6.14, 4.0, 0.25, "Wniosek: narzędzie do wstępnego porządkowania ofert.", size=8.6, bold=True, color=GREEN_DARK)
    slide.notes_slide.notes_text_frame.text = (
        "Wnioski bez marketingowego języka: model jest lepszy od baseline, ale błąd jest duży. "
        "Wymienić trzy ograniczenia i powiedzieć, czego nie wolno twierdzić. "
        "To jest miejsce na pytanie o ograniczenia."
    )

    # ------------------------------------------------------------------ 7
    slide = new_slide(
        prs,
        7,
        "07 · wkład",
        "Każdy zakres ma dowód w repozytorium",
        "Trzy role, jeden kontrakt i wspólny wynik. Historia commitów i dokumenty są częścią dowodu.",
        "Źródło: README.md, docs/tests.md, docs/presentation.md, historia git i Issue odbioru.",
    )
    people = [
        (
            "A",
            "Adrian Świeca",
            "Dane, walidacja i audyt",
            [
                "Walidacja danych wejściowych i API",
                "Testy T-01–T-06, przegląd dokumentacji",
                "Audyt dokumentacji i zgłoszenie #20 (BOM)",
            ],
            "tests/test_calculation.py · docs/tests.md",
            GREEN,
        ),
        (
            "B",
            "Kacper Stopa",
            "Metoda, ocena i demonstracja",
            [
                "Ridge, baseline, R2 / R4 / R6",
                "Ocena jakości i ranking cech",
                "Scenariusz, slajdy, odbiór v1.0.0",
            ],
            "results/ · docs/presentation.md",
            GOLD,
        ),
        (
            "C",
            "Bartłomiej Taper",
            "Interfejs, automatyzacja i wydanie",
            [
                "Formularz React, CLI, R1 / R3",
                "CI, pomiar czasu, zależności",
                "Wydanie i tag v1.0.0",
            ],
            "frontend/ · scripts/benchmark.py",
            RGBColor(0x5B, 0x8F, 0x84),
        ),
    ]
    for index, (letter, name, role, items, evidence, accent) in enumerate(people):
        x = 0.66 + index * 4.12
        add_rect(slide, x, 2.18, 3.85, 3.55, fill=SURFACE, line=LINE, radius=0.05)
        add_rect(slide, x, 2.18, 3.85, 0.10, fill=accent, line=None, radius=0.5)
        add_text(slide, x + 0.22, 2.42, 0.45, 0.35, letter, size=22, bold=True, color=accent)
        add_text(slide, x + 0.72, 2.44, 2.95, 0.3, name, size=12.2, bold=True, color=INK)
        add_text(slide, x + 0.22, 2.84, 3.4, 0.28, role, size=8.8, bold=True, color=MUTED)
        add_bullets(slide, x + 0.22, 3.25, 3.4, 1.5, items, size=8.9, bullet_color=accent, spacing=6)
        add_rect(slide, x + 0.22, 5.10, 3.4, 0.38, fill=BG, line=None, radius=0.2)
        add_text(slide, x + 0.34, 5.20, 3.18, 0.2, "Dowód: " + evidence, size=7.4, color=MUTED)

    add_rect(slide, 0.66, 5.95, 12.0, 0.72, fill=GREEN_DARK, line=None, radius=0.06)
    add_text(slide, 0.88, 6.10, 11.55, 0.42, "AI: wsparcie redakcji, kodu i slajdów. Wszystkie liczby pochodzą z zapisanych wyników.  Repo: github.com/kollekka/Marabuty", size=9.2, bold=True, color=WHITE)
    slide.notes_slide.notes_text_frame.text = (
        "Wkład: nie wyliczanka commitów, tylko zakresy i dowody. "
        "Wskazać, że tag v1.0.0 jest zamrożony, a odbiór jest osobnym krokiem. "
        "Podziękować i zaprosić do pytań."
    )

    out = ROOT / "slides.pptx"
    prs.save(out)
    print(f"Zapisano {out}")


def build_markdown() -> None:
    """Zapisuje czytelne źródło treści w formacie Marp (bez sterowania layoutem PPTX)."""
    text = textwrap.dedent(
        f"""\
        ---
        marp: true
        theme: default
        paginate: true
        size: 16:9
        title: Marabuty — orientacyjna wycena samochodu
        description: Prezentacja projektu Marabuty, wersja {VERSION}
        ---

        <!--
        Źródło treści prezentacji. Plik PPTX buduje scripts/build_slides.py.
        Wszystkie liczby pochodzą z results/ i docs/; nie dodawać liczb bez dowodu.
        -->

        # Cena auta to nie jedna liczba

        **Problem:** kupujący potrzebuje orientacyjnego zakresu i oceny oferty, a nie pozornej precyzji.

        - R1 — cena w PLN w kilka sekund (T-10: mediana 1,501 s)
        - R2 — przedział niepewności
        - R3 — poniżej / w granicach / powyżej prognozy

        **Demo:** Toyota Corolla 2020, 65 000 km, cena ofertowa 64 000 PLN.

        Zespół: Adrian Świeca · Kacper Stopa · Bartłomiej Taper · {VERSION}

        ---

        # 203 698 aut z jednej migawki

        **Model uczy się na cenach ofertowych, nie transakcyjnych.**

        | Element | Wartość |
        |---|---|
        | Eksport źródłowy | 233 040 rekordów, 103 kolumny |
        | Po czyszczeniu | 228 318 rekordów, 81 kolumn |
        | Zakres modelu | 203 698 aut `Używane` |
        | Podział 70/15/15 | 142 588 / 30 555 / 30 555 |
        | Próbka techniczna | 25 rekordów |

        ![w:900](slides-assets/chart-data-split.png)

        Ograniczenie: jedna migawka 2026-11-01, ceny ofertowe, brak historii cen.

        ---

        # Ridge bije baseline, ale próg 15% MAPE nie jest spełniony

        **Nie jest najdokładniejszy: las losowy i HGB mają niższe MAE, ale MAPE 21,7–22,1% nadal przekracza próg.**

        ![w:820](slides-assets/chart-model-mae.png)

        | Metryka | Ridge | Baseline |
        |---|---:|---:|
        | MAE | 14 049 PLN | 31 392 PLN |
        | MAPE | 24,5% | 67,2% |
        | Przedział 80% | pokrycie 0,802 (artefakt 70/15/15) | — |

        Las losowy i HistGradientBoosting: MAE 12,8–12,9 tys. PLN, MAPE 21,7–22,1%. Ridge wybrano za interpretowalność.

        ---

        # Jedna ścieżka, jawne błędy i brak ukrytego fallbacku

        **Skrócona ścieżka sukcesu z diagramu sekwencji Lab 5.**

        `Formularz React → FastAPI /predict + Pydantic → PredictionRuntime → Ridge + kalibrator → porównanie ceny → JSON`

        - artefakt: `ridge-used-v1`, `price-ridge.joblib` + `manifest.json`
        - błędy: `400`, `422`, `503 model_not_ready`, `500 prediction_failed`
        - brak zapisu wyceny w MVP (ADR-001); brak ceny zastępczej

        Źródło: `docs/diagrams/sequence.mmd`.

        ---

        # Demo działa end-to-end i bezpiecznie odrzuca błąd

        **Toyota Corolla 2020: 70 112,82 PLN; przedział 53 302,70–86 922,94 PLN; `around_estimate`.**

        ![w:760](slides-assets/frontend-result.png)

        - 89 passed (`pytest`, 15,31 s)
        - mediana CLI 1,501 s (5 powtórzeń, T-10)
        - pokrycie przedziału 0,802 przy nominalnym 0,8
        - błędne wejście: kod 1, komunikat `model: Field required`, brak pliku
        - UI zaokrągla 70 112,82 do 70 113 zł; JSON zachowuje grosze

        ---

        # Model porządkuje oferty, ale nie zastępuje wyceny eksperta

        **Rok produkcji dominuje (39–62%), ale ranking nie dowodzi przyczynowości.**

        ![w:820](slides-assets/chart-feature-importance.png)

        Co wiemy: wszystkie modele biją baseline; przedział ma pokrycie 0,802.

        Granice: MAPE 24,3–24,5% > 15%; jedna migawka; ceny ofertowe; przedział globalny może nie obejmować skrajnych aut.

        ---

        # Każdy zakres ma dowód w repozytorium

        | Osoba | Zakres | Dowód |
        |---|---|---|
        | Adrian Świeca | dane, walidacja, testy, audyt | `docs/tests.md`, `tests/` |
        | Kacper Stopa | metoda, ocena, demo, odbiór | `results/`, `docs/presentation.md` |
        | Bartłomiej Taper | interfejs, CI, pomiar, wydanie | `frontend/`, `scripts/benchmark.py`, tag `v1.0.0` |

        AI: wsparcie redakcji, kodu i slajdów. Wszystkie liczby z zapisanych wyników.

        Repozytorium: <https://github.com/kollekka/Marabuty>
        """
    )
    path = ROOT / "docs" / "slides.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Zapisano {path}")


def main() -> None:
    build_charts()
    build_pptx()
    build_markdown()


if __name__ == "__main__":
    main()
