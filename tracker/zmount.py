"""Citu ražotāju Z bajoneta preču atpazīšana pēc nosaukuma.

lens_key("Viltrox AF 35mm F1,8 Nikon Z EVO") -> "viltrox 35 f1.8 ii"
Vienāda atslēga nozīmē vienu un to pašu objektīvu, lai kā veikals to rakstītu.
"""
import re
from difflib import SequenceMatcher

BRANDS = ("viltrox", "sigma", "tamron", "samyang", "laowa", "ttartisan", "7artisans", "meike", "sirui",
          "voigtlander", "yongnuo", "zeiss", "songraw", "thypoch", "astrhori", "irix", "rollei",
          "lensbaby", "meyer", "nisi", "polarpro", "mitakon", "tokina")
_NUM = r"\d{1,3}(?:[.,]\d)?"
_AP = r"(?:0[.,]95|1[.,]05|1[.,]25|2[.,]82|\d{1,2}[.,]\d|\d{1,2})"


def _n(x):
    return f"{float(x.replace(',', '.')):g}"


def optics(t):
    """(fokuss, diafragma) no nosaukuma ar mazajiem burtiem, piemēram ("24-70", "f2.8", ...)."""
    zoom = re.search(rf"(?<![\w.,])({_NUM})(?:\s*-\s*|\s)({_NUM})\s*(?:mm|(?=f/))", t)
    prime = re.search(rf"(?<![\d.,])({_NUM})\s*(?:mm|(?=f/?\d))", t)
    if zoom and float(_n(zoom[1])) >= float(_n(zoom[2])):      # "MK-60 60mm" nav tālummaiņa
        zoom = None
    m = zoom or prime
    if not m:
        return None
    rest = t[m.end():]
    ap = (re.search(rf"^\W*(?:af\s*)?([ft]?)[\s/:]*({_AP})", rest)
          or re.search(rf"\b([ft])[\s/]*({_AP})", rest))
    if not ap:
        return None
    aperture = _n(ap[2]).replace("2.82", "2.8")       # "f/2.82 X" ir salipis "f/2.8 2X"
    if zoom:
        second = re.match(r"\s*[-\s]\s*(\d(?:[.,]\d)?)(?![\d.,]*x)\b", rest[ap.end():])
        if second:
            aperture += "-" + _n(second[1])
    return "-".join(_n(x) for x in m.groups()), ("t" if ap[1] == "t" else "f") + aperture


def lens_key(title):
    t = re.sub(r"\s+", " ", title.lower().replace("ä", "a").replace("–", "-"))
    brand = next((b for b in BRANDS if b in t), "laowa" if "aksen" in t else "sirui" if "saturn" in t else None)
    if not brand:
        return None
    t = t.replace("7artisans", "7artisans ")
    found = optics(t)
    if not found:
        return None
    key = [brand, *found]
    if key == ["laowa", "14", "t4"]:        # FotoFoto pārrakstīšanās, tas ir f/4
        key[2] = "f4"
    words = set(re.split(r"[^a-z0-9]+", t))
    if ("tilt" in t or "t/s" in t) and "shift only" not in t:
        key.append("ts")
    elif "shift" in t:
        key.append("shift")
    if re.search(r"4[.,]5r\b", t):
        key.append("r")
    for w in ("iii", "ii"):
        if w in words and brand not in ("tamron", "sigma", "laowa", "lensbaby", "irix"):
            key.append(w)
    if brand == "viltrox" and key[1:3] == ["35", "f1.8"] and "evo" in words and "ii" not in words:
        key.append("ii")
    if brand == "laowa":
        if key[1:3] in (["10", "f2.8"], ["12", "f2.8"]):
            key.append("af" if re.search(r"auto ?focus|\baf\b", t) else "mf")
            if "lite" in words:
                key.append("lite")
        if re.search(r"(?<!non-)coaxial", t):
            key.append("coaxial")
        if "nanomorph" in t:
            key.append("nanomorph")
    for w in ("moonlit", "ultron"):
        if w in words:
            key.append(w)
    if brand in ("7artisans", "meike"):
        key += [w for w in ("lite", "max", "pro", "se") if w in words]
    if brand == "irix" and "macro" in words:
        key.append("macro")
    return " ".join(key)


def same_title(a, b):
    """Precēm bez fokusa un diafragmas (adapteriem) salīdzina visu nosaukumu."""
    a, b = (re.sub(r"[^a-z0-9]+", " ", x.lower()).strip() for x in (a, b))
    numbers = [set(re.findall(r"\d+", x)) for x in (a, b)]      # "Velvet 56" nav "Velvet 85", M42 nav M39
    return numbers[0] == numbers[1] and SequenceMatcher(None, a, b).ratio() >= 0.8
