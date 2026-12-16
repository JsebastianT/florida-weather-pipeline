from datetime import datetime

import pytest

from pipeline import load, report, transform

NOW = datetime(2026, 12, 14, 2, 0)


@pytest.fixture
def engine(sample_response):
    engine = load.get_engine("sqlite:///:memory:")
    load.init_db(engine)
    load.upsert_weather(engine, transform.transform({"Tampa": sample_response}))
    return engine


def test_load_frame_reads_rows(engine):
    df = report.load_frame(engine)

    assert len(df) == 3
    assert df["observed_at"].is_monotonic_increasing


def test_build_report_writes_both_charts(engine, tmp_path):
    rows = report.build_report(engine, tmp_path, None, NOW)

    assert rows == 3
    assert (tmp_path / "temperature-light.png").stat().st_size > 0
    assert (tmp_path / "temperature-dark.png").stat().st_size > 0


def test_summary_table_has_one_row_per_city(engine):
    table = report.summary_table(report.load_frame(engine), NOW)

    assert table.count("| Tampa |") == 1
    assert "18.4" in table  # today's high


def test_update_readme_replaces_marker_block(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(f"intro\n{report.README_START}\nold\n{report.README_END}\noutro\n")

    report.update_readme(readme, "| table |", NOW, 120)
    text = readme.read_text()

    assert "old" not in text
    assert "| table |" in text
    assert text.startswith("intro") and text.rstrip().endswith("outro")


def test_update_readme_requires_markers(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("no markers here")

    with pytest.raises(ValueError):
        report.update_readme(readme, "| table |", NOW, 1)
