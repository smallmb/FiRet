"""验证情绪评估离线快照的内容完整性、零数据库可复现性与指标一致性。"""

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

from app.modules.news.sentiment_evaluation import LABELS, score
from scripts.evaluate_temporal_sentiment import evaluate

DATA_DIR = Path(__file__).resolve().parent / "data"


def test_sentiment_v2_snapshot_is_self_contained_and_reproducible() -> None:
    snapshot_path = DATA_DIR / "firet_sentiment_v2_snapshot.json"
    samples = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert len(samples) == 57
    assert len({sample["symbol"] for sample in samples}) == 47

    for sample in samples:
        assert sample["label"] in LABELS
        assert sample["title"]
        assert sample["name"]
        assert sample["published"]
        assert sha256(sample["title"].encode()).hexdigest() == sample["title_sha256"]

    split_at = datetime.fromisoformat("2026-12-08T00:00:00+08:00")
    cases = evaluate(samples, split_at, adapter=None, offline=True)
    assert len(cases) == 55

    dev = [case for case in cases if case["split"] == "dev"]
    test = [case for case in cases if case["split"] == "test"]
    assert len(dev) == 28
    assert len(test) == 27

    dev_metrics = score([c["label"] for c in dev], [c["rules"] for c in dev])
    test_metrics = score([c["label"] for c in test], [c["rules"] for c in test])
    assert dev_metrics["accuracy"] == 1.0
    assert dev_metrics["macro_f1"] == 1.0
    assert test_metrics["accuracy"] >= 0.8
    assert test_metrics["covered_accuracy"] >= 0.8

    saved_report = json.loads((DATA_DIR / "sentiment_evaluation_report.json").read_text(encoding="utf-8"))
    assert saved_report["dedup_count"] == len(cases)
    assert saved_report["metrics"]["dev"]["rules"]["macro_f1"] == dev_metrics["macro_f1"]
    assert saved_report["metrics"]["test"]["rules"]["macro_f1"] == test_metrics["macro_f1"]
