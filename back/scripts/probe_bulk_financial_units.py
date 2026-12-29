import akshare as ak,json
a=ak.stock_lrb_em(date="20260930")
b=ak.stock_xjll_em(date="20260930")
for name,df in [("income",a),("cashflow",b)]:
 print("FIELDS",name,list(df.columns),flush=True)
 print("SAMPLES",name,df[df["股票代码"].astype(str).isin(("600036","601398","000001","300750"))].head(5).to_json(orient="records",force_ascii=False,date_format="iso"),flush=True)
