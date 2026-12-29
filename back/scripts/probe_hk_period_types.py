import akshare as a
x=a.stock_financial_hk_analysis_indicator_em(symbol="00700",indicator="报告期")
print(x[["REPORT_DATE","DATE_TYPE_CODE","START_DATE","FISCAL_YEAR","CURRENCY"]].to_json(orient="records",force_ascii=False,date_format="iso"),flush=True)
