"""Unit tests for podcast CRUD endpoints, pagination, and ownership isolation."""

from __future__ import annotations

import time

from tests.conftest import register_and_login


def test_podcast_routes_require_authentication(client, fake_collections):
    assert client.post("/api/podcasts", json={"title": "Test"}).status_code == 401
    assert client.get("/api/podcasts").status_code == 401
    assert client.get("/api/podcasts/507f1f77bcf86cd799439011").status_code == 401
    assert (
        client.put("/api/podcasts/507f1f77bcf86cd799439011", json={"title": "New"}).status_code
        == 401
    )
    assert client.delete("/api/podcasts/507f1f77bcf86cd799439011").status_code == 401


def test_podcast_crud_lifecycle_and_pagination(client, fake_collections):
    token, user = register_and_login(client, email="owner@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create two podcasts with distinct timestamps to verify newest-first sorting
    res1 = client.post(
        "/api/podcasts",
        headers=headers,
        json={
            "title": "Episode 1",
            "description": "First episode",
            "tags": ["intro", "ai"],
            "metadata": {"episode": 1},
        },
    )
    assert res1.status_code == 201
    p1 = res1.get_json()["data"]["podcast"]
    assert p1["user_id"] == user["id"]
    assert p1["status"] == "created"

    time.sleep(0.01)

    res2 = client.post(
        "/api/podcasts",
        headers=headers,
        json={
            "title": "Episode 2",
            "description": "Second episode",
            "status": "queued",
        },
    )
    assert res2.status_code == 201
    p2 = res2.get_json()["data"]["podcast"]

    # List page 1 limit 1 -> newest first (Episode 2)
    list_res = client.get("/api/podcasts?page=1&limit=1", headers=headers)
    assert list_res.status_code == 200
    list_data = list_res.get_json()["data"]
    assert len(list_data["podcasts"]) == 1
    assert list_data["podcasts"][0]["id"] == p2["id"]
    assert list_data["pagination"] == {
        "page": 1,
        "limit": 1,
        "total": 2,
        "total_pages": 2,
        "has_next": True,
        "has_prev": False,
    }

    # Filter by status
    filtered = client.get("/api/podcasts?status=queued", headers=headers)
    assert filtered.status_code == 200
    assert len(filtered.get_json()["data"]["podcasts"]) == 1
    assert filtered.get_json()["data"]["podcasts"][0]["id"] == p2["id"]

    # Invalid ObjectId handling
    bad_oid = client.get("/api/podcasts/not-an-object-id", headers=headers)
    assert bad_oid.status_code == 400
    assert bad_oid.get_json()["error_code"] == "INVALID_OBJECT_ID"

    # Get single
    get_res = client.get(f"/api/podcasts/{p1['id']}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.get_json()["data"]["podcast"]["title"] == "Episode 1"

    # Update permitted fields (immutable user_id ignored)
    upd_res = client.put(
        f"/api/podcasts/{p1['id']}",
        headers=headers,
        json={
            "title": "Episode 1 Updated",
            "description": "Revised notes",
            "user_id": "000000000000000000000000",
        },
    )
    assert upd_res.status_code == 200
    updated = upd_res.get_json()["data"]["podcast"]
    assert updated["title"] == "Episode 1 Updated"
    assert updated["user_id"] == user["id"]

    # Update with only immutable fields rejected
    bad_upd = client.put(
        f"/api/podcasts/{p1['id']}",
        headers=headers,
        json={"user_id": "000000000000000000000000"},
    )
    assert bad_upd.status_code == 400
    assert bad_upd.get_json()["error_code"] == "VALIDATION_ERROR"

    # Delete
    del_res = client.delete(f"/api/podcasts/{p1['id']}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.get_json()["data"]["deleted_id"] == p1["id"]

    # Confirm deleted
    assert client.get(f"/api/podcasts/{p1['id']}", headers=headers).status_code == 404


def test_users_cannot_access_modify_or_delete_other_users_podcasts(client, fake_collections):
    token_a, _user_a = register_and_login(client, name="Alice", email="alice@example.com")
    token_b, _user_b = register_and_login(client, name="Bob", email="bob@example.com")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    create_res = client.post(
        "/api/podcasts",
        headers=headers_a,
        json={"title": "Alice Private Episode"},
    )
    podcast_id = create_res.get_json()["data"]["podcast"]["id"]

    # Bob's list must be empty
    bob_list = client.get("/api/podcasts", headers=headers_b)
    assert bob_list.status_code == 200
    assert bob_list.get_json()["data"]["podcasts"] == []

    # Bob cannot get, update, or delete Alice's podcast
    assert client.get(f"/api/podcasts/{podcast_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/api/podcasts/{podcast_id}",
            headers=headers_b,
            json={"title": "Hacked Title"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/podcasts/{podcast_id}", headers=headers_b).status_code == 404

    # Alice's podcast must remain intact
    alice_get = client.get(f"/api/podcasts/{podcast_id}", headers=headers_a)
    assert alice_get.status_code == 200
    assert alice_get.get_json()["data"]["podcast"]["title"] == "Alice Private Episode"


def test_trailing_slash_and_unsafe_metadata_keys(client, fake_collections):
    token, _user = register_and_login(client, email="safe@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Trailing slash should not redirect (CORS-safe)
    list_res = client.get("/api/podcasts/", headers=headers)
    assert list_res.status_code == 200

    # MongoDB operator keys ($) and dotted keys (.) rejected
    bad_op = client.post(
        "/api/podcasts",
        headers=headers,
        json={"title": "Bad Meta", "metadata": {"$ne": None}},
    )
    assert bad_op.status_code == 400
    assert bad_op.get_json()["error_code"] == "VALIDATION_ERROR"

    bad_dot = client.post(
        "/api/podcasts",
        headers=headers,
        json={"title": "Bad Dot", "metadata": {"nested": {"a.b": 1}}},
    )
    assert bad_dot.status_code == 400
    assert bad_dot.get_json()["error_code"] == "VALIDATION_ERROR"
