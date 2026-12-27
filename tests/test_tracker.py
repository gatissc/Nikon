import json
import shutil
from decimal import Decimal as D

import pytest


from tracker import extract
from tracker.__main__ import ROOT, best_offer, eur_factor, find_alerts, load_config, main, merge, shop_link, usd_rate
from tracker.extract import ExtractError, Offer, to_price, verify
from tracker.fetch import Fetcher, FetchError

CONFIG = load_config(ROOT / "config.yaml")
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


def ok(pid, title):
    verify(Offer(title, D(P[pid]["ref"])), P[pid])


@pytest.mark.parametrize("pid,title", [
    ("z6iii", "Z6 III Body"), ("z6iii", "NIKON Z6 III Mirrorless Digital Camera (Body Only)"),
    ("z5ii", "MILC Body Nikon Z5 II 24.5 MP"), ("z5iic", "Nikon Z5 II C Body(black)"),
    ("z50ii", "Digitālā fotokamera Nikon Z50 II (Z 50 II), (Z50II)"), ("z30", "Nikon Z 30 Body"),
    ("zf", "Nikon Z f (ZF) Body Black"), ("z9", "Digitālā fotokamera Nikon Z 9 Body, black"),
    ("zr", "Nikon ZR Body Full Frame cinema camera, 24.5Mp, 6K R3D"),
    ("z24-120-f4", "Nikon Nikkor Z 24-120mm f/4.0 S lens"), ("z24-70-f4", "Nikon Nikkor Z 24-70mm 1:4 S"),
    ("z180-600-f5.6-6.3", "NIKKOR Z 180-600mm f/5.6-6.3 VR"), ("z35-f1.8", "Nikon Nikkor Z 35mm 1:1,8 S"),
    ("z24-200-f4-6.3", "Nikon Z 24-200mm f4,0-6,3 VR"), ("z40-f2-se", "Nikon Nikkor Z 40mm f2,0 SE"),
    ("z40-f2", "Nikon NIKKOR Z 40mm f/2 Nikon Z-mount"), ("z35-f1.2", "Nikon Nikkor Z 35mm 1.2 S Wide Angle Lens"),
    ("z70-200-f2.8-ii", "Nikon NIKKOR Z 70-200mm f/2.8 VR S II"), ("ftz-ii", "Nikon FTZ II Mount Adapter"),
    ("tc-1.4x", "Nikon Z Teleconverter TC-1.4x"), ("tc-2x", "Nikon Z TC-2x Teleconverter")])
def test_accepts_right_product(pid, title):
    ok(pid, title)


@pytest.mark.parametrize("pid,title", [
    ("z6iii", "TELESIN Chest Mount for Sports Cameras"),  # īsts gadījums: adrese pārgāja citai precei
    ("z6iii", "Nikon Z6 II Body"), ("z6ii", "Nikon Z6 III Body"), ("z5ii", "Nikon Z50 II body"),
    ("z5ii", "Nikon Z5 IIC Mirrorless Camera Body"), ("zf", "Nikon Z fc Body"), ("z5", "Nikon Z5 II Body"),
    ("z6iii", "Nikon Z6 III + FTZ II"), ("z6iii", "Nikon Z6 III Kit 24-200mm"),
    ("z8", "Nikon Z8 Mirrorless Camera Body with NIKKOR Z 24-120mm f/4 S Lens"),
    ("z8", "Nikon Z8 body (used)"), ("z8", "Nikon Z8 Gehäuse Einzelstück"),
    ("z24-120-f4", "Nikon Z8 Body + Z 24-120mm f/4"), ("z24-50-f4-6.3", "Nikon Z5 NIKKOR Z 24-50mm f4-6.3"),
    ("z24-70-f2.8", "Nikon NIKKOR Z 24-70mm f/2.8 S II"), ("z24-70-f2.8-ii", "Nikon NIKKOR Z 24-70mm f/2.8 S"),
    ("z24-70-f4", "Nikon NIKKOR Z 24-70mm f/2.8 S"), ("z28-f2.8", "Nikon NIKKOR Z 17-28mm f/2.8"),
    ("z28-f2.8", "Nikon NIKKOR Z 28mm f/2.8 SE"), ("z50-f1.8", "Nikon Nikkor AF 50mm f/1.8D"),
    ("z50-f1.8", "Nikon NIKKOR Z 50mm f/1.4"), ("z50-f2.8", "Nikon NIKKOR Z DX 16-50mm f/2.8 VR")])
def test_rejects_wrong_product(pid, title):
    with pytest.raises(ExtractError, match="cita prece"):
        ok(pid, title)


def test_every_product_name_matches_only_itself():
    def fits(title, p):
        try:
            verify(Offer(title, D(p["ref"])), p)
            return True
        except ExtractError:
            return False
    nikon = [p for p in P.values() if p["system"] == "nikon"]
    own = [p for p in nikon if p["kind"] in ("body", "lens", "other")]
    for a in own:
        title = a["name"] + (" Body" if a["kind"] == "body" else "")
        assert [b["id"] for b in nikon if fits(title, b)] == [a["id"]]


def test_other_brands():
    """Īsti veikalu nosaukumi: katrs der savai precei un nevienai citai no līdzīgajām."""
    keyed = [p for p in P.values() if p["system"] == "nikon" and p["kind"] == "lens3" and not p["match"].startswith("=")]
    assert len({p["match"] for p in keyed}) == len(keyed)
    for pid, title, price in json.loads((ROOT / "tests/nosaukumi.json").read_text()):
        verify(Offer(title, D(str(price))), P[pid])
    for wrong in ("Viltrox AF 35mm F1.8 Sony E", "Viltrox AF 35mm F1.8 II EVO Nikon Z", "Viltrox AF 35mm F1.2 Nikon Z"):
        assert not extract.matches(wrong, P["x-viltrox-35-f1.8"])


def test_brand_is_never_confused_with_nikon():
    for title, pid in (("Viltrox AF 85mm f/1.8 Nikon Z", "z85-f1.8"), ("Zeiss Otus ML 50mm F/1.4 For Nikon Z", "z50-f1.4"),
                       ("Tamron 28-75mm F/2.8 Di III VXD G2 Nikon Z", "z28-75-f2.8")):
        with pytest.raises(ExtractError, match="cita prece"):
            ok(pid, title)


def test_promix():
    page = """<div class="product-main-block"><h1>Nikon Z8 Body <span>(new)</span></h1> ID: 7 %s Skaits:
      <div class="price">Cena: <span class="old-price">4640.00</span> 3298.70 €</div></div>"""
    o = extract.promix(page % "Pēc pasūtījuma")
    assert (o.title, o.price, o.regular, o.stock) == ("Nikon Z8 Body", D("3298.70"), D("4640.00"), "pasūtāma")
    assert [extract.promix(page % x).stock for x in ("Nav pieejams !", "Izpārdošana !")] == ["nav", "ir"]
    with pytest.raises(ExtractError):
        extract.promix((page % "").replace("3298.70", "0.00"))


def test_center():
    item = """<div data-item_id="%s"><a href="/x"><h3>%s</h3></a>%s<p class="price">%s</p></div>"""
    body = "<main>" + item % (7, "SONY 24-70mm F2.8 G Master 2, E-mount pilna kadra objektīvs", '<p class="stock_is">Saņem rīt</p>',
        '<s class="Price">2499</s> <b>CASHBACK <span class="Price">100</span></b><span class="Price">2199</span>') \
        + item % (77, "SONY 55mm F1.8 ZEISS, E-mount pilna kadra objektīvs", "", '<span class="Price">869</span>') + "</main>"
    o = extract.center(body, "https://center.lv/s/#https://center.lv/s/7-24-70mm-F2-8")
    assert (o.price, o.regular, o.stock) == (D(2199), D(2499), "ir")
    verify(o, P["s-24-70-f2.8-ii"])
    o = extract.center(body, "https://center.lv/s/#https://center.lv/s/77-55mm-F1-8-SEL-55F18Z")
    assert (o.price, o.regular, o.stock) == (D(869), None, "pasūtāma")
    verify(o, P["s-55-f1.8"])
    with pytest.raises(ExtractError, match="vairs nav"):
        extract.center(body, "https://center.lv/s/#https://center.lv/s/8-x")


def test_listing_is_loaded_once_even_when_it_fails():
    for reply in ("lapa", FetchError("nav savienojuma")):
        f, calls = Fetcher(0), []

        def get(url):
            calls.append(url)
            if isinstance(reply, Exception):
                raise reply
            return reply
        f.get = get
        for _ in range(3):
            if isinstance(reply, Exception):
                with pytest.raises(FetchError):
                    f.listing("u")
            else:
                assert f.listing("u") == reply
        assert calls == ["u"]


def test_manufacturer_stores():
    v = {"name": "Laowa 12mm f/2.8 Lite Zero-D FF", "variation": "Mount: Nikon Z, Focus: Auto Focus (5-blade Aperture)",
         "prices": {"price": "69900", "regular_price": "79900", "currency_code": "USD"}, "is_in_stock": True}
    o = extract.laowa_variation(json.dumps(v))
    assert (o.price, o.regular, o.currency, o.stock) == (D(699), D(799), "USD", "ir")
    assert extract.lens_key(o.title) == "laowa 12 f2.8 af lite"
    o = extract.shopify(json.dumps({"title": "Viltrox AF 23mm F1.4 Nikon Z", "variants": [
        {"price": 20000, "compare_at_price": None, "available": False},
        {"price": 23900, "compare_at_price": 29900, "available": True}]}))
    assert (o.price, o.regular, o.stock) == (D(239), D(299), "ir")


def test_currency():
    usd = {"rate": 1.1, "date": "2027-01-04"}
    assert eur_factor({}, None) == 1
    assert round(eur_factor({"currency": "USD", "vat": 21}, usd) * 100, 2) == 110
    with pytest.raises(ExtractError):
        eur_factor({"currency": "USD"}, None)

    class F:
        get = staticmethod(lambda u: "<Cube time='2027-01-04'><Cube currency='USD' rate='1.1'/></Cube>")
    assert usd_rate(F, {}) == usd

    class Broken:
        get = staticmethod(lambda u: "")
    assert usd_rate(Broken, {"usd": usd}) == usd
    # kritumu salīdzina eiro: 1100 USD = 1000 €, nav zemāks par 990 €
    old = [row("2027-01-01", "990"), row("2027-01-01", "1200", "viltrox")]
    a, = find_alerts(old, [row("2027-01-02", "1100", "viltrox")], 5, {"viltrox": 1 / 1.1})
    assert not a["lowest"] and a["price"] == "1000.00"
    assert shop_link("https://a.lv/wp-json/x/1#https://a.lv/p/") == "https://a.lv/p/"


def test_rejects_absurd_price():
    with pytest.raises(ExtractError, match="neticama"):
        verify(Offer("Nikon Z8 Body", D("19.44")), P["z8"])


def row(first, price, shop="aio", last=None, stock="ir"):
    return {"product": "z8", "shop": shop, "first": first, "last": last or first, "price": price,
            "regular_price": "", "stock": stock}


def spans(rows):
    return [(r["first"][-2:], r["last"][-2:], r["price"]) for r in rows]


def test_merge_runs():
    h = merge([row("2027-01-01", "10")], [row("2027-01-02", "10.00")])
    assert spans(h) == [("01", "02", "10")]                                 # tā pati cena: posms pagarinās
    h = merge(h, [row("2027-01-02", "9")])
    assert spans(h) == [("01", "01", "10"), ("02", "02", "9")]              # mainījās tajā pašā dienā
    h = merge(h, [row("2027-01-02", "8")])
    assert spans(h) == [("01", "01", "10"), ("02", "02", "8")]
    h = merge(h, [row("2027-01-05", "8", stock="nav")])
    assert spans(h)[-1] == ("05", "05", "8") and len(h) == 3                # mainījās pieejamība
    assert len(merge(h, [row("2027-01-05", "8", "erhardt")])) == 4


def test_alerts():
    old = [row("2027-01-01", "3000"), row("2027-01-01", "2500", "220")]
    assert not find_alerts(old, [row("2027-01-02", "2990")], 5)             # neliels kritums, nav zemākā
    a, = find_alerts(old, [row("2027-01-02", "2800")], 5)
    assert not a["lowest"]
    a, = find_alerts(old, [row("2027-01-02", "2470", "220")], 5)
    assert a["lowest"]
    assert not find_alerts(old, [row("2027-01-02", "2495", "220")], 5)
    assert not find_alerts(old, [row("2027-01-02", "2000", stock="nav")], 5)
    assert not find_alerts(old, [row("2027-01-02", "3000")], 5)
    assert not find_alerts([], [row("2027-01-02", "1")], 5)


def test_stock():
    page = '<h1>x</h1><meta property="product:price:amount" content="1,379.00"><meta property="product:availability" content="%s">'
    assert [extract.meta(page % v).stock for v in ("in stock", "out of stock", "preorder", "?")] == ["ir", "nav", "pasūtāma", ""]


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


def test_cheapest_available_listing_wins():
    pages = {"a": Offer("Nikon Z8 Body", D(3000)), "b": Offer("Nikon Z8 Body", D(2800), stock="nav"),
             "c": Offer("Nikon Z8 Body", D(2900)), "d": Offer("Cits", D(2700))}

    class F:
        get = staticmethod(pages.get)
    assert best_offer(lambda o: o, F, P["z8"], ["a", "b", "c", "d"])[0] == "c"
    with pytest.raises(ExtractError):
        best_offer(lambda o: o, F, P["z8"], ["d"])


def test_links_and_config():
    assert shop_link(P["z8"]["urls"]["mpphoto"]) == "https://mpphoto.lv/products/nikon-z8-body/"
    for p in CONFIG["products"]:
        assert set(p["urls"]) <= set(CONFIG["shops"])
    assert all(s["strategy"] in extract.STRATEGIES for s in CONFIG["shops"].values())


def test_failed_run_keeps_history(tmp_path):
    for d in ("data", "tracker", "katalogs"):
        shutil.copytree(ROOT / d, tmp_path / d)
    shutil.copy(ROOT / "config.yaml", tmp_path)
    before = (tmp_path / "data/prices.csv").read_text().splitlines()

    class Down:
        def get(self, url):
            raise FetchError("nav savienojuma")
    assert main([], tmp_path, Down) == 1
    assert sorted((tmp_path / "data/prices.csv").read_text().splitlines()) == sorted(before)
    status = json.loads((tmp_path / "data/status.json").read_text())
    assert len(status["errors"]) == sum(len(p["urls"]) for p in load_config(ROOT / "config.yaml")["products"])
    assert "/*DATI*/" not in (tmp_path / "docs/index.html").read_text()


# --- Canon un Sony -------------------------------------------------------------------------------------------

from tracker.mounts import identify  # noqa: E402


@pytest.mark.parametrize("title,want", [
    ("Canon EOS R6 Mark II Body", ("canon", "body", "r6 ii")),
    ("Canon EOS R5 C", ("canon", "body", "r5 c")),
    ("Canon EOS R50 V Body", ("canon", "body", "r50 v")),
    ("Canon PowerShot G7 X Mark III Silver", ("canon", "body", "powershot g7x iii")),
    ("Sony Alpha ILCE-7 V (ILCE7M5) Gehäuse", ("sony", "body", "a7 v")),
    ("Sony Alpha A7C R Silver", ("sony", "body", "a7cr")),
    ("Sony A9 Mark II Body (ILCE-9M2)", ("sony", "body", "a9 ii")),
    ("Canon RF 100-500mm F4.5-7.1L IS USM", ("canon", "lens", "100-500 f4.5-7.1")),
    ("Canon RF 70-200mm F2.8L IS USM Z", ("canon", "lens", "70-200 f2.8 z")),
    ("Sony SEL 24-240mm 1:3,5-6,3 FE OSS", ("sony", "lens", "24-240 f3.5-6.3")),
    ("Sony SEL-24F14GM lens FE 24mm F1.4 GM", ("sony", "lens", "24 f1.4")),
    ("Sony FE 24-70mm f/2.8 GM II", ("sony", "lens", "24-70 f2.8 ii")),
    ("Sigma 30mm F1.4 DC DN Canon RF", ("canon", "lens3", "sigma 30 f1.4")),
    # Komplekti, citi bajoneti un piederumi
    ("Canon EOS R7 + RF-S 18-150mm f/3.5-6.3 IS STM", None), ("Canon EF 24-70mm f/2.8L II USM", None),
    ("Sony A7 IV kit 28-70mm (ILCE-7M4K)", None), ("Sony FE 1.4x Teleconverter", None),
    ("Sigma 24-70mm f/2.8 DG OS HSM Art Canon EF", None), ("Tamron 90mm F/2.8 Di III Macro VXD Nikon Z", None),
    ("Canon Extender RF 2x", None), ("Laowa 105mm f/2 STF | Sony A", None),
])
def test_identify(title, want):
    assert identify(title) == want


def test_canon_sony_catalogue():
    mine = [p for p in CONFIG["products"] if p["system"] != "nikon"]
    assert {p["system"] for p in CONFIG["products"]} == {"nikon", "canon", "sony"}
    assert len({(p["system"], p["kind"], p["match"]) for p in mine}) == len(mine)
    assert len({p["id"] for p in CONFIG["products"]}) == len(CONFIG["products"])
    for pid, title, price in json.loads((ROOT / "tests/nosaukumi_canon_sony.json").read_text()):
        verify(Offer(title, D(str(price))), P[pid])
