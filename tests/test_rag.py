from app.config import DOCS_DIR
from app.rag.ingest import chunk_directory, doc_type_for
from app.rag.retriever import merge_evidence, retrieve
from app.rag.store import index_stats


def test_every_chunk_has_citation_metadata():
    chunks = chunk_directory(DOCS_DIR)
    assert len(chunks) > 40
    for c in chunks:
        assert c.page >= 1 and c.section and c.text and c.doc.endswith(".pdf")
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_sections_and_pages_match_the_source():
    by_section = {c.section: c for c in chunk_directory(DOCS_DIR)}
    e3 = by_section["5.2 E3 - Side Brush Stalled"]
    assert e3.doc == "Nimbus_R7_User_Manual.pdf" and e3.page == 5
    assert "Phillips" in e3.text
    assert by_section["5.4 E5 - Bumper Sensor Fault"].page == 6
    assert by_section["3. Exclusions"].doc_type == "warranty"


def test_footer_and_meta_lines_are_not_indexed():
    for c in chunk_directory(DOCS_DIR):
        assert "Fictional document for academic use" not in c.text


def test_doc_type_detection():
    assert doc_type_for("Nimbus_Warranty_Policy.pdf") == "warranty"
    assert doc_type_for("Service_Bulletin_SB-07.pdf") == "bulletin"
    assert doc_type_for("random.pdf") == "other"


def test_index_contains_all_documents(fake_index):
    path, _, chunks = fake_index
    stats = index_stats(path)
    assert sum(stats.values()) == len(chunks)
    assert set(stats) == {p.name for p in DOCS_DIR.glob("*.pdf")}


def test_retrieve_with_error_code_boost(fake_index):
    path, llm, _ = fake_index
    hits = retrieve("E3 side brush stalled not rotating", category="error_code", key_terms=["E3"], top_k=3, llm=llm, path=path)
    assert hits[0].section.startswith("5.2 E3")
    assert hits == sorted(hits, key=lambda h: h.score, reverse=True)


def test_merge_keeps_best_score_per_chunk(fake_index):
    path, llm, _ = fake_index
    a = retrieve("warranty exclusions liquid damage", llm=llm, path=path, top_k=4)
    b = retrieve("warranty exclusions liquid damage", category="warranty_return", llm=llm, path=path, top_k=4)
    merged = merge_evidence(a, b)
    assert len({m.chunk_id for m in merged}) == len(merged)
    assert merged[0].score >= max(a[0].score, b[0].score)
