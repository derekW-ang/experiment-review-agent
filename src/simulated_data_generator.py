"""固定、通用且可复现的 SQLite 模拟业务数据生成器。"""
from datetime import datetime, timedelta
from pathlib import Path
import math
import random
import sqlite3

HISTORY_START = datetime(2026, 4, 1)
ANALYSIS_START = datetime(2026, 7, 1)
ANALYSIS_END = datetime(2026, 8, 1)
PAY_TOOLS = ("bt", "kj", "xjk", "xxhf", "wx")
PAY_WEIGHTS = (18, 24, 20, 10, 28)
SUCCESS_RATES = {"bt": 0.84, "kj": 0.87, "xjk": 0.85, "xxhf": 0.80, "wx": 0.88}


def generate_demo_database(db_path: Path, seed: int = 20260701, user_count: int = 8000) -> None:
    """生成与任何实验ID、策略和分组无关的固定模拟数据库。"""
    if user_count < 1:
        raise ValueError("user_count必须为正整数")
    rng = random.Random(seed)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as conn:
        conn.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE user_info(
          uid TEXT PRIMARY KEY, device_id TEXT, ip TEXT, register_time DATETIME NOT NULL);
        CREATE TABLE experiment_population(
          uid TEXT PRIMARY KEY, random_bucket INTEGER NOT NULL CHECK(random_bucket BETWEEN 0 AND 9999),
          FOREIGN KEY(uid) REFERENCES user_info(uid));
        CREATE TABLE trade_order(
          order_id TEXT PRIMARY KEY, uid TEXT NOT NULL, order_amount REAL NOT NULL CHECK(order_amount >= 10),
          pay_tool TEXT NOT NULL CHECK(pay_tool IN ('bt','kj','xjk','xxhf','wx')),
          pay_status TEXT NOT NULL CHECK(pay_status IN ('SUCCESS','FAILED')),
          pay_succ_time DATETIME, create_time DATETIME NOT NULL,
          FOREIGN KEY(uid) REFERENCES user_info(uid),
          CHECK((pay_status='SUCCESS' AND pay_succ_time IS NOT NULL AND pay_succ_time >= create_time)
             OR (pay_status='FAILED' AND pay_succ_time IS NULL)));
        CREATE INDEX idx_population_uid ON experiment_population(uid);
        CREATE INDEX idx_population_bucket ON experiment_population(random_bucket);
        CREATE INDEX idx_order_uid_time ON trade_order(uid, create_time);
        CREATE INDEX idx_order_pay_tool ON trade_order(pay_tool);
        CREATE INDEX idx_order_pay_status ON trade_order(pay_status);
        """)
        users: list[tuple[object, ...]] = []
        population: list[tuple[object, ...]] = []
        orders: list[tuple[object, ...]] = []
        order_number = 0
        for index in range(user_count):
            uid = f"user_{index + 1:08d}"
            registered = _registration_time(rng)
            users.append((uid, f"dev_{rng.randrange(10**10):010d}",
                          f"10.{rng.randrange(256)}.{rng.randrange(256)}.{rng.randrange(1, 255)}",
                          registered.isoformat(sep=" ")))
            # 随机桶与后续交易生成使用独立随机源，避免分桶与行为相关。
            bucket_rng = random.Random(f"{seed}:bucket:{uid}")
            population.append((uid, bucket_rng.randrange(10000)))

            history_count = _tiered_count(rng, (15, 30, 35, 15, 5), ((0, 0), (1, 2), (3, 6), (7, 15), (16, 30)))
            july_count = _tiered_count(rng, (35, 45, 15, 5), ((0, 0), (1, 3), (4, 8), (9, 20)))
            for period_start, period_end, count in (
                (HISTORY_START, ANALYSIS_START, history_count),
                (ANALYSIS_START, ANALYSIS_END, july_count),
            ):
                for _ in range(count):
                    created = period_start + timedelta(seconds=rng.randrange(int((period_end - period_start).total_seconds())))
                    tool = rng.choices(PAY_TOOLS, PAY_WEIGHTS)[0]
                    amount = round(max(10.0, min(5000.0, rng.lognormvariate(math.log(220), 1.05))), 2)
                    success = rng.random() < SUCCESS_RATES[tool]
                    order_number += 1
                    orders.append(_order(order_number, uid, amount, tool, success, created))
        conn.executemany("INSERT INTO user_info VALUES (?,?,?,?)", users)
        conn.executemany("INSERT INTO experiment_population VALUES (?,?)", population)
        conn.executemany("INSERT INTO trade_order VALUES (?,?,?,?,?,?,?)", orders)


def _registration_time(rng: random.Random) -> datetime:
    """按新老用户层级生成覆盖2024年至2026年6月的注册时间。"""
    lower, upper = rng.choices(
        ((1, 30), (31, 90), (91, 180), (181, 365), (366, 911)),
        weights=(12, 18, 20, 25, 25),
    )[0]
    return ANALYSIS_START - timedelta(days=rng.randint(lower, upper), seconds=rng.randrange(86400))


def _tiered_count(rng: random.Random, weights: tuple[int, ...], ranges: tuple[tuple[int, int], ...]) -> int:
    """从业务活跃层级分布生成订单数。"""
    lower, upper = rng.choices(ranges, weights=weights)[0]
    return rng.randint(lower, upper)


def _order(number: int, uid: str, amount: float, tool: str, success: bool,
           created: datetime) -> tuple[object, ...]:
    """创建满足支付时间约束的订单记录。"""
    paid = created + timedelta(seconds=30 + number % 600) if success else None
    return (f"order_{number:010d}", uid, amount, tool, "SUCCESS" if success else "FAILED",
            paid.isoformat(sep=" ") if paid else None, created.isoformat(sep=" "))
