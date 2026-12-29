"""Calculate stored technical indicator snapshots for selected CN/HK stocks."""
import argparse
import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[3]/".env")
from app.modules.technical.service import evaluate
from app.platform.database import get_session_factory
from app.modules.instruments.instrument_model import InstrumentDimension
from sqlalchemy import select

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--symbols",default="SSE:600036,SZSE:002594,HKEX:00700,HKEX:00941")
    p.add_argument("--intervals",default="1D,1W,1M,1Y")
    p.add_argument("--adjust",default="none")
    p.add_argument("--limit",type=int,default=25)
    p.add_argument("--from-db",action="store_true",help="select stocks from database (bounded by --limit)")
    args=p.parse_args()
    if args.from_db:
        with get_session_factory()() as s:
            symbols=s.execute(select(InstrumentDimension.symbol).where(
                InstrumentDimension.instrument_type=="stock",InstrumentDimension.is_active.is_(True))
                .order_by(InstrumentDimension.symbol).limit(max(1,min(args.limit,2000)))).scalars().all()
    else:
        symbols=[x.strip().upper() for x in args.symbols.split(",") if x.strip()]
    for symbol in symbols:
        for interval in args.intervals.split(","):
            try:res=evaluate(symbol,interval.strip(),args.adjust)
            except Exception as exc:res={"symbol":symbol,"interval":interval,"error":type(exc).__name__+":"+str(exc)[:100]}
            print(json.dumps(res,ensure_ascii=False,default=str),flush=True)
if __name__=="__main__":main()
