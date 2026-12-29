"""Source-specific classification write policy: never conflate taxonomies."""
from sqlalchemy import text

def save_ths_industry(c,symbol,node,*,source_api):
    # THS classification is a separate scheme. Never equate it to FactSet.
    if node is None:return 0
    iid=c.scalar(text("SELECT instrument_id FROM dim_instrument WHERE symbol=:s AND instrument_type='stock'"),{"s":symbol})
    if iid is None:return 0
    c.execute(text("""INSERT INTO dim_industry_scheme(scheme_code,name,source,market_scope,locale,methodology,is_active)
       VALUES('fuyao_ths','同花顺行业','Fuyao','CN','zh-CN','同花顺行业指数归属，非FactSet分类',true) ON CONFLICT DO NOTHING"""))
    did=c.scalar(text("""INSERT INTO dim_industry(scheme_code,name,node_type,source_code)
       VALUES('fuyao_ths',:name,'industry',:code) ON CONFLICT(scheme_code,name) DO UPDATE SET name=excluded.name
       WHERE dim_industry.source_code=excluded.source_code RETURNING industry_id"""),dict(name=node["name"],code=node["thscode"]))
    if did is None:return 0
    c.execute(text("""INSERT INTO rel_instrument_industry(instrument_id,scheme_code,industry_id,observed_at,source_api,source_record_id,confidence)
       VALUES(:iid,'fuyao_ths',:did,now(),:api,:code,1)
       ON CONFLICT(instrument_id,scheme_code) DO UPDATE SET industry_id=excluded.industry_id,observed_at=excluded.observed_at,source_api=excluded.source_api,source_record_id=excluded.source_record_id
       """),dict(iid=iid,did=did,api=source_api,code=node["thscode"]))
    return 1
