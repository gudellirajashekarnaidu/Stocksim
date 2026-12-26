"""Currency conversion & realistic statutory charge helpers."""

USD_INR = 84.0


def to_usd(amount: float, currency: str = "USD") -> float:
    if (currency or "USD").upper() == "INR":
        return round(amount / USD_INR, 4)
    return round(float(amount), 4)


def from_usd(amount_usd: float, currency: str = "USD") -> float:
    if (currency or "USD").upper() == "INR":
        return round(amount_usd * USD_INR, 2)
    return round(float(amount_usd), 2)


def calculate_trade_charges(
    gross_value_usd: float,
    side: str = "BUY",
    product_type: str = "CNC",
    instrument: str = "EQUITY"
) -> dict:
    """
    Realistic brokerage + statutory charges breakdown (in USD wallet base).
    Mirrors Indian/US discount broker fee structure (Groww/Zerodha-like).
    """
    gross = max(0.0, float(gross_value_usd))
    side = side.upper()
    product = (product_type or "CNC").upper()

    # Flat capped brokerage (max ~$0.24 = ₹20 per order, or 0.05%)
    brokerage = min(0.24, round(gross * 0.0005, 4))

    # Securities Transaction Tax (STT)
    if instrument == "FNO_OPT":
        stt = round(gross * (0.000625 if side == "SELL" else 0.0), 4)
    elif instrument == "FNO_FUT":
        stt = round(gross * (0.000125 if side == "SELL" else 0.0), 4)
    elif product == "MIS":
        stt = round(gross * (0.00025 if side == "SELL" else 0.0), 4)
    else:
        stt = round(gross * 0.001, 4)

    # Exchange transaction charge (~0.00325% equity, 0.05% options)
    exch_rate = 0.0005 if instrument == "FNO_OPT" else 0.0000325
    exchange_fee = round(gross * exch_rate, 4)

    # Stamp duty on BUY side only
    stamp_duty = round(gross * (0.00015 if product == "CNC" else 0.00003), 4) if side == "BUY" else 0.0

    # Regulatory fee (~0.0001%)
    sebi_fee = round(gross * 0.000001, 4)

    # GST 18% on brokerage + exchange fee + SEBI fee
    gst = round((brokerage + exchange_fee + sebi_fee) * 0.18, 4)

    total = round(brokerage + stt + exchange_fee + stamp_duty + sebi_fee + gst, 2)

    return {
        "brokerage": round(brokerage, 2),
        "stt": round(stt, 2),
        "exchangeFee": round(exchange_fee, 2),
        "stampDuty": round(stamp_duty, 2),
        "sebiFee": round(sebi_fee, 4),
        "gst": round(gst, 2),
        "total": total,
    }
