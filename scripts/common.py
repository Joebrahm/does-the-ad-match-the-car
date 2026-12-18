"""Shared logic: scrubbing, keyword baseline, VIN truth, comparison, trust gate."""
import re

FIELDS = ("cylinders", "drivetrain", "fuel", "mileage")

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
_PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.\-]*)?\(?\d{3}\)?[\s.\-*]*\d{3}[\s.\-*]*\d{4}(?!\d)")
_STREET = re.compile(
    r"\b\d{1,5}\s+(?:[NSEW]\.?\s+)?(?:[A-Z][\w']*\s+){1,3}"
    r"(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Boulevard|Dr|Drive|Hwy|Highway|Ln|Lane|Pkwy|Way)\b\.?")


def scrub(text):
    text = _EMAIL.sub("[email]", text)
    text = _URL.sub("[url]", text)
    text = _PHONE.sub("[phone]", text)
    return _STREET.sub("[address]", text)


def keyword_extract(text):
    """Baseline with no large model: first keyword match per field, with its context."""
    def found(value, m):
        return {"value": value, "evidence": text[max(0, m.start() - 60):m.end() + 60]}

    out = {f: {"value": None, "evidence": ""} for f in FIELDS}
    m = re.search(r"\bv[- ]?(6|8)\b|\b(3|4|5|6|8|10)[- ]?cyl|\b(?:inline|i)[- ]?(4|6)\b", text, re.I)
    if m:
        out["cylinders"] = found(int(next(g for g in m.groups() if g)), m)
    m = re.search(r"\b(4x4|4wd|awd|all[- ]wheel[- ]drive|four[- ]wheel[- ]drive)\b|"
                  r"\b(2wd|4x2|fwd|rwd|front[- ]wheel[- ]drive|rear[- ]wheel[- ]drive)\b", text, re.I)
    if m:
        out["drivetrain"] = found("4WD/AWD" if m[1] else "2WD", m)
    m = re.search(r"\b(diesel)\b|\b(hybrid)\b|\b(electric vehicle|fully electric)\b|\b(gasoline|gas engine)\b", text, re.I)
    if m:
        out["fuel"] = found(["diesel", "hybrid", "electric", "gas"][m.lastindex - 1], m)
    number = r"(\d{1,3}(?:,\d{3})+|\d{1,3}k\b|\d{4,6})"
    m = (re.search(r"\b(?:mileage|odometer)\b\s*[:\-]?\s*" + number, text, re.I)
         or re.search(r"\b" + number + r"\s*(?:original\s+|actual\s+)?(?:miles|mi)\b", text, re.I))
    if m:
        out["mileage"] = found(int(m[1].lower().replace(",", "").replace("k", "000")), m)
    return out


def truth(listing, vin):
    """What each claim is checked against. None means we cannot judge."""
    cyl = vin.get("EngineCylinders", "")
    drive = vin.get("DriveType", "").lower()
    if re.search(r"4wd|4x4|awd|all-wheel", drive) and not re.search(r"4x2|2wd", drive):
        drivetrain = "4WD/AWD"
    elif re.search(r"fwd|rwd|front|rear|4x2|2wd", drive) and not re.search(r"4wd|awd|4x4", drive):
        drivetrain = "2WD"
    else:
        drivetrain = None
    fuel_text = vin.get("FuelTypePrimary", "").lower()
    electrified = (vin.get("ElectrificationLevel", "") + vin.get("FuelTypeSecondary", "")).lower()
    if "hev" in electrified or "hybrid" in electrified or ("electric" in electrified and "gas" in fuel_text):
        fuel = "hybrid"
    else:
        fuel = next((v for k, v in (("diesel", "diesel"), ("gasoline", "gas"), ("electric", "electric"))
                     if k in fuel_text), None)
    try:
        miles = int(float(listing.get("odometer") or 0))
    except ValueError:
        miles = 0
    if miles < 1000 or miles in (1234, 12345, 111111, 123456, 1234567, 999999):
        miles = None  # placeholder odometer values
    return {"cylinders": int(cyl) if cyl.isdigit() else None,
            "drivetrain": drivetrain, "fuel": fuel, "mileage": miles}


def agrees(field, a, b):
    if a is None or b is None:
        return a is None and b is None
    if field == "mileage":
        return abs(a - b) <= max(2000, 0.05 * b)
    if field == "fuel" and {a, b} == {"gas", "hybrid"}:
        return True  # a hybrid burns gasoline, so "gas" is not a contradiction (added after seeing test alerts)
    return a == b


def _squash(s):
    return re.sub(r"\W+", "", s.lower())


def verdict(field, claim, true_value):
    """Ungated result: none, supported, contradicted, or manual when truth is unknown."""
    if claim["value"] is None:
        return "none"
    if true_value is None:
        return "manual"
    return "supported" if agrees(field, claim["value"], true_value) else "contradicted"


def gate(field, primary, second, true_value, text):
    """Auto-decide only if the quote is real and both models read the same value."""
    result = verdict(field, primary, true_value)
    if primary["value"] is None:
        return "manual" if second["value"] is not None else "none"
    quote = _squash(primary.get("evidence", ""))
    if not quote or quote not in _squash(text):
        return "manual"
    if second["value"] is None or not agrees(field, second["value"], primary["value"]):
        return "manual"
    return result


def leftover(field, original, text):
    """Does a planted-error ad still state the original (true) value somewhere?
    Deliberately broad: any hit removes the ad from the clean planted-error set, for every method alike."""
    if field == "cylinders":
        n = original
        pat = (rf"(?<![0-9.])(?:v|i|h|l)[\s\-]?{n}(?![0-9.])|(?<![0-9.]){n}[\s\-]*cyl|"
               rf"cyl(?:inder)?s?\W{{0,4}}{n}(?![0-9])|inline[\s\-]?{n}|flat[\s\-]?{n}")
        return bool(re.search(pat, text, re.I))
    if field == "drivetrain":
        pat = (r"4x4|4wd|awd|all[\s\-]*wheel|four[\s\-]*wheel[\s\-]*drive|4[\s\-]*wheel[\s\-]*drive|4matic|xdrive|quattro"
               if original == "4WD/AWD" else
               r"2wd|4x2|fwd|rwd|front[\s\-]*wheel|rear[\s\-]*wheel[\s\-]*drive|2[\s\-]*wheel[\s\-]*drive|sdrive")
        return bool(re.search(pat, text, re.I))
    if field == "fuel":
        pat = r"diesel" if original == "diesel" else r"gasoline|\bgas\b(?!\s*(?:mileage|saver|saving))|unleaded"
        return bool(re.search(pat, text, re.I))
    for m in re.finditer(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?\s*k\b|\d{4,7})", text, re.I):
        raw = m[1].lower().replace(",", "").strip()
        value = float(raw[:-1]) * 1000 if raw.endswith("k") else float(raw)
        if abs(value - original) <= max(2000, 0.02 * original) and (value == original or "mile" in text[max(0, m.start() - 25):m.end() + 25].lower()):
            return True
    return False


def keyword_extract_repaired(text):
    """POST-HOC sensitivity check, not the baseline: same rules with a mileage pattern repaired after seeing
    test misses (words glued together where line breaks were lost, and a 'Miles:' label)."""
    out = keyword_extract(text)
    number = r"(\d{1,3}(?:,\d{3})+|\d{1,3}k(?![a-z])|\d{4,6})"
    m = (re.search(r"(?:mileage|odometer|miles)\s*[:\-]\s*" + number, text, re.I)
         or re.search(number + r"\s*(?:original\s+|actual\s+|low\s+)*miles", text, re.I))
    if m:
        out["mileage"] = {"value": int(m[1].lower().replace(",", "").replace("k", "000")),
                          "evidence": text[max(0, m.start() - 60):m.end() + 60]}
    return out
