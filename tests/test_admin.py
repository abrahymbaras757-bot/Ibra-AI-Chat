
def test_non_admin_cannot_access_admin_api(app, helpers):
    admin = app.test_client()
    user = app.test_client()
    helpers["register"](admin, "adminroot")
    helpers["register"](user, "normaluser")
    response = user.get("/api/admin/stats")
    assert response.status_code == 403


def test_admin_stats_and_cannot_disable_self(client, helpers):
    helpers["register"](client, "adminstats")
    stats = client.get("/api/admin/stats")
    assert stats.status_code == 200
    assert stats.get_json()["total_users"] == 1
    response = client.patch("/api/admin/users/1", json={"is_active": False}, headers=helpers["api_headers"](client))
    assert response.status_code == 400


def test_admin_can_disable_and_reenable_regular_user(app, helpers):
    admin = app.test_client()
    user = app.test_client()
    helpers["register"](admin, "adminmanage")
    helpers["register"](user, "userdisable")
    response = admin.patch("/api/admin/users/2", json={"is_active": False}, headers=helpers["api_headers"](admin))
    assert response.status_code == 200
    assert user.get("/api/conversations").status_code == 401
    response = admin.patch("/api/admin/users/2", json={"is_active": True}, headers=helpers["api_headers"](admin))
    assert response.status_code == 200


def test_admin_cannot_delete_self(client, helpers):
    helpers["register"](client, "adminnodelete")
    response = client.delete("/api/admin/users/1", headers=helpers["api_headers"](client))
    assert response.status_code == 400
