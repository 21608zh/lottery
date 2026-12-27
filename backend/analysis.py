"""Descriptive statistics on a newest-first window of validated draws."""
from collections import Counter
from datetime import date
from itertools import combinations
from math import sqrt


def group(n, limit):
    return (n-1)*3//limit


def consecutive(newer, older):
    a, b = newer["issue"][-5:], older["issue"][-5:]
    if a[:2] == b[:2]:
        return int(a)-int(b) == 1
    return int(a[:2]) == int(b[:2])+1 and a.endswith("001") and 0 < (
        date.fromisoformat(newer["date"]) - date.fromisoformat(older["date"])).days <= 14


def shape(nums, limit, previous=None):
    k = len(nums)
    primes = sum(n in (2,3,5,7,11,13,17,19,23,29,31) for n in nums)
    diffs = {b-a for a,b in combinations(nums,2)}
    return dict(total=sum(nums), span=nums[-1]-nums[0], odd=sum(n%2 for n in nums),
                small=sum(n<=limit//2 for n in nums),
                adjacent=sum(b-a==1 for a,b in zip(nums, nums[1:])),
                repeat=len(set(nums).intersection(previous)) if previous else None,
                tails=k-len({n%10 for n in nums}),
                thirds=[sum(group(n,limit)==i for n in nums) for i in range(3)],
                mod=[sum(n%3==i for n in nums) for i in range(3)],
                prime=[primes,k-primes-int(1 in nums),int(1 in nums)], ac=len(diffs)-k+1)


def metrics(rows, zone, rule):
    limit,size = rule
    length = len(rows)
    p = size/limit
    expected = length*p
    sigma = sqrt(expected*(1-p))
    numbers = []
    for n in range(1,limit+1):
        hits = [i for i,r in enumerate(rows) if n in r[zone]]
        count = len(hits)
        z = (count-expected)/sigma
        intervals = [b-a-1 for a,b in zip(hits,hits[1:])]
        streak = longest = current = 0
        last = -2
        for i in hits:
            streak = streak+1 if i == last+1 else 1
            if streak == i+1:
                current = streak
            longest = max(longest,streak)
            last = i
        gap = hits[0] if hits else length
        ema = p
        for r in reversed(rows):
            ema += (2/11)*(int(n in r[zone])-ema)
        numbers.append(dict(n=n, count=count, freq=round(count/length,5), z=round(z,3),
            heat=2 if z>=1.5 else 1 if z>=0.5 else -2 if z<=-1.5 else -1 if z<=-0.5 else 0,
            gap=gap, max_gap=max([gap,*intervals,length-1-hits[-1] if hits else 0]),
            mean_gap=round(sum(intervals)/len(intervals),2) if intervals else None,
            last=rows[hits[0]]["date"] if hits else None, streak=current, longest=longest,
            ema=round(ema,5)))
    return numbers


def analyze(rows, zone, rule, focus):
    if not rows:
        raise ValueError("选择的时段暂无开奖数据，请调整区间或同步")
    limit,size = rule
    if not 1 <= focus <= limit:
        raise ValueError("所选号码超出范围")
    pairs, triples, following = Counter(), Counter(), Counter()
    matrix = [[0]*limit for _ in range(limit)]
    sample = 0
    for i,row in enumerate(rows):
        balls = row[zone]
        pairs.update(combinations(balls,2))
        triples.update(combinations(balls,3))
        for a,b in combinations(balls,2):
            matrix[a-1][b-1] += 1
            matrix[b-1][a-1] += 1
        if i and focus in balls and consecutive(rows[i-1],row):
            following.update(rows[i-1][zone])
            sample += 1
    return dict(numbers=metrics(rows,zone,rule), matrix=matrix, pairs=pairs.most_common(10),
                triples=triples.most_common(10), next_counts=[following[i] for i in range(1,limit+1)],
                next_sample=sample, expected=len(rows)*size/limit,
                pair_expected=len(rows)*size*(size-1)/(limit*(limit-1)),
                records=[{**r, "shape":shape(r[zone],limit,rows[i+1][zone] if i+1<len(rows)
                    and consecutive(r,rows[i+1]) else None)} for i,r in enumerate(rows)])
