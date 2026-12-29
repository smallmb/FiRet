"""Architecture regression checks, not mechanical module layout rules."""
import ast,unittest,importlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"app"
COMPAT={"platform/queue_worker.py","platform/roles.py","platform/monitoring.py"}
def imports(path):
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(n,ast.ImportFrom) and n.level==0 and n.module:
            yield n.lineno,n.module
        if isinstance(n,ast.Import):
            for a in n.names:yield n.lineno,a.name

class ArchitectureTests(unittest.TestCase):
    def test_no_reverse_http_dependencies(self):
        failures=[]
        for layer in ("modules","platform","adapters"):
            for p in (ROOT/layer).rglob("*.py"):
                if p.relative_to(ROOT).as_posix() in COMPAT:continue
                for line,name in imports(p):
                    if name.startswith(("app.entrypoints","app.api")) or name=="market_data":
                        failures.append((str(p.relative_to(ROOT)),line,name))
        self.assertEqual(failures,[])
    def test_adapters_do_not_own_database_writes(self):
        failures=[]
        for p in (ROOT/"adapters").rglob("*.py"):
            for line,name in imports(p):
                if name.startswith(("sqlalchemy","app.models","app.repositories","app.platform.database")) or (name.startswith("app.modules.") and any(x in name for x in ("repository","models","ingestion"))):
                    failures.append((str(p.relative_to(ROOT)),line,name))
        self.assertEqual(failures,[])
    def test_platform_no_business_dependencies(self):
        failures=[]
        for p in (ROOT/"platform").rglob("*.py"):
            if p.relative_to(ROOT).as_posix() in COMPAT:continue
            for line,name in imports(p):
                if name.startswith(("app.modules","app.adapters","app.collectors","app.models")):
                    failures.append((str(p.relative_to(ROOT)),line,name))
        self.assertEqual(failures,[])
    def test_legacy_imports_resolve_to_single_implementation(self):
        for old,new in (
          ("app.core.database","app.platform.database"),
          ("app.api.market_routes","app.entrypoints.api.market_routes"),
          ("app.collectors.news.collector","app.modules.news.collector"),
          ("app.integrations.fuyao.client","app.adapters.fuyao.client"),
          ("app.repositories.delayed_snapshot_repository","app.modules.quotes.delayed_snapshot_repository")):
            self.assertIs(importlib.import_module(old),importlib.import_module(new))
        from app.models.analytics_layers import NewsArticle
        from app.modules.news.models import NewsArticle as owner
        self.assertIs(NewsArticle,owner)
