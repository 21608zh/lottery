"""Historical sampling preferences and explicit constraints, never a probability forecast."""
from datetime import date
from math import exp, log
from random import Random
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .analysis import group, metrics, shape

Weight = Annotated[StrictInt, Field(ge=0,le=100)]
Count = Annotated[StrictInt, Field(ge=0,le=35)]


class Strategy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["hot","cold","mix","gap","ema","balanced","link","shape","monte","custom"]
    window: Literal[10,30,50,100,300,0] = 100
    start: date | None = None
    end: date | None = None
    weights: tuple[Weight,Weight,Weight,Weight,Weight] = (30,20,15,20,15)
    exclude_front: list[StrictInt] = Field(default_factory=list,max_length=35)
    exclude_back: list[StrictInt] = Field(default_factory=list,max_length=16)
    odd: Count | None = None
    small: Count | None = None
    hot: Count | None = None
    cold: Count | None = None
    min_sum: StrictInt = Field(ge=0,le=630,default=0)
    max_sum: StrictInt = Field(ge=0,le=630,default=630)
    adjacent: Count | None = None
    repeat: Count | None = None
    thirds: tuple[Count,Count,Count] | None = None

    @model_validator(mode="after")
    def check(self):
        if self.method=="custom" and sum(self.weights)==0:
            raise ValueError("至少设置一项非零权重")
        if self.min_sum > self.max_sum:
            raise ValueError("最小和值不能超过最大和值")
        if self.start and self.end and self.start>self.end:
            raise ValueError("起始日期不能晚于结束日期")
        return self


def score(item, method, weights, p):
    hot = exp(max(-2,min(2,item["z"]*0.65)))
    factors = [hot,1/hot,0.25+item["gap"]*p,0.15+item["ema"]/p,1]
    if method=="custom":
        return sum(a*b for a,b in zip(factors,weights))/sum(weights)
    return factors[{"hot":0,"cold":1,"gap":2,"ema":3}.get(method,4)]


def weighted(pool, need, scores, rng):
    if not need:
        return []
    # Independent exponential keys give a weighted draw without replacement.
    return sorted(pool,key=lambda n:-log(1-rng.random())/scores[n])[:need]


class Sampler:
    def __init__(self, q, rows, rules, *, rng=None, statistics=None):
        if not rows:
            raise ValueError("尚无可用开奖数据，请先同步或调整统计区间")
        self.rows, self.rules, self.cfg = rows, rules, q.strategy
        self.rng = rng or Random()
        self.last = rows[0]["front"]
        self.scores = []
        self.groups = {}
        for z,rule,locks in zip(("front","back"), rules,(q.front,q.back)):
            limit,size = rule
            stats = statistics[z] if statistics else metrics(rows,z,rule)
            scores = {item["n"]:score(item,self.cfg.method,self.cfg.weights,size/limit) for item in stats}
            if self.cfg.method=="link":
                refs = locks or [rows[0][z][0]]
                related = [r[z] for r in rows if set(refs).intersection(r[z])]
                for n in scores:
                    scores[n] = 1+sum(n in balls for balls in related)
            if z=="front":
                self.groups = {item["n"]:(item["heat"]>0)-(item["heat"]<0) for item in stats}
            self.scores.append(scores)

    def build(self, front, back):
        cfg, rng = self.cfg, self.rng
        limit = self.rules[0][0]
        pools = []
        for z,zone,rule,excluded in zip(("主区","副区"),(front,back),self.rules,
                                       (cfg.exclude_front,cfg.exclude_back)):
            if any(not 1<=n<=rule[0] for n in excluded):
                raise ValueError(f"{z}排除的号码超出范围")
            if set(zone.fixed).intersection(excluded):
                raise ValueError(f"{z}同时锁定并排除了同一个号码")
            pool=[n for n in zone.pool if n not in excluded]
            if len(pool)<zone.need:
                raise ValueError(f"{z}排除号码过多")
            pools.append(pool)
        k=len(front.fixed)+front.need
        if any(v is not None and v>k for v in (cfg.odd,cfg.small)):
            raise ValueError("奇数或小号数量超过主区球数")
        if cfg.thirds and sum(cfg.thirds)!=k:
            raise ValueError("分区数之和须等于主区球数，混合规格请取消分区限制")
        low=sum(front.fixed)+sum(pools[0][:front.need])
        high=sum(front.fixed)+sum(pools[0][::-1][:front.need])
        if low>cfg.max_sum or high<cfg.min_sum:
            raise ValueError(f"按当前球数与锁号，主区和值仅可在 {low} 至 {high} 之间")
        buckets=None
        if cfg.method=="mix":
            if (cfg.hot is None)!=(cfg.cold is None):
                raise ValueError("请同时填写热号与冷号数量，或同时留空")
            counts={x:sum(self.groups[n]==x for n in front.fixed) for x in (-1,0,1)}
            bins={x:[n for n in pools[0] if self.groups[n]==x] for x in counts}
            if cfg.hot is None:
                needs={x:0 for x in counts}
                for _ in range(front.need):
                    x=min((x for x in bins if needs[x]<len(bins[x])),key=lambda x:counts[x]+needs[x])
                    needs[x]+=1
            else:
                needs={1:cfg.hot-counts[1],-1:cfg.cold-counts[-1],0:k-cfg.hot-cfg.cold-counts[0]}
                if any(not 0<=needs[x]<=len(bins[x]) for x in bins):
                    raise ValueError("冷热温配额与可选号码或锁号冲突，请调整配额或留空自动搭配")
            buckets=[(bins[x],needs[x]) for x in bins]
        elif cfg.thirds:
            buckets=[]
            for x,quota in enumerate(cfg.thirds):
                pool=[n for n in pools[0] if group(n,limit)==x]
                need=quota-sum(group(n,limit)==x for n in front.fixed)
                if not 0<=need<=len(pool):
                    raise ValueError("分区限制与锁号或排除号冲突")
                buckets.append((pool,need))
        else:
            buckets=[(pools[0],front.need)]
        def candidate():
            nums=front.fixed.copy()
            for pool,n in buckets:
                nums.extend(weighted(pool,n,self.scores[0],rng))
            nums.sort()
            if not cfg.min_sum<=sum(nums)<=cfg.max_sum:
                return None
            if cfg.odd is not None and sum(n%2 for n in nums)!=cfg.odd:
                return None
            if cfg.small is not None and sum(n<=limit//2 for n in nums)!=cfg.small:
                return None
            if cfg.adjacent is not None and sum(b-a==1 for a,b in zip(nums,nums[1:]))>cfg.adjacent:
                return None
            if cfg.repeat is not None and len(set(nums).intersection(self.last))>cfg.repeat:
                return None
            if cfg.thirds and cfg.method=="mix" and tuple(shape(nums,limit)["thirds"])!=cfg.thirds:
                return None
            return nums

        def pick():
            # Rank valid candidates against a rescaled historical profile or a balance target.
            baseline = rng.choice(self.rows)["front"]
            profile = shape(baseline,limit)
            if cfg.method=="shape":
                scale=k/len(baseline)
                odd,small,total,thirds = (profile["odd"]*scale,profile["small"]*scale,
                                         sum(baseline)*scale,[x*scale for x in profile["thirds"]])
            else:
                odd,small,total,thirds = k/2,k/2,k*(limit+1)/2,[k/3]*3
            best,best_loss=None,float("inf")
            tries={"balanced":24,"shape":36,"monte":100}.get(cfg.method,1)
            for _ in range(tries):
                nums=candidate()
                if nums is None:
                    continue
                if tries==1:
                    best=nums
                    break
                s=shape(nums,limit)
                loss=abs(s["odd"]-odd)+abs(s["small"]-small)+abs(sum(nums)-total)/limit
                loss+=sum(abs(a-b) for a,b in zip(s["thirds"],thirds))/2
                if cfg.method=="monte":
                    loss+=abs(s["span"]-profile["span"])/limit + abs(s["adjacent"]-profile["adjacent"])
                if loss<best_loss:
                    best,best_loss=nums,loss
            if not best:
                return None
            return {"front":best,"back":sorted(back.fixed+weighted(pools[1],back.need,self.scores[1],rng))}
        return pick, max(30,6000//{"balanced":24,"shape":36,"monte":100}.get(cfg.method,1))
