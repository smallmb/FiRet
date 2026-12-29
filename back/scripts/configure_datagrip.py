"""为指定的本机 DataGrip 项目增加项目数据库连接，密码只保存在 pgpass。"""

import argparse
import os
from pathlib import Path
import shutil
import uuid
import xml.etree.ElementTree as ET

from dotenv import dotenv_values
from sqlalchemy.engine import make_url


def main() -> None:
    """保留原有数据源，为当前项目创建单独的 PostgreSQL 连接。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, help="DataGrip 项目目录")
    arguments = parser.parse_args()
    project = Path(arguments.project).resolve()
    config_dir = project / ".idea"
    shared = config_dir / "dataSources.xml"
    local = config_dir / "dataSources.local.xml"
    if not shared.exists() or not local.exists():
        raise RuntimeError("指定目录不是已有的 DataGrip 项目")
    url = make_url(dotenv_values(Path(__file__).resolve().parents[1] / ".env")["DATABASE_URL"])
    if url.host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("该工具只配置本机数据库")

    def escape(value: str) -> str:
        """按 PostgreSQL 密码文件规则转义字段。"""
        return value.replace("\\", "\\\\").replace(":", "\\:")

    passfile = Path(os.environ["APPDATA"]) / "postgresql" / "pgpass.conf"
    passfile.parent.mkdir(parents=True, exist_ok=True)
    prefix = ":".join(escape(str(value)) for value in (url.host, url.port or 5432, url.database, url.username)) + ":"
    lines = passfile.read_text(encoding="utf-8").splitlines() if passfile.exists() else []
    lines = [line for line in lines if not line.startswith(prefix)]
    lines.append(prefix + escape(url.password or ""))
    passfile.write_text("\n".join(lines) + "\n", encoding="utf-8")

    trees = [ET.parse(shared), ET.parse(local)]
    name = "FiReT_stock_analysis"
    component = trees[0].getroot().find("component")
    source = next((item for item in component.findall("data-source") if item.get("name") == name), None)
    identifier = source.get("uuid") if source is not None else str(uuid.uuid4())
    if source is None:
        source = ET.SubElement(component, "data-source", {"source": "LOCAL", "name": name, "uuid": identifier})

    def field(parent, tag, value):
        """更新单个设置，不触碰其他数据库连接。"""
        element = parent.find(tag)
        if element is None:
            element = ET.SubElement(parent, tag)
        element.text = value

    field(source, "driver-ref", "postgresql")
    field(source, "synchronize", "true")
    field(source, "jdbc-driver", "org.postgresql.Driver")
    # 客户端不再弹窗索取密码，JDBC 仍使用本机 pgpass 向服务器进行密码认证。
    field(source, "auth-provider", "no-auth")
    field(source, "jdbc-url", f"jdbc:postgresql://{url.host}:{url.port or 5432}/{url.database}?user={url.username}")
    field(source, "working-dir", "$ProjectFileDir$")
    local_component = trees[1].getroot().find("component")
    local_source = next((item for item in local_component.findall("data-source") if item.get("uuid") == identifier), None)
    if local_source is None:
        local_source = ET.SubElement(local_component, "data-source", {"name": name, "uuid": identifier})
    field(local_source, "user-name", url.username)
    mapping = local_source.find("schema-mapping")
    if mapping is not None:
        local_source.remove(mapping)
    scope = ET.SubElement(ET.SubElement(local_source, "schema-mapping"), "introspection-scope")
    database = ET.SubElement(scope, "node", {"kind": "database", "qname": url.database})
    ET.SubElement(database, "name", {"qname": "public"})
    for path, tree in zip((shared, local), trees):
        backup = path.with_suffix(path.suffix + ".before-firet.bak")
        if not backup.exists():
            shutil.copy2(path, backup)
        ET.indent(tree, space="  ")
        tree.write(path, encoding="UTF-8", xml_declaration=True)
    print(f"DataGrip connection prepared: {name}; {url.host}:{url.port or 5432}/{url.database}; user={url.username}; password not displayed")


if __name__ == "__main__":
    main()
