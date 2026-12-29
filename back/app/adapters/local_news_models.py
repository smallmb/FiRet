"""兼容旧新闻模块的导入路径，所有模型调用都走远程 API。"""
from .news_model_config import load_config
from .news_models import NewsAPI


def __getattr__(name):
    """旧入口按需读取当前模型名称，避免继续显示环境变量中的旧值。"""
    if name == "READER":
        return load_config().model
    if name == "ENCODER":
        return load_config().embedding_model
    raise AttributeError(name)


def encode(texts):
    """兼容旧的批量编码调用。"""
    return NewsAPI().encode(texts)


def interpret(prompt, labels):
    """兼容旧的事件解读调用。"""
    return NewsAPI().interpret(prompt, labels)
