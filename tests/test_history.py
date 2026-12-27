import asyncio
from datetime import date, timedelta
from random import Random
import sqlite3

import httpx
import pytest

from backend import history, main
from backend.analysis import analyze, shape
from backend.draw import Draw, generate, RULES, overlap
from backend.history import Store, record, from_csv, to_csv, missing, SOURCES


def sample(game="dlt", count=100):
    rng=Random(724)
    first=date(2023,1,1)
    return [record(game,f"23{i+1:03d}",(first+timedelta(days=i*3)).isoformat(),
                   *(rng.sample(range(1,m+1),n) for m,n in RULES[game]),"CSV") for i in reversed(range(count))]


@pytest.fixture
def store(tmp_path):
    s=Store(tmp_path/"test.db")
    s.initialize()
    return s


def test_init_import_rollback_reopen(store):
    r=sample()
    assert store.put("dlt",r)==(100,0)
    store.initialize()
    assert store.read("dlt")==r
    assert store.read("dlt",start=r[80]["date"],end=r[50]["date"])==r[50:81]
    copy=from_csv("dlt",to_csv("dlt",r))
    assert store.put("dlt",copy)==(0,0)
    conflict={**r[0],"front":[1,2,3,4,5]}
    with pytest.raises(ValueError):
        store.put("dlt",[sample(count=101)[0],conflict])
    assert store.read("dlt")==r
    assert store.put("dlt",[{**conflict,"source":SOURCES["dlt"]}])==(1,1)
    assert store.read("dlt")[0]["front"]==conflict["front"]
    assert missing("dlt",r[:1]+r[2:])[-1]==r[1]["issue"]


def test_bad_db_preserved(tmp_path):
    p=tmp_path/"broken.sqlite"
    p.write_bytes(b"unreadable sqlite file")
    with pytest.raises(sqlite3.DatabaseError):
        Store(p).initialize()
    assert p.read_bytes()==b"unreadable sqlite file"


def test_sync_and_offline(store,monkeypatch):
    rows=sample()
    monkeypatch.setattr(history,"official",lambda *args:([{**rows[0],"source":SOURCES["dlt"]}],1))
    monkeypatch.setattr(history,"archive",lambda *args:rows[1:])
    store.sync("dlt")
    assert len(store.read("dlt"))==100
    def offline(*args):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(history,"official",offline)
    monkeypatch.setattr(history,"archive",offline)
    store.sync("dlt")
    status=store.status("dlt")
    assert status["count"]==100 and "不可用" in status["note"] and not status["busy"]


def test_empty_boot(store,monkeypatch):
    monkeypatch.setattr(main,"store",store)
    monkeypatch.setenv("LOTTERY_OFFLINE","1")
    async def run():
        async with main.lifespan(main.app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url="http://test") as c:
                base="/api/v1/history/dlt/"
                assert (await c.get(base+"status")).json()["count"]==0
                assert (await c.get(base+"analysis")).status_code==422
                assert (await c.post("/api/v1/generate",json={})).status_code==200
                assert (await c.post(base+"csv",content=to_csv("dlt",sample()))).json()["added"]==100
                assert (await c.post(base+"csv",content=b"bad")).status_code==422
                assert len((await c.get(base+"csv")).text.splitlines())==101
                assert len((await c.get(base+"analysis?window=30")).json()["records"])==30
                res=await c.post("/api/v1/generate",json={"algorithm":"stats","strategy":{"method":"custom","window":10}})
                assert res.json()["sample"]["count"]==10
    asyncio.run(run())


def test_known_distribution():
    rows=sample(count=5)
    for row,back in zip(rows,[[1,2],[1,2],[2,3],[1,4],[3,4]]):
        row["back"]=back
    data=analyze(rows,"back",(12,2),1)
    stat=data["numbers"][0]
    assert (stat["count"],stat["gap"],stat["max_gap"],stat["mean_gap"],stat["longest"],stat["streak"])==(3,0,1,0.5,2,2)
    assert data["matrix"][0][1]==2 and data["next_sample"]==2
    assert data["next_counts"][:4]==[1,2,1,0]
    assert data["numbers"][-1]["last"] is None and data["numbers"][-1]["gap"]==5
    s=shape([1,2,3,11,30],35,[1,11,12,15,16])
    assert s["repeat"]==2 and s["adjacent"]==2 and s["tails"]==1 and s["prime"]==[3,1,1]


@pytest.mark.parametrize("game",RULES)
@pytest.mark.parametrize("method","hot cold mix gap ema balanced link shape monte custom".split())
def test_policies(game,method):
    base=[n for _,n in RULES[game]]
    plan=dict(singles=3,multiples=2,sizes=[base[0]+1,base[1]])
    q=Draw(lottery=game,algorithm="stats",plan=plan,front=[6],strategy=dict(method=method,exclude_front=[12],exclude_back=[3]))
    data=generate(q,sample(game))
    assert len(data["tickets"])==5
    for i,t in enumerate(data["tickets"]):
        assert 6 in t["front"] and 12 not in t["front"] and 3 not in t["back"]
        assert not any(overlap(t,p,RULES[game]) for p in data["tickets"][:i])


def test_constraints():
    rows=sample()
    q=Draw(algorithm="stats",strategy=dict(method="custom",odd=3,small=2,min_sum=60,max_sum=130,
        adjacent=1,repeat=2,thirds=[1,2,2]))
    row=generate(q,rows)["tickets"][0]
    s=shape(row["front"],35,rows[0]["front"])
    assert s["odd"]==3 and s["small"]==2 and s["thirds"]==[1,2,2]
    assert 60<=s["total"]<=130 and s["adjacent"]<=1 and s["repeat"]<=2
    with pytest.raises(ValueError):
        generate(Draw(algorithm="stats",front=[1],strategy=dict(method="ema",exclude_front=[1])),rows)
    with pytest.raises(ValueError):
        generate(Draw(algorithm="stats",strategy=dict(method="mix",hot=5,cold=5)),rows)
    with pytest.raises(ValueError):
        generate(q,[])
