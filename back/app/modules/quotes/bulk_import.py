"""Idempotent, checkpointed official daily K dump import, no secret URLs in logs."""
import argparse,hashlib,time,io
from pathlib import Path
from datetime import datetime,timezone
from dotenv import load_dotenv
from sqlalchemy import text
from app.platform.database import get_engine
from app.platform.collector_lock import collector_lock
from app.modules.quotes.trading_calendar import completed_daily_date
COLUMNS=["thscode","currency","interval","adjusted","date_ms","open_price","high_price","low_price","close_price","volume","turnover"]
BATCH=50000
SQL="""
WITH typed AS (
 SELECT CASE split_part(thscode,'.',2) WHEN 'SH' THEN 'SSE:' WHEN 'SZ' THEN 'SZSE:' WHEN 'BJ' THEN 'BSE:' END || split_part(thscode,'.',1) symbol,
 (to_timestamp(date_ms/1000.0) AT TIME ZONE 'Asia/Shanghai')::date trade_date,
 open_price,high_price,low_price,close_price,volume,turnover
 FROM fuyao_dump_stage
 WHERE thscode ~ '^[0-9]{6}[.](SH|SZ|BJ)$' AND currency='CNY' AND period='1d' AND adjusted='none'
 AND date_ms BETWEEN 631152000000 AND %(max_ms)s
 AND open_price>0 AND close_price>0 AND low_price>0
 AND high_price>=greatest(open_price,close_price) AND low_price<=least(open_price,close_price)
 AND high_price<1e12 AND volume>=0 AND volume<1e23 AND turnover>=0 AND turnover<1e23
), valid AS (
 SELECT DISTINCT ON (t.symbol,t.trade_date) t.* FROM typed t JOIN dim_a_stock a USING(symbol)
 WHERE t.trade_date<=%(end)s AND a.currency='CNY'
 ORDER BY t.symbol,t.trade_date
)
INSERT INTO fact_a_stock_daily_bar(symbol,trade_date,adjust_mode,open,high,low,close,volume,turnover,currency,provider,source_api,fetched_at,volume_unit)
SELECT symbol,trade_date,'none',open_price,high_price,low_price,close_price,volume,turnover,'CNY','Fuyao','market-dump:daily-k-10y',now(),'share'
FROM valid ON CONFLICT(symbol,trade_date,adjust_mode) DO NOTHING
"""
def run(path):
    import pyarrow.parquet as pq
    import pyarrow.csv as csv
    import pyarrow as pa
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    digest=h.hexdigest()[:24]
    category="fd:"+digest
    pf=pq.ParquetFile(path)
    missing=set(COLUMNS)-set(pf.schema_arrow.names)
    if missing:raise ValueError("unexpected schema: "+str(sorted(missing)))
    end=completed_daily_date("SSE:600519",datetime.now(timezone.utc))
    max_ms=int(datetime.now(timezone.utc).timestamp()*1000)
    engine=get_engine()
    with engine.connect() as c:
        done={int(r[0].split("=")[1]) for r in c.execute(text("select message from sync_log where category=:cat and status='success'"),{"cat":category}) if r[0] and r[0].startswith("batch=")}
    print("DUMP_ROWS",pf.metadata.num_rows,"RESUME_BATCHES",len(done),"CUTOFF",end,flush=True)
    db=engine.raw_connection()
    total=0;processed=0
    try:
        with db.cursor() as cur:
            cur.execute("""CREATE TEMP TABLE fuyao_dump_stage(thscode text,currency text,period text,adjusted text,date_ms bigint,open_price numeric,high_price numeric,low_price numeric,close_price numeric,volume numeric,turnover numeric) ON COMMIT DELETE ROWS""")
        db.commit()
        for idx,batch in enumerate(pf.iter_batches(batch_size=BATCH,columns=COLUMNS,use_threads=False)):
            if batch.schema.names!=COLUMNS:batch=batch.select(COLUMNS)
            if idx in done:continue
            started=datetime.now(timezone.utc)
            buf=pa.BufferOutputStream()
            csv.write_csv(batch,buf,write_options=csv.WriteOptions(include_header=False))
            with db.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout='5s'")
                cur.execute("SET LOCAL statement_timeout='90s'")
                with cur.copy("COPY fuyao_dump_stage FROM STDIN WITH (FORMAT CSV)") as copy:copy.write(buf.getvalue().to_pybytes())
                cur.execute(SQL,{"end":end,"max_ms":max_ms});n=cur.rowcount
                cur.execute("INSERT INTO sync_log(category,status,started_at,completed_at,row_count,message) VALUES(%s,'success',%s,now(),%s,%s)",(category,started,n,"batch="+str(idx)))
            db.commit();total+=n;processed+=batch.num_rows
            print("BATCH",idx,"ROWS",batch.num_rows,"NEW",n,"NEW_TOTAL",total,flush=True)
            time.sleep(0.5)
    except BaseException:
        db.rollback();raise
    finally:db.close()
    path.with_suffix(path.suffix+".complete").write_text(digest,encoding="utf-8")
    print("DUMP_COMPLETE",category,"PROCESSED_THIS_RUN",processed,"INSERTED_THIS_RUN",total,flush=True)

def main():
    load_dotenv(Path(__file__).resolve().parents[3]/".env")
    p=argparse.ArgumentParser();p.add_argument("path",type=Path);args=p.parse_args()
    with collector_lock(734120261121) as acquired:
        if not acquired:return 1
        run(args.path)
    return 0
if __name__=="__main__":raise SystemExit(main())
