"""Match single and compound tickets against the rules in effect for each issue."""
from collections import Counter
from math import comb
from typing import Literal

from pydantic import BaseModel, Field, StrictInt

from .draw import RULES


class Ticket(BaseModel, extra="forbid"):
    front: list[StrictInt] = Field(max_length=35)
    back: list[StrictInt] = Field(max_length=16)


class Check(BaseModel, extra="forbid"):
    tickets: list[Ticket] = Field(min_length=1, max_length=100)
    issue: str | None = Field(None, pattern=r"^[0-9]{5,7}$")
    window: Literal[1, 30, 100, 300, 0] = 1


# Same winning hit patterns, with ranks changing between editions of 大乐透.
DLT_HITS = [(5,2),(5,1),(5,0),(4,2),(4,1),(3,2),(4,0),(3,1),(2,2),(3,0),(2,1),(1,2),(0,2)]
DLT = [
    ("26014", dict(zip(DLT_HITS, [1,2,3,3,4,5,5,6,6,7,7,7,7]))),
    ("19019", dict(zip(DLT_HITS, [1,2,3,4,5,6,7,8,8,9,9,9,9]))),
    ("14052", dict(zip(DLT_HITS, [1,2,3,3,4,4,5,5,5,6,6,6,6]))),
    ("00000", dict(zip(DLT_HITS, [1,2,3,4,5,6,6,7,7,8,8,8,8]))),
]
SSQ = {(6,1):1, (6,0):2, (5,1):3, (5,0):4, (4,1):4, (4,0):5, (3,1):5,
       (2,1):6, (1,1):6, (0,1):6}


def ranks(game, issue, bonuses):
    if game == "dlt":
        return next(table for since, table in DLT if issue >= since)
    if issue < "2026014":
        return SSQ
    active = bonuses.get(issue)
    if active is None or active:
        return {**SSQ, (3,0): "福运奖待核" if active is None else "福运奖"}
    return SSQ


def grade(table, a, b):
    rank = table.get((a,b))
    if isinstance(rank, int):
        return "一二三四五六七八九"[rank-1] + "等奖"
    return rank


def zone_counts(total, hits, size):
    return [(i, comb(hits,i)*comb(total-hits,size-i))
            for i in range(min(hits,size), max(-1, size-total+hits-1), -1)]


def match(game, ticket, draw, table):
    hits, counts = [], []
    for z, (_,size) in zip(("front","back"), RULES[game]):
        matched = len(set(ticket[z]).intersection(draw[z]))
        hits.append(matched)
        counts.append(zone_counts(len(ticket[z]), matched, size))
    prizes = Counter()
    for a, n in counts[0]:
        for b, m in counts[1]:
            if label := grade(table, a, b):
                prizes[label] += n*m
    pending = prizes.pop("福运奖待核", 0)
    return dict(hits=hits, prizes=prizes, wins=sum(prizes.values()), pending=pending)


def from_issue(rows, issue):
    if not rows:
        raise ValueError("暂无开奖数据，请先在数据分析中同步或导入历史记录")
    if not issue:
        return rows
    for i, row in enumerate(rows):
        if row["issue"] == issue:
            return rows[i:]
    raise ValueError("本机没有该期开奖记录，请检查期号或同步数据")


def check(game, q, rows, bonuses):
    if len(q.tickets) > 1 and q.window != 1:
        raise ValueError("多期对照请一次选择一组号码")
    tickets = [t.model_dump() for t in q.tickets]
    for i, ticket in enumerate(tickets, 1):
        units = 1
        for z, (limit,size) in zip(("front","back"), RULES[game]):
            nums = ticket[z]
            if len(nums)<size or len(set(nums))!=len(nums) or not 1<=min(nums)<=max(nums)<=limit:
                raise ValueError(f"第 {i} 组号码数量、范围或重复情况不正确")
            units *= comb(len(nums), size)
        if units > 10000:
            raise ValueError(f"第 {i} 组超过 10000 注，请缩小复式范围")
    result = []
    for draw in from_issue(rows, q.issue)[:q.window or None]:
        table = ranks(game, draw["issue"], bonuses)
        result.append(dict(draw=draw, results=[match(game,t,draw,table) for t in tickets]))
    return result
