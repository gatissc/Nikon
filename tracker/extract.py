"""Cenas nolasīšana no veikalu atbildēm un preces identitātes pārbaude."""
import html
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

from .mounts import identify
from .zmount import lens_key, same_title


class ExtractError(Exception):
    """Lapa atvērta, bet cenu nevar droši nolasīt."""


@dataclass
class Offer:
    title: str
    price: Decimal
    regular: Decimal | None = None
    currency: str = "EUR"
    stock: str = ""          # ir / pasūtāma / nav / tukšs, ja lapā nav norādīts


def to_price(text) -> Decimal:
    """'2 055,45 €', '2.055,45', '2,055.45' un '2055.45' -> Decimal('2055.45')."""
    s = re.sub(r"[^\d.,]", "", str(text)).strip(".,")
    if "," in s and "." in s:
        thousands = "," if s.rfind(".") > s.rfind(",") else "."
        s = s.replace(thousands, "")
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        s = re.sub(r"[.,]", "", s)
    try:
        return Decimal(s.replace(",", ".")).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ExtractError(f"nesaprotama cena: {str(text)[:40]!r}") from None


def _check_currency(cur):
    if cur and str(cur).upper() != "EUR":
        raise ExtractError(f"cena nav eiro: {cur}")


def _stock(value):
    v = re.sub(r"[^a-z]", "", str(value or "").lower().rsplit("/", 1)[-1])
    if v in ("instock", "limitedavailability", "onlineonly", "instoreonly"):
        return "ir"
    if v in ("preorder", "backorder", "presale", "availablefororder", "madetoorder"):
        return "pasūtāma"
    return "nav" if v in ("outofstock", "soldout", "discontinued", "oos") else ""


def _nodes(data):
    if isinstance(data, list):
        for d in data:
            yield from _nodes(d)
    elif isinstance(data, dict):
        yield data
        yield from _nodes(data.get("@graph", []))


def _title(soup):
    if soup.h1 and soup.h1.get_text(strip=True):
        return soup.h1.get_text(" ", strip=True)
    og = soup.find("meta", property="og:title")
    return og.get("content", "") if og else ""


def jsonld(body):
    soup = BeautifulSoup(body, "html.parser")
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "", strict=False)
        except ValueError:
            continue
        for node in _nodes(data):
            kind = node.get("@type")
            if "Product" not in (kind if isinstance(kind, list) else [kind]):
                continue
            offers = node.get("offers") or {}
            offer = (offers or [{}])[0] if isinstance(offers, list) else offers
            price = offer.get("price") or offer.get("lowPrice")
            if price:
                _check_currency(offer.get("priceCurrency"))
                return Offer(node.get("name") or _title(soup), to_price(price),
                             stock=_stock(offer.get("availability")))
    raise ExtractError("lapā nav schema.org cenas")


def meta(body):
    soup = BeautifulSoup(body, "html.parser")
    for attrs in ({"property": "og:price:amount"}, {"property": "product:price:amount"},
                  {"itemprop": "price"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            cur = (soup.find("meta", property="og:price:currency")
                   or soup.find("meta", property="product:price:currency")
                   or soup.find("meta", itemprop="priceCurrency"))
            _check_currency(cur.get("content") if cur else None)
            av = soup.find("meta", property="product:availability") or soup.find(itemprop="availability")
            return Offer(_title(soup), to_price(tag["content"]),
                         stock=_stock(av and (av.get("content") or av.get("href"))))
    raise ExtractError("lapā nav <meta> cenas")


def og_title(body):
    soup = BeautifulSoup(body, "html.parser")
    tag = soup.find("meta", property="og:title")
    m = re.fullmatch(r"\s*(.+?)\s+-\s+([\d\s.,]+)\s*€\s*", tag.get("content", "") if tag else "")
    if not m:
        raise ExtractError("og:title virsrakstā nav cenas")
    return Offer(m[1], to_price(m[2]))


def fotofoto(body):
    """fotofoto.lt: cena ir vienīgajā <span class="kaina">, nosaukums ir og:title."""
    soup = BeautifulSoup(body, "html.parser")
    prices = soup.select("span.kaina")
    if len(prices) != 1:
        raise ExtractError(f"gaidīta viena cena, atrastas {len(prices)}")
    og = soup.find("meta", property="og:title")
    title = (og.get("content") if og else "") or (soup.title.get_text() if soup.title else "")
    # "+ EU garantija 24 mėn." nosaukumā nav komplekts
    title = re.sub(r"\s*\+\s*EU (garantija|warranty).*", "", title, flags=re.I)
    return Offer(title, to_price(prices[0].get_text()))


def _whole_dict(body):
    try:
        data = json.loads(body)
    except ValueError:
        raise ExtractError("atbilde nav JSON") from None
    if not isinstance(data, dict):
        raise ExtractError("negaidīts atbildes formāts")
    return data


def laowa_variation(body):
    """venuslens.net: viens produkta variants (stiprinājums, fokusēšana) no WooCommerce API."""
    p = _whole_dict(body)
    prices = p["prices"]
    price = Decimal(prices["price"]) / 100
    regular = Decimal(prices["regular_price"] or 0) / 100
    values = re.sub(r"(^|, )[^:,]+: ", r"\1", html.unescape(p.get("variation") or ""))
    name = html.unescape(p["name"])
    title = f"{name if 'laowa' in name.lower() else 'Laowa ' + name} | {values}"
    stock = "nav" if not p.get("is_in_stock", True) else "pasūtāma" if p.get("is_on_backorder") else "ir"
    return Offer(title, price, regular if regular > price else None, prices["currency_code"], stock)


def shopify(body):
    """viltrox.com: produkta .js; ja ir vairākas krāsas, ņem lētāko pieejamo. Pamatvalūta ir USD."""
    p = _whole_dict(body)
    v = min(p["variants"], key=lambda v: (not v["available"], v["price"]))
    price, regular = Decimal(v["price"]) / 100, Decimal(v.get("compare_at_price") or 0) / 100
    return Offer(p["title"], price, regular if regular > price else None, "USD",
                 "ir" if v["available"] else "nav")


def promix(body):
    """pro-mix.lv: cena ir .price, kurā iekļauta arī pārsvītrotā .old-price."""
    soup = BeautifulSoup(body, "html.parser")
    box = soup.select_one(".product-main-block")
    price = box and box.select_one(".price")
    if not price or not soup.h1:
        raise ExtractError("lapā nav cenas")
    old = price.select_one(".old-price")
    regular = to_price(old.extract().get_text()) if old else None
    value = to_price(price.get_text())
    if not value:
        raise ExtractError("cena nav norādīta (0 €)")
    m = re.search(r"ID:\s*\d+\s*(.*?)\s*Skaits", box.get_text(" ", strip=True), re.S)
    state = m[1].lower() if m else ""
    stock = ("pasūtāma" if "pasūt" in state else "nav" if "nav " in state
             else "ir" if re.search(r"noliktav|veikal|pieejam|izpārdošana", state) else "")
    title = re.sub(r"\s*\(new\)\s*$", "", soup.h1.get_text(" ", strip=True))
    return Offer(title, value, regular if regular and regular > value else None, stock=stock)


def center(body, url):
    """center.lv: visas kategorijas preces ir vienā saraksta lapā; vajadzīgo atrod pēc numura adresē aiz #."""
    number = re.search(r"/(\d+)-[^/]*$", url)[1]
    m = re.search(rf'<div data-item_id="{number}">.*?(?=<div data-item_id=|</main>|\Z)', body, re.S)
    if not m:
        raise ExtractError("preces vairs nav veikala sarakstā")
    item = BeautifulSoup(m[0], "html.parser")
    box = item.select_one("p.price")
    if not box or not item.h3:
        raise ExtractError("sarakstā nav cenas")
    for extra in box.find_all("b"):          # "CASHBACK 200", "Ietaupi 600" nav preces cena
        extra.extract()
    old = box.select_one("s.Price")
    prices = box.select("span.Price")
    if len(prices) != 1:
        raise ExtractError(f"gaidīta viena cena, atrastas {len(prices)}")
    price, regular = to_price(prices[0].get_text()), to_price(old.get_text()) if old else None
    title = item.h3.get_text(" ", strip=True)
    title = re.sub(r"\bG Master 2\b", "GM II", title)
    title = re.sub(r"\b(a6\d00)A\b", r"\1", title)
    title = re.sub(r"\s+ar fiksēto objektīvu", "", title)
    title = re.sub(r"^(SONY .*)\bZEISS\b", r"\1ZA", title)
    title = re.sub(r"^(SONY (?:35|50)mm F1\.8) (?=.*APS-C)", r"\1 OSS ", title)
    code = re.search(r"(?<=-)(SEL-?\d\w*)$", url)                 # atšķir, piemēram, FE 35/1.8 no E 35/1.8 OSS
    if code and title.startswith("SONY"):
        title += f" ({code[1].replace('-', '')})"
    return Offer(title, price, regular if regular and regular > price else None,
                 stock="ir" if item.select_one("p.stock_is") else "pasūtāma")      # preces lapā tad raksta "Drīzumā"


center.listing = True       # adrese pirms # ir kopīga daudzām precēm, tāpēc to ielādē vienreiz


def aio_md(body):
    title = re.search(r"^#\s+(.+)$", body, re.M)
    price = re.search(r"^\W*Price:\W*([\d\s.,]+)\s*EUR", body, re.M)
    if not title:
        raise ExtractError("negaidīts datu lapas formāts")
    if not price:
        raise ExtractError("cena nav norādīta (prece nav pieejama)")
    return Offer(title[1], to_price(price[1]))


def woo_api(body):
    try:
        items = json.loads(body)
    except ValueError:
        raise ExtractError("API atbilde nav JSON") from None
    if not isinstance(items, list) or len(items) != 1:
        raise ExtractError("API neatrada tieši vienu preci")
    p = items[0]["prices"]
    _check_currency(p.get("currency_code"))
    unit = Decimal(10) ** int(p.get("currency_minor_unit", 2))

    def money(v):
        return (Decimal(v) / unit).quantize(Decimal("0.01")) if v else None

    price, regular = money(p.get("price")), money(p.get("regular_price"))
    if not price:
        raise ExtractError("API atbildē nav cenas")
    stock = "nav" if not items[0].get("is_in_stock", True) else (
        "pasūtāma" if items[0].get("is_on_backorder") else "ir")
    return Offer(html.unescape(items[0]["name"]), price,
                 regular if regular and regular > price else None, stock=stock)


STRATEGIES = {f.__name__: f for f in (jsonld, meta, og_title, aio_md, woo_api, fotofoto, promix, laowa_variation, shopify, center)}

# Komplekti, piederumi un lietotas preces nav tā pati prece.
_SET = re.compile(r"\+|\bkit\b|\bwith\b|\bplus\b|\bbundle\b|\bar objekt", re.I)
_BUNDLE = re.compile(r"\s\+\s|\bbundle\b", re.I)
_NOT_BODY = re.compile(r"\bftz|\bgrip\b|\d{2,3}\s*(-\s*\d{2,3}\s*)?mm\b", re.I)
_NOT_LENS = re.compile(r"\bbody\b|\bkorpuss\b|\bfilt|\bhood\b|\bgegenlicht"
                       r"|\bz(5|6|7|8|9|30|50|fc?|r)\b|\bz f\b|\bz ?\d i", re.I)
_USED = re.compile(r"\bused\b|\bkundenretoure\b|\beinzelst|\bgebraucht|\bnaudot|\blietot|\bkasutatud\b"
                   r"|\brefurbished\b|\bopen.?box\b|\bwhite.?box\b|\bdemo\b", re.I)


def lens_matches(text, spec):
    """spec: '24-70 2.8 II', '180-600 5.6-6.3', '28 2.8 SE'. Der gan nosaukumam, gan adresei.

    Veikali diafragmu raksta dažādi (f/4-6.3, f4,0-6,3, 1:1,8, f28), tāpēc salīdzina tikai ciparus.
    """
    focal, aperture, *flags = spec.split()
    f = r"\s*[-–_]\s*".join(map(re.escape, focal.split("-")))
    variants = {""}
    for a in aperture.split("-"):
        d = a.replace(".", "")
        variants = {v + x for v in variants for x in ({d} if "." in a else {d, d + "0"})}
    variants |= {"1" + v for v in variants}
    found = False
    for m in re.finditer(rf"(?<![\d.,])(?<!\d[-–_ ]){f}[\s_-]*(?:mm)?[\s_/-]*f?[\s_/:-]*((?:\d[\s.,:/_–-]*)+)", text, re.I):
        found |= re.sub(r"\D", "", m[1]) in variants
    words = {w.upper() for w in re.split(r"[^A-Za-z]+", text)}
    return found and "Z" in words and all((x in words) == (x in flags) for x in ("II", "SE"))


def matches(text, product):
    if product.get("system", "nikon") != "nikon":
        kind = product["kind"]
        return identify(text) in [(product["system"], kind, m) for m in product["match"].split(" | ")]
    if product["kind"] in ("lens3", "adapter"):
        z_mount = re.search(r"nikon|z.mount", text, re.I)
        return any(same_title(text, m[1:]) if m.startswith("=") else lens_key(text) == m and bool(z_mount)
                   for m in product["match"].split(" | "))
    if product["kind"] == "lens":
        # Cita ražotāja objektīvs ar tādu pašu fokusu un diafragmu nav Nikon objektīvs.
        return not lens_key(text) and lens_matches(text, product["match"])
    return bool(re.search(product["match"], re.sub(r"[\s_]+", "", text.lower())))


def verify(offer, product, factor=1):
    """Pārliecinās, ka lapā tiešām ir meklētā prece par ticamu cenu. factor pārvērš cenu eiro."""
    title = offer.title
    wrong = {"body": _NOT_BODY, "lens": _NOT_LENS}.get(product["kind"])
    if product.get("system", "nikon") != "nikon":
        wrong = None          # identify() komplektus un piederumus jau atsijā
    is_set = (_SET if product["kind"] in ("body", "lens", "other") else _BUNDLE).search(title)
    if (not matches(title, product) or is_set or _USED.search(title)
            or (wrong and wrong.search(title))):
        raise ExtractError(f"lapā ir cita prece: {title[:70]}")
    low, high = product["ref"] * 0.45, product["ref"] * 2.2
    price = float(offer.price) * factor
    if not low <= price <= high:
        raise ExtractError(f"neticama cena {price:.2f} € (gaidīts {low:.0f}-{high:.0f} €)")
