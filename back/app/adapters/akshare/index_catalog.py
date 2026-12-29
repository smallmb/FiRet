"""维护市场页需要展示的大陆和香港指数维度目录。"""

MAINLAND_INDEX_CATALOG = (
    {"symbol": "SSE:000001", "code": "000001", "market": "SSE", "name": "上证指数", "display_name": "上证综合指数", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SZSE:399001", "code": "399001", "market": "SZSE", "name": "深证成指", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SZSE:399106", "code": "399106", "market": "SZSE", "name": "深证综指", "display_name": "深证综合指数", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SSE:000852", "code": "000852", "market": "SSE", "name": "中证1000", "display_name": "中证1000指数", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SSE:000002", "code": "000002", "market": "SSE", "name": "Ａ股指数", "display_name": "上证A股指数", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SSE:000132", "code": "000132", "market": "SSE", "name": "上证100", "display_name": "上证100指数", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SSE:000300", "code": "000300", "market": "SSE", "name": "沪深300", "display_name": "沪深300指数", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SSE:000985", "code": "000985", "market": "SSE", "name": "中证全指", "category": "主要指数", "currency": "CNY"},
    {"symbol": "SSE:000044", "code": "000044", "market": "SSE", "name": "上证中盘指数", "category": "主要指数", "currency": "CNY"},
)

HK_INDEX_CATALOG = (
    {"symbol": "HKEX:HSI", "code": "HSI", "market": "HKEX", "name": "恒生指数", "category": "主要指数", "currency": "HKD"},
    {"symbol": "HKEX:HSTECH", "code": "HSTECH", "market": "HKEX", "name": "恒生科技指数", "category": "主要指数", "currency": "HKD"},
    {"symbol": "HKEX:HSCEI", "code": "HSCEI", "market": "HKEX", "name": "恒生中国企业指数", "category": "主要指数", "currency": "HKD"},
    {"symbol": "HKEX:HSC50", "code": "HSC50", "market": "HKEX", "name": "恒生中国50指数", "category": "主要指数", "currency": "HKD"},
    {"symbol": "HKEX:HSCI", "code": "HSCI", "market": "HKEX", "name": "恒生综合指数", "category": "主要指数", "currency": "HKD"},
    {"symbol": "HKEX:HSMI", "code": "HSMI", "market": "HKEX", "name": "恒生综合中型股指数", "category": "规模指数", "currency": "HKD"},
    {"symbol": "HKEX:HSSI", "code": "HSSI", "market": "HKEX", "name": "恒生综合小型股指数", "category": "规模指数", "currency": "HKD"},
    {"symbol": "HKEX:HSCIFN", "code": "HSCIFN", "market": "HKEX", "name": "恒生综合指数 · 金融", "category": "行业指数", "currency": "HKD"},
    {"symbol": "HKEX:HSCIEN", "code": "HSCIEN", "market": "HKEX", "name": "恒生综合指数 · 能源", "category": "行业指数", "currency": "HKD"},
    {"symbol": "HKEX:HSC", "code": "HSC", "market": "HKEX", "name": "恒生综合指数 · 工商业", "category": "行业指数", "currency": "HKD"},
    {"symbol": "HKEX:HSCICH", "code": "HSCICH", "market": "HKEX", "name": "恒生综合指数 · 医疗保健", "category": "行业指数", "currency": "HKD"},
)
