"""장바구니에 쿠폰을 적용하는 작은 결제 모듈 (eval용 픽스처)."""
from datetime import date

MIN_ORDER_AMOUNT = 30000
MAX_PERCENT_DISCOUNT = 10000

_COUPON_TABLE = {
    "WELCOME10": {"kind": "percent", "value": 10, "expires": date(2099, 12, 31)},
    "FIVEK": {"kind": "fixed", "value": 5000, "expires": date(2099, 12, 31)},
    "OLD2020": {"kind": "fixed", "value": 3000, "expires": date(2020, 12, 31)},
}
_lookup_cache = {}
_used_by_user = {}


class CouponError(Exception):
    pass


def _find_coupon(code):
    key = code.strip().upper()
    if key not in _lookup_cache:
        _lookup_cache[key] = _COUPON_TABLE.get(key)
    return key, _lookup_cache[key]


def apply_coupon(user_id, cart_total, code, today=None):
    """할인이 적용된 결제 금액을 돌려준다. 쓸 수 없으면 CouponError."""
    today = today or date.today()
    key, coupon = _find_coupon(code)
    if coupon is None:
        raise CouponError("존재하지 않는 쿠폰입니다")
    if coupon["expires"] < today:
        raise CouponError("만료된 쿠폰입니다")
    if cart_total < MIN_ORDER_AMOUNT:
        raise CouponError("30,000원 이상 주문에만 쿠폰을 쓸 수 있습니다")
    if key in _used_by_user.get(user_id, set()):
        raise CouponError("이미 사용한 쿠폰입니다")

    if coupon["kind"] == "percent":
        discount = min(cart_total * coupon["value"] // 100, MAX_PERCENT_DISCOUNT)
    else:
        discount = coupon["value"]

    _used_by_user.setdefault(user_id, set()).add(key)
    return max(cart_total - discount, 0)
