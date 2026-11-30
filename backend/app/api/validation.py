"""Explicit request validation (framework-free, collects all field errors)."""

from __future__ import annotations

import math
import re

from app.api.http import ApiError

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class Validator:
    def __init__(self, data: dict, prefix: str = ""):
        self.data = data if isinstance(data, dict) else {}
        self.prefix = prefix
        self.errors: list[dict] = []
        if not isinstance(data, dict):
            self.errors.append({"field": prefix or "body", "issue": "must be an object"})

    def add_error(self, key: str, issue: str) -> None:
        self.errors.append({"field": f"{self.prefix}{key}", "issue": issue})

    def number(self, key, lo, hi, required=True, default=None):
        v = self.data.get(key, None)
        if v is None:
            if required:
                self.add_error(key, "is required")
            return default
        if isinstance(v, bool) or not isinstance(v, (int, float)) or math.isnan(v) or math.isinf(v):
            self.add_error(key, "must be a number")
            return default
        if not lo <= v <= hi:
            self.add_error(key, f"must be between {lo} and {hi}")
            return default
        return float(v)

    def integer(self, key, lo, hi, required=True, default=None):
        v = self.data.get(key, None)
        if v is None:
            if required:
                self.add_error(key, "is required")
            return default
        if isinstance(v, bool) or not isinstance(v, int):
            self.add_error(key, "must be an integer")
            return default
        if not lo <= v <= hi:
            self.add_error(key, f"must be between {lo} and {hi}")
            return default
        return v

    def text(self, key, max_len, required=False, default=""):
        v = self.data.get(key, None)
        if v is None:
            if required:
                self.add_error(key, "is required")
            return default
        if not isinstance(v, str):
            self.add_error(key, "must be a string")
            return default
        v = _CONTROL.sub("", v).strip()
        if len(v) > max_len:
            self.add_error(key, f"must be at most {max_len} characters")
            return default
        if required and not v:
            self.add_error(key, "must not be empty")
        return v

    def choice(self, key, options, required=True, default=None):
        v = self.data.get(key, None)
        if v is None:
            if required:
                self.add_error(key, "is required")
            return default
        if v not in options:
            self.add_error(key, f"must be one of {', '.join(map(str, options))}")
            return default
        return v

    def boolean(self, key, default=False):
        v = self.data.get(key, None)
        if v is None:
            return default
        if not isinstance(v, bool):
            self.add_error(key, "must be true or false")
            return default
        return v

    def obj(self, key, required=True) -> "Validator":
        v = self.data.get(key, None)
        child = Validator(v if isinstance(v, dict) else {}, prefix=f"{self.prefix}{key}.")
        if v is None and required:
            self.add_error(key, "is required")
        elif v is not None and not isinstance(v, dict):
            self.add_error(key, "must be an object")
        return child

    def array(self, key, max_len, required=False) -> list:
        v = self.data.get(key, None)
        if v is None:
            if required:
                self.add_error(key, "is required")
            return []
        if not isinstance(v, list):
            self.add_error(key, "must be an array")
            return []
        if len(v) > max_len:
            self.add_error(key, f"must have at most {max_len} items")
            return []
        return v

    def no_extra(self, allowed: set[str]) -> None:
        for k in self.data:
            if k not in allowed:
                self.add_error(k, "is not an allowed field")

    def merge(self, *children: "Validator") -> None:
        for c in children:
            self.errors.extend(c.errors)

    def raise_if_errors(self) -> None:
        if self.errors:
            raise ApiError(400, "VALIDATION_ERROR", "Some details need fixing: " + "; ".join(f"{e['field']} {e['issue']}" for e in self.errors[:3]) + ".", self.errors)


def location(v: Validator, key: str) -> dict | None:
    loc = v.obj(key)
    lat = loc.number("lat", -90, 90)
    lon = loc.number("lon", -180, 180)
    v.merge(loc)
    return {"lat": lat, "lon": lon} if lat is not None and lon is not None else None
