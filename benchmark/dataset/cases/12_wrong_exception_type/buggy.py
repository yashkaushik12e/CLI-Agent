def get_config_value(config, key):
    try:
        return config[key]
    except ValueError:
        return None
