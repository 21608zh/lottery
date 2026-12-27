import asyncio
from collections import Counter
from datetime import date, timedelta
from itertools import combinations, product
from random import Random

import httpx
import pytest

from backend import main
from backend.backtest import Trial, trial
from backend.checks import Check, check, grade, match, ranks
from backend.draw import RULES
from backend.history import Store, SOURCES, record


def history(game):
    rng = Random(222)
    return [record(game, f"23{i:03d}", (date(2023,1,1)+timedelta(days=2*i)).isoformat(),
                   *(rng.sample(range(1,n+1),size) for n,size in RULES[game]),"CSV")
            for i in range(80,0,-1)]


@pytest.mark.parametrize("issue,pair,label", [
    ("14051",(3,2),"六等奖"),("14052",(3,2),"四等奖"),
    ("19018",(4,2),"三等奖"),("19019",(4,2),"四等奖"),
    ("26013",(3,1),"八等奖"),("26014",(3,1),"六等奖"),
    ("26014",(4,0),"五等奖"),("26014",(0,2),"七等奖"),
    ("26014",(1,1),None),("26014",(5,2),"一等奖")
])
def test_dlt_period(issue,pair,label):
    assert grade(ranks("dlt",issue,{}), *pair)==label


def test_bonus_and_migration(tmp_path):
    s=Store(tmp_path/"ssq.db")
    s.initialize()
    row=dict(issue="2026014",date="2026-02-01",front=list(range(1,7)),back=[1],source=SOURCES["ssq"])
    s.put("ssq",[row])
    ticket=dict(front=[1,2,3,7,8,9],back=[2])
    def result():
        return check("ssq",Check(tickets=[ticket]),s.read("ssq"),s.bonuses())[0]["results"][0]
    assert result()["pending"]==1 and result()["wins"]==0
    assert grade(ranks("ssq","2026013",{}),3,0) is None
    for active in (True,False):
        s.put("ssq",[dict(row,fyj=active)])
        s.initialize()
        assert result()["pending"]==0
        assert result()["wins"]==int(active)
        assert result()["prizes"]==({"福运奖":1} if active else {})


@pytest.mark.parametrize("game",["ssq","dlt"])
def test_compound_matches_enumeration(game):
    draw=history(game)[0]
    ticket={z:sorted(set(draw[z])|{1,2,3,4}) for z in ("front","back")}
    table=ranks(game,draw["issue"],{})
    outcome=match(game,ticket,draw,table)
    expected=Counter()
    for f,b in product(combinations(ticket["front"],RULES[game][0][1]),
                       combinations(ticket["back"],RULES[game][1][1])):
        name=grade(table,len(set(f)&set(draw["front"])),len(set(b)&set(draw["back"])))
        if name:
            expected[name]+=1
    assert outcome["prizes"]==expected
    assert outcome["wins"]==sum(expected.values())
    assert outcome["prizes"]["一等奖"]==1


@pytest.mark.parametrize("game",["ssq","dlt"])
def test_trial_reproducible_and_no_lookahead(game):
    data=history(game)
    q=Trial(variants=[dict(strategy=dict(method=m),front=[1],back=[])
        for m in "hot cold mix gap ema balanced link shape monte custom".split()],
        seed=42,periods=10,window=30,count=3,issue=data[1]["issue"])
    out=trial(game,q,data,{})
    assert out==trial(game,q,data[1:],{})
    sim=out["simulation"]
    assert sum(n for _,n in sim["distribution"])==500
    assert len(out["groups"])==11
    data[1]["front"]=list(range(2,2+RULES[game][0][1]))
    after=trial(game,q,data,{})
    for j,(before,changed) in enumerate(zip(out["groups"],after["groups"])):
        tickets=[r["ticket"] for r in before["records"]]
        assert len(tickets)==30
        assert tickets==[r["ticket"] for r in changed["records"]]
        if j:
            assert all(1 in t["front"] for t in tickets)
        for i in range(0,30,3):
            assert len(set(str(t) for t in tickets[i:i+3]))==3
    with pytest.raises(ValueError,match="不连续"):
        trial(game,q,data[:15]+data[16:],{})
    with pytest.raises(ValueError,match="至少需要"):
        trial(game,q,data[:30],{})


def test_offline_endpoints(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"store",Store(tmp_path/"api.db"))
    monkeypatch.setenv("LOTTERY_OFFLINE","1")
    url="/api/v1/history/dlt/"
    data=history("dlt")
    payload=dict(tickets=[dict(front=data[0]["front"],back=data[0]["back"])])

    async def run():
        transport=httpx.ASGITransport(app=main.app)
        async with main.lifespan(main.app), httpx.AsyncClient(transport=transport,base_url="http://test") as c:
            assert (await c.post(url+"check",json=payload)).status_code==422
            main.store.put("dlt",data)
            assert (await c.get(url+"issues")).json()[0]["issue"]=="23080"
            assert (await c.post(url+"check",json=payload)).json()[0]["results"][0]["prizes"]=={"一等奖":1}
            assert len((await c.post(url+"check",json=dict(payload,window=0,issue="23003"))).json())==3
            for bad in [dict(payload,issue="22011"),dict(tickets=payload["tickets"]*2,window=30),
                        dict(tickets=[dict(front=[1,1,2,3,4],back=[1,2])]),
                        dict(tickets=[dict(front=list(range(1,35)),back=[1,2])])]:
                assert (await c.post(url+"check",json=bad)).status_code==422
            req=dict(variants=[dict(strategy=dict(method="mix"),front=[],back=[])],window=10,periods=10)
            assert (await c.post(url+"backtest",json=req)).json()["draws"][-1]["issue"]=="23080"
    asyncio.run(run())
