# millnorway

Read [Mill](https://millnorway.com) devices in Python or from the command line.
Read-only, with no dependencies. Needs Python 3.10 or later.

Supported so far: **Mill Sense**, with temperature, humidity, eCO2, TVOC and
battery level.

This is an unofficial project, not affiliated with or endorsed by Mill. It uses
the cloud API behind Mill's app, which has no public documentation that we know of, so it
may stop working if Mill changes that API.

## Install

```
pip install millnorway
```

## Python

```python
from millnorway import MillClient

client = MillClient("you@example.com", "password")
for sense in client.sense_devices():
    print(sense.name, sense.temperature, sense.humidity, sense.eco2)
```

Use the same login as in the Mill app. Keep the client and call `sense_devices()` again
for new readings: it reuses its token and renews it when it expires.

Each `Sense` has these fields. A reading Mill did not send is `None`.

| Field | Meaning |
|---|---|
| `temperature` | °C |
| `humidity` | % |
| `eco2` | ppm, estimated from TVOC and not a direct CO2 measurement |
| `tvoc` | ppb (the API gives no unit, so this one is assumed) |
| `battery` | % |
| `measured_at` | time of the reading, as a UTC `datetime` |
| `name`, `model`, `device_id`, `house`, `room`, `connected` | about the device |
| `raw` | everything Mill returned for the device |

`room` is `None` for a Sense that is not in a room, or if Mill sends no room name.

`sense.to_dict()` returns everything except `raw`, ready for `json.dumps`.

Failures raise `MillError`, or its subclasses `MillAuthError` (login rejected) and
`MillRateLimitError` (too many requests). Mill limits request rates, so avoid
polling more than about once a minute.

## Command line

```
millnorway sense                # readable summary
millnorway sense --json         # one JSON object per device per line
millnorway sense --watch 300    # repeat every 5 minutes (minimum 60 seconds)
millnorway sense --raw          # everything Mill returns
```

It asks for your login, or reads it from `MILL_USER` and `MILL_PASSWORD`. Nothing
is saved to disk. `--raw` and `--json` output includes device IDs, so remove those
before posting it in an issue.

## Why not a local API?

Mill's [local API](https://github.com/Mill-International-AS/Generation_3_REST_API)
documents its Generation 3 heaters and Wi-Fi socket, but not the Sense.

## Development

```
uv run pytest
uv run ruff check
uv run mypy
```

The tests run against a fake local server and need no Mill account.

## Credits

The API endpoints were learned from
[pymill](https://github.com/Danielhiversen/pymill), which also controls Mill
heaters and is asyncio-based.

## License

[MIT](https://github.com/routeralle-se/millnorway/blob/main/LICENSE)
