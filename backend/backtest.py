"""Walk-forward single-ticket comparisons with a reproducible uniform reference."""
from collections import Counter
from math import comb
from statistics import mean
from typing import Literal

from pydantic import BaseModel, Field, StrictInt

from .analysis import consecutive, metrics
from .checks import Ticket, from_issue, grade, ranks
from .draw import Draw, RULES, Zone, sample_rows, seeded
from .strategy import Sampler, Strategy


class Variant(Ticket):
    strategy: Strategy


class Trial(BaseModel, extra="forbid"):
    variants: list[Variant] = Field(min_length=1, max_length=12)
    window: Literal[10,30,50,100,300] = 100
    periods: Literal[10,30,50,100,300] = 30
    count: Literal[1,3,5] = 1
    seed: StrictInt = Field(ge=0,le=999999999,default=2026)
    issue: str | None = Field(None, pattern=r"^[0-9]{5,7}$")


def uniform(rules, count, rng):
    front, back = [Zone(rule, [], None) for rule in rules]
    return [dict(front=front.at(i//back.total),back=back.at(i%back.total))
            for i in rng.sample(range(front.total*back.total), count)]


def simulate(rules, tables, count, rng, rounds=500):
    # For each draw the uniform combination space can be partitioned into
    # winning and losing ranks. Sampling distinct ranks preserves dependence.
    (m,a), (n,b) = rules
    total = comb(m,a)*comb(n,b)
    winning = [sum(comb(a,i)*comb(m-a,a-i)*comb(b,j)*comb(n-b,b-j)
                   for (i,j),rank in table.items() if rank!="福运奖待核") for table in tables]
    space = range(total)
    runs = sorted(sum(k < limit for limit in winning for k in rng.sample(space,count))
                  for _ in range(rounds))
    return dict(rounds=rounds, low=runs[rounds*5//100], high=runs[rounds*95//100],
                mean=round(mean(runs),2), distribution=sorted(Counter(runs).items()))


def trial(game, q, rows, bonuses):
    needed = q.periods+q.window
    data = from_issue(rows, q.issue)[:needed]
    if len(data)<needed:
        raise ValueError(f"该截止期及以前共 {len(data)} 期，至少需要 {needed} 期，请缩短区间或同步历史")
    for newer, older in zip(data, data[1:]):
        if not consecutive(newer, older):
            raise ValueError(f"第 {older['issue']} 至 {newer['issue']} 期之间记录不连续，请补齐数据或更换区间")
    rules = RULES[game]
    size = tuple(k for _,k in rules)
    plans = []
    for v in q.variants:
        cfg = v.strategy.model_copy(update=dict(start=None,end=None,window=q.window))
        plans.append(Draw(algorithm="stats", lottery=game, strategy=cfg, front=v.front, back=v.back))
    result = [dict(wins=0, pending=0, hits=[0,0], prizes=Counter(), records=[]) for _ in range(len(plans)+1)]
    tables = []
    for i in reversed(range(q.periods)):
        draw, train = data[i], data[i+1:i+1+q.window]
        table = ranks(game, draw["issue"], bonuses)
        tables.append(table)
        stats = {z:metrics(train,z,rule) for z,rule in zip(("front","back"),rules)}
        batches = [uniform(rules,q.count,seeded(game,q.seed,draw["issue"],"random"))]
        for index, plan in enumerate(plans,1):
            rng = seeded(game,q.seed,draw["issue"],plan.strategy.method)
            sampler = Sampler(plan,train,rules,rng=rng,statistics=stats)
            try:
                tickets,_ = sample_rows(plan,None,size,q.count,[],sampler)
            except ValueError as exc:
                raise ValueError(f"策略 {index} 在第 {draw['issue']} 期无法生成单式，{exc}") from exc
            batches.append(tickets)
        for group,batch in zip(result,batches):
            for ticket in batch:
                hits = [len(set(ticket[z]).intersection(draw[z])) for z in ("front","back")]
                label = grade(table,*hits)
                if label == "福运奖待核":
                    group["pending"] += 1
                elif label:
                    group["wins"] += 1
                    group["prizes"][label] += 1
                for j in range(2):
                    group["hits"][j] += hits[j]
                group["records"].append(dict(ticket=ticket,hits=hits,prize=label))
    return dict(groups=result,draws=data[:q.periods][::-1],first_training=data[-1]["issue"],
                simulation=simulate(rules,tables,q.count,seeded(game,q.seed,"simulation")))
