def parse_config(path):
    with open(path) as f:
        return json.load(f)
