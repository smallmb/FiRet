"""参考 TradingAgents 的代理分工和 Agent Skills 文件组织。"""
from pathlib import Path

import yaml

SKILL_DIR = Path(__file__).with_name("skills")

# 代理共享模型，工具范围按研究职责划分。
AGENTS = {
    "equity": {
        "name": "股票研究",
        "instructions": "研究公司业务、财报与新闻。核对报告期和来源，区分披露事实与推断。",
        "tools": ["company_financials", "news_events", "search_news", "search_company_news", "web_search", "read_webpage", "stock_quote", "price_history"],
    },
    "macro": {
        "name": "市场研究",
        "instructions": "研究市场指数及宏观事件。按数据日期解释变化，缺少日历或行业数据时说明。",
        "tools": ["market_snapshot", "stock_quote", "price_history", "news_events", "search_news", "web_search", "read_webpage"],
    },
    "quant": {
        "name": "量化研究",
        "instructions": "利用价格历史和技术指标描述趋势、动量与波动，注明周期和复权口径。",
        "tools": ["stock_quote", "price_history", "technical_indicators"],
    },
    "risk": {
        "name": "风险分析",
        "instructions": "检查交易假设、止损距离与波动风险。使用用户给出的仓位和价格，缺失时询问。",
        "tools": ["stock_quote", "price_history", "technical_indicators", "company_financials"],
    },
}


def load_skills() -> dict:
    """按需读取技能说明文件，正文只在选用技能时进入模型。"""
    result = {}
    for path in sorted(SKILL_DIR.glob("*/SKILL.md")):
        _, header, body = path.read_text(encoding="utf-8").split("---", 2)
        fields = yaml.safe_load(header)
        name = fields["name"]
        interface_path = path.parent / "agents" / "openai.yaml"
        interface = yaml.safe_load(interface_path.read_text(encoding="utf-8"))["interface"] if interface_path.exists() else {}
        result[name] = {
            "description": fields["description"],
            "agent": fields["metadata"]["agent"],
            "instructions": body.strip(),
            "display_name": interface.get("display_name", name),
            "default_prompt": interface.get("default_prompt", "").removeprefix(f"${name} "),
        }
    return result


def research_catalog(skill_id: str | None) -> dict:
    """向执行器提供技能目录，代理只获得各自声明的工具。"""
    skills = load_skills()
    return {"skills": skills, "agents": AGENTS, "selected": skill_id}
