"""独立采集、保存宏观指标及其发布周期数据。"""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.adapters.akshare.macro import fetch_macro, normalize_macro
from app.modules.macro.indicators import DERIVED_SPECS, INDICATORS_BY_TASK
from app.modules.macro.models import indicator, observation
from app.platform.database import get_engine
from app.platform.sync_log import log_sync


def sync_macro(task_filter: str | None = None):
    """同步宏观指标；可选仅刷新指定来源，并将单源失败记入同步日志。"""
    if task_filter is not None and task_filter not in INDICATORS_BY_TASK:
        raise ValueError(f"未知宏观采集任务：{task_filter}")
    tasks = (
        [(task_filter, INDICATORS_BY_TASK[task_filter])]
        if task_filter is not None
        else list(INDICATORS_BY_TASK.items())
    )
    for task, specs in tasks:
        started = datetime.now(timezone.utc)
        try:
            request, rows = fetch_macro(task, timeout=45)
            now = datetime.now(timezone.utc)
            records = {
                (code, day): {
                    "code": code,
                    "period_end": day,
                    "period_label": label,
                    "value": value,
                    "fetched_at": now,
                }
                for code, day, label, value in normalize_macro(task, rows, specs)
            }
            if not records:
                raise ValueError("没有可保存的有效指标")

            with get_engine().begin() as connection:
                for code, name, unit, frequency in specs:
                    statement = insert(indicator).values(
                        code=code,
                        name=name,
                        unit=unit,
                        frequency=frequency,
                        source_api=request["source_api"],
                    )
                    # 字段定义有调整时同步更新维度表元数据，不需要变更物理表结构。
                    connection.execute(
                        statement.on_conflict_do_update(
                            index_elements=["code"],
                            set_={
                                key: getattr(statement.excluded, key)
                                for key in ("name", "unit", "frequency", "source_api")
                            },
                        )
                    )

                values = list(records.values())
                for offset in range(0, len(values), 500):
                    statement = insert(observation).values(values[offset : offset + 500])
                    connection.execute(
                        statement.on_conflict_do_update(
                            index_elements=["code", "period_end"],
                            set_={
                                key: getattr(statement.excluded, key)
                                for key in ("value", "period_label", "fetched_at")
                            },
                        )
                    )

            log_sync(
                "macro:" + task.removeprefix("macro_china_"),
                "success",
                started,
                now,
                len(records),
                None,
            )
            print(task, len(records), flush=True)
        except Exception as error:
            log_sync(
                "macro:" + task.removeprefix("macro_china_"),
                "failed",
                started,
                datetime.now(timezone.utc),
                0,
                str(error)[:200],
            )
            print(task, type(error).__name__, str(error)[:100], flush=True)
    sync_derived_macro()


def sync_derived_macro():
    """从年度基础序列计算名义 GDP 增速和中央财政债务/GDP。"""
    started = datetime.now(timezone.utc)
    try:
        with get_engine().begin() as connection:
            rows = connection.execute(
                select(
                    observation.c.code,
                    observation.c.period_end,
                    observation.c.period_label,
                    observation.c.value,
                    observation.c.fetched_at,
                ).where(
                    observation.c.code.in_(
                        ["gdp_annual", "central_debt_balance"]
                    )
                ).order_by(observation.c.period_end)
            ).mappings()
            source_points = {"gdp_annual": [], "central_debt_balance": []}
            for row in rows:
                source_points[row["code"]].append(dict(row))

            gdp_points = source_points["gdp_annual"]
            debt_points = {
                point["period_end"]: point
                for point in source_points["central_debt_balance"]
            }
            derived = {code: [] for code in DERIVED_SPECS}
            for previous, current in zip(gdp_points, gdp_points[1:]):
                if current["period_end"].year - previous["period_end"].year != 1:
                    continue
                if previous["value"]:
                    derived["gdp_nominal_yoy"].append(
                        {
                            "code": "gdp_nominal_yoy",
                            "period_end": current["period_end"],
                            "period_label": current["period_label"],
                            "value": (current["value"] / previous["value"] - 1) * 100,
                            "fetched_at": max(previous["fetched_at"], current["fetched_at"]),
                        }
                    )

                debt = debt_points.get(current["period_end"])
                if current["value"] and debt:
                    derived["central_debt_gdp"].append(
                        {
                            "code": "central_debt_gdp",
                            "period_end": current["period_end"],
                            "period_label": current["period_label"],
                            "value": debt["value"] / current["value"] * 100,
                            "fetched_at": max(debt["fetched_at"], current["fetched_at"]),
                        }
                    )

            for code, (name, unit, frequency, source_api) in DERIVED_SPECS.items():
                statement = insert(indicator).values(
                    code=code,
                    name=name,
                    unit=unit,
                    frequency=frequency,
                    source_api=source_api,
                )
                connection.execute(
                    statement.on_conflict_do_update(
                        index_elements=["code"],
                        set_={
                            key: getattr(statement.excluded, key)
                            for key in ("name", "unit", "frequency", "source_api")
                        },
                    )
                )
                if derived[code]:
                    statement = insert(observation).values(derived[code])
                    connection.execute(
                        statement.on_conflict_do_update(
                            index_elements=["code", "period_end"],
                            set_={
                                key: getattr(statement.excluded, key)
                                for key in ("value", "period_label", "fetched_at")
                            },
                        )
                    )

        count = sum(len(points) for points in derived.values())
        log_sync("macro:derived", "success", started, datetime.now(timezone.utc), count, None)
        print("macro:derived", count, flush=True)
    except Exception as error:
        log_sync(
            "macro:derived",
            "failed",
            started,
            datetime.now(timezone.utc),
            0,
            str(error)[:200],
        )
        print("macro:derived", type(error).__name__, str(error)[:100], flush=True)
