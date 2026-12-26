"""Cenas nolasīšana no veikalu atbildēm un preces identitātes pārbaude."""
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup


class ExtractError(Exception):
    """Lapa atvērta, bet cenu nevar droši nolasīt."""


@dataclass
class Offer:
    title: str
    price: Decimal
    regular: Decimal | None = None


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
                return Offer(node.get("name") or _title(soup), to_price(price))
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
            return Offer(_title(soup), to_price(tag["content"]))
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
    return Offer(items[0]["name"], price, regular if regular and regular > price else None)


STRATEGIES = {f.__name__: f for f in (jsonld, meta, og_title, aio_md, woo_api, fotofoto)}

# Komplekti, piederumi un lietotas preces nav tā pati prece.
_NOT_BODY = re.compile(r"\+|\bkit\b|\bwith\b|\bftz|\bar objekt|\d{2,3}\s*(-\s*\d{2,3}\s*)?mm\b", re.I)
_NOT_LENS = re.compile(r"\+|\bkit\b|\bwith\b|\bbody\b|\bkorpuss\b|\bfilt", re.I)
_USED = re.compile(r"\bused\b|\bkundenretoure\b|\beinzelst|\bgebraucht|\bnaudot|\blietot|\bkasutatud\b|\brefurbished\b|\bopen.?box\b", re.I)


def verify(offer, product):
    """Pārliecinās, ka lapā tiešām ir meklētā prece par ticamu cenu."""
    title = offer.title
    compact = re.sub(r"\s+", "", title.lower())
    wrong_kind = (_NOT_BODY if product["kind"] == "body" else _NOT_LENS).search(title)
    if not re.search(product["match"], compact) or wrong_kind or _USED.search(title):
        raise ExtractError(f"lapā ir cita prece: {title[:70]}")
    low, high = product["range"]
    if not low <= offer.price <= high:
        raise ExtractError(f"neticama cena {offer.price} € (gaidīts {low}-{high} €)")
