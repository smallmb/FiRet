"""固定版本中文 FinBERT 的单句推理，内存映射权重避免重复分配。"""
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits
from tokenizers import BertWordPieceTokenizer

ROOT = Path(os.getenv("FIRET_FINBERT_DIR") or Path(os.getenv("LOCALAPPDATA", "~")).expanduser() / "FiReT/finbert-tone-chinese")
DIGEST = "0c25b105902f90d1e039d511944af4f49d1490f6698e701f2704a714ca74e66b"


@lru_cache(maxsize=1)
def _load():
    """仅加载核验过的固定浮点权重，不执行外部模型代码。"""
    path = ROOT / "model.safetensors"
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != DIGEST:
            raise ValueError("中文金融模型校验失败")
        f.seek(0)
        size = int.from_bytes(f.read(8), "little")
        header = json.loads(f.read(size))
    raw = np.memmap(path, dtype="uint8", mode="r")
    weights = {key: np.ndarray(info["shape"], dtype="<f4", buffer=raw,
                               offset=8+size+info["data_offsets"][0])
               for key, info in header.items() if key != "__metadata__"}
    tokenizer = BertWordPieceTokenizer(str(ROOT / "vocab.txt"), lowercase=True)
    tokenizer.enable_truncation(max_length=128)
    return tokenizer, weights


def _softmax(x):
    exp = np.exp(x - x.max(axis=-1, keepdims=True))
    return exp / exp.sum(axis=-1, keepdims=True)


@lru_cache(maxsize=2048)
def infer(text):
    """按固定的十二层、十二头结构计算分类及中间层句向量。"""
    tokenizer, w = _load()

    def linear(x, key):
        return x @ w[key+".weight"].T + w[key+".bias"]

    def norm(x, key):
        centered = x - x.mean(axis=-1, keepdims=True)
        scaled = centered / np.sqrt((centered**2).mean(axis=-1, keepdims=True) + 1e-12)
        return scaled * w[key+".weight"] + w[key+".bias"]

    ids = tokenizer.encode(text).ids
    prefix = "bert.embeddings."
    x = norm(w[prefix+"word_embeddings.weight"][ids] + w[prefix+"position_embeddings.weight"][:len(ids)]
             + w[prefix+"token_type_embeddings.weight"][0], prefix+"LayerNorm")
    for layer in range(12):
        key = f"bert.encoder.layer.{layer}."
        q, k, v = [linear(x, key+"attention.self."+name).reshape(len(ids), 12, 64).transpose(1, 0, 2)
                   for name in ("query", "key", "value")]
        attention = _softmax(q @ k.transpose(0, 2, 1) / 8) @ v
        context = attention.transpose(1, 0, 2).reshape(len(ids), 768)
        x = norm(x + linear(context, key+"attention.output.dense"), key+"attention.output.LayerNorm")
        z = linear(x, key+"intermediate.dense")
        # 使用双曲正切近似高斯误差线性单元。
        z = .5*z*(1+np.tanh(.79788456*(z+.044715*z*z*z)))
        x = norm(x + linear(z, key+"output.dense"), key+"output.LayerNorm")
        if layer == 7:
            vector = x[1:-1].mean(axis=0) if len(ids) > 2 else x[0]
    logits = linear(np.tanh(linear(x[0], "bert.pooler.dense")), "classifier")
    return _softmax(logits), vector / max(float(np.linalg.norm(vector)), 1e-8)


def encode_finance(texts):
    """批量返回方向及向量。模型标签顺序取自对应版本的配置。"""
    with threadpool_limits(limits=2, user_api="blas"):
        predictions = [infer(text) for text in texts]
    probs = predictions[0][0]
    label = ("中性", "正面", "负面")[int(probs.argmax())]
    return label, np.stack([v for _, v in predictions])
