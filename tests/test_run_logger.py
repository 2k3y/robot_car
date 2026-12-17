import csv

from services.run_logger import RunLogger


def test_run_logger_writes_header_and_row(tmp_path):
    path = tmp_path / "nested" / "run.csv"
    log = RunLogger(path)
    log.log(0, 0.1234, 30.04, 5.04, 0.0, 0.01234, -0.05, 5.0, 42.0, 55.0)
    log.close()
    log.close()  # повторное закрытие не падает
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == RunLogger.COLUMNS
    assert rows[1][:3] == ["0", "0.123", "30.0"]
    assert len(rows[1]) == len(RunLogger.COLUMNS)
