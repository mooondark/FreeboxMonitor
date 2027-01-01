"""CSV cells opened in a spreadsheet."""
import re

# A negative measure such as "-52 dBm" stays as it is
_MEASURE = re.compile(r"-\d+([.,]\d+)?( ?[A-Za-z%°]+)?")


def guard(text):
    """A leading apostrophe keeps a spreadsheet from reading the cell as a formula."""
    if text[:1] in ("=", "+", "-", "@", "'", "\t", "\r") and not _MEASURE.fullmatch(text):
        return "'" + text
    return text


def unguard(text):
    return text.removeprefix("'")
