def test_owner_can_change_password_and_old_password_stops_working(owner_client):
    email = owner_client.get("/api/settings").json()["user"]["email"]
    response = owner_client.post(
        "/api/settings/password",
        json={
            "current_password": "TestPassword123!",
            "new_password": "NewTestPassword456!",
        },
    )
    assert response.status_code == 200, response.text

    login = owner_client.post(
        "/api/auth/login",
        json={"email": email, "password": "TestPassword123!"},
    )
    assert login.status_code == 401
    login = owner_client.post(
        "/api/auth/login",
        json={"email": email, "password": "NewTestPassword456!"},
    )
    assert login.status_code == 200


def test_password_change_requires_current_password(owner_client):
    response = owner_client.post(
        "/api/settings/password",
        json={
            "current_password": "wrong-password",
            "new_password": "NewTestPassword456!",
        },
    )
    assert response.status_code == 400
