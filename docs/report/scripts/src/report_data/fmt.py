"""Định dạng số kiểu Việt Nam: dấu phẩy thập phân, dấu chấm phân cách nghìn."""

from decimal import ROUND_HALF_UP, Decimal


def number(x: float, decimals: int = 1) -> str:
    """Số nguyên in không có phần thập phân; số thực làm tròn nửa lên tới `decimals` chữ số."""
    if isinstance(x, int):
        text = f"{x:,}"
    else:
        q = Decimal(str(x)).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
        text = f"{q:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def pvalue(x: float) -> str:
    """Giá trị p ba chữ số thập phân; dưới 0,001 in là "< 0,001" để không hiện 0,000."""
    return "< 0,001" if x < 0.001 else number(x, 3)


def percent(part: int, total: int, decimals: int = 1) -> str | None:
    """Tỉ lệ phần trăm, không kèm dấu %. Tổng bằng 0 thì không có giá trị."""
    if not total:
        return None
    return number(Decimal(part) * 100 / Decimal(total), decimals)


def as_written(x: float) -> str:
    """Giữ đúng số chữ số thập phân như khi ghi (dùng cho số chép từ tài liệu)."""
    if isinstance(x, int):
        return number(x)
    decimals = len(repr(x).split(".")[1]) if "." in repr(x) else 0
    return number(x, decimals)


def signed(x: float, decimals: int = 1) -> str:
    """Số có dấu cho chênh lệch: `+9,4`, `−1,5` (dấu trừ U+2212); làm tròn về 0 thì không dấu."""
    text = number(abs(float(x)), decimals)
    if not text.strip("0,"):
        return text
    return ("−" if x < 0 else "+") + text
