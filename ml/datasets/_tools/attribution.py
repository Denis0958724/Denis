"""Generate docs/DATA_ATTRIBUTION.md from all dataset manifests.

Reads ml/datasets/*/manifest.csv and lists, per dataset and license, every third-party file with
its author and source page. Our own synthetic data and Denis's photos are summarised by count.

Usage: ml/.venv/Scripts/python.exe -I ml/datasets/_tools/attribution.py
"""
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "DATA_ATTRIBUTION.md"
LICENSE_URLS = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-2.0": "https://creativecommons.org/licenses/by/2.0/",
    "CC-BY-2.5": "https://creativecommons.org/licenses/by/2.5/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-SA-2.0": "https://creativecommons.org/licenses/by-sa/2.0/",
    "CC-BY-SA-2.5": "https://creativecommons.org/licenses/by-sa/2.5/",
    "CC-BY-SA-3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}
OWN = {"synthetic", "own-denis"}


def esc(s: str) -> str:
    return (s or "").replace("|", "/").replace("\n", " ").strip()


def main() -> int:
    manifests = sorted((ROOT / "ml" / "datasets").glob("*/manifest.csv"))
    now = datetime.now(timezone(timedelta(hours=2))).strftime("%Y-%m-%d %H:%M")
    lines = [
        "# Атрибуция данных",
        "",
        f"Файл генерируется скриптом `ml/datasets/_tools/attribution.py` из манифестов датасетов. Обновлено: {now} (Киев).",
        "",
        "Для обучения моделей использованы только изображения с открытыми лицензиями (CC0, CC BY, CC BY-SA, public domain), "
        "официальные публичные уведомления облэнерго (графики отключений), фото участника и синтетика, сгенерированная нашими скриптами. "
        "Изображения из Open Images V7 распространяются Google с пометкой CC BY 2.0; аннотации Open Images - CC BY 4.0. "
        "Если вы автор файла и указание неверно, напишите в issues репозитория.",
        "",
    ]
    for m in manifests:
        ds = m.parent.name
        with m.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        lic_count = Counter(r["license"] for r in rows)
        lines += [f"## {ds}", "", "| Лицензия | Файлов |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in sorted(lic_count.items())]
        lines.append("")
        by_lic = defaultdict(list)
        for r in rows:
            if r["license"] not in OWN:
                by_lic[r["license"]].append(r)
        for lic in sorted(by_lic):
            url = LICENSE_URLS.get(lic, "")
            title = f"[{lic}]({url})" if url else lic
            lines += [f"### {ds}: {title}", "", "| Файл | Автор | Источник |", "|---|---|---|"]
            for r in sorted(by_lic[lic], key=lambda x: x["file"]):
                name = Path(r["file"]).name
                lines.append(f"| {esc(name)} | {esc(r['author']) or 'не указан'} | {esc(r['source_url'])} |")
            lines.append("")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT} from {len(manifests)} manifests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
