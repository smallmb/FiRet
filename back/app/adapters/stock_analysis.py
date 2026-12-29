"""读取 Stock Analysis 公开证券表格，仅解析可见的员工和评级记录。"""

from datetime import date
import re

from bs4 import BeautifulSoup
import httpx

EXCHANGES = {"HKEX": "HKG", "SSE": "SHA", "SZSE": "SHE"}
MONTHS = {name: n for n, name in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), start=1
)}
LABELS = {"Strong Buy": "强烈买入", "Buy": "买入", "Hold": "持有",
          "Sell": "卖出", "Strong Sell": "强烈卖出"}


def _tables(symbol, section):
    exchange, code = symbol.split(":")
    market = EXCHANGES[exchange]
    ticker = str(int(code)).zfill(4) if market == "HKG" else code
    url = f"https://stockanalysis.com/quote/{market.lower()}/{ticker}/{section}/"
    response = httpx.get(url, timeout=8)
    if response.status_code == 404:
        return url, []
    response.raise_for_status()
    page = BeautifulSoup(response.content, "html.parser")
    if not page.title or f"({market}:{ticker})" not in page.title.get_text():
        raise ValueError("来源页面的证券身份不匹配")
    tables = []
    for table in page.select("main table"):
        rows = [[cell.get_text(" ", strip=True) for cell in row.select("th,td")]
                for row in table.select("tr")]
        if rows and rows[0]:
            tables.append(rows)
    return url, tables


def employee_history(symbol):
    """只读取日期和人数，跳过未提供的单元格，不依赖来源的同比算法。"""
    url, tables = _tables(symbol, "employees")
    records = []
    for rows in tables:
        if rows[0][:2] != ["Date", "Employees"]:
            continue
        for row in rows[1:]:
            if len(row) < 2 or not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)", row[1]):
                continue
            try:
                month, day, year = row[0].replace(",", "").split()
                period = date(int(year), MONTHS[month], int(day))
            except (ValueError, KeyError):
                continue
            count = int(row[1].replace(",", ""))
            if count > 0:
                records.append((period, count))
        break
    return url, records


def monthly_ratings(symbol):
    """核对每个月五档票数总和，缺档、损坏或受限的月份不参与汇总。"""
    url, tables = _tables(symbol, "forecast")
    months = []
    for table in tables:
        if table[0][0] != "Rating":
            continue
        values = {row[0]: row for row in table[1:] if row}
        for column, label in enumerate(table[0][1:], start=1):
            match = re.fullmatch(r"([A-Z][a-z]{2}) ['’](\d{2})", label)
            if not match:
                continue
            try:
                first = date(2000 + int(match[2]), MONTHS[match[1]], 1)
                counts = {cn: int(values[key][column]) for key, cn in LABELS.items()}
                total = int(values["Total"][column])
            except (ValueError, IndexError, KeyError):
                continue
            if total > 0 and min(counts.values()) >= 0 and sum(counts.values()) == total:
                months.append({"month": first.isoformat()[:7], "counts": counts, "total": total})
        break
    return url, months
