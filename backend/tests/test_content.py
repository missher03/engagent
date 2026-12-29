import json
from app.services import content


def test_quality_check_flags_missing_words():
    qc = content.quality_check("The model works well. It is good.", ["baseline", "model"], "B1")
    assert not qc["passed"]
    assert any("baseline" in p for p in qc["problems"])


def test_report_vocab_is_filed_and_has_full_content(client):
    """Từ trong report.pdf: có nhóm riêng, từ mới đủ nội dung (không cần LLM), từ cũ giữ lĩnh vực gốc."""
    from app.services import vocab_data

    bundled = json.loads(vocab_data.CONTENT_BUNDLED.read_text(encoding="utf-8"))
    assert len(bundled) > 400
    assert all(e.get(f) for e in bundled.values() for f in vocab_data.CONTENT_FIELDS)
    cats = {c["key"]: c for c in client.get("/api/categories").json()["categories"]}
    new = [s for s in cats["rpt"]["subtopics"] if not s["key"].startswith("rpt-known-")]
    assert sum(s["count"] for s in new) == len(bundled)
    assert all(s["ready"] == s["count"] for s in new)
    word = next(w for w in client.get("/api/words", params={"subtopic": "rpt-verbs"}).json() if w["term"] == "mitigate")
    assert word["meaning_vi"] and word["enriched"] and word["category"] == "rpt"
    known = client.get("/api/words", params={"subtopic": "rpt-known-ai"}).json()
    assert known and all(w["category"] != "rpt" for w in known)
