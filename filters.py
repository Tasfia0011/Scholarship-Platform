"""Small functions the templates use to format values, e.g. {{ date|day }}."""


def day(value):
    return f"{value.day} {value:%b %Y}" if value else "-"


def moment(value):
    return f"{value.day} {value:%b %Y, %H:%M}" if value else "-"


def initials(name):
    skip = ("of", "the", "and", "for")
    words = [w for w in (name or "").replace("-", " ").split() if w.lower() not in skip]
    return "".join(w[0] for w in words[:2]).upper() or "?"


def tone(number):
    return int(number) % 8


def money(value, currency=""):
    if value is None:
        return "Not stated"
    return f"{currency or ''} {value:,.0f}".strip()
