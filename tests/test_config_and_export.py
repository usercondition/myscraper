import json
from pathlib import Path

from myscraper.config import ScrapeConfig, load_config
from myscraper.exporter import export_results


def test_load_yaml_config(tmp_path: Path):
    path = tmp_path / "job.yaml"
    path.write_text(
        """
name: demo
start_urls:
  - https://example.com/
fields:
  - name: title
    selector: h1
output: out.json
""",
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.name == "demo"
    assert config.start_urls == ["https://example.com/"]
    assert config.fields[0].name == "title"
    assert config.respect_robots is True


def test_from_dict_requires_fields():
    try:
        ScrapeConfig.from_dict({"start_urls": ["https://example.com/"]})
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "field" in str(exc)


def test_export_json_and_csv(tmp_path: Path):
    items = [
        {"title": "One", "tags": ["a", "b"], "url": "https://example.com/1"},
        {"title": "Two", "tags": [], "url": "https://example.com/2"},
    ]
    json_path = export_results(items, tmp_path / "out.json")
    csv_path = export_results(items, tmp_path / "out.csv")
    jsonl_path = export_results(items, tmp_path / "out.jsonl")

    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded[0]["title"] == "One"
    assert "One" in csv_path.read_text(encoding="utf-8")
    assert "a; b" in csv_path.read_text(encoding="utf-8")
    assert len(jsonl_path.read_text(encoding="utf-8").strip().splitlines()) == 2
