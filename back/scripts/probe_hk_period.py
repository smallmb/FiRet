import akshare as a
try:
 d=a.stock_financial_hk_analysis_indicator_em(symbol="00700",indicator="报告期")
 print("SHAPE",len(d),list(d.columns)[:60],flush=True)
 print("SAMPLES",d.head(5)[[c for c in ("REPORT_DATE","CURRENCY","OPERATE_INCOME","BASIC_EPS","HOLDER_PROFIT","REPORT_TYPE") if c in d.columns]].to_json(orient="records",force_ascii=False,date_format="iso"),flush=True)
except Exception as e:print("ERROR",repr(e),flush=True)
