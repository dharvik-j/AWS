"""DynamoStore against moto's DynamoDB emulator, using the same key schema as infrastructure/template.yaml."""

import pytest

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

from app.services.store import ConflictError, DynamoStore, set_store  # noqa: E402

TABLE = "nivara-test"
INCIDENT = {"id": "mumbai-pilot~1795960000000abc123", "lat": 19.04352, "lon": 72.86185, "zoneId": "Z097", "severity": 2,
            "category": "WATERLOGGING", "description": "Knee deep", "status": "UNVERIFIED", "source": "COMMUNITY",
            "createdAt": "2026-11-29T10:41:07Z", "updatedAt": "2026-11-29T10:41:07Z", "reporterKey": "abc"}


@pytest.fixture
def store(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with moto.mock_aws():
        boto3.client("dynamodb").create_table(
            TableName=TABLE,
            AttributeDefinitions=[{"AttributeName": "PK", "AttributeType": "S"}, {"AttributeName": "SK", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            BillingMode="PROVISIONED",
            ProvisionedThroughput={"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
        )
        yield DynamoStore(TABLE)


def test_incident_round_trip_keeps_types(store):
    store.put_incident(INCIDENT)
    got = store.get_incident(INCIDENT["id"])
    assert got == INCIDENT  # floats and ints survive the Decimal conversion; key attributes are stripped
    assert isinstance(got["lat"], float) and isinstance(got["severity"], int)
    assert store.get_incident("missing") is None


def test_list_incidents_since_is_time_ordered(store):
    older = {**INCIDENT, "id": "mumbai-pilot~1795900000000aaa111"}
    newer = {**INCIDENT, "id": "mumbai-pilot~1795990000000bbb222"}
    elsewhere = {**INCIDENT, "id": "chennai-south~1795990000000ccc333"}
    for item in (newer, older, INCIDENT, elsewhere):
        store.put_incident(item)
    ids = [i["id"] for i in store.list_incidents("mumbai-pilot", "1795950000000")]
    assert ids == [INCIDENT["id"], newer["id"]]


def test_review_is_conditional(store):
    store.put_incident(INCIDENT)
    updated = store.review_incident(INCIDENT["id"], "UNVERIFIED", {"status": "VERIFIED", "reviewedBy": "r1"})
    assert updated["status"] == "VERIFIED" and updated["reviewedBy"] == "r1"
    with pytest.raises(ConflictError) as err:
        store.review_incident(INCIDENT["id"], "UNVERIFIED", {"status": "REJECTED"})
    assert err.value.args[0] == "VERIFIED"
    with pytest.raises(KeyError):
        store.review_incident("missing", "UNVERIFIED", {"status": "VERIFIED"})


def test_audit_and_delete(store):
    store.put_incident(INCIDENT)
    store.put_audit(INCIDENT["id"], {"at": "2026-11-29T10:45:00Z", "action": "VERIFIED", "by": "r1", "note": ""})
    assert store.list_audit(INCIDENT["id"])[0]["action"] == "VERIFIED"
    store.delete_incidents([INCIDENT["id"]])
    assert store.get_incident(INCIDENT["id"]) is None


def test_closures(store):
    store.put_closure("mumbai-pilot", {"segmentId": 4032, "roadName": "Eastern Express Highway", "reason": "Flooded"})
    store.put_closure("mumbai-pilot", {"segmentId": 17, "roadName": "Sion Road", "reason": "Flooded"})
    store.put_closure("chennai-south", {"segmentId": 17, "roadName": "Other road", "reason": "Flooded"})
    assert [c["segmentId"] for c in store.list_closures("mumbai-pilot")] == [17, 4032]
    assert [c["roadName"] for c in store.list_closures("chennai-south")] == ["Other road"]
    assert store.delete_closure("mumbai-pilot", 17) is True
    assert store.delete_closure("mumbai-pilot", 17) is False
    assert len(store.list_closures("chennai-south")) == 1


def test_weather_cache(store):
    assert store.get_weather("19.0,72.9") is None
    store.put_weather("19.0,72.9", {"r1": 12.4, "r3": 30.0, "r24": 88.2, "fetchedAt": "2026-11-29T10:45:00Z", "observedAt": None})
    assert store.get_weather("19.0,72.9")["r1"] == 12.4 and store.get_weather("13.0,80.2") is None


def test_rate_limit_counts_per_window(store):
    assert [store.hit_rate_limit("k", 1, 2) for _ in range(3)] == [False, False, True]
    assert store.hit_rate_limit("k", 2, 2) is False  # a new window starts fresh


def test_full_report_and_review_flow_on_dynamodb(store, client, responder):
    set_store(store)
    status, created, _ = client.call("POST", "/api/v1/incidents", {"lat": 19.04352, "lon": 72.86185, "severity": 3})
    assert status == 201
    status, reviewed, _ = responder.call("PATCH", f"/api/v1/incidents/{created['id']}/verify", {"decision": "VERIFIED"})
    assert status == 200 and reviewed["status"] == "VERIFIED"
    _, zones, _ = client.call("GET", "/api/v1/zones")
    zone = next(z for z in zones["zones"] if z["id"] == created["zoneId"])
    assert zone["level"] == "CRITICAL"  # verified waist-deep water lifts the zone to at least 80
