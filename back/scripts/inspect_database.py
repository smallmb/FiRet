"""输出本机数据库连接和表统计，隐藏密码，供 DataGrip 排查使用。"""

import json
from pathlib import Path
import sys

from dotenv import dotenv_values
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url


def main() -> None:
    """使用项目实际连接验证服务器，并列出 public 的表和行数。"""
    sys.stdout.reconfigure(encoding="utf-8")
    config = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    url = make_url(config["DATABASE_URL"])
    engine = create_engine(url)
    with engine.connect() as connection:
        identity = dict(connection.execute(text("select current_database() as database, current_user as username, inet_server_port() as port")).mappings().one())
        tables = inspect(connection).get_table_names(schema="public")
        counts = {table: connection.execute(text(f'SELECT count(*) FROM public."{table}"')).scalar_one() for table in tables}
    print(json.dumps({"connection": {"host": url.host, **identity, "password_configured": bool(url.password)}, "tables": counts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
