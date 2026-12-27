"""Canon RF un Sony E sistēmas preču atpazīšana pēc nosaukuma.

identify("Sony Alpha a7 IV Body (ILCE-7M4)")   -> ("sony", "body", "a7 iv")
identify("Canon RF 70-200mm F2.8L IS USM Z")   -> ("canon", "lens", "70-200 f2.8 z")
identify("Sigma 30mm F1.4 DC DN Canon RF")     -> ("canon", "lens3", "sigma 30 f1.4")
Ja prece nav droši atpazīstama, atgriež None.
"""
import re

from .zmount import BRANDS, lens_key, optics

_ACCESSORY = re.compile(
    r"hood|blende|filter|\bcap\b|\bcage|strap|\bgrip|tripod|support|\bring\b|adapt|converter|\bcase\b|batter|akumul"
    r"|charger|flash|remote|bundle|\bkit\b|\bkits\b|\s\+\s|\bwith\b|\bplus\b|\bset\b|\bmit\b|bayonet|microphone|gimbal"
    r"|protector|cover|housing|\bbag\b|\bskin\b|zibspuld|soma\b|vāciņ|\bgeb\b|\blens control|focus gear", re.I)
_ROMAN = {"2": "ii", "3": "iii", "4": "iv", "5": "v", "6": "vi", "7": "vii"}


def _gen(x):
    return _ROMAN.get(x, x or "")


def _clean(title):
    t = re.sub(r"[_\s]+", " ", title.lower().replace("α", "a").replace("ä", "a").replace("–", "-").replace("’", ""))
    t = re.sub(r"(?<=\d)(?: -+ |-{2,})(?=\d+(?: ?mm)?\b)", "-", t)      # "100 - 400"
    t = re.sub(r"(?<=\d)-5-6\b", "-5.6", t)                             # "f4-5-6"
    t = re.sub(r"\b1:(?=\d)", "f/", t)
    t = re.sub(r"(?<=\d)mm/(?=[t\d])", "mm f/", t).replace("f/t", "t")
    t = re.sub(r"(?<=\d)l\b", " l", t)
    return re.sub(r"\b(rf-s|rf|fe|e)(?=\d{2,3}(?:-\d+)? ?mm)", r"\1 ", t)


def body(t):
    """Kamera bez objektīva."""
    if re.search(r"\d\s*mm\b|\d-\d+/\d|rf-s|\blens\b|\boptik|objekt|\brf ?\d", t):
        return None
    m = re.search(r"powershot\s*(g7 ?x|g5 ?x|g1 ?x|sx\d+|v1|v10)\b\s*(?:mark|mk)?\s*(iii|ii|[23])?\b", t)
    if m:
        return "canon", " ".join(filter(None, ["powershot", m[1].replace(" ", ""), _gen(m[2])]))
    if "canon" in t or "eos" in t:
        m = re.search(r"\b(?:eos[ -]?)?r(10|100|50|1|3|5|6|7|8|p)[ -]?(c|v)?\b\s*(?:mark|mk\.?)?[ -]?(iii|ii|[23])?\b", t)
        if m:
            return "canon", " ".join(filter(None, ["r" + m[1], m[2], _gen(m[3])]))
        return ("canon", "r") if re.search(r"\beos[ -]r\b(?![ -]?(?:system|\d))", t) else None
    if "sony" not in t and "ilce" not in t:
        return None
    m = re.search(r"\bzv-? ?(e10|e1|1f|1)\b[ -]*(?:mark|mk|m)?[ -]?(ii|2)?\b", t)
    if m:
        return "sony", " ".join(filter(None, ["zv-" + m[1], _gen(m[2])]))
    m = re.search(r"\b(?:ilme-?)?fx-?(30|3|2|5|6|9)a?\b", t)
    if m:
        return "sony", "fx" + m[1]
    m = re.search(r"\brx ?(100|10|1r)\b[ -]*(?:mark|mk|m)?[ -]?(vii|vi|va|v|iv|iii|ii|[2-7])?\b", t) or \
        re.search(r"\bdsc-?rx(100|10|1r)m?(\d)?\b", t)
    if m:
        return "sony", " ".join(filter(None, ["rx" + m[1], _gen(m[2])]))
    m = re.search(r"\bilce-?(1|7c|7r|7s|7|9|6\d00)(r)?(?:m(\d))?[a-z]?(?: (vi|v|iv|iii|ii))?\b", t)
    if m:
        return "sony", " ".join(filter(None, ["a" + m[1] + (m[2] or ""), _gen(m[3]) or m[4]]))
    t = re.sub(r"\balpha[ -]?a?[ -]?(?=\d)", "a", t)
    m = re.search(r"\ba ?(7 ?c ?r|7 ?c|7 ?r|7 ?s|1|7|9|6\d00)\b[ -]*(?:mark|mk|m)?[ -]?(vi|v|iv|iii|ii|[2-6])?\b", t) or \
        re.search(r"\ba ?(7r|7s|7c|7|9|1)m(\d)\b", t)
    if not m:
        return None
    return "sony", " ".join(filter(None, ["a" + m[1].replace(" ", ""), _gen(m[2])]))


def mount(t):
    """Citu ražotāju objektīviem: tieši viens bajonets, citādi None."""
    t = t.rsplit("|", 1)[-1]
    if re.search(r"nikon|fuji|\bxf\b|l[- ]mount|leica|\bmft\b|m4/3|micro four|\bef\b|ef-m|ef-s|a-mount|sony a\b"
                 r"|\bpl\b|hasselblad|\bxcd\b|\bgfx\b|pentax|\bvm\b|m43|canon ef", t):
        return None
    sony = bool(re.search(r"sony|\bfe\b|\be[- ]mount|\bnex\b", t))
    canon = bool(re.search(r"\brf\b|rf-s|rf-?mount|canon[ -]?r\b|eos[ -]?r\b", t))
    return None if sony == canon else "sony" if sony else "canon"


def canon_lens(t):
    if not re.search(r"\brf\b|rf-s", t) or re.search(r"\bef\b|ef-s|ef-m|\beos\b|\br\d+\b", t):
        return None
    if re.search(r"\b1200mm f/?8", t):
        return "1200 f8"
    o = optics(t)
    if not o:
        return None
    key = [o[0], o[1]]
    if key == ["70-200", "f2.8"] and re.search(r"\bz\b|rf 70-200\w*z", t):
        key.append("z")
    if re.search(r"\bds\b", t):
        key.append("ds")
    return " ".join(key)


def sony_lens(t):
    if re.search(r"\bsal ?\d|a-mount|sony a\b|\bdt\b|ilce|\balpha \d|\ba\d{1,4}\b|\bzv", t):
        return None
    if re.search(r"conversion|station", t):
        return None
    # "SEL-24F14GM FE 24mm F1.4" - kods sajauktu skaitļus, tāpēc optiku lasa bez tā
    o = optics(re.sub(r"\bsel[- ]{0,2}(?!\d+ ?mm|\d+-\d)p?\d+(f\d+)?[a-z]*\d?\b", " ", t))
    if not o:
        return None
    key = [o[0], o[1]]
    if re.search(r"\bii\b|\bgm ?2\b|\bgm ?ii\b|sel ?\w*(gm|g|oss)2\b|\bmark 2\b", t):
        key.append("ii")
    k = " ".join(key[:2])
    if k in ("50 f1.4", "35 f1.4") and re.search(r"\bza\b|zeiss|planar|distagon|sel ?\d+f14z", t):
        key.append("za")
    if k in ("35 f1.8", "50 f1.8") and re.search(r"\boss\b|\bsel[- ]*\d\df18(?!f)", t):
        key.append("oss")
    if k == "16-35 f4" and re.search(r"\bpz\b|power zoom|1635g\b", t):
        key.append("pz")
    if k == "100 f2.8" and "macro" in t:
        key.append("macro")
    return " ".join(key)


def identify(title):
    t = _clean(title)
    if _ACCESSORY.search(t):
        return None
    own_sony = re.search(r"^\W*sony", t)
    third = any(b in t for b in BRANDS) or "aksen" in t
    if third and not (own_sony and re.search(r"\bza\b|sel ?\d|sonnar|distagon|tessar|planar", t)):
        system, key = mount(t), lens_key(title)
        if not system or not key:
            return None
        words = set(re.split(r"[^a-z0-9]+", t))
        brand = key.split()[0]
        extra = []
        if brand == "tamron" and "g2" in words:
            extra.append("g2")
        if brand == "sigma":
            extra += [w for w in ("ii", "hsm") if w in words]
            if key == "sigma 15 f1.4" and words & {"fisheye", "dg"}:
                extra.append("fisheye")
        if brand == "samyang":
            extra.append("af" if "af" in words else "mf")
        if brand == "zeiss":
            extra += [w for w in ("batis", "loxia", "touit") if w in words]
        return system, "lens3", " ".join([key, *extra])
    b = body(t)
    if b:
        return b[0], "body", b[1]
    if re.search(r"^\W*canon|\bcanon (lens )?rf\b", t) and "for canon" not in t:
        k = canon_lens(t)
        return ("canon", "lens", k) if k else None
    if own_sony:
        k = sony_lens(t)
        return ("sony", "lens", k) if k else None
    return None
