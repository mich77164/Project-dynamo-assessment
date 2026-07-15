import json
from pathlib import Path

import pytest


REPORT_PATH = Path("/app/report.json")


@pytest.fixture(scope="module")
def report():
    assert REPORT_PATH.exists(), "no report.json found"
    return json.loads(REPORT_PATH.read_text())


def test_report_exists(report):
    assert REPORT_PATH.stat().st_size > 0, "report.json is empty"


def test_report_total_requests(report):
    assert report["total_requests"] == 6, f"expected 6, got {report.get('total_requests')}"


def test_report_unique_ips(report):
    assert report["unique_ips"] == 3, f"expected 3, got {report.get('unique_ips')}"


def test_report_top_path(report):
    assert report["top_path"] == "/index.html", f"expected /index.html, got {report.get('top_path')}"
