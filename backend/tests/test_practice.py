import copy

PACK = {
    "format": "engagent-practice", "title": "Demo project defense",
    "course": {"topic": "Demo", "title": "Demo reading course", "goal": "defense", "lessons": [
        {"title": "Part 1", "content": {"sections": [{"heading": "Intro", "paragraphs": ["We built a small web app for a library."]}]},
         "quiz": {"questions": [{"question": "What was built?", "options": ["A web app", "A car"], "answer": "A web app"}],
                  "open": {"question": "Describe it.", "model_answer": "It is a web app."}}}]},
    "qa": {"groups": [{"name": "Overview", "items": [
        {"question": "What did you build?", "answer": "I built a small web app for a library.", "points": ["web app"], "followup": "Who uses it?"}]}]},
}


def test_import_read_and_practice(client):
    assert client.post("/api/practice/import", json=PACK).json() == {"title": PACK["title"], "lessons": 1, "questions": 1}
    course = next(c for c in client.get("/api/study/courses").json() if c["topic"] == "Demo")
    base = f"/api/study/courses/{course['id']}/lessons/0"
    assert client.get(base).json()["content"]["sections"][0]["heading"] == "Intro"
    assert client.post(f"{base}/quiz").json()["questions"][0]["answer"] == "A web app"  # dùng câu hỏi trong file, không gọi AI
    client.post(f"{base}/done", json={"score": 8})

    # Nhập lại: cập nhật tại chỗ, giữ tiến độ
    client.post("/api/practice/import", json=PACK)
    again = [c for c in client.get("/api/study/courses").json() if c["topic"] == "Demo"]
    assert len(again) == 1 and again[0]["lessons"][0]["score"] == 8
    sets = [s for s in client.get("/api/practice/sets").json() if s["title"] == PACK["title"]]
    assert len(sets) == 1

    url = f"/api/practice/sets/{sets[0]['id']}/grade"
    r = client.post(url, json={"question": "What did you build?", "answer": "I built a web app for my library."}).json()
    assert r["feedback_vi"] and r["followup"] == "Who uses it?"
    assert client.post(url, json={"question": "What did you build?", "answer": "an app"}).status_code == 400
    assert client.post(url, json={"question": "Unknown?", "answer": "I built a web app for my library."}).status_code == 404


def test_import_rejects_bad_files(client):
    assert client.post("/api/practice/import", json={"title": "x"}).status_code == 422
    assert client.post("/api/practice/import", json={"format": "engagent-practice", "title": "x"}).status_code == 400
    bad = copy.deepcopy(PACK)
    bad["course"]["lessons"][0]["quiz"]["questions"][0]["answer"] = "A boat"
    assert client.post("/api/practice/import", json=bad).status_code == 400


def test_sets_are_private(client):
    from fastapi.testclient import TestClient

    from app.main import app

    client.post("/api/practice/import", json=PACK)
    sid = client.get("/api/practice/sets").json()[0]["id"]
    r = TestClient(app).post("/api/auth/register", json={"username": "practice_other", "password": "secret456"})
    other = TestClient(app, headers={"Authorization": f"Bearer {r.json()['token']}"})
    assert other.get("/api/practice/sets").json() == []
    assert other.delete(f"/api/practice/sets/{sid}").status_code == 404
    assert client.delete(f"/api/practice/sets/{sid}").json()["ok"]
