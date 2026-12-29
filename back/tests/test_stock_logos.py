"""核对批量返回的图标与本地文件，并保证缺图不影响证券列表。"""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.modules.instruments import logos


class StockLogoTests(unittest.TestCase):
    def setUp(self):
        # 隔离现有缓存和清单，测试不访问外部站点。
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.enterContext(patch.object(logos, "LOGO_DIRECTORY", self.root))
        self.enterContext(patch.object(logos, "LOGO_CACHE", self.root / "manifest.json"))

    def test_batch_matches_image_route_and_scans_once_per_exchange(self):
        for path in ("CN/SZSE/000901.svg", "HKEX/HKEX/00772.png"):
            target = self.root / path
            target.parent.mkdir(parents=True)
            target.write_bytes(b"logo")
        symbols = ["SZSE:000901", "SZSE:000901", "SZSE:001283", "HKEX:772", "HKEX:00772", "USD:1"]
        with patch.object(logos, "_cached_codes", wraps=logos._cached_codes) as scan:
            urls = logos.local_logo_urls(symbols)
            self.assertEqual(scan.call_count, 2)
        self.assertEqual(set(urls), {"SZSE:000901", "HKEX:772", "HKEX:00772"})
        self.assertEqual(urls["HKEX:772"], "/api/v1/market/logos/HKEX/HKEX/00772")
        for symbol, url in urls.items():
            self.assertEqual(logos.local_logo_url(symbol), url)
            self.assertIsNotNone(logos.local_logo_file(*url.split("/")[-3:]))

    def test_missing_and_incomplete_files_keep_original_quotes(self):
        directory = self.root / "CN" / "SZSE"
        directory.mkdir(parents=True)
        (directory / "000901.svg").mkdir()
        (directory / "001283.tmp").touch()
        rows = [{"symbol": "SZSE:000901"}, {"symbol": "SZSE:001283"}, {"symbol": "SSE:603993"}]
        self.assertEqual(logos.with_local_logos(rows), [{**row, "logo_url": None} for row in rows])
        self.assertTrue(all("logo_url" not in row for row in rows))
        # 文件预热完成后，下一次查询直接可见。
        (directory / "001283.svg").write_bytes(b"logo")
        self.assertEqual(logos.with_local_logos(rows)[1]["logo_url"], "/api/v1/market/logos/CN/SZSE/001283")
