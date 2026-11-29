def total(lines, vat_rate=0.1):
    return round(sum(q * p for q, p in lines) * (1 + vat_rate))
