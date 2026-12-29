"""Reuse verified company profile classifications, without inventing FactSet mappings."""
from sqlalchemy import text
from app.platform.database import get_engine

def sync_classification():
    with get_engine().begin() as c:
        c.execute(text("""
          INSERT INTO dim_industry_scheme
            (scheme_code,name,source,market_scope,locale,methodology,is_active)
          VALUES
            ('cninfo_profile','巨潮公司行业','巨潮资讯','CN','zh-CN',
             '上市公司资料中的行业字段；目录层级仅对唯一名称进行精确匹配',TRUE),
            ('hk_em_profile','港股公司行业','东方财富','HK','zh-HK',
             '东方财富公司资料中的行业字段',TRUE)
          ON CONFLICT (scheme_code) DO UPDATE SET
            name=excluded.name,
            source=excluded.source,
            market_scope=excluded.market_scope,
            locale=excluded.locale,
            methodology=excluded.methodology,
            is_active=excluded.is_active"""))
        base="""SELECT i.instrument_id, CASE WHEN i.market='HK' THEN 'hk_em_profile' ELSE 'cninfo_profile' END scheme_code,
                       trim(p.industry) name,p.source_api,p.fetched_at
                FROM dim_company_profile p JOIN dim_instrument i USING(instrument_id)
                WHERE i.market IN ('CN','HK') AND i.is_active AND nullif(trim(p.industry),'') IS NOT NULL
                  AND p.source_api IN ('AKShare:stock_profile_cninfo','AKShare:stock_hk_company_profile_em')"""
        c.execute(text("INSERT INTO dim_industry(scheme_code,name) SELECT DISTINCT scheme_code,name FROM ("+base+") p ON CONFLICT DO NOTHING"))
        n=c.execute(text("""INSERT INTO rel_instrument_industry(instrument_id,scheme_code,industry_id,observed_at,source_api)
              SELECT p.instrument_id,p.scheme_code,d.industry_id,p.fetched_at,p.source_api FROM ("""+base+""") p JOIN dim_industry d USING(scheme_code,name)
              ON CONFLICT(instrument_id,scheme_code) DO UPDATE SET industry_id=excluded.industry_id,observed_at=excluded.observed_at,source_api=excluded.source_api
              WHERE rel_instrument_industry.observed_at < excluded.observed_at""")).rowcount
        return n

def sync_cn_hierarchy():
    """Exact match to the official source directory; unresolved names remain flat."""
    from app.adapters.akshare.business import fetch
    from collections import defaultdict
    rows=fetch("stock_industry_category_cninfo",{"symbol":"证监会行业分类标准"},timeout=40)
    by_code={str(r["类目编码"]):r for r in rows if not r.get("终止日期")}
    by_name=defaultdict(list)
    for r in by_code.values():by_name[str(r["类目名称"]).strip()].append(r)
    n=0
    with get_engine().begin() as c:
        current=c.execute(text("SELECT industry_id,name FROM dim_industry WHERE scheme_code='cninfo_profile'")).all()
        for iid,name in current:
            matches=by_name.get(name,[])
            if len(matches)!=1:continue
            row=matches[0]
            path=[];seen=set()
            while str(row.get("父类编码")) in by_code and str(row["父类编码"]) not in seen:
                parent_code=str(row["父类编码"])
                if parent_code=="0":break
                seen.add(parent_code);row=by_code[parent_code];path.append(row)
            parent_id=None
            for parent in reversed(path):
                pname=str(parent["类目名称"]).strip()
                if not pname or pname==name:continue
                pid=c.execute(text("""INSERT INTO dim_industry(scheme_code,name,parent_id) VALUES('cninfo_profile',:name,:parent)
                  ON CONFLICT(scheme_code,name) DO UPDATE SET parent_id=excluded.parent_id
                  WHERE dim_industry.industry_id IS DISTINCT FROM excluded.parent_id
                  RETURNING industry_id"""),{"name":pname,"parent":parent_id}).scalar()
                if pid is None:continue
                parent_id=pid
            if parent_id and parent_id!=iid:
                c.execute(text("UPDATE dim_industry SET parent_id=:pid WHERE industry_id=:iid"),{"pid":parent_id,"iid":iid});n+=1
    return n
