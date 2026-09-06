from draft_agent.projections import ProjectionSource, _draftsharks_parser, _scrape_one, _table_parser, scrape_sources


def test_registry_contains_ten_sources():
    from draft_agent.projections import DEFAULT_SOURCES
    assert len(DEFAULT_SOURCES) == 10
    assert len({source.name for source in DEFAULT_SOURCES}) == 10


def test_source_failure_isolated():
    result = _scrape_one(ProjectionSource("broken", "https://invalid.example", lambda *_: []), 0.001)
    assert result.error


def test_scrape_sources_keeps_success_and_failure(monkeypatch):
    def fake_scrape(source, _timeout):
        return type("Result", (), {"source": source.name})()
    monkeypatch.setattr("draft_agent.projections._scrape_one", fake_scrape)
    sources = [ProjectionSource("one", "one", lambda *_: []), ProjectionSource("two", "two", lambda *_: [])]
    assert {result.source for result in scrape_sources(sources)} == {"one", "two"}


def test_draftsharks_parser_reads_json_ld():
    body = '<script type="application/ld+json">{"@type":"ItemList","itemListElement":[{"position":1,"item":{"name":"Test Runner","jobTitle":"Running Back","affiliation":{"name":"TST"}}}]}</script>'
    rows = _draftsharks_parser(body, "draftsharks")
    assert rows[0].name == "Test Runner"
    assert rows[0].position == "RB"


def test_table_parser_reads_free_ranking_table():
    body = '<table><tr><td>1.</td><td><a>Test Runner</a></td><td>TST</td><td>RB</td></tr></table>'
    rows = _table_parser(body, "free-table")
    assert rows[0].team == "TST"
    assert rows[0].rank == 1
