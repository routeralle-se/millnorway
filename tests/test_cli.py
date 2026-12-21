import io
import json

import pytest

from millnorway import MillClient, cli


@pytest.fixture(autouse=True)
def login(mill, monkeypatch):
    monkeypatch.setenv("MILL_USER", "user")
    monkeypatch.setenv("MILL_PASSWORD", "secret")
    monkeypatch.setattr(cli, "MillClient", lambda u, p: MillClient(u, p, base_url=mill.url))


def test_text(capsys):
    assert cli.main(["sense"]) == 0
    out = capsys.readouterr().out
    assert "A (Mill Sense), room: Bedroom" in out
    assert "tvoc        0 ppb" in out


def test_json(capsys):
    assert cli.main(["sense", "--json"]) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line["name"] for line in lines] == ["A", "B"]
    assert "raw" not in lines[0]


def test_raw(capsys):
    assert cli.main(["sense", "--raw"]) == 0
    assert '"batteryPercentage": 90' in capsys.readouterr().out


def test_login_prompt_stays_off_stdout(monkeypatch, capsys):
    monkeypatch.delenv("MILL_USER")
    monkeypatch.setattr("sys.stdin", io.StringIO("user\n"))
    assert cli.main(["sense", "--json"]) == 0
    captured = capsys.readouterr()
    assert "Mill login" in captured.err
    assert "Mill login" not in captured.out


def test_wrong_password_stops_watch(monkeypatch, capsys):
    monkeypatch.setenv("MILL_PASSWORD", "wrong")
    assert cli.main(["sense", "--watch", "60"]) == 1
    assert "Mill API error" in capsys.readouterr().err


def test_watch_survives_a_temporary_error(mill, monkeypatch, capsys):
    steps = iter([500, None])

    def sleep(seconds):
        try:
            mill.fail_with = next(steps)
        except StopIteration:
            raise KeyboardInterrupt from None

    monkeypatch.setattr(cli.time, "sleep", sleep)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["sense", "--json", "--watch", "60"])
    captured = capsys.readouterr()
    assert len(captured.out.splitlines()) == 4
    assert "HTTP 500" in captured.err


def test_watch_minimum():
    with pytest.raises(SystemExit):
        cli.main(["sense", "--watch", "5"])


def test_product_is_required():
    with pytest.raises(SystemExit):
        cli.main([])
