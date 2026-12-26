import json
import shutil
from decimal import Decimal as D

import pytest
import yaml

from tracker import extract
from tracker.__main__ import ROOT, find_alerts, load_config, main, merge, shop_link
from tracker.extract import ExtractError, Offer, to_price, verify
from tracker.fetch import Fetcher, FetchError

CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
P = {p["id"]: p for p in CONFIG["products"]}


@pytest.mark.parametrize("text,want", [
    ("2055.45", "2055.45"), ("€ 2 055,45", "2055.45"), ("2.149,00 €", "2149.00"),
    ("1,848.00", "1848.00"), ("1899", "1899.00"), ("1.899", "1899.00"), (1799, "1799.00")])
def test_price(text, want):
    assert to_price(text) == D(want)


def test_jsonld():
    ld = {"@graph": [{"@type": "WebSite"}, {"@type": "Product", "name": "Nikon Z8 korpuss", "offers": {
        "@type": "Offer", "price": "2955.07", "priceCurrency": "EUR"}}]}
    o = extract.jsonld(f'<script type="application/ld+json">{json.dumps(ld)}</script>')
    assert (o.title, o.price) == ("Nikon Z8 korpuss", D("2955.07"))
    with pytest.raises(ExtractError):
        extract.jsonld("<h1>Tukšs</h1>")


def test_meta_and_og_title():
    o = extract.meta('<h1>Nikon Z6 III Body</h1><meta itemprop="price" content="2055.45">')
    assert o.price == D("2055.45")
    o = extract.og_title('<meta property="og:title" content="Z6 III Body - 1991.39 €">')
    assert (o.title, o.price) == ("Z6 III Body", D("1991.39"))
    with pytest.raises(ExtractError):
        extract.meta('<meta property="og:price:amount" content="99">'
                     '<meta property="og:price:currency" content="USD">')


def test_aio():
    o = extract.aio_md("# MILC Body Nikon Z5 II\n\n**Price:** 1657.99 EUR\n**Price without VAT (21%):** 1 EUR\n")
    assert o.price == D("1657.99")
    with pytest.raises(ExtractError, match="nav pieejama"):
        extract.aio_md("# MILC Body Nikon Z 6III\n**Price without VAT (21%):** 5 EUR\n")


def test_woo():
    item = {"name": "Nikon Z8 Body", "prices": {"price": "285000", "regular_price": "318000",
                                                 "currency_minor_unit": 2, "currency_code": "EUR"}}
    o = extract.woo_api(json.dumps([item]))
    assert (o.price, o.regular) == (D("2850.00"), D("3180.00"))
    with pytest.raises(ExtractError):
        extract.woo_api("[]")


def test_fotofoto():
    page = '<title>x</title><meta property="og:title" content="Nikon Z6 III Body + EU garantija 24 mėn."><span class="kaina">1 798.00 €</span>'
    o = extract.fotofoto(page)
    assert (o.title, o.price) == ("Nikon Z6 III Body", D("1798.00"))
    with pytest.raises(ExtractError):
        extract.fotofoto(page + '<span class="kaina">9.00 €</span>')


@pytest.mark.parametrize("pid,title", [
    ("z6iii", "Z6 III Body"), ("z6iii", "Nikon Z6 III Body Mirrorless Camera 24.5MP 6K Video 1890"),
    ("z5ii", "MILC Body Nikon Z5 II 24.5 MP"), ("z5ii", "Z5 II Black"),
    ("z50ii", "Digitālā fotokamera Nikon Z50 II (Z 50 II), (Z50II)"),
    ("zf", "Nikon Z f (ZF) Body Black"), ("z9", "Digitālā fotokamera Nikon Z 9 Body, black"),
    ("zr", "Nikon ZR Body Full Frame cinema camera, 24.5Mp, 6K R3D"),
    ("z24-120f4", "Nikon Nikkor Z 24-120mm f/4.0 S lens"),
    ("z180-600", "NIKKOR Z 180-600mm f/5.6-6.3 VR")])
def test_accepts_right_product(pid, title):
    verify(Offer(title, D(sum(P[pid]["range"]) // 2)), P[pid])


@pytest.mark.parametrize("pid,title", [
    ("z6iii", "TELESIN Chest Mount for Sports Cameras"),  # īsts gadījums: adrese pārgāja citai precei
    ("z6iii", "Nikon Z6 II Body"), ("z5ii", "Nikon Z50 II body"), ("zf", "Nikon Z fc Body"),
    ("z6iii", "Nikon Z6 III + FTZ II"), ("z6iii", "Nikon Z6 III Kit 24-200mm"),
    ("z8", "Nikon Z8 Mirrorless Camera Body with NIKKOR Z 24-120mm f/4 S Lens"),
    ("z8", "Nikon Z8 body (used)"), ("z8", "Nikon Z8 Gehäuse Einzelstück"), ("z24-120f4", "Nikon Z8 Body + Z 24-120mm")])
def test_rejects_wrong_product(pid, title):
    with pytest.raises(ExtractError, match="cita prece"):
        verify(Offer(title, D(sum(P[pid]["range"]) // 2)), P[pid])


def test_rejects_absurd_price():
    with pytest.raises(ExtractError, match="neticama"):
        verify(Offer("Nikon Z8 Body", D("19.44")), P["z8"])


def row(date, price, shop="aio"):
    return {"date": date, "product": "z8", "shop": shop, "price": price, "regular_price": "", "source": "auto"}


def test_merge_keeps_one_row_per_day():
    assert [r["price"] for r in merge([row("2027-01-01", "10")], [row("2027-01-01", "9")])] == ["9"]


def test_alerts():
    old = [row("2027-01-01", "3000"), row("2027-01-01", "2500", "220")]
    assert not find_alerts(old, [row("2027-01-02", "2990")], 5)         # neliels kritums, nav zemākā
    a, = find_alerts(old, [row("2027-01-02", "2800")], 5)
    assert not a["lowest"]
    a, = find_alerts(old, [row("2027-01-02", "2470", "220")], 5)
    assert a["lowest"]
    assert not find_alerts(old, [row("2027-01-02", "2495", "220")], 5)
    again = old + [row("2027-01-02", "2800")]
    assert not find_alerts(again, [row("2027-01-02", "2800")], 5)       # tajā pašā dienā neatkārto
    assert not find_alerts([], [row("2027-01-02", "1")], 5)


class Resp:
    def __init__(self, status, text=""):
        self.status_code, self.text, self.ok = status, text, status < 400
        self.headers = {"Content-Type": "text/html; charset=utf-8"}


class Web:
    def __init__(self, robots, page):
        self.headers, self.robots, self.page, self.seen = {}, robots, page, []

    def get(self, url, timeout):
        self.seen.append(url)
        return self.robots if url.endswith("robots.txt") else self.page


def test_robots_and_delay():
    web, naps = Web(Resp(200, "User-agent: *\nCrawl-delay: 10\nDisallow: /*/slepts"), Resp(200, "ok")), []
    f = Fetcher(3, web, naps.append)
    assert f.get("https://x.lv/a") == "ok"
    assert 9 < naps[0] <= 10
    with pytest.raises(FetchError, match="aizliedz"):
        f.get("https://x.lv/lv/slepts")
    assert not any("slepts" in u for u in web.seen)


def test_blocked_shop():
    web = Web(Resp(404), Resp(403))
    f = Fetcher(0, web, lambda s: None)
    for _ in range(3):
        with pytest.raises(FetchError, match="noraidīja"):
            f.get("https://x.lv/a")
    assert len(web.seen) == 2      # robots.txt un viena lapa; pēc atteikuma vairs neprasa


def test_links_and_config():
    assert shop_link(P["z8"]["urls"]["mpphoto"]) == "https://mpphoto.lv/products/nikon-z8-body/"
    for p in CONFIG["products"]:
        assert set(p["urls"]) <= set(CONFIG["shops"])
    assert all(s["strategy"] in extract.STRATEGIES for s in CONFIG["shops"].values())


def test_failed_run_keeps_history(tmp_path):
    for d in ("data", "docs"):
        shutil.copytree(ROOT / d, tmp_path / d)
    shutil.copy(ROOT / "config.yaml", tmp_path)
    before = (tmp_path / "data/prices.csv").read_text().splitlines()

    class Down:
        def get(self, url):
            raise FetchError("nav savienojuma")
    assert main([], tmp_path, Down()) == 1
    assert sorted((tmp_path / "data/prices.csv").read_text().splitlines()) == sorted(before)
    site = json.loads((tmp_path / "docs/data/data.json").read_text())
    assert len(site["errors"]) == sum(len(p["urls"]) for p in load_config(ROOT / "config.yaml")["products"])
