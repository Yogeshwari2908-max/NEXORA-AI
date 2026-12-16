from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_auth_lifecycle_and_token_revocation(test_db_and_client):
    client, _ = test_db_and_client

    # Unauthenticated request rejected
    assert client.get("/api/documents").status_code == 401

    # Register
    reg = client.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "Password123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"name": "Alice2", "email": "alice@example.com", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Login works
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    login_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Profile read & update
    me = client.get("/api/auth/me", headers=login_headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    upd = client.put("/api/auth/me", headers=login_headers, json={"bio": "AI Researcher"})
    assert upd.status_code == 200
    assert upd.json()["bio"] == "AI Researcher"

    # Logout revokes current token
    out = client.post("/api/auth/logout", headers=login_headers)
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers=login_headers).status_code == 401

    # Password reset workflow
    reset_req = client.post("/api/auth/password-reset/request", json={"email": "alice@example.com"})
    assert reset_req.status_code == 200
    preview_token = reset_req.json()["reset_token_preview"]
    assert preview_token

    confirm = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": preview_token, "new_password": "NewPassword456!"},
    )
    assert confirm.status_code == 200

    # Old password rejected, new password accepted
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Password123!"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "NewPassword456!"}).status_code == 200


def test_per_user_document_and_resource_isolation(test_db_and_client):
    client, _ = test_db_and_client
    headers_a = register_and_get_headers(client, "User A", "usera@example.com")
    headers_b = register_and_get_headers(client, "User B", "userb@example.com")

    # User A creates collection & uploads document
    col_resp = client.post("/api/collections", headers=headers_a, json={"name": "ML Notes", "color": "#6366f1"})
    assert col_resp.status_code == 201
    col_id = col_resp.json()["id"]

    up = client.post(
        "/api/documents/upload",
        headers=headers_a,
        files={"files": ("secret_ml.txt", b"Supervised learning uses labeled examples for classification and regression.", "text/plain")},
        data={"collection_id": col_id},
    )
    assert up.status_code == 201
    doc_id = up.json()[0]["id"]

    # User B cannot see, access, edit, download, delete, or search User A's data
    assert client.get("/api/documents", headers=headers_b).json()["total"] == 0
    assert client.get(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.put(f"/api/documents/{doc_id}", headers=headers_b, json={"title": "Hacked"}).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/documents/{doc_id}/download", headers=headers_b).status_code == 404
    assert client.get("/api/collections", headers=headers_b).json() == []
    assert client.post("/api/ai/summarize", headers=headers_b, json={"document_id": doc_id}).status_code == 404

    search_b = client.post("/api/search/hybrid", headers=headers_b, json={"query": "supervised learning"})
    assert search_b.status_code == 200
    assert search_b.json()["total"] == 0
