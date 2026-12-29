"""按新时段冻结待标注样本，不使用模型预测或规则方向选取新闻。"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import select

from app.modules.instruments.instrument_model import InstrumentDimension as I
from app.modules.news.models import NewsArticle as A, NewsInstrumentRelation as R
from app.modules.news.sentiment_evaluation import same_report
from app.platform.database import get_session_factory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start = datetime.fromisoformat(args.start)
    now = datetime.now(timezone.utc)
    if start.tzinfo is None or start >= now:
        parser.error("需要带时区的过去日期")
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    query = (select(A.article_id, A.title, A.canonical_url.label("url"), I.name, I.symbol,
                    A.published_at.label("published")).select_from(R)
             .join(A, A.article_id == R.article_id).join(I, I.instrument_id == R.instrument_id)
             .where(I.instrument_type == "stock", A.published_at.between(start, now),
                    R.created_at <= now, A.fetched_at <= now)
             .order_by(A.published_at, A.article_id, I.symbol))
    with get_session_factory()() as session:
        rows = session.execute(query).mappings().all()
    # 同一文章只取一个明确提及的目标，按证券比较转载，随后按标题哈希打散。
    accepted, groups, ids, urls = [], {}, set(), set()
    for row in rows:
        if row["article_id"] in ids or row["url"] in urls or row["name"] not in row["title"]:
            continue
        earlier = groups.setdefault(row["symbol"], [])
        if any(same_report(row, old) for old in earlier):
            continue
        earlier.append(row)
        ids.add(row["article_id"])
        if row["url"]:
            urls.add(row["url"])
        accepted.append(dict(row, title_sha256=sha256(row["title"].encode()).hexdigest(),
                             event_group=str(row["article_id"]), label="", rationale=""))
    accepted.sort(key=lambda item: item["title_sha256"])
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(accepted[:1000], stream, ensure_ascii=False, indent=2, default=str)
    print(f"关联记录 {len(rows)}，候选 {len(accepted)}，冻结 {min(len(accepted), 1000)}")


if __name__ == "__main__":
    main()
