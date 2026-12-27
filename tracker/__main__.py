"""Palaišana: python -m tracker            (savāc cenas un pārbūvē lapu)
              python -m tracker --build    (tikai pārbūvē lapu)"""
import argparse
import csv
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .extract import STRATEGIES, ExtractError, verify
from .fetch import Fetcher, FetchError

ROOT = Path(__file__).resolve().parent.parent
# Viena rinda = laika posms, kurā cena un pieejamība veikalā nemainījās.
FIELDS = ["product", "shop", "first", "last", "price", "regular_price", "stock"]
STALE_DAYS = 7


def load_history(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save_history(path, rows):
    rows.sort(key=lambda r: (r["product"], r["shop"], r["first"]))
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def load_config(path):
    """Izslēgtos veikalus (enabled: false) izņem gan no savākšanas, gan no lapas."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    for p in config["products"]:
        p["system"] = "nikon"
    for extra in sorted((path.parent / "katalogs").glob("*.yaml")):      # katalogs/canon.yaml, katalogs/sony.yaml
        more = yaml.safe_load(extra.read_text(encoding="utf-8"))["products"]
        config["products"] += [{**p, "system": extra.stem} for p in more]
    config["shops"] = {k: v for k, v in config["shops"].items() if v.get("enabled", True)}
    for p in config["products"]:
        p["urls"] = {s: u for s, u in p["urls"].items() if s in config["shops"]}
    return config


def usd_rate(fetcher, status):
    """ECB eiro kurss. Ja ECB neatbild, izmanto pēdējo zināmo."""
    try:
        body = fetcher.get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml")
        day, rate = re.search(r"time='([\d-]+)'", body), re.search(r"currency='USD' rate='([\d.]+)'", body)
        return {"rate": float(rate[1]), "date": day[1]}
    except (FetchError, TypeError):
        return status.get("usd")


def eur_factor(shop, usd):
    """Ar ko jāreizina veikala cena, lai iegūtu salīdzināmu cenu eiro ar PVN.

    Vēsturē glabā veikala paša cenu un valūtu: tā valūtas kurss nerada viltus cenu izmaiņas.
    """
    f = 1 + shop.get("vat", 0) / 100
    if shop.get("currency", "EUR") == "USD":
        if not usd:
            raise ExtractError("nav valūtas kursa")
        f /= usd["rate"]
    return f


def url_list(urls):
    return urls if isinstance(urls, list) else [urls]


def best_offer(read, fetcher, product, urls, shop=None, usd=None):
    """Ja veikalā precei ir vairāki ieraksti, ņem lētāko pieejamo."""
    found, error = [], None
    for url in urls:
        try:
            if getattr(read, "listing", False):
                offer = read(fetcher.listing(url.split("#")[0]), url)
            else:
                offer = read(fetcher.get(url))
            if offer.currency != (shop or {}).get("currency", "EUR"):
                raise ExtractError(f"negaidīta valūta {offer.currency}")
            verify(offer, product, eur_factor(shop or {}, usd))
            found.append((offer.stock == "nav", offer.price, url, offer))
        except (FetchError, ExtractError) as e:
            error = error or e
    if not found:
        raise error
    return min(found, key=lambda x: x[:2])[2:]


def collect_shop(shop, config, fetcher, today, usd=None):
    """Viena veikala kļūme neaptur pārējos."""
    rows, errors = [], []
    read = STRATEGIES[config["shops"][shop]["strategy"]]
    for product in config["products"]:
        if shop not in product["urls"]:
            continue
        key = {"product": product["id"], "shop": shop}
        try:
            url, offer = best_offer(read, fetcher, product, url_list(product["urls"][shop]),
                                    config["shops"][shop], usd)
        except (FetchError, ExtractError) as e:
            errors.append({**key, "error": str(e)})
        except Exception as e:  # negaidīts lapas formāts
            errors.append({**key, "error": f"negaidīta kļūda ({type(e).__name__})"})
        else:
            rows.append({**key, "first": today, "last": today, "price": str(offer.price),
                         "regular_price": str(offer.regular or ""), "stock": offer.stock, "url": url})
            print(f"OK    {shop:12} {product['id']:16} {offer.price} {offer.currency} {offer.stock}", flush=True)
            continue
        print(f"KĻŪDA {shop:12} {product['id']:16} {errors[-1]['error']}", flush=True)
    return rows, errors


def collect(config, make_fetcher, today, usd=None):
    """Veikalus apstaigā vienlaikus, bet katrā veikalā lapas lasa pa vienai."""
    with ThreadPoolExecutor(max_workers=len(config["shops"])) as pool:
        done = list(pool.map(lambda s: collect_shop(s, config, make_fetcher(), today, usd), config["shops"]))
    return [r for rows, _ in done for r in rows], [e for _, errs in done for e in errs]


def merge(history, new):
    """Ja nekas nav mainījies, pagarina posmu; citādi sāk jaunu."""
    rows = [dict(r) for r in history]
    latest = {}
    for r in rows:
        k = (r["product"], r["shop"])
        if k not in latest or r["last"] > latest[k]["last"]:
            latest[k] = r
    for n in new:
        old = latest.get((n["product"], n["shop"]))
        if old and Decimal(old["price"]) == Decimal(n["price"]) and old["stock"] == n["stock"]:
            old.update(last=n["last"], regular_price=n["regular_price"])
        elif old and old["first"] == n["first"]:      # atkārtota palaišana tajā pašā dienā
            old.update(n)
        else:
            if old and old["last"] == n["first"]:
                old["last"] = (date.fromisoformat(n["first"]) - timedelta(days=1)).isoformat()
            rows.append(dict(n))
    return rows


def find_alerts(history, new, threshold, factors=None):
    """Kritumi pret iepriekšējo cenu un jauni zemākie rādītāji."""
    alerts = []

    def eur(h):
        return Decimal(h["price"]) * Decimal(str((factors or {}).get(h["shop"], 1)))
    for r in new:
        past = [h for h in history if h["product"] == r["product"]]
        same = sorted((h for h in past if h["shop"] == r["shop"]), key=lambda h: h["last"])
        if not same or r["stock"] == "nav":
            continue
        price, prev = eur(r), eur(same[-1])
        if price >= prev:
            continue
        drop = (prev - price) / prev * 100
        # Vismaz 1 % zem līdzšinējā minimuma, lai centu svārstības neradītu paziņojumus.
        lowest = price <= min(map(eur, past)) * Decimal("0.99")
        if drop >= threshold or lowest:
            alerts.append({**r, "previous": f"{prev:.2f}", "price": f"{price:.2f}", "drop": drop, "lowest": lowest})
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
                     f"({shop_link(a['url'])}) | {a['previous']} € | **{a['price']} €** "
                     f"| {-a['drop']:.1f} % | {'zemākā līdz šim' if a['lowest'] else ''} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def shop_link(url):
    """Cilvēkam domāta saite: API un .md adreses pārvērš par veikala lapu."""
    if "#https://" in url:
        return url.split("#", 1)[1]
    if "/wp-json/" in url and "slug=" in url:
        return f"{url.split('/wp-json/')[0]}/products/{url.split('slug=')[1]}/"
    return url.removesuffix(".md").removesuffix(".js")


def build_site(root, config, history, status, today):
    fresh = (date.fromisoformat(today) - timedelta(days=STALE_DAYS)).isoformat()
    runs = {}
    for r in sorted(history, key=lambda r: r["first"]):
        runs.setdefault((r["product"], r["shop"]), []).append(r)
    errors = {}
    for e in status["errors"]:
        errors.setdefault(e["shop"], []).append(e)
    names = {p["id"]: p["name"] for p in config["products"]}
    usd = status.get("usd")
    # Kamēr kurss nav zināms, veikalus svešā valūtā nerāda.
    factor = {k: eur_factor(v, usd) for k, v in config["shops"].items() if usd or v.get("currency", "EUR") == "EUR"}
    products = []
    for p in config["products"]:
        offers = []
        for shop, url in p["urls"].items():
            h = runs.get((p["id"], shop))
            if h and shop in factor:
                f = factor[shop]
                url = status.get("chosen", {}).get(f"{p['id']}/{shop}", url_list(url)[0])
                offers.append({"v": shop, "u": shop_link(url), "akt": h[-1]["last"] >= fresh,
                               "r": round(float(h[-1]["regular_price"] or 0) * f, 2),
                               "h": [[r["first"], r["last"], round(float(r["price"]) * f, 2), r["stock"], int(i > 0)]
                                     for i, r in enumerate(h)]})
        products.append({"k": p["id"], "n": p["name"], "g": p["kind"], "b": p["system"], "p": offers})
    shops = []
    system = {p["id"]: p["system"] for p in config["products"]}
    for k, v in config["shops"].items():
        note = v.get("note", "")
        if v.get("currency") == "USD" and usd:
            note += f" Kurss: 1 € = {usd['rate']} USD (ECB, {usd['date']})."
        part = {}
        for b in dict.fromkeys(system.values()):
            mine = [h[-1]["last"] for (p, s), h in runs.items() if s == k and system.get(p) == b]
            part[b] = {"sk": sum(d >= fresh for d in mine),
                       "nn": sum(k in p["urls"] for p in config["products"] if p["system"] == b),
                       "d": max(mine, default=""),
                       "kl": [[names[e["product"]], e["error"]] for e in errors.get(k, [])
                              if system.get(e["product"]) == b]}
        shops.append({"k": k, "n": v["name"], "c": v["country"], "u": v["home"], "imp": v.get("import", False),
                      "z": note, "b": part})
    data = {"t": status["last_run"], "repo": os.environ.get("GITHUB_REPOSITORY", "gatissc/Nikon"),
            "skirnes": products, "veikali": shops}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (root / "tracker/sablons.html").read_text(encoding="utf-8").replace("/*DATI*/null", text, 1)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs/index.html").write_text(page, encoding="utf-8")


def main(argv=None, root=ROOT, make_fetcher=None):
    args = argparse.ArgumentParser()
    args.add_argument("--build", action="store_true", help="nesavākt cenas, tikai pārbūvēt lapu")
    args = args.parse_args(argv)
    config = load_config(root / "config.yaml")
    csv_path, status_path = root / "data/prices.csv", root / "data/status.json"
    history = load_history(csv_path)
    status = (json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists()
              else {"last_run": None, "errors": []})
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Europe/Riga")).date().isoformat()
    new = []
    if not args.build:
        settings = config["settings"]
        products = {p["id"]: p for p in config["products"]}
        make_fetcher = make_fetcher or (lambda: Fetcher(settings["delay_seconds"]))
        usd = usd_rate(make_fetcher(), status)
        new, errors = collect(config, make_fetcher, today, usd)
        factors = {k: eur_factor(v, usd) for k, v in config["shops"].items()
                   if usd or v.get("currency", "EUR") == "EUR"}
        write_alerts(root / "alerts.md",
                     find_alerts(history, new, settings["alert_drop_percent"], factors), config)
        history = merge(history, new)
        save_history(csv_path, history)
        chosen = {**status.get("chosen", {}), **{f"{r['product']}/{r['shop']}": r["url"] for r in new
                                                if isinstance(products[r["product"]]["urls"][r["shop"]], list)}}
        status = {"last_run": now.isoformat(timespec="seconds"), "errors": errors, "chosen": chosen, "usd": usd}
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\nNolasītas {len(new)} cenas, kļūdas: {len(errors)}")
    build_site(root, config, history, status, today)
    return 0 if new or args.build else 1


if __name__ == "__main__":
    sys.exit(main())
