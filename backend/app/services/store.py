"""Persistence: DynamoDB in AWS, an in-memory or JSON-file store for local development and tests.

DynamoDB single-table layout (table has PK, SK and TTL attribute `ttl`):
  incident     PK=INC          SK=<incident id: time-sortable>
  audit entry  PK=AUDIT#<id>   SK=<iso time>
  closure      PK=CLOSURE      SK=<segment id, zero padded>
  weather      PK=WEATHER      SK=LATEST
  rate limit   PK=RL#<key>     SK=<window>            (ttl)
"""

from __future__ import annotations

import json
import threading
import time
from decimal import Decimal
from pathlib import Path
from typing import Protocol

INCIDENT_TTL_DAYS = 30


class ConflictError(Exception):
    pass


class Store(Protocol):
    def put_incident(self, item: dict) -> None: ...
    def get_incident(self, incident_id: str) -> dict | None: ...
    def list_incidents(self, since_id: str) -> list[dict]: ...
    def review_incident(self, incident_id: str, expected: str, updates: dict) -> dict: ...
    def delete_incidents(self, ids: list[str]) -> None: ...
    def put_audit(self, incident_id: str, entry: dict) -> None: ...
    def list_audit(self, incident_id: str) -> list[dict]: ...
    def list_closures(self) -> list[dict]: ...
    def put_closure(self, item: dict) -> None: ...
    def delete_closure(self, segment_id: int) -> bool: ...
    def get_weather(self) -> dict | None: ...
    def put_weather(self, item: dict) -> None: ...
    def hit_rate_limit(self, key: str, window: int, limit: int) -> bool: ...


# --------------------------------------------------------------------- memory

class MemoryStore:
    def __init__(self):
        self._lock = threading.RLock()
        self.incidents: dict[str, dict] = {}
        self.audit: dict[str, list[dict]] = {}
        self.closures: dict[int, dict] = {}
        self.weather: dict | None = None
        self.rate: dict[str, int] = {}

    def _changed(self) -> None:
        pass

    def put_incident(self, item):
        with self._lock:
            self.incidents[item["id"]] = dict(item)
            self._changed()

    def get_incident(self, incident_id):
        with self._lock:
            item = self.incidents.get(incident_id)
            return dict(item) if item else None

    def list_incidents(self, since_id):
        with self._lock:
            return [dict(v) for k, v in sorted(self.incidents.items()) if k >= since_id]

    def review_incident(self, incident_id, expected, updates):
        with self._lock:
            item = self.incidents.get(incident_id)
            if item is None:
                raise KeyError(incident_id)
            if item["status"] != expected:
                raise ConflictError(item["status"])
            item.update(updates)
            self._changed()
            return dict(item)

    def delete_incidents(self, ids):
        with self._lock:
            for i in ids:
                self.incidents.pop(i, None)
                self.audit.pop(i, None)
            self._changed()

    def put_audit(self, incident_id, entry):
        with self._lock:
            self.audit.setdefault(incident_id, []).append(dict(entry))
            self._changed()

    def list_audit(self, incident_id):
        with self._lock:
            return [dict(e) for e in self.audit.get(incident_id, [])]

    def list_closures(self):
        with self._lock:
            return [dict(v) for _, v in sorted(self.closures.items())]

    def put_closure(self, item):
        with self._lock:
            self.closures[int(item["segmentId"])] = dict(item)
            self._changed()

    def delete_closure(self, segment_id):
        with self._lock:
            existed = self.closures.pop(int(segment_id), None) is not None
            self._changed()
            return existed

    def get_weather(self):
        with self._lock:
            return dict(self.weather) if self.weather else None

    def put_weather(self, item):
        with self._lock:
            self.weather = dict(item)
            self._changed()

    def hit_rate_limit(self, key, window, limit):
        with self._lock:
            k = f"{key}#{window}"
            self.rate[k] = self.rate.get(k, 0) + 1
            return self.rate[k] > limit


class FileStore(MemoryStore):
    """MemoryStore persisted to a JSON file, so local development survives restarts."""

    def __init__(self, path: Path):
        super().__init__()
        self.path = Path(path)
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.incidents = data.get("incidents", {})
            self.audit = data.get("audit", {})
            self.closures = {int(k): v for k, v in data.get("closures", {}).items()}
            self.weather = data.get("weather")

    def _changed(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"incidents": self.incidents, "audit": self.audit,
                                   "closures": self.closures, "weather": self.weather}), encoding="utf-8")
        tmp.replace(self.path)


# -------------------------------------------------------------------- dynamodb

def _to_dynamo(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


_STRIP = ("PK", "SK", "ttl")


def _clean(item: dict) -> dict:
    return {k: v for k, v in _from_dynamo(item).items() if k not in _STRIP}


class DynamoStore:
    def __init__(self, table_name: str):
        import boto3  # available in the Lambda runtime
        from boto3.dynamodb.conditions import Key

        self._key = Key
        self.table = boto3.resource("dynamodb").Table(table_name)

    def _query_all(self, **kwargs) -> list[dict]:
        items, start = [], None
        while True:
            if start:
                kwargs["ExclusiveStartKey"] = start
            res = self.table.query(**kwargs)
            items.extend(res.get("Items", []))
            start = res.get("LastEvaluatedKey")
            if not start:
                return items

    def put_incident(self, item):
        ttl = int(time.time()) + INCIDENT_TTL_DAYS * 86400
        self.table.put_item(Item=_to_dynamo({**item, "PK": "INC", "SK": item["id"], "ttl": ttl}))

    def get_incident(self, incident_id):
        res = self.table.get_item(Key={"PK": "INC", "SK": incident_id})
        return _clean(res["Item"]) if "Item" in res else None

    def list_incidents(self, since_id):
        items = self._query_all(KeyConditionExpression=self._key("PK").eq("INC") & self._key("SK").gte(since_id))
        return [_clean(i) for i in items]

    def review_incident(self, incident_id, expected, updates):
        from botocore.exceptions import ClientError

        names, values, sets = {"#st": "status"}, {":expected": expected}, []
        for i, (k, v) in enumerate(updates.items()):
            names[f"#f{i}"] = k
            values[f":v{i}"] = _to_dynamo(v)
            sets.append(f"#f{i} = :v{i}")
        try:
            res = self.table.update_item(
                Key={"PK": "INC", "SK": incident_id},
                UpdateExpression="SET " + ", ".join(sets),
                ConditionExpression="attribute_exists(PK) AND #st = :expected",
                ExpressionAttributeNames=names, ExpressionAttributeValues=values, ReturnValues="ALL_NEW",
            )
        except ClientError as err:
            if err.response["Error"]["Code"] == "ConditionalCheckFailedException":
                current = self.get_incident(incident_id)
                if current is None:
                    raise KeyError(incident_id) from err
                raise ConflictError(current["status"]) from err
            raise
        return _clean(res["Attributes"])

    def delete_incidents(self, ids):
        with self.table.batch_writer() as batch:
            for i in ids:
                batch.delete_item(Key={"PK": "INC", "SK": i})

    def put_audit(self, incident_id, entry):
        ttl = int(time.time()) + INCIDENT_TTL_DAYS * 86400
        self.table.put_item(Item=_to_dynamo({**entry, "PK": f"AUDIT#{incident_id}", "SK": entry["at"], "ttl": ttl}))

    def list_audit(self, incident_id):
        return [_clean(i) for i in self._query_all(KeyConditionExpression=self._key("PK").eq(f"AUDIT#{incident_id}"))]

    def list_closures(self):
        return [_clean(i) for i in self._query_all(KeyConditionExpression=self._key("PK").eq("CLOSURE"))]

    def put_closure(self, item):
        self.table.put_item(Item=_to_dynamo({**item, "PK": "CLOSURE", "SK": f"{int(item['segmentId']):07d}"}))

    def delete_closure(self, segment_id):
        res = self.table.delete_item(Key={"PK": "CLOSURE", "SK": f"{int(segment_id):07d}"}, ReturnValues="ALL_OLD")
        return "Attributes" in res

    def get_weather(self):
        res = self.table.get_item(Key={"PK": "WEATHER", "SK": "LATEST"})
        return _clean(res["Item"]) if "Item" in res else None

    def put_weather(self, item):
        self.table.put_item(Item=_to_dynamo({**item, "PK": "WEATHER", "SK": "LATEST"}))

    def hit_rate_limit(self, key, window, limit):
        res = self.table.update_item(
            Key={"PK": f"RL#{key}", "SK": str(window)},
            UpdateExpression="ADD hits :one SET #ttl = :ttl",
            ExpressionAttributeNames={"#ttl": "ttl"},
            ExpressionAttributeValues={":one": 1, ":ttl": int(time.time()) + 3600},
            ReturnValues="UPDATED_NEW",
        )
        return int(res["Attributes"]["hits"]) > limit


_store = None


def get_store():
    global _store
    if _store is None:
        from app.config import get_settings

        s = get_settings()
        if s.store == "dynamodb":
            _store = DynamoStore(s.table_name)
        elif s.store == "file":
            _store = FileStore(s.file_store_path)
        else:
            _store = MemoryStore()
    return _store


def set_store(store) -> None:
    global _store
    _store = store
