def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_dashboard_requires_login(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_accepts_seeded_admin(client):
    response = client.post("/login", data={"username": "admin", "password": "test-password"})
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_login_rejects_bad_password(client):
    response = client.post("/login", data={"username": "admin", "password": "wrong"})
    assert response.status_code == 200
    assert b"Invalid username or password" in response.data


def test_add_client_and_generate_program(logged_in_client):
    response = logged_in_client.post("/clients", data={"name": "Asha"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Asha" in response.data
    with logged_in_client.application.app_context():
        from flask import current_app
        import sqlite3
        conn = sqlite3.connect(current_app.config["DATABASE"])
        client_id = conn.execute("SELECT id FROM clients WHERE name='Asha'").fetchone()[0]
        conn.close()
    response = logged_in_client.post(f"/clients/{client_id}/program", data={"program_type": "Beginner"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Generated" in response.data


def test_duplicate_client_is_handled(logged_in_client):
    logged_in_client.post("/clients", data={"name": "Asha"})
    response = logged_in_client.post("/clients", data={"name": "Asha"})
    assert response.status_code == 200
    assert b"already exists" in response.data


def test_workout_can_be_created(logged_in_client):
    logged_in_client.post("/clients", data={"name": "Ravi"})
    with logged_in_client.application.app_context():
        from flask import current_app
        import sqlite3
        conn = sqlite3.connect(current_app.config["DATABASE"])
        client_id = conn.execute("SELECT id FROM clients WHERE name='Ravi'").fetchone()[0]
        conn.close()
    response = logged_in_client.post(
        f"/clients/{client_id}/workouts",
        data={"date": "2026-11-30", "workout_type": "Strength", "duration_min": "45", "notes": "Upper body"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Workout saved" in response.data
    assert b"Upper body" in response.data
