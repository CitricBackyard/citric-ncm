"""配置与方法的参数校验。"""

from __future__ import annotations

__all__ = ["limit", "offset", "require_int", "require_number", "track_limit"]


def require_int(value: object, *, name: str, minimum: int) -> int:
    """要求 ``value`` 是整数且 ``>= minimum``，返回它。"""

    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def require_number(value: object, *, name: str, minimum: float, exclusive: bool = False) -> None:
    """要求 ``value`` 是数字且 ``>= minimum``（``exclusive`` 时严格大于）。"""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number, got {type(value).__name__}")
    if exclusive:
        if value <= minimum:
            raise ValueError(f"{name} must be > {minimum}, got {value}")
    elif value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")


def limit(value: object) -> int:
    """``limit`` 必须是正整数。"""

    return require_int(value, name="limit", minimum=1)


def offset(value: object, *, name: str = "offset") -> int:
    """偏移量必须是非负整数。"""

    return require_int(value, name=name, minimum=0)


def track_limit(value: object) -> int | None:
    """``None`` -> 全部；``0`` -> 不取；正数 -> 上限。"""

    if value is None:
        return None
    return require_int(value, name="track_limit", minimum=0)
