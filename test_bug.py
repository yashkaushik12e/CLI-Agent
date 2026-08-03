def divide(a, b):
    return a / b

def safe_divide(a, b):
    if b == 0:
        return None
    return a / b