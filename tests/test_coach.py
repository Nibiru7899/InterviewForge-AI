from conftest import auth_header


def test_coach_requires_authentication(client):
    assert client.get("/api/learning/coach").status_code == 401


def test_coach_returns_humanized_topics_and_prerequisites(client):
    headers = auth_header(client, "coach@example.com")
    response = client.get("/api/learning/coach?role_id=ai-ml-engineer", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["role_id"] == "ai-ml-engineer"
    assert body["topics"] and all(t["role_id"] == "ai-ml-engineer" for t in body["topics"])
    first = body["topics"][0]
    assert first["name"] and first["competency_name"] and "." in first["id"]
    assert set(first) == {
        "id",
        "name",
        "role_id",
        "competency_id",
        "competency_name",
        "importance",
        "prerequisites",
    }
    ids = {t["id"] for t in body["topics"]}
    assert all(set(t["prerequisites"]) <= ids for t in body["topics"])


def test_coach_all_roles_and_unknown_role(client):
    headers = auth_header(client, "coach2@example.com")
    everything = client.get("/api/learning/coach", headers=headers).json()
    assert len({t["role_id"] for t in everything["topics"]}) >= 3
    assert client.get("/api/learning/coach?role_id=nope", headers=headers).status_code == 404
