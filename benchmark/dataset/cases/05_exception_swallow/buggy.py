def parse_config(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        pass
