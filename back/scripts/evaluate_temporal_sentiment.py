"""按事件去重及发布时间验证个股情绪规则及可选的远程 API。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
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
from app.modules.instruments.instrument_model import InstrumentDimension as I
from app.modules.news.event_agent import read_direction
from app.modules.news.event_review import review_evidence
from app.modules.news.models import NewsArticle as A
from app.modules.news.sentiment_evaluation import LABELS, score, deduplicate_cases, same_report
from app.modules.news.stock_events import extract, similar
from app.modules.news.stock_sentiment import linked_articles
from app.platform.database import get_session_factory


def recall(session, stock_id, sample, excluded, labels_by_company):
    """以事件发布时间为检索截止，排除评估事件及其近似转载。"""
    cutoff = sample["published"]
    stmt = (linked_articles(stock_id, cutoff).where(A.published_at < cutoff, A.article_id.not_in(excluded))
            .order_by(A.published_at.desc(), A.article_id.desc()).limit(160))
    recent = []
    for row in session.execute(stmt).mappings():
        entry = dict(row, published=row["published_at"], symbol=sample["symbol"], url=row["canonical_url"])
        if any(same_report(entry, held) for held in labels_by_company):
            continue
        if any(same_report(entry, other) for other in recent):
            continue
        recent.append(entry)
        if len(recent) >= 24:
            break
    return recent


def predict(case, history, adapter):
    """分别计数推理错误、无效引用和模型主动拒判。"""
    try:
        result = read_direction(case["name"], case["title"], history, adapter)
    except ModelUnavailable:
        return "待核实", "推理失败"
    if result is None:
        return "待核实", "引用核验失败"
    return result["interpretation"], "有效"


def _is_self_contained(samples) -> bool:
    required = ("name", "title", "source", "published", "url")
    return bool(samples) and all(all(field in sample and sample[field] is not None for field in required) for sample in samples)


def evaluate(samples, split_at, adapter, *, structured=False, offline=False):
    """保留证据快照和逐案预测，保证报告可复核；支持离线快照零数据库复现。"""
    case_data = []
    stock_ids = {}
    seen = set()
    now = datetime.now(timezone.utc)
    use_offline = offline or (_is_self_contained(samples) and (adapter is None or structured))
    if use_offline:
        if not _is_self_contained(samples):
            raise ValueError("离线模式要求样本文件包含 name/title/source/published/url 字段")
        for sample in samples:
            symbol, aid = sample["symbol"], sample["article_id"]
            key = symbol, aid
            if key in seen or sample["label"] not in LABELS or not sample["event_group"]:
                raise ValueError(f"样本标识或标签无效：{key}")
            seen.add(key)
            if sha256(str(sample["title"]).encode()).hexdigest() != sample["title_sha256"]:
                raise ValueError(f"标题哈希变更：{key}")
            published = sample["published"]
            if isinstance(published, str):
                published = datetime.fromisoformat(published)
            case_data.append(dict(sample, published=published))
    else:
        factory = get_session_factory()
        with factory() as session:
            for sample in samples:
                symbol, aid = sample["symbol"], sample["article_id"]
                key = symbol, aid
                if key in seen or sample["label"] not in LABELS or not sample["event_group"]:
                    raise ValueError(f"样本标识或标签无效：{key}")
                seen.add(key)
                stock = session.scalars(select(I).where(I.symbol == symbol, I.instrument_type == "stock")).one()
                row = session.execute(linked_articles(stock.instrument_id, now).where(A.article_id == aid)).mappings().one()
                if sha256(row["title"].encode()).hexdigest() != sample["title_sha256"]:
                    raise ValueError(f"标题哈希变更：{key}")
                stock_ids[symbol] = stock.instrument_id
                case_data.append(dict(sample, name=stock.name, title=row["title"], source=row["source_name"],
                                      published=row["published_at"], url=row["canonical_url"]))
    cases = deduplicate_cases(case_data)
    ids = {sample["article_id"] for sample in case_data}
    for index, case in enumerate(cases, 1):
        case["split"] = "dev" if case["published"] < split_at else "test"
        input_row = dict(case, summary=None, published_at=case["published"],
                         canonical_url=case["url"], source_name=case["source"])
        rule = extract(input_row, case["name"])
        case["rules"] = rule["label"] if rule and rule["label"] in LABELS else "待核实"
        if adapter is None or structured:
            continue
        if use_offline:
            prior = []
        else:
            with factory() as session:
                prior = recall(session, stock_ids[case["symbol"]], case, ids,
                               [known for known in case_data if known["name"] == case["name"]])
        matches = []
        if prior and adapter.encoder:
            vectors = adapter.encode([case["title"], *(item["title"] for item in prior)])
            similarities = vectors[1:] @ vectors[0]
            ranked = sorted(zip(similarities, prior), key=lambda item: -item[0])
            matches = [dict(article_id=row["article_id"], title=row["title"], published=row["published"],
                            similarity=round(float(sim), 4)) for sim, row in ranked[:3] if sim >= .78]
        elif prior:
            # 标题评估只比较已通过去重的同股标题，复用线上文本检索。
            target = dict(case, evidence=case["title"], kind="标题")
            pool = [dict(row, evidence=row["title"], kind="标题") for row in prior]
            matches = [dict(article_id=row["article_id"], title=row["title"], published=row["published"],
                            similarity=row["similarity"] / 100) for row in similar(target, pool, case["name"])]
        case["history"] = matches
        case["api"], case["api_status"] = predict(case, [], adapter)
        if matches:
            case["api_history"], case["api_history_status"] = predict(case, [row["title"][:100] for row in matches], adapter)
        else:
            case["api_history"] = case["api"]
            case["api_history_status"] = case["api_status"]
        print(f"已评估 {index}/{len(cases)} {case['split']} {case['symbol']} 历史 {len(matches)}", flush=True)
    if structured and adapter is not None:
        # 只发送公司名与新闻标题。模型看不到人工标签、开发集划分、历史回报或规则方向。
        def review(case):
            return review_evidence(case["name"], dict(label=case["rules"], evidence=case["title"]), adapter)

        with ThreadPoolExecutor(max_workers=3) as pool:
            for index, (case, result) in enumerate(zip(cases, pool.map(review, cases)), 1):
                case["review"] = result
                case["model"] = result.get("interpretation", "待核实")
                case["assessment"] = result["assessment"]
                print(f"已核验 {index}/{len(cases)} {case['split']} {result['review_status']}", flush=True)
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_snapshot = ROOT / "tests/data/firet_sentiment_v2_snapshot.json"
    default_manifest = default_snapshot if default_snapshot.exists() else ROOT / "tests/data/firet_sentiment_v2.json"
    parser.add_argument("--samples", type=Path, default=default_manifest)
    parser.add_argument("--split-at", default="2026-12-08T00:00:00+08:00")
    parser.add_argument("--offline", action="store_true", help="使用内嵌快照字段离线复现，无需连接数据库")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--api", "--qwen", action="store_true", help="复跑旧版有无历史对照，可能产生费用")
    mode.add_argument("--structured", action="store_true", help="使用当前结构化事件核验，可能产生费用")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    split_at = datetime.fromisoformat(args.split_at)
    if split_at.utcoffset() is None:
        parser.error("--split-at 需要时区")
    load_dotenv(ROOT/".env")
    manifest = args.samples.read_bytes()
    samples = json.loads(manifest)
    try:
        adapter = NewsAPI() if args.api or args.structured else None
        cases = evaluate(samples, split_at, adapter, structured=args.structured, offline=args.offline)
    except ModelUnavailable as exc:
        parser.error(str(exc))
    methods = ["rules"] + (["api", "api_history"] if args.api else [])
    if args.structured:
        methods.extend(["model", "assessment"])
    groups = {name:[case for case in cases if case["split"] == name] for name in ("dev", "test")}
    if not all(groups.values()):
        parser.error("时间切分后开发集或测试集为空")
    if args.api:
        groups["test_retrieved"] = [case for case in groups["test"] if case["history"]]
    metrics = {
        name: {method:score([case["label"] for case in group], [case[method] for case in group])
               for method in methods}
        for name, group in groups.items() if group
    }
    result = dict(manifest_sha256=sha256(manifest).hexdigest(), api_model=adapter.reader if adapter else None,
                  embedding_model=adapter.encoder if adapter else None, input_count=len(samples),
                  dedup_count=len(cases), split_at=split_at, cases=cases, metrics=metrics)
    args.output.write_text(json.dumps(result, default=lambda d:d.isoformat(), ensure_ascii=False, indent=2)+"\n",
                           encoding="utf-8")


if __name__ == "__main__":
    main()
