"""Approved RSSHub route inventory."""
FEEDS={
    "cls_telegraph":("财联社快讯","/cls/telegraph","BOTH"),
    "cls_hk":("财联社港股快讯","/cls/telegraph/hk","HK"),
    "cls_company":("财联社公司公告","/cls/telegraph/announcement","CN"),
    "wallstreetcn_live":("华尔街见闻快讯","/wallstreetcn/live","BOTH"),
    "wallstreetcn_a":("华尔街见闻A股","/wallstreetcn/live/a-stock","CN"),
    "wallstreetcn_hk":("华尔街见闻港股","/wallstreetcn/live/hk-stock","HK"),
    "gelonghui_live":("格隆汇快讯","/gelonghui/live","BOTH"),
    "gelonghui_stock":("格隆汇股票文章","/gelonghui/home/stock","BOTH"),
}


# Independent sources retain their real publisher and canonical article URL.
DIRECT_FEEDS = {
    "eastmoney_live": ("东方财富快讯", "stock_info_global_em", "BOTH", "https://kuaixun.eastmoney.com/7_24.html"),
    "futu_live": ("富途快讯", "stock_info_global_futu", "BOTH", "https://news.futunn.com/main/live"),
    "ths_live": ("同花顺快讯", "stock_info_global_ths", "BOTH", "https://news.10jqka.com.cn/realtimenews.html"),
}
