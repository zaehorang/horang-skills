def total(lines, vat_rate=0.1):
    subtotal = sum(qty * price for qty, price in lines)
    return round(subtotal * (1 + vat_rate))
