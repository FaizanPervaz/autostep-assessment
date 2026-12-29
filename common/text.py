"""Text of the input, made safe to print: it may be quoted on a page and must not shape the page."""


def one_line(value):
    """The value with every text in it on one line, so that a note or a name cannot start a heading or a table row."""
    if isinstance(value, str):
        return " ".join(value.split()) if "\n" in value or "\r" in value else value
    if isinstance(value, dict):
        return {one_line(key): one_line(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [one_line(item) for item in value]
    return value


def cell(value) -> str:
    """One table cell: a bar in a name would open a column."""
    return str(one_line(value)).replace("|", "/")
