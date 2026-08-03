def _clean(part):
    return part.strip().title()

def format_name(first, last):
    return _clean(first) + " " + _clean(last)
