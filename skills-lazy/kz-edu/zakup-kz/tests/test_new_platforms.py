"""Unit tests (mocked HTTP) and CLI dispatch tests for Tizilim, Mitwork, and ERG."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from platforms.erg import cli as erg_cli, client as erg_client  # noqa: E402
from platforms.mitwork import cli as mitwork_cli, client as mitwork_client  # noqa: E402
from platforms.tizilim import cli as tizilim_cli, client as tizilim_client  # noqa: E402
from zakup_core.errors import (  # noqa: E402
    NotFoundError,
    PartialSearchFailureError,
    PortalParseError,
)


def _create_sample_workspace(root: Path):
    (root / "keywords" / "groups").mkdir(parents=True)
    (root / "keywords" / "ktp.yaml").write_text(
        "id: ktp\n"
        "name: KTP Substations\n"
        "platforms:\n  - tizilim\n  - mitwork\n  - erg\n"
        "search_terms:\n  ru:\n    - КТП\n    - трансформатор\n"
        "filters:\n  min_budget: 1000000\n",
        encoding="utf-8",
    )
    (root / "keywords" / "groups" / "electrical.yaml").write_text(
        "id: electrical\n"
        "name: Electrical Group\n"
        "keyword_sets:\n  - ktp\n"
        "platforms:\n  - tizilim\n  - mitwork\n  - erg\n",
        encoding="utf-8",
    )


class TizilimTests(unittest.TestCase):
    SAMPLE_LOTS = {
        "data": [
            {
                "id": 9001,
                "number": 233956,
                "name_ru": "Поставка КТП 10/0,4 кВ 630 кВА",
                "name_kz": "КТП жеткізу",
                "code": "271141.100.000001",
                "quantity": "2.000",
                "amount": "15500000.00",
                "company_id": "050140001234",
                "customer": {"name_ru": 'ТОО "Казахмыс Смэлтинг"'},
                "type": {"name_ru": "Открытый конкурс"},
                "status": "Опубликован",
                "end_date": "2027-01-25 11:00:00+05",
            },
            {
                "id": 9002,
                "number": 233957,
                "name_ru": "Мелкий трансформатор тока",
                "code": "271142.000.000001",
                "amount": "250000.00",
                "status": "Опубликован",
                "end_date": "2027-01-20 11:00:00+05",
            },
        ],
        "meta": {"current_page": 1, "last_page": 1},
    }

    SAMPLE_TENDERS = {
        "data": [
            {
                "number": "2026.ОК-48660",
                "name_ru": "Поставка КТПН 10/0,4 кВ",
                "customer": {"name_ru": 'ТОО "Кызылкум"', "bin": "040140000111"},
                "lots_count": 1,
                "offers_count": 0,
                "amount": "15500000.00",
                "type": {"name_ru": "Открытый конкурс"},
                "status": {"name_ru": "Опубликован", "name_en": "Published"},
                "start_date": "2026-12-23 11:00:00+05",
                "end_date": "2027-01-25 11:00:00+05",
            }
        ],
        "meta": {"current_page": 1, "last_page": 1},
    }

    def test_search_url_defaults_and_flags(self):
        u1 = tizilim_client.search_url("КТП")
        self.assertIn("/api/public/lots?", u1)
        self.assertIn("status%5B%5D=PUBLISHED", u1)
        self.assertIn("search=", u1)

        u2 = tizilim_client.search_url("КТП", tenders=True, all_statuses=True)
        self.assertIn("/api/public/tenders?", u2)
        self.assertNotIn("status", u2)

    def test_parse_lots_and_tenders(self):
        lots, last_page = tizilim_client.parse_response(self.SAMPLE_LOTS, is_tender=False)
        self.assertEqual(last_page, 1)
        self.assertEqual(len(lots), 2)
        first = lots[0]
        self.assertEqual(first["id"], "9001")
        self.assertEqual(first["number"], "233956")
        self.assertEqual(first["enstru"], "271141.100.000001")
        self.assertEqual(first["customer"], 'ТОО "Казахмыс Смэлтинг"')
        self.assertEqual(first["customer_bin"], "050140001234")
        self.assertEqual(first["amount"], 15500000.0)
        self.assertEqual(first["status"], "Опубликован")
        self.assertEqual(first["deadline"], "2027-01-25T11:00:00+05:00")
        self.assertEqual(first["url"], "https://public.tizilim.gov.kz/ru/common/tender?search=233956")

        tenders, _ = tizilim_client.parse_response(self.SAMPLE_TENDERS, is_tender=True)
        self.assertEqual(tenders[0]["number"], "2026.ОК-48660")
        self.assertEqual(tenders[0]["customer_bin"], "040140000111")
        self.assertEqual(tenders[0]["status"], "Опубликован")

    def test_parse_invalid_payload_raises(self):
        with self.assertRaises(PortalParseError):
            tizilim_client.parse_response({"unexpected": True})

    def test_find_with_group_filters_and_price_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_sample_workspace(root)
            with mock.patch.object(tizilim_client, "fetch_json", return_value=self.SAMPLE_LOTS):
                out = io.StringIO()
                err = io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    rc = tizilim_cli.main([
                        "find", "--group", "electrical", "--workspace", str(root),
                        "--max-budget", "20000000", "--json",
                    ])
                self.assertEqual(rc, 0)
                rows = json.loads(out.getvalue())
                # 250k lot filtered out by min_budget: 1000000 from ktp.yaml
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["number"], "233956")
                self.assertEqual(rows[0]["matched_keywords"], ["КТП", "трансформатор"])

                # With --no-filters both lots pass
                out2 = io.StringIO()
                with redirect_stdout(out2), redirect_stderr(io.StringIO()):
                    rc2 = tizilim_cli.main([
                        "find", "--group", "electrical", "--workspace", str(root),
                        "--no-filters", "--json",
                    ])
                self.assertEqual(rc2, 0)
                self.assertEqual(len(json.loads(out2.getvalue())), 2)

    def test_brief_found_and_not_found(self):
        def fake_fetch(url):
            if "/tenders?" in url:
                return self.SAMPLE_TENDERS
            return self.SAMPLE_LOTS

        with mock.patch.object(tizilim_client, "fetch_json", side_effect=fake_fetch):
            out = io.StringIO()
            with redirect_stdout(out):
                tizilim_client.brief_item("2026.ОК-48660")
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["tender"]["number"], "2026.ОК-48660")
            self.assertEqual(len(payload["lots"]), 2)

        with mock.patch.object(tizilim_client, "fetch_json", return_value={"data": [], "meta": {"last_page": 1}}):
            with self.assertRaises(NotFoundError):
                tizilim_client.brief_item("9999999")

    def test_partial_failure_raises_exit_2(self):
        def flaky(url):
            if "%D0%9A%D0%A2%D0%9F" in url:
                return self.SAMPLE_LOTS
            raise TimeoutError("timed out")

        with mock.patch.object(tizilim_client, "fetch_json", side_effect=flaky):
            out = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                with self.assertRaises(PartialSearchFailureError):
                    tizilim_client.find_lots(["КТП", "КСО"], 10, None, False)
            self.assertEqual(len(json.loads(out.getvalue())), 2)

    def test_discover_saves_to_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_sample_workspace(root)
            ws = root / "tizilim"
            ws.mkdir()
            self.assertEqual(tizilim_client._safe_identifier("2026_OK_123"), "2026-OK-123")
            with mock.patch.object(tizilim_client, "fetch_json", return_value=self.SAMPLE_LOTS):
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(io.StringIO()):
                    rc = tizilim_cli.main([
                        "discover", "--workspace", str(ws), "--group", "electrical",
                    ])
                self.assertEqual(rc, 0)
                saved = list((ws / "1_selecting").glob("*"))
                self.assertEqual(len(saved), 1)
                self.assertTrue((saved[0] / "lot.json").is_file())


class MitworkTests(unittest.TestCase):
    SAMPLE_LIST_HTML = """
    <html><body>
    <table class="table table-striped table-bordered">
    <thead><tr><th>Номер</th><th>Наименование</th><th>Доп</th><th>Сумма</th><th>Заказчик</th><th>Статус</th></tr></thead>
    <tbody>
    <tr class="item" data-key="249114">
      <td>249114</td>
      <td><a href="https://eep.mitwork.kz/ru/publics/lot/249114">Комплектная трансформаторная подстанция КТПН 630 кВА</a> <span class="label label-default">27.11.41</span></td>
      <td>КТПН 10/0,4 кВ с силовым трансформатором</td>
      <td>16 475 000,00\xa0KZT</td>
      <td><a href="/ru/publics/subject/30533" title="АО &quot;ЗКМК&quot;">030440000059</a></td>
      <td>Опубликован</td>
    </tr>
    <tr class="item" data-key="249115">
      <td>249115</td>
      <td><a href="https://eep.mitwork.kz/ru/publics/lot/249115">Кабель силовой</a> <span class="label label-default">27.32.13</span></td>
      <td>ВВГнг</td>
      <td>500 000,00\xa0KZT</td>
      <td><a href="/ru/publics/subject/30534" title="ТОО Тест">110140000123</a></td>
      <td>Опубликован</td>
    </tr>
    </tbody></table>
    <ul class="pagination"><li><a href="/ru/publics/lots?page=1">1</a></li><li><a href="/ru/publics/lots?page=2">2</a></li></ul>
    </body></html>
    """

    SAMPLE_DETAIL_HTML = """
    <html><body>
    <table id="w0" class="table table-striped table-bordered detail-view">
      <tr><th>Наименование на русском языке</th><td>Комплектная трансформаторная подстанция КТПН 630 кВА</td></tr>
      <tr><th>Код КТРУ</th><td>27.11.41</td></tr>
      <tr><th>Описание на русском языке</th><td>КТПН 10/0,4 кВ наружной установки</td></tr>
      <tr><th>Срок поставки на русском языке</th><td>30 календарных дней</td></tr>
      <tr><th>Расчет полной стоимости</th><td><h4>16 475 000,00\xa0KZT x 1 Шт = 16 475 000,00\xa0KZT</h4></td></tr>
      <tr><th>Заказчик</th><td><a href="/ru/publics/subject/30533">АО "ЗКМК"</a></td></tr>
    </table>
    <table class="table table-striped table-bordered">
      <thead><tr><th>Страна</th><th>Место поставки</th><th>Количество</th></tr></thead>
      <tbody><tr><td>Казахстан</td><td>г. Уральск</td><td>1.000</td></tr></tbody>
    </table>
    <table id="w3" class="table table-striped table-bordered detail-view">
      <tr><th>Дата начала приема заявок</th><td>2026-12-20 09:00:00</td></tr>
      <tr><th>Дата окончания приема заявок</th><td>2026-12-30 18:00:00 <span class="label label-info">через 7 дней</span></td></tr>
      <tr><th>Способ закупки</th><td>Открытый тендер</td></tr>
      <tr><th>Статус</th><td>Опубликовано</td></tr>
    </table>
    <table class="table table-striped table-bordered">
      <thead><tr><th>Категория документа</th><th>Наименование документа</th><th>Размер</th><th>Хэш</th><th>&nbsp;</th></tr></thead>
      <tbody><tr><td>Технические спецификации</td><td>spec_ktpn.pdf</td><td>120 КБ</td><td><code>abc123</code></td>
      <td><a href="https://eep.mitwork.kz/ru/files/download/abc123/?buyId=777">Скачать</a></td></tr></tbody>
    </table>
    </body></html>
    """

    def test_search_url(self):
        u = mitwork_client.search_url("КТП")
        self.assertIn("https://eep.mitwork.kz/ru/publics/lots?", u)
        self.assertIn("filter%5Bsearch%5D=", u)
        self.assertIn("filter%5Blot_status%5D=5", u)

    def test_parse_listing_html(self):
        items, max_page = mitwork_client.parse_listing_html(self.SAMPLE_LIST_HTML)
        self.assertEqual(max_page, 2)
        self.assertEqual(len(items), 2)
        first = items[0]
        self.assertEqual(first["id"], "249114")
        self.assertEqual(first["title"], "Комплектная трансформаторная подстанция КТПН 630 кВА")
        self.assertEqual(first["enstru"], "27.11.41")
        self.assertEqual(first["customer"], 'АО "ЗКМК"')
        self.assertEqual(first["customer_bin"], "030440000059")
        self.assertEqual(first["amount"], 16475000.0)
        self.assertEqual(first["status"], "Опубликован")
        self.assertEqual(first["url"], "https://eep.mitwork.kz/ru/publics/lot/249114")

    def test_parse_listing_invalid_html_raises(self):
        with self.assertRaises(PortalParseError):
            mitwork_client.parse_listing_html("<html><body>502 Bad Gateway</body></html>")
        empty_items, max_page = mitwork_client.parse_listing_html("<html><body>Ничего не найдено</body></html>")
        self.assertEqual(empty_items, [])
        self.assertEqual(max_page, 1)

    def test_discover_saves_to_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_sample_workspace(root)
            ws = root / "mitwork"
            ws.mkdir()
            with mock.patch.object(mitwork_client, "fetch_html", return_value=self.SAMPLE_LIST_HTML):
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(io.StringIO()):
                    rc = mitwork_cli.main([
                        "discover", "--workspace", str(ws), "--group", "electrical",
                    ])
                self.assertEqual(rc, 0)
                saved = list((ws / "1_selecting").glob("*"))
                self.assertEqual(len(saved), 1)
                self.assertEqual(saved[0].name, "249114_249114")

    def test_parse_detail_html_and_brief(self):
        with mock.patch.object(mitwork_client, "fetch_html", return_value=self.SAMPLE_DETAIL_HTML):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = mitwork_cli.main(["brief", "249114", "--json"])
            self.assertEqual(rc, 0)
            detail = json.loads(out.getvalue())
            self.assertEqual(detail["id"], "249114")
            self.assertEqual(detail["enstru"], "27.11.41")
            self.assertEqual(detail["amount"], 16475000.0)
            self.assertEqual(detail["deadline"], "2026-12-30T18:00:00+05:00")
            self.assertEqual(detail["method"], "Открытый тендер")
            self.assertEqual(detail["location"], "г. Уральск")
            self.assertEqual(len(detail["documents"]), 1)
            self.assertIn("/files/download/abc123/", detail["documents"][0]["url"])

    def test_find_with_group_and_min_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_sample_workspace(root)
            with mock.patch.object(mitwork_client, "fetch_html", return_value=self.SAMPLE_LIST_HTML):
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(io.StringIO()):
                    rc = mitwork_cli.main([
                        "find", "--group", "electrical", "--workspace", str(root),
                        "--min-price", "1000000", "--json",
                    ])
                self.assertEqual(rc, 0)
                rows = json.loads(out.getvalue())
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["id"], "249114")
                self.assertEqual(rows[0]["matched_keywords"], ["КТП", "трансформатор"])


class ErgTests(unittest.TestCase):
    SAMPLE_RESPONSE = {
        "GetAuctionsResult": [
            {
                "ID": 629711,
                "NUM": "T/55143/21/12/26",
                "STATUS": 4,
                "MAIN_CATEGORY_TITLE": "-",
                "MAIN_CATEGORY_TRU_TITLE": "03030501-Ремонт и ТО электродвиг, генер, трансф-в",
                "DETAILED_NAME_PURCHASE_SUBJECT": "Поставка КТП 10/0,4 кВ 1000 кВА",
                "CO_TAKING_END_DATE_1": "2026-12-28T15:00:00",
                "PUBLISH_DATE_1": "2026-12-21T00:00:00",
                "ContactFullName": "Мозговой Дмитрий Федорович",
                "CONTACT_EMAIL": "Dmitriy.Mozgovoy@erg.kz",
                "CONTACT_PHONE": "+7 (7182) 370192",
                "Customers": "Казахстанский электролизный завод АО",
                "CustomerNameForAu": None,
                "PositionCount": 3,
                "IsClosed": False,
                "STAGE": 1,
            }
        ]
    }

    def test_search_url_always_enforces_status_4_without_dates(self):
        u1 = erg_client.search_url("трансформатор")
        self.assertIn("AuStatus=4", u1)
        self.assertIn("EstmcPosName=", u1)

        # Even if caller passes au_status=None, "", or 0 without dates, AuStatus=4 MUST be enforced!
        for bad_status in (None, "", 0, 9):
            u2 = erg_client.search_url("КТП", au_status=bad_status)
            self.assertIn("AuStatus=4", u2)

        # With explicit start_date & end_date, au_status=None is permitted
        u3 = erg_client.search_url("КТП", au_status=None, start_date="2026-12-01", end_date="2026-12-23")
        self.assertIn("StartDate=2026-12-01", u3)
        self.assertIn("EndDate=2026-12-23", u3)

    def test_parse_response_and_normalization(self):
        items = erg_client.parse_response(self.SAMPLE_RESPONSE)
        self.assertEqual(len(items), 1)
        rec = items[0]
        self.assertEqual(rec["id"], "629711")
        self.assertEqual(rec["number"], "T/55143/21/12/26")
        self.assertEqual(rec["title"], "Поставка КТП 10/0,4 кВ 1000 кВА")
        self.assertEqual(rec["category"], "03030501-Ремонт и ТО электродвиг, генер, трансф-в")
        self.assertEqual(rec["customer"], "Казахстанский электролизный завод АО")
        self.assertEqual(rec["deadline"], "2026-12-28T15:00:00+05:00")
        self.assertEqual(rec["contact"]["name"], "Мозговой Дмитрий Федорович")
        self.assertEqual(rec["contact"]["email"], "Dmitriy.Mozgovoy@erg.kz")
        self.assertEqual(rec["contact"]["phone"], "+7 (7182) 370192")
        self.assertEqual(rec["position_count"], 3)
        self.assertEqual(rec["url"], "https://torgi.erg.kz/contests")

    def test_parse_invalid_payload_raises(self):
        with self.assertRaises(PortalParseError):
            erg_client.parse_response({"bad": "shape"})

    def test_brief_by_id_and_num_and_not_found(self):
        with mock.patch.object(erg_client, "fetch_json", return_value=self.SAMPLE_RESPONSE):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = erg_cli.main(["brief", "T/55143/21/12/26", "--json"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out.getvalue())["id"], "629711")

            out2 = io.StringIO()
            with redirect_stdout(out2):
                rc2 = erg_cli.main(["brief", "629711", "--json"])
            self.assertEqual(rc2, 0)
            self.assertEqual(json.loads(out2.getvalue())["number"], "T/55143/21/12/26")

            err = io.StringIO()
            with redirect_stderr(err):
                rc3 = erg_cli.main(["brief", "999999", "--json"])
            self.assertEqual(rc3, 50)
            self.assertEqual(json.loads(err.getvalue())["code"], "NOT_FOUND")

    def test_find_and_discover_with_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_sample_workspace(root)
            ws = root / "erg"
            ws.mkdir()
            with mock.patch.object(erg_client, "fetch_json", return_value=self.SAMPLE_RESPONSE):
                out = io.StringIO()
                with redirect_stdout(out), redirect_stderr(io.StringIO()):
                    # ERG has no budget field, so use --no-filters when ktp.yaml has min_budget
                    rc = erg_cli.main([
                        "discover", "--workspace", str(ws), "--group", "electrical", "--no-filters",
                    ])
                self.assertEqual(rc, 0)
                saved = list((ws / "1_selecting").glob("*"))
                self.assertEqual(len(saved), 1)
                self.assertEqual(saved[0].name, "629711_629711")


class NewPlatformsCliDispatchTests(unittest.TestCase):
    def test_router_and_standalone_search_urls(self):
        cases = [
            ([str(SCRIPTS_DIR / "zakup-tizilim"), "search", "КТП"], "https://api.tizilim.gov.kz/api/public/lots?"),
            ([str(SCRIPTS_DIR / "zakup"), "tizilim", "search", "--tenders", "КТП"], "https://api.tizilim.gov.kz/api/public/tenders?"),
            ([str(SCRIPTS_DIR / "zakup"), "tz", "search", "КТП"], "https://api.tizilim.gov.kz/api/public/lots?"),
            ([str(SCRIPTS_DIR / "zakup-mitwork"), "search", "КТП"], "https://eep.mitwork.kz/ru/publics/lots?"),
            ([str(SCRIPTS_DIR / "zakup"), "mitwork", "search", "КТП"], "https://eep.mitwork.kz/ru/publics/lots?"),
            ([str(SCRIPTS_DIR / "zakup"), "mw", "search", "КТП"], "https://eep.mitwork.kz/ru/publics/lots?"),
            ([str(SCRIPTS_DIR / "zakup-erg"), "search", "КТП"], "https://torgi.erg.kz/api/SupplierAuctionService/GetAuctions?AuStatus=4"),
            ([str(SCRIPTS_DIR / "zakup"), "erg", "search", "КТП"], "https://torgi.erg.kz/api/SupplierAuctionService/GetAuctions?AuStatus=4"),
        ]
        for cmd, expected_prefix in cases:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertTrue(proc.stdout.strip().startswith(expected_prefix), f"{cmd} -> {proc.stdout!r}")

    def test_structured_cli_usage_errors(self):
        cases = [
            ([str(SCRIPTS_DIR / "zakup-tizilim"), "find", "--limit", "0", "--json"], "tizilim"),
            ([str(SCRIPTS_DIR / "zakup-mitwork"), "find", "--min-price", "abc", "--json"], "mitwork"),
            ([str(SCRIPTS_DIR / "zakup-erg"), "brief", "--json"], "erg"),
        ]
        for cmd, expected_platform in cases:
            proc = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, f"{cmd} -> rc={proc.returncode}, stderr={proc.stderr!r}")
            payload = json.loads(proc.stderr)
            self.assertEqual(payload["code"], "CLI_USAGE_ERROR")
            self.assertEqual(payload["platform"], expected_platform)


if __name__ == "__main__":
    unittest.main()
