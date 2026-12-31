"""通过真实新闻快照复跑标题级情绪试评估。"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from sqlalchemy import select

from app.adapters.news_models import ModelUnavailable, NewsAPI
from app.modules.news.event_agent import read_direction
from app.modules.instruments.instrument_model import InstrumentDimension as I
from app.modules.news.models import NewsArticle as A
from app.modules.news.sentiment_evaluation import LABELS, score
from app.modules.news.stock_events import extract
from app.modules.news.stock_sentiment import linked_articles
from app.platform.database import get_session_factory


def main():
    """按固定样本读库，遇到样本变更时停止，避免静默改变分母。"""
    parser = argparse.ArgumentParser(description=__doc__)
    default_snapshot = ROOT / "tests/data/firet_sentiment_pilot_snapshot.json"
    default_manifest = default_snapshot if default_snapshot.exists() else ROOT / "tests/data/firet_sentiment_pilot.json"
    parser.add_argument("--samples", type=Path, default=default_manifest)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--offline", action="store_true", help="使用内嵌快照字段离线复现，无需连接数据库")
    parser.add_argument("--api", action="store_true", help="通过远程 API 评估，可能产生费用")
    args = parser.parse_args()
    load_dotenv(ROOT/".env")
    try:
        adapter = NewsAPI() if args.api else None
    except ModelUnavailable as exc:
        parser.error(str(exc))
    manifest = args.samples.read_bytes()
    samples = json.loads(manifest)
    cases = []
    now = datetime.now(timezone.utc)
    seen = set()
    self_contained = bool(samples) and all(
        all(k in sample and sample[k] is not None for k in ("name", "title", "url", "published_at"))
        for sample in samples
    )
    if args.offline or self_contained:
        if not self_contained:
            parser.error("离线模式要求样本文件包含 name/title/url/published_at 字段")
        for sample in samples:
            symbol, aid, label = sample["symbol"], sample["article_id"], sample["label"]
            if label not in LABELS or (symbol, aid) in seen:
                raise ValueError(f"样本标签无效或重复：{symbol}/{aid}")
            seen.add((symbol, aid))
            if sha256(str(sample["title"]).encode()).hexdigest() != sample["title_sha256"]:
                raise ValueError(f"新闻标题内容已变更：{symbol}/{aid}")
            row = {
                "article_id": aid,
                "title": sample["title"],
                "summary": None,
                "canonical_url": sample["url"],
                "source_name": sample.get("source") or "",
                "published_at": datetime.fromisoformat(str(sample["published_at"])),
            }
            event = extract(row, sample["name"])
            rule = event["label"] if event and event["label"] in LABELS else "待核实"
            cases.append(dict(sample, rules=rule))
    else:
        with get_session_factory()() as session:
            for sample in samples:
                symbol, aid, label = sample["symbol"], sample["article_id"], sample["label"]
                if label not in LABELS or (symbol, aid) in seen:
                    raise ValueError(f"样本标签无效或重复：{symbol}/{aid}")
                seen.add((symbol, aid))
                stock = session.execute(select(I).where(I.symbol == symbol, I.instrument_type == "stock")).scalar_one()
                stmt = linked_articles(stock.instrument_id, now).where(A.article_id == aid)
                row = dict(session.execute(stmt).mappings().one())
                if sha256(row["title"].encode()).hexdigest() != sample["title_sha256"]:
                    raise ValueError(f"新闻标题内容已变更：{symbol}/{aid}")
                # 试评估把同一真实标题交给两种方法，评估集中没有行情或历史收益标签。
                event = extract(dict(row, summary=None), stock.name)
                rule = event["label"] if event and event["label"] in LABELS else "待核实"
                cases.append(dict(sample, name=stock.name, title=row["title"], url=row["canonical_url"],
                                  published_at=row["published_at"].isoformat(), rules=rule))
    methods = ["rules"]
    if adapter:
        methods.extend(["api", "consensus"])
        for case in cases:
            try:
                answer = read_direction(case["name"], case["title"], [], adapter)
            except ModelUnavailable as exc:
                parser.error(str(exc))
            label = answer["interpretation"] if answer else "待核实"
            case.update(api=label, consensus=label if case["rules"] == label else "待核实")
    truth = [case["label"] for case in cases]
    result = dict(sample_sha256=sha256(manifest).hexdigest(), api_model=adapter.reader if adapter else None,
                  evaluated_at=now.isoformat(), protocol="title-pilot-v2", cases=cases,
                  metrics={key:score(truth, [case[key] for case in cases])
                           for key in methods})
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output+"\n", encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
