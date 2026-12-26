from itertools import combinations, product
import pytest
from pydantic import ValidationError

from backend.draw import Draw, RULES, generate
from backend.main import month_calendar


def expand(ticket, game):
    a,b = RULES[game]
    return set(product(combinations(ticket["front"], a[1]), combinations(ticket["back"], b[1])))


@pytest.mark.parametrize("game,sizes,units", [
    ("dlt",[6,2],6), ("dlt",[5,3],3), ("dlt",[6,3],18),
    ("ssq",[7,1],7), ("ssq",[6,2],2), ("ssq",[7,2],14),
    ("ssq",[6,16],16), ("dlt",[5,12],66),
])
@pytest.mark.parametrize("algorithm",["daily","random","chaos","moon","pair","zodiac"])
def test_batch(game,sizes,units,algorithm):
    fixed = dict(front=list(range(1, RULES[game][0][1]+1)), back=list(range(1,RULES[game][1][1]+1)))
    plan=dict(singles=4, multiples=3, sizes=sizes, fixed=[fixed])
    q=Draw(lottery=game, algorithm=algorithm, names=["A","B"], zodiac="天秤座",plan=plan,front=[8])
    data=generate(q)
    assert data["units"] == units
    assert data["bets"] == 4+3*units
    assert data["amount"] == 2*data["bets"]
    assert len(data["tickets"])==7
    assert data["tickets"][0]==fixed
    assert all(8 in t["front"] for t in data["tickets"][1:])
    assert len(set().union(*(expand(t,game) for t in data["tickets"]))) == data["bets"]
    if algorithm!="random":
        assert data==generate(q)
    assert generate(q.model_copy(update={"round":2}))["tickets"][0]==fixed


def test_full_range_and_locks():
    result = generate(Draw(plan=dict(singles=0,multiples=1,sizes=[18,2]),front=list(range(1,19))))
    assert result["bets"] == 8568
    assert result["tickets"][0]["front"] == list(range(1,19))
    q=Draw(date="2026-12-26",keep_date=True,plan=dict(singles=2,multiples=1,sizes=[6,3]))
    assert all(26 in t["front"] and 12 in t["back"] for t in generate(q)["tickets"])


def test_identity_and_months():
    assert generate(Draw(algorithm="pair",names=["A","小李"]))==generate(Draw(algorithm="pair",names=["小李","a"]))
    assert len(month_calendar(2024,2))==29
    assert len(month_calendar(2100,2))==28
    assert month_calendar(2024,2)[28]==generate(Draw(date="2024-02-29"))["fortune"]


@pytest.mark.parametrize("changes",[
    dict(singles=-1),dict(multiples=6),dict(singles=0,multiples=0),dict(sizes=[5,2]),
    dict(sizes=[19,2]),dict(sizes=[5,13]),dict(sizes=[4,3]),dict(sizes=[6,0]),
    dict(fixed=[dict(front=[1,2,3,4,5],back=[6,6])]),
    dict(fixed=[dict(front=[1,2,3,4,5],back=[1,2])]*2),
    dict(fixed=[dict(front=[1,2,3,4,36],back=[1,2])]),
])
def test_reject_invalid_plans(changes):
    with pytest.raises(ValidationError):
        Draw(plan={**dict(singles=2,multiples=1,sizes=[6,2]),**changes})


def test_no_retries_forever():
    with pytest.raises(ValueError):
        generate(Draw(plan=dict(singles=1,multiples=1,sizes=[6,2]),front=[1,2,3,4,5],back=[1,2]))
