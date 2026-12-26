import asyncio
from datetime import date, timedelta
from itertools import combinations
from math import comb

import httpx
import pytest

from backend.draw import RULES, Zone, today
from backend.main import app

async def post(params):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post("/api/v1/generate", json=params)


def draw(**params):
    response = asyncio.run(post(params))
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("game", RULES)
@pytest.mark.parametrize("algorithm", ["daily", "birthday", "wish", "elements", "random"])
@pytest.mark.parametrize("count", [1, 5, 10])
def test_draws(game, algorithm, count):
    q = dict(lottery=game, algorithm=algorithm, count=count, date="2024-02-29",
             front=[3, 1], back=[2], birthday="2000-02-29", wish="平安")
    data = draw(**q)
    tickets = data["tickets"]
    assert len(tickets) == count
    assert len({(tuple(t["front"]), tuple(t["back"])) for t in tickets}) == count
    for ticket in tickets:
        for z, (limit, size) in zip(("front", "back"), RULES[game]):
            values = ticket[z]
            assert len(values) == size
            assert sorted(set(values)) == values
            assert 1 <= min(values) <= max(values) <= limit
            assert set(q[z]).issubset(values)
    if algorithm != "random":
        assert draw(**q) == data
        assert draw(**q, round=2)["tickets"] != tickets


def test_unranking():
    for n in range(1, 10):
        for k in range(n + 1):
            zone = Zone((n, k), [], None)
            assert zone.total == comb(n, k)
            assert [tuple(zone.at(i)) for i in range(zone.total)] == list(combinations(range(1, n+1), k))


def test_calendar_and_fortune():
    assert draw()["date"] == today().isoformat()
    first = draw(date="2024-02-10")
    assert first["calendar"]["lunar"] == "农历正月初一"
    assert first["fortune"] == draw(date="2024-02-10", algorithm="random", lottery="ssq")["fortune"]
    assert draw(date="2024-04-04")["calendar"]["term"] == "清明"
    assert draw()["combinations"] == 21425712
    assert draw(lottery="ssq")["combinations"] == 17721088


@pytest.mark.parametrize("day", ["1900-01-01", "2100-12-31", "2024-02-29", "2000-08-08"])
@pytest.mark.parametrize("game", RULES)
def test_anchor(day, game):
    parsed = date.fromisoformat(day)
    rows = draw(date=day, lottery=game, keep_date=True, count=10, front=[parsed.day])["tickets"]
    assert all(parsed.day in r["front"] and parsed.month in r["back"] for r in rows)


def test_identity():
    a = draw(algorithm="wish", wish="　去看海 ")
    assert a == draw(algorithm="wish", wish="去看海")
    assert a["tickets"] != draw(algorithm="wish", wish="开心")["tickets"]
    assert draw(algorithm="birthday", birthday="2000-01-01")["tickets"] != draw(
        algorithm="birthday", birthday="2000-02-01")["tickets"]


def test_dense_locks():
    fixed = dict(front=[1, 2, 3, 4, 5], back=[1])
    assert draw(**fixed, count=10)["combinations"] == 11
    assert draw(front=fixed["front"], back=[1, 2])["combinations"] == 1


@pytest.mark.parametrize("params", [
    dict(lottery="none"), dict(algorithm="predict"), dict(algorithm="birthday"),
    dict(algorithm="birthday", birthday=(today() + timedelta(days=1)).isoformat()),
    dict(algorithm="wish", wish="  "), dict(algorithm="wish", wish="x" * 81),
    dict(front=[2, 2]), dict(front=[0]), dict(back=[13]), dict(lottery="ssq", back=[3, 5]),
    dict(lottery="ssq", front=[34]), dict(front=[True]), dict(count=3), dict(round=0),
    dict(date="2025-02-29"), dict(date="1899-12-31"), dict(date="2101-01-01"),
    dict(count=10, front=[1, 2, 3, 4, 5], back=[1, 2]),
    dict(keep_date=True, date="2025-08-08", front=[1, 2, 3, 4, 5]),
    dict(algorithm="random", keep_date=True), dict(unknown="private"),
])
def test_invalid(params):
    response = asyncio.run(post(params))
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert "private" not in response.text
