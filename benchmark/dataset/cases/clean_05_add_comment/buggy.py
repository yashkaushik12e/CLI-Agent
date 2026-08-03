def apply_tax(price, rate):
    # rate is expressed as a decimal, e.g. 0.07 for 7%
    return price * (1 + rate)
