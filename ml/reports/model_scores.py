"""Model leaderboard for Svitlo-Planer: scores, top-10 chart, per-type charts,
cost vs efficiency, and the charge-reader comparison. Output: docs/models/model_scores.pdf

Run: ml/.venv/Scripts/python.exe ml/reports/model_scores.py
Data: ml/reports/model_scores.json (edit it when a model changes; latencies are measured here).

Score (0-100) = 50*quality + 20*safety + 15*speed + 15*size
  quality - main honest test metric of the task (0..1, real data where it exists)
  safety  - 1 - share of confident wrong answers on trap / real sets; capped at 0.5 if any
            dangerous silent autosave was found on a real photo
  speed   - 1 - log10(latency_ms)/3, clipped to 0..1 (1 ms -> 1, 1000 ms -> 0)
  size    - 1 - size_mb/15, clipped to 0..1 (15 MB is the project limit per model)
"""
import json
import math
import os
import time

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(os.path.dirname(__file__), "model_scores.json")
OUT = os.path.join(ROOT, "docs", "models", "model_scores.pdf")

C_BG = "#F6F4EF"
C_TEXT = "#1D1F1E"
C_TEXT2 = "#5B605C"
C_PRIMARY = "#1F3A33"
C_AMBER = "#D9961A"
C_SLATE = "#3E4A57"
C_SLATE2 = "#8796A6"
C_GREEN = "#2F7D5B"
C_RED = "#B23A2E"
TYPE_COLORS = {"Тип устройства": "#1F3A33", "Заряд": "#D9961A", "Графики": "#3E4A57",
               "Тексты": "#2F7D5B", "Личный расход": "#8796A6"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": C_TEXT2,
                     "axes.labelcolor": C_TEXT, "xtick.color": C_TEXT2, "ytick.color": C_TEXT2,
                     "figure.facecolor": C_BG, "axes.facecolor": C_BG, "savefig.facecolor": C_BG})


def measure_latency(path, shape, runs=30):
    import onnxruntime as ort

    # Deliberately the plain (fused) session: the leaderboard's speed column describes the app's
    # onnxruntime-web runtime on the phone, which runs the INT8 QDQ models fused. The server runs
    # them unfused (T-138), so server latency is larger (digits ~2,8 -> 6,5 ms, digits_tables
    # ~2,0 -> 14,3 ms); the leaderboard and Denis's decision keep the app-like number (T-142).
    sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    name = sess.get_inputs()[0].name
    x = np.random.default_rng(0).random(shape, dtype=np.float32)
    for _ in range(3):
        sess.run(None, {name: x})
    t = []
    for _ in range(runs):
        t0 = time.perf_counter()
        sess.run(None, {name: x})
        t.append((time.perf_counter() - t0) * 1000)
    return float(np.median(t))


with open(DATA, encoding="utf-8") as fh:
    data = json.load(fh)
lat_cache = {}
for f in data["onnx"]:
    p = os.path.join(ROOT, "ml", "models", f["file"])
    if os.path.exists(p):
        lat_cache[f["file"]] = measure_latency(p, tuple(f["shape"]))
        print(f"latency {f['file']}: {lat_cache[f['file']]:.1f} ms")

models = []
for m in data["models"]:
    lat = m.get("latency_ms")
    if lat is None:
        lat = sum(lat_cache.get(fn, 0.0) for fn in m["latency_from"])
    size = m["size_mb"]
    speed = min(1, max(0, 1 - math.log10(max(lat, 1.0)) / 3))
    sz = min(1, max(0, 1 - size / 15))
    safety = m["safety"]
    if m.get("dangerous_real"):
        safety = min(safety, 0.5)
    parts = {
        "Качество": 50 * m["quality"],
        "Безопасность": 20 * safety,
        "Скорость": 15 * speed,
        "Компактность": 15 * sz,
    }
    models.append({**m, "latency": lat, "safety_eff": safety, "speed": speed, "size_s": sz,
                   "parts": parts, "score": sum(parts.values())})

models.sort(key=lambda m: m["score"], reverse=True)
PART_COLORS = {"Качество": C_PRIMARY, "Безопасность": C_GREEN, "Скорость": C_AMBER, "Компактность": C_SLATE2}


def label(m):
    tag = {"shipped": "", "candidate": " (выпускается)", "old": " (старая)", "rejected": " (не выпущена)"}[m["status"]]
    return m["name"] + tag


def stacked(ax, items, title):
    y = np.arange(len(items))[::-1]
    left = np.zeros(len(items))
    for part, col in PART_COLORS.items():
        vals = np.array([it["parts"][part] for it in items])
        ax.barh(y, vals, left=left, color=col, height=0.62, label=part)
        left += vals
    for yi, it in zip(y, items, strict=True):
        ax.text(it["score"] + 1, yi, f"{it['score']:.1f}", va="center", color=C_TEXT, fontsize=8.5)
    ax.set_yticks(y)
    ax.set_yticklabels([label(it) for it in items], fontsize=8.5)
    ax.set_xlim(0, 108)
    ax.set_title(title, loc="left", color=C_TEXT, fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#DDD8CC", linewidth=0.6)
    ax.set_axisbelow(True)


PREVIEW = os.environ.get("MODEL_SCORES_PREVIEW_DIR")
_page = [0]


def emit(pdf, fig):
    pdf.savefig(fig)
    _page[0] += 1
    if PREVIEW:
        fig.savefig(os.path.join(PREVIEW, f"page{_page[0]}.png"), dpi=80)
    plt.close(fig)


with PdfPages(OUT) as pdf:
    # 1. title + criteria + table
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(0.05, 0.93, "Світло-Планер: рейтинг моделей", fontsize=20, fontweight="bold", color=C_TEXT)
    fig.text(0.05, 0.895,
             f"Данные: {data['as_of']}. Источник: карточки docs/models/*, ml/models/manifest.json, задачи T-xxx; "
             "задержка измерена этим скриптом на CPU (onnxruntime).", fontsize=9, color=C_TEXT2)
    crit = ("Баллы (0-100) = 50 x Качество + 20 x Безопасность + 15 x Скорость + 15 x Компактность\n"
            "Качество - главная честная метрика задачи на тесте (реальные данные, где они есть).\n"
            "Безопасность - 1 минус доля уверенных неверных ответов; не выше 0,5, если найдено "
            "опасное молчаливое автосохранение на реальном фото.\n"
            "Скорость - 1 ms = 1, 1000 ms = 0 (логарифмическая шкала). "
            "Компактность - 0 MB = 1, 15 MB (лимит проекта) = 0.")
    fig.text(0.05, 0.785, crit, fontsize=9.5, color=C_TEXT, linespacing=1.6)
    ax = fig.add_axes([0.03, 0.05, 0.94, 0.70])
    ax.axis("off")
    rows = [[str(i + 1), label(m), m["type"], m["arch"], f"{m['quality']:.3f}", f"{m['safety_eff']:.2f}",
             f"{m['latency']:.1f}", f"{m['size_mb']:.2f}", f"{m['score']:.1f}"] for i, m in enumerate(models)]
    tab = ax.table(cellText=rows,
                   colLabels=["#", "Модель", "Тип", "Архитектура", "Качество", "Безоп.", "мс", "МБ", "Баллы"],
                   loc="upper left", cellLoc="left",
                   colWidths=[0.03, 0.30, 0.11, 0.28, 0.065, 0.055, 0.05, 0.05, 0.06])
    tab.auto_set_font_size(False)
    tab.set_fontsize(7.6)
    for (r, _), cell in tab.get_celld().items():
        cell.set_edgecolor("#DDD8CC")
        cell.set_height(0.055)
        if r == 0:
            cell.set_facecolor(C_PRIMARY)
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("white" if r % 2 else "#EFECE4")
    emit(pdf, fig)

    # 2. top-10
    fig, ax = plt.subplots(figsize=(11.69, 8.27))
    top = models[:10]
    stacked(ax, top, "Топ-10 моделей по баллам")
    ax.legend(loc="lower right", frameon=False, ncol=4)
    ax.set_xlabel("Баллы (максимум 100)")
    fig.tight_layout(rect=(0.02, 0.02, 0.98, 0.97))
    emit(pdf, fig)

    # 3. per type
    types = list(TYPE_COLORS)
    fig, axes = plt.subplots(3, 2, figsize=(11.69, 8.27))
    axes = axes.ravel()
    for ax, t in zip(axes, types, strict=False):
        items = [m for m in models if m["type"] == t]
        stacked(ax, items, t)
    axes[-1].axis("off")
    axes[-1].legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in PART_COLORS.values()],
                    labels=list(PART_COLORS), loc="center", frameon=False, title="Из чего складываются баллы")
    fig.suptitle("Баллы по типам моделей", x=0.02, ha="left", fontsize=14, fontweight="bold", color=C_TEXT)
    fig.tight_layout(rect=(0.02, 0.02, 0.98, 0.95))
    emit(pdf, fig)

    # 4. cost vs efficiency
    fig, ax = plt.subplots(figsize=(11.69, 8.27))
    for m in models:
        cost = (min(m["size_mb"] / 15, 1) + min(max(math.log10(max(m["latency"], 1)) / 3, 0), 1)) / 2
        m["cost"] = cost
        ax.scatter(cost, m["quality"], s=60, color=TYPE_COLORS[m["type"]], alpha=0.55, edgecolor="white", linewidth=0.8)
        m["_lab"] = label(m)
    pts = sorted(models, key=lambda m: (round(m["cost"], 2), -m["quality"]))
    used = []
    for m in pts:
        dy = 4
        for (ux, uy) in used:
            if abs(ux - m["cost"]) < 0.06 and abs(uy - m["quality"]) < 0.012:
                dy -= 11
        used.append((m["cost"], m["quality"]))
        ax.annotate(m["_lab"], (m["cost"], m["quality"]), textcoords="offset points", xytext=(7, dy),
                    fontsize=7.5, color=C_TEXT2)
    avg_off = {"Тип устройства": (45, -40), "Графики": (45, -60), "Заряд": (12, -14), "Тексты": (12, -14),
               "Личный расход": (12, -16)}
    for t, col in TYPE_COLORS.items():
        items = [m for m in models if m["type"] == t]
        cx = np.mean([m["cost"] for m in items])
        cy = np.mean([m["quality"] for m in items])
        ax.scatter(cx, cy, s=260, color=col, marker="s", edgecolor=C_TEXT, linewidth=1.0, zorder=3)
        ax.annotate(f"{t} (среднее)", (cx, cy), textcoords="offset points", xytext=avg_off[t],
                    fontsize=9.5, fontweight="bold", color=col)
    ax.set_xlabel("Затратность: среднее от размера (доля от 15 МБ) и задержки (лог-шкала до 1000 мс), "
                  "0 = дёшево, 1 = дорого")
    ax.set_ylabel("Эффективность: качество на честном тесте (0..1)")
    ax.set_xlim(-0.02, 0.85)
    ax.set_ylim(0.5, 1.02)
    ax.axhspan(0.9, 1.02, color=C_GREEN, alpha=0.06)
    ax.axvspan(-0.02, 0.3, color=C_GREEN, alpha=0.06)
    ax.text(0.0, 1.005, "лучше всего: верхний левый угол (дёшево и точно)", fontsize=8.5, color=C_GREEN)
    ax.set_title("Затратность и эффективность: каждая модель (круги) и среднее по типу (квадраты)",
                 loc="left", fontsize=12, fontweight="bold", color=C_TEXT)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#DDD8CC", linewidth=0.6)
    fig.tight_layout()
    emit(pdf, fig)

    # 5. charge reader comparison
    comp = data["digits_comparison"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.69, 8.27), gridspec_kw={"width_ratios": [1.4, 1]})
    metrics = comp["metrics"]
    names = comp["models"]
    cols = [C_SLATE2, C_RED, C_AMBER]
    x = np.arange(len(metrics))
    w = 0.26
    for i, (n, col) in enumerate(zip(names, cols, strict=True)):
        vals = [mm["values"][i] for mm in metrics]
        ax1.bar(x + (i - 1) * w, vals, w, label=n, color=col)
        for xi, v in zip(x, vals, strict=True):
            ax1.text(xi + (i - 1) * w, v + 1, f"{v:.0f}", ha="center", fontsize=7.5, color=C_TEXT)
    ax1.set_xticks(x)
    ax1.set_xticklabels([mm["name"] for mm in metrics], rotation=18, ha="right", fontsize=8.5)
    ax1.set_ylim(0, 112)
    ax1.set_ylabel("%, больше = лучше")
    ax1.legend(frameon=False, loc="upper left")
    ax1.set_title("Чтение заряда с экрана: старая против новых", loc="left", fontsize=12,
                  fontweight="bold", color=C_TEXT)
    ax1.spines[["top", "right"]].set_visible(False)
    ax1.grid(axis="y", color="#DDD8CC", linewidth=0.6)
    ax1.set_axisbelow(True)
    ax2.axis("off")
    ax2.text(0, 1.0, comp["summary"], va="top", fontsize=9.3, color=C_TEXT, linespacing=1.55, wrap=True)
    fig.tight_layout()
    emit(pdf, fig)

print("saved", OUT)
for i, m in enumerate(models, 1):
    print(f"{i:2d}. {m['score']:5.1f}  {label(m)}  q={m['quality']:.3f} s={m['safety_eff']:.2f} "
          f"lat={m['latency']:.1f}ms size={m['size_mb']}MB")
