"""Persist normalized annual financial metrics with source provenance."""
from datetime import datetime,timezone
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from app.modules.fundamentals.models import FinancialReport,FinancialMetricValue

def insert_annual_metrics(c,symbol,records,*,source):
    iid=c.scalar(text("SELECT instrument_id FROM dim_instrument WHERE symbol=:s AND instrument_type='stock'"),{"s":symbol})
    if iid is None:return 0,0
    n=valid=0
    for day,disclosed,vals in records:
        valid+=1
        st=insert(FinancialReport).values(instrument_id=iid,report_period=day,report_type="annual",statement_scope="consolidated",disclosure_date=disclosed,currency="CNY",revision_no=1,source=source,fetched_at=datetime.now(timezone.utc))
        rid=c.execute(st.on_conflict_do_nothing(index_elements=["instrument_id","report_period","report_type","statement_scope","source","revision_no"]).returning(FinancialReport.report_id)).scalar()
        if rid is None:rid=c.scalar(text("""SELECT report_id FROM fact_financial_report WHERE instrument_id=:i AND report_period=:d AND report_type='annual' AND statement_scope='consolidated' AND source=:source AND revision_no=1"""),dict(i=iid,d=day,source=source))
        defs=dict(c.execute(text("SELECT metric_code,default_unit FROM dim_financial_metric WHERE metric_code=ANY(:codes)"),{"codes":list(vals)}).all())
        for code,(amount,label) in vals.items():
            if code not in defs:continue
            st=insert(FinancialMetricValue).values(report_id=rid,metric_code=code,metric_value=amount,reported_unit=defs[code],reported_currency="CNY",segment_code="consolidated",source_label=label,fetched_at=datetime.now(timezone.utc))
            n+=len(c.execute(st.on_conflict_do_nothing(index_elements=["report_id","metric_code","segment_code"]).returning(FinancialMetricValue.metric_value_id)).all())
    return n,valid
