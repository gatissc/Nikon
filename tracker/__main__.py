"""Palaišana: python -m tracker            (savāc cenas un atjauno lapas datus)
              python -m tracker --build    (tikai pārbūvē lapas datus)"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .extract import STRATEGIES, ExtractError, verify
from .fetch import Fetcher, FetchError

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ["date", "product", "shop", "price", "regular_price", "source"]


def load_history(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save_history(path, rows):
    rows.sort(key=lambda r: (r["date"], r["product"], r["shop"]))
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load_config(path):
    """Izslēgtos veikalus (enabled: false) izņem gan no savākšanas, gan no lapas."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    config["shops"] = {k: v for k, v in config["shops"].items() if v.get("enabled", True)}
    for p in config["products"]:
        p["urls"] = {s: u for s, u in p["urls"].items() if s in config["shops"]}
    return config


def collect(config, fetcher, today):
    """Atgriež (jaunās rindas, kļūdas). Viena veikala kļūme neaptur pārējos."""
    rows, errors = [], []
    for product in config["products"]:
        for shop, url in product["urls"].items():
            key = {"product": product["id"], "shop": shop}
            try:
                offer = STRATEGIES[config["shops"][shop]["strategy"]](fetcher.get(url))
                verify(offer, product)
            except (FetchError, ExtractError) as e:
                errors.append({**key, "error": str(e)})
            except Exception as e:  # negaidīts lapas formāts
                errors.append({**key, "error": f"negaidīta kļūda ({type(e).__name__})"})
            else:
                rows.append({"date": today, **key, "price": str(offer.price),
                             "regular_price": str(offer.regular or ""), "source": "auto"})
                print(f"OK    {product['id']:10} {shop:10} {offer.price}")
                continue
            print(f"KĻŪDA {product['id']:10} {shop:10} {errors[-1]['error']}")
    return rows, errors


def merge(history, new):
    """Vienai precei vienā veikalā dienā ir viena rinda; jaunākā aizstāj veco."""
    table = {(r["date"], r["product"], r["shop"]): r for r in history}
    table.update({(r["date"], r["product"], r["shop"]): r for r in new})
    return list(table.values())


def find_alerts(history, new, threshold):
    """Kritumi pret iepriekšējo dienu ar datiem un jauni zemākie rādītāji."""
    alerts = []
    for r in new:
        past = [h for h in history if h["product"] == r["product"] and h["date"] < r["date"]]
        same = sorted((h for h in past if h["shop"] == r["shop"]), key=lambda h: h["date"])
        if not same:
            continue
        # Ja šodien jau bija palaists ar to pašu cenu, neatkārtojam.
        if any(h["date"] == r["date"] and h["product"] == r["product"] and h["shop"] == r["shop"]
               and Decimal(h["price"]) == Decimal(r["price"]) for h in history):
            continue
        price, prev = Decimal(r["price"]), Decimal(same[-1]["price"])
        drop = (prev - price) / prev * 100
        # Vismaz 1 % zem līdzšinējā minimuma, lai centu svārstības neradītu paziņojumus.
        lowest = price <= min(Decimal(h["price"]) for h in past) * Decimal("0.99")
        if drop >= threshold or lowest:
            alerts.append({**r, "previous": prev, "drop": drop, "lowest": lowest})
    return alerts


def write_alerts(path, alerts, config):
    path.unlink(missing_ok=True)
    if not alerts:
        return
    products = {p["id"]: p for p in config["products"]}
    lines = ["| Prece | Veikals | Bija | Tagad | Izmaiņa | |", "|---|---|---:|---:|---:|---|"]
    for a in sorted(alerts, key=lambda a: -a["drop"]):
        p = products[a["product"]]
        lines.append(f"| {p['name']} | [{config['shops'][a['shop']]['name']}]"
                     f"({shop_link(p['urls'][a['shop']])}) | {a['previous']} € | **{a['price']} €** "
                     f"| {-a['drop']:.1f} % | {'zemākā līdz šim' if a['lowest'] else ''} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def shop_link(url):
    """Cilvēkam domāta saite: API un .md adreses pārvērš par veikala lapu."""
    if "/wp-json/" in url and "slug=" in url:
        return f"{url.split('/wp-json/')[0]}/products/{url.split('slug=')[1]}/"
    return url.removesuffix(".md")


def build_site(path, config, history, status):
    data = {
        **status,
        "shops": [{"id": k, "name": v["name"]} for k, v in config["shops"].items()],
        "products": [{"id": p["id"], "name": p["name"], "kind": p["kind"],
                      "links": {s: shop_link(u) for s, u in p["urls"].items()}}
                     for p in config["products"]],
        "history": [[r["date"], r["product"], r["shop"], float(r["price"]),
                     float(r["regular_price"]) if r["regular_price"] else None]
                    for r in sorted(history, key=lambda r: r["date"])
                    if r["shop"] in config["shops"]],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main(argv=None, root=ROOT, fetcher=None):
    args = argparse.ArgumentParser()
    args.add_argument("--build", action="store_true", help="nesavākt cenas, tikai pārbūvēt lapu")
    args = args.parse_args(argv)
    config = load_config(root / "config.yaml")
    csv_path, status_path = root / "data/prices.csv", root / "data/status.json"
    history = load_history(csv_path)
    status = (json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists()
              else {"last_run": None, "errors": []})
    new = []
    if not args.build:
        now = datetime.now(timezone.utc)
        today = now.astimezone(ZoneInfo("Europe/Riga")).date().isoformat()
        settings = config["settings"]
        new, errors = collect(config, fetcher or Fetcher(settings["delay_seconds"]), today)
        write_alerts(root / "alerts.md",
                     find_alerts(history, new, settings["alert_drop_percent"]), config)
        history = merge(history, new)
        save_history(csv_path, history)
        status = {"last_run": now.isoformat(timespec="seconds"), "errors": errors}
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\nNolasītas {len(new)} cenas, kļūdas: {len(errors)}")
    build_site(root / "docs/data/data.json", config, history, status)
    return 0 if new or args.build else 1


if __name__ == "__main__":
    sys.exit(main())
