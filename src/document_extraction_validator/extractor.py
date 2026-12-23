"""Pull invoice fields out of plain text and check them.

Real document AI is messy. A model reads a scan, guesses the fields,
and sometimes guesses wrong. The part I can build and test today is
the safety net after that guess: does each field look right, do the
numbers add up, and which fields should a human look at first?

So this v1 works on text that is already extracted. No OCR, no model.
Each field comes back with a confidence score. A clean labelled line
like "Total: $120.00" scores high. A number I only found by guessing
scores low, and low fields go to the review list instead of passing
quietly.
"""

import re
from datetime import date

# Fields a normal invoice should have. Missing one is a review flag,
# not a silent pass.
REQUIRED = ["invoice_number", "invoice_date", "vendor", "total"]

KNOWN_CURRENCIES = {"USD", "EUR", "GBP", "INR", "CAD", "AUD"}

MONEY = r"[$€£]?\s*([\d,]+\.\d{2})"


def _field(value, confidence, source_line=""):
    return {
        "value": value,
        "confidence": round(confidence, 2),
        "source": source_line.strip(),
    }


def _find_labelled(lines, labels, pattern):
    """Look for "Label: value" lines. Exact label means high trust."""
    for line in lines:
        for label in labels:
            match = re.match(
                rf"\s*{re.escape(label)}\s*[:#-]?\s*{pattern}",
                line,
                re.IGNORECASE,
            )
            if match:
                return match, line
    return None, ""


def _money(text):
    return float(text.replace(",", ""))


def extract(text):
    """Read invoice text, return {field: {value, confidence, source}}."""
    lines = [line for line in text.splitlines() if line.strip()]
    fields = {}

    match, line = _find_labelled(
        lines, ["invoice number", "invoice no", "invoice"], r"([A-Za-z]{0,4}-?\d[\w-]*)"
    )
    if match:
        fields["invoice_number"] = _field(match.group(1), 0.95, line)

    match, line = _find_labelled(
        lines, ["invoice date", "date"], r"(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})"
    )
    if match:
        fields["invoice_date"] = _field(match.group(1), 0.95, line)

    match, line = _find_labelled(lines, ["vendor", "from", "billed by"], r"(.+)")
    if match:
        fields["vendor"] = _field(match.group(1).strip(), 0.9, line)

    for name, labels in [
        ("subtotal", ["subtotal", "sub total"]),
        ("tax", ["tax", "vat", "gst"]),
        ("total", ["total due", "amount due", "grand total", "total"]),
    ]:
        match, line = _find_labelled(lines, labels, MONEY)
        if match:
            fields[name] = _field(_money(match.group(1)), 0.95, line)

    # No labelled total? The biggest money number is probably it, but
    # "probably" is exactly what the review list is for.
    if "total" not in fields:
        amounts = []
        for line in lines:
            for found in re.findall(MONEY, line):
                amounts.append((_money(found), line))
        if amounts:
            value, line = max(amounts)
            fields["total"] = _field(value, 0.55, line)

    match = re.search(r"\b(USD|EUR|GBP|INR|CAD|AUD)\b", text)
    if match:
        fields["currency"] = _field(match.group(1), 0.9)
    elif "$" in text:
        # A dollar sign alone does not say which dollar. Flag it.
        fields["currency"] = _field("USD", 0.6)

    match = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    if match:
        fields["contact_email"] = _field(match.group(0), 0.85)

    return fields


def _parse_date(value):
    try:
        if "-" in value:
            year, month, day = (int(p) for p in value.split("-"))
        else:
            month, day, year = (int(p) for p in value.split("/"))
        return date(year, month, day)
    except (ValueError, TypeError):
        return None


def validate(fields, today=None, min_confidence=0.8):
    """Check extracted fields. Return problems and a review list.

    A field lands in review when it is missing, looks wrong, or was
    extracted with low confidence. Nothing low-trust passes quietly.
    """
    today = today or date.today()
    problems = []
    review = []

    for name in REQUIRED:
        if name not in fields:
            problems.append(f"{name} is missing")
            review.append(name)

    for name, field in fields.items():
        if field["confidence"] < min_confidence and name not in review:
            problems.append(
                f"{name} confidence {field['confidence']} is below {min_confidence}"
            )
            review.append(name)

    if "invoice_date" in fields:
        parsed = _parse_date(fields["invoice_date"]["value"])
        if parsed is None:
            problems.append("invoice_date is not a real date")
            if "invoice_date" not in review:
                review.append("invoice_date")
        elif parsed > today:
            problems.append("invoice_date is in the future")
            if "invoice_date" not in review:
                review.append("invoice_date")

    if "total" in fields and fields["total"]["value"] <= 0:
        problems.append("total must be more than zero")
        if "total" not in review:
            review.append("total")

    if "tax" in fields and "total" in fields:
        if fields["tax"]["value"] > fields["total"]["value"]:
            problems.append("tax is bigger than the total")
            if "tax" not in review:
                review.append("tax")

    # The check I trust most: do the numbers add up?
    if all(name in fields for name in ("subtotal", "tax", "total")):
        expected = round(
            fields["subtotal"]["value"] + fields["tax"]["value"], 2
        )
        if abs(expected - fields["total"]["value"]) > 0.01:
            problems.append(
                f"subtotal + tax is {expected}, but total says "
                f"{fields['total']['value']}"
            )
            if "total" not in review:
                review.append("total")

    if "currency" in fields:
        if fields["currency"]["value"] not in KNOWN_CURRENCIES:
            problems.append("currency is not one I know")
            if "currency" not in review:
                review.append("currency")

    return {
        "ok": not problems,
        "problems": problems,
        "needs_review": review,
    }


def process(text, today=None):
    """Extract, then validate. One call, plain dict out."""
    fields = extract(text)
    report = validate(fields, today=today)
    return {"fields": fields, **report}
