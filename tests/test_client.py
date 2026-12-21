import datetime as dt

import pytest
from conftest import device

from millnorway import MillAuthError, MillClient, MillError, MillRateLimitError, Sense


@pytest.fixture
def client(mill):
    return MillClient("user", "secret", base_url=mill.url)


def test_reads_sense_devices_in_rooms_and_without_a_room(client):
    a, b = client.sense_devices()
    assert (a.name, a.house, a.room) == ("A", "Home", "Bedroom")
    assert (b.name, b.house, b.room) == ("B", "Home", None)
    assert (a.temperature, a.humidity, a.eco2, a.tvoc, a.battery) == (21.4, 38, 612, 0, 90)
    assert a.measured_at == dt.datetime(2025, 12, 21, 6, 53, 20, tzinfo=dt.timezone.utc)


def test_includes_shared_houses(client, mill):
    mill.routes["/houses"] = {"sharedHouses": [{"id": "h1", "name": "Cabin"}]}
    assert {s.house for s in client.sense_devices()} == {"Cabin"}


def test_missing_metrics_become_none():
    sense = Sense.from_api(device("A", lastMetrics=None))
    assert sense.temperature is None
    assert sense.to_dict()["measured_at"] is None


def test_signs_in_once(client, mill):
    client.sense_devices()
    client.sense_devices()
    assert mill.requests.count("/customer/auth/sign-in") == 1


def test_expired_token_is_refreshed(client, mill):
    client.sense_devices()
    mill.token = "token-2"
    mill.requests.clear()
    assert len(client.sense_devices()) == 2
    assert mill.requests.count("/customer/auth/refresh") == 1
    assert "/customer/auth/sign-in" not in mill.requests


def test_rejected_refresh_token_signs_in_again(client, mill):
    client.sense_devices()
    mill.token, mill.refresh_works = "token-2", False
    mill.requests.clear()
    assert len(client.sense_devices()) == 2
    assert mill.requests.count("/customer/auth/sign-in") == 1


def test_wrong_password(mill):
    with pytest.raises(MillAuthError):
        MillClient("user", "wrong", base_url=mill.url).sense_devices()


@pytest.mark.parametrize("status, kind", [(429, MillRateLimitError), (500, MillError)])
def test_http_errors(client, mill, status, kind):
    mill.fail_with = status
    with pytest.raises(kind) as caught:
        client.sense_devices()
    assert caught.value.status == status


def test_unreachable_server():
    with pytest.raises(MillError) as caught:
        MillClient("user", "secret", base_url="http://127.0.0.1:1").sense_devices()
    assert caught.value.status is None


def test_repr_hides_raw(client):
    assert "raw" not in repr(client.sense_devices()[0])
