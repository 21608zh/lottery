import hashlib
import json
import random
import secrets
import unicodedata
from datetime import date as Date, datetime, timedelta, timezone
from functools import lru_cache
from math import comb
from typing import Literal

from lunar_python import Solar
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from .strategy import Strategy, Sampler


def today() -> Date:
    return datetime.now(timezone(timedelta(hours=8))).date()


RULES = {"dlt": ((35, 5), (12, 2)), "ssq": ((33, 6), (16, 1))}
SIGNS = [
    ("好事在路上", "今天适合走一条新路，转角或许有惊喜。", "向日葵黄", "#ffbd20", "散步"),
    ("顺其自然", "让时间慢一点，听完一首喜欢的歌。", "湖水蓝", "#399bdf", "听歌"),
    ("小满即安", "给日子留一点空白，装下意外的小欢喜。", "薄荷绿", "#40b78c", "放松"),
    ("心有回响", "给惦记的人发条消息，说说最近的小事。", "蜜桃粉", "#f38883", "联络老友"),
    ("灵感来敲门", "把一闪而过的念头写下来，它值得一试。", "鸢尾紫", "#9b83d6", "写作"),
    ("晴空万里", "抬头看看云，今天的天空也只出现一次。", "天青蓝", "#48b7c5", "看云"),
    ("花开有时", "给自己一点耐心，种下的种子正在发芽。", "青草绿", "#80b146", "养花"),
    ("甜度刚好", "试试没吃过的口味，给平常的一天加点甜。", "橘子橙", "#f48835", "尝鲜"),
    ("轻装出发", "收拾一个小角落，也给新鲜事腾点地方。", "珊瑚红", "#ee6150", "整理"),
    ("好梦可期", "把今天最开心的事，留到睡前再回味一次。", "丁香紫", "#ae83c4", "记录生活"),
]


ZODIAC = "白羊座 金牛座 双子座 巨蟹座 狮子座 处女座 天秤座 天蝎座 射手座 摩羯座 水瓶座 双鱼座".split()


class Single(BaseModel):
    model_config = ConfigDict(extra="forbid")
    front: list[StrictInt] = Field(max_length=6)
    back: list[StrictInt] = Field(max_length=2)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    singles: StrictInt = Field(ge=0, le=10)
    multiples: StrictInt = Field(ge=0, le=5)
    sizes: tuple[StrictInt, StrictInt]
    fixed: list[Single] = Field(default_factory=list, max_length=10)

    def validate_for(self, rules):
        if not self.singles + self.multiples or len(self.fixed) > self.singles:
            raise ValueError("请检查单式、复式及固定注数")
        if any(not base <= size <= limit for size, (limit, base) in zip(self.sizes, rules)):
            raise ValueError("所选球数超出范围")
        if self.multiples and not 2 <= self.units(rules) <= 10000:
            raise ValueError("复式至少一个区需多选号码，且每组最多展开 10000 注")
        seen = set()
        for row in self.fixed:
            for nums, (limit, base) in zip((row.front, row.back), rules):
                if len(nums) != base or len(set(nums)) != base or not all(1 <= n <= limit for n in nums):
                    raise ValueError("固定单式号码数量、范围或重复情况有误")
                nums.sort()
            key = (tuple(row.front), tuple(row.back))
            if key in seen:
                raise ValueError("固定单式不能重复")
            seen.add(key)

    def units(self, rules):
        return comb(self.sizes[0], rules[0][1]) * comb(self.sizes[1], rules[1][1])


class Draw(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
    lottery: Literal["dlt", "ssq"] = "dlt"
    algorithm: Literal["daily", "birthday", "elements", "wish", "random",
                       "moon", "zodiac", "pair", "chaos", "stats"] = "daily"
    strategy: Strategy | None = None
    plan: Plan | None = None
    zodiac: str = Field(default="", max_length=5)
    names: tuple[str, str] = ("", "")
    date: Date = Field(default_factory=today, ge=Date(1900, 1, 1), le=Date(2100, 12, 31))
    birthday: Date | None = Field(default=None, ge=Date(1900, 1, 1))
    wish: str = Field(default="", max_length=80)
    count: Literal[1, 5, 10] = 1
    round: StrictInt = Field(default=1, ge=1, le=1000000)
    front: list[StrictInt] = Field(default_factory=list, max_length=35)
    back: list[StrictInt] = Field(default_factory=list, max_length=16)
    keep_date: bool = False

    @model_validator(mode="after")
    def validate_draw(self):
        if (self.algorithm == "stats") != bool(self.strategy):
            raise ValueError("数据选号需要配套的策略设置")
        if self.algorithm == "birthday" and (not self.birthday or self.birthday > today()):
            raise ValueError("请填写有效的出生日期，不能晚于今天")
        if self.algorithm == "wish" and not self.wish:
            raise ValueError("写下一个心愿再生成吧")
        if self.keep_date and self.algorithm != "daily":
            raise ValueError("保留月日仅适用于今日运势")
        if self.algorithm == "zodiac" and self.zodiac not in ZODIAC:
            raise ValueError("请选择星座")
        if self.algorithm == "pair" and any(not name or len(name) > 30 for name in self.names):
            raise ValueError("请填写两个昵称，每个不超过 30 字")
        rules = RULES[self.lottery]
        if self.plan:
            self.plan.validate_for(rules)
        for i, (values, (limit, size)) in enumerate(zip((self.front, self.back), rules)):
            if self.plan and self.plan.singles == len(self.plan.fixed) and self.plan.multiples:
                size = self.plan.sizes[i]
            if len(set(values)) != len(values) or not all(1 <= v <= limit for v in values):
                raise ValueError("锁定号码重复或超出范围")
            if len(values) > size:
                raise ValueError("锁定号码过多，请先解锁")
        return self


def seeded(*parts):
    payload = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()
    return random.Random(int.from_bytes(hashlib.sha256(payload).digest(), "big"))


@lru_cache(maxsize=128)
def calendar_info(day: Date):
    lunar = Solar.fromYmd(day.year, day.month, day.day).getLunar()
    trigram = "乾兑离震巽坎艮坤"[(lunar.getYear() + abs(lunar.getMonth()) + lunar.getDay() - 1) % 8]
    return {
        "lunar": f"农历{lunar.getMonthInChinese()}月{lunar.getDayInChinese()}",
        "term": lunar.getJieQi(),
        "ganzhi": lunar.getDayInGanZhi(),
        "elements": lunar.getEightChar().getDayWuXing(),
        "trigram": trigram,
        "phase": lunar.getYueXiang(),
        "moon_day": lunar.getDay(),
    }


def fortune(day: Date):
    rng = seeded("fortune", day.isoformat())
    title, text, color, hex_code, activity = rng.choice(SIGNS)
    return dict(title=title, text=text, color=color, hex=hex_code,
                activity=activity, number=rng.randint(1, 33))


def birthday_key(q, _):
    b = q.birthday
    age = q.date.year - b.year - ((q.date.month, q.date.day) < (b.month, b.day))
    return b.isoformat(), age


def elements_key(_, info):
    return info["ganzhi"], info["elements"], info["trigram"], info["lunar"]


def chaos_key(q, _):
    x = seeded("logistic", q.date.isoformat(), q.round).uniform(0.01, 0.99)
    for _ in range(64):
        x = 3.99 * x * (1 - x)
    return x.hex()


KEYS = {
    "daily": lambda q, _: (q.date.isoweekday(), q.keep_date),
    "birthday": birthday_key,
    "elements": elements_key,
    "wish": lambda q, _: unicodedata.normalize("NFKC", q.wish),
    "moon": lambda _, info: (info["phase"], info["moon_day"]),
    "zodiac": lambda q, _: ZODIAC.index(q.zodiac),
    "pair": lambda q, _: sorted(unicodedata.normalize("NFKC", n).casefold() for n in q.names),
    "chaos": chaos_key,
}


class Zone:
    def __init__(self, rule, locked, anchor):
        limit, size = rule
        self.fixed = sorted(set(locked) | ({anchor} if anchor else set()))
        self.pool = [n for n in range(1, limit + 1) if n not in self.fixed]
        self.need = size - len(self.fixed)
        if self.need < 0:
            raise ValueError("月日和锁定号码超出本区容量，请先解锁")
        self.total = comb(len(self.pool), self.need)

    def at(self, rank):
        # 按字典序定位第 rank 个组合，避免枚举整个号码池。
        result, left = self.fixed.copy(), self.need
        for i, value in enumerate(self.pool):
            if not left:
                break
            block = comb(len(self.pool) - i - 1, left - 1)
            if rank < block:
                result.append(value)
                left -= 1
            else:
                rank -= block
        return sorted(result)


def overlap(row, previous, rules):
    # 两个号码池能展开出相同单式，当且仅当两个区的交集都够选一注。
    return all(len(set(row[z]).intersection(previous[z])) >= rule[1]
               for z, rule in zip(("front", "back"), rules))


def sample_rows(q, info, sizes, count, existing, sampler=None):
    rules = RULES[q.lottery]
    front = Zone((rules[0][0], sizes[0]), q.front, q.date.day if q.keep_date else None)
    back = Zone((rules[1][0], sizes[1]), q.back, q.date.month if q.keep_date else None)
    total = front.total * back.total
    if total < count:
        raise ValueError(f"当前锁号只能组成 {total} 注，请减少注数或解锁号码")
    if sampler:
        pick, budget = sampler.build(front,back)
        selected = []
        for _ in range(budget):
            row = pick()
            if row and not any(overlap(row, other, rules) for other in existing + selected):
                selected.append(row)
                if len(selected)==count:
                    return selected,total
        raise ValueError("未找到足够的不重复组合，请放宽和值、比例、分区或锁号限制")
    if q.algorithm == "random":
        rng = secrets.SystemRandom()
    else:
        rng = seeded("v1", q.date.isoformat(), q.lottery, q.algorithm,
                     KEYS[q.algorithm](q, info), front.fixed, back.fixed, q.round)
    selected = []
    # 首批沿用原来的抽样顺序，发生重叠时才补抽，限制高密度锁号下的工作量。
    for attempt in range(5):
        for i in rng.sample(range(total), count if attempt == 0 else min(total, 128)):
            row = {"front": front.at(i // back.total), "back": back.at(i % back.total)}
            if any(overlap(row, other, rules) for other in existing + selected):
                continue
            selected.append(row)
            if len(selected) == count:
                return selected, total
        if total <= 128 and attempt:
            break
    raise ValueError("本组无法避开重复注，请减少锁号、复式组数或每组球数")


def generate(q: Draw, rows=None):
    rules = RULES[q.lottery]
    sampler = Sampler(q, rows, rules) if q.strategy else None
    base = (rules[0][1], rules[1][1])
    plan = q.plan or Plan(singles=q.count, multiples=0, sizes=base)
    info = calendar_info(q.date)
    singles = [row.model_dump() for row in plan.fixed]
    multiples = []
    total = 1
    if plan.multiples:
        multiples, total = sample_rows(q, info, plan.sizes, plan.multiples, singles, sampler)
    if len(singles) < plan.singles:
        new, total = sample_rows(q, info, base, plan.singles - len(singles), singles + multiples, sampler)
        singles.extend(new)
    units = plan.units(rules) if multiples else 0
    bets = len(singles) + len(multiples) * units
    return dict(date=q.date, calendar=info, fortune=fortune(q.date), tickets=singles + multiples,
                combinations=total, bets=bets, amount=bets * 2, units=units,
                sample={"count":len(rows),"issue":rows[0]["issue"]} if rows else None)
