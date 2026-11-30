
import os
import random
import sqlite3
from datetime import date
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
    g,
)
from werkzeug.security import check_password_hash, generate_password_hash


PROGRAM_TEMPLATES = {
    "Fat Loss": [
        "Full Body HIIT",
        "Circuit Training",
        "Cardio + Weights",
    ],
    "Muscle Gain": [
        "Push/Pull/Legs",
        "Upper/Lower Split",
        "Full Body Strength",
    ],
    "Beginner": [
        "Full Body 3x/week",
        "Light Strength + Mobility",
    ],
}


def connect_db(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(app):
    db_path = app.config["DATABASE"]

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = connect_db(db_path)

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Staff'
        );

        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            age INTEGER,
            height REAL,
            weight REAL,
            program TEXT,
            calories INTEGER,
            target_weight REAL,
            target_adherence INTEGER,
            membership_status TEXT NOT NULL DEFAULT 'Active',
            membership_end TEXT
        );

        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            week TEXT NOT NULL,
            adherence INTEGER NOT NULL CHECK(adherence BETWEEN 0 AND 100)
        );

        CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            date TEXT NOT NULL,
            workout_type TEXT NOT NULL,
            duration_min INTEGER NOT NULL CHECK(duration_min > 0),
            notes TEXT
        );

        CREATE TABLE IF NOT EXISTS exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workout_id INTEGER,
            name TEXT NOT NULL,
            sets INTEGER,
            reps INTEGER,
            weight REAL,
            FOREIGN KEY(workout_id)
                REFERENCES workouts(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            date TEXT NOT NULL,
            weight REAL,
            waist REAL,
            bodyfat REAL
        );
    """)

    # Create default admin user if one does not exist.
    admin = conn.execute(
        "SELECT username FROM users WHERE username = 'admin'"
    ).fetchone()

    if not admin:
        password_hash = generate_password_hash(
            app.config["DEFAULT_ADMIN_PASSWORD"],
            method="pbkdf2:sha256"
        )

        conn.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
            """,
            ("admin", password_hash, "Admin")
        )

    conn.commit()
    conn.close()


def create_app(test_config=None):

    app = Flask(__name__)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get(
            "SECRET_KEY",
            "dev-only-change-me"
        ),
        DATABASE=os.environ.get(
            "ACEEST_DATABASE",
            str(Path(app.instance_path) / "aceest_fitness.db")
        ),
        DEFAULT_ADMIN_PASSWORD=os.environ.get(
            "ACEEST_ADMIN_PASSWORD",
            "admin123"
        ),
    )

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    init_db(app)

    # Open database connection for each request.
    @app.before_request
    def open_connection():
        g.db = connect_db(app.config["DATABASE"])

    # Close database connection after each request.
    @app.teardown_request
    def close_connection(error=None):
        db = g.pop("db", None)

        if db is not None:
            db.close()

    def db():
        return g.db

    # Authentication helper.
    def login_required():
        if "username" not in session:
            return redirect(url_for("login"))

        return None

    # Health check endpoint for Docker and Kubernetes.
    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "application": "ACEest Fitness",
            "version": "3.2.4-web"
        }, 200

    # Login.
    @app.route("/login", methods=["GET", "POST"])
    def login():

        if request.method == "POST":

            username = request.form.get(
                "username", ""
            ).strip()

            password = request.form.get("password", "")

            user = db().execute(
                "SELECT * FROM users WHERE username = ?",
                (username,)
            ).fetchone()

            if user and check_password_hash(
                    user["password_hash"],
                    password
            ):
                session.clear()

                session["username"] = user["username"]
                session["role"] = user["role"]

                return redirect(url_for("dashboard"))

            flash(
                "Invalid username or password.",
                "error"
            )

        return render_template("login.html")

    # Logout.
    @app.post("/logout")
    def logout():
        session.clear()

        return redirect(url_for("login"))

    # Dashboard.
    @app.get("/")
    def dashboard():

        required = login_required()

        if required:
            return required

        clients = db().execute(
            "SELECT * FROM clients ORDER BY name"
        ).fetchall()

        workouts = db().execute(
            """
            SELECT * FROM workouts
            ORDER BY date DESC, id DESC
            LIMIT 10
            """
        ).fetchall()

        return render_template(
            "dashboard.html",
            clients=clients,
            workouts=workouts,
            username=session["username"],
            today=date.today().isoformat()
        )

    # Client management.
    @app.route("/clients", methods=["GET", "POST"])
    def clients():

        required = login_required()

        if required:
            return required

        if request.method == "POST":

            name = request.form.get(
                "name", ""
            ).strip()

            if not name:
                flash(
                    "Client name is required.",
                    "error"
                )

            else:
                try:
                    db().execute(
                        """
                        INSERT INTO clients
                        (name, membership_status)
                        VALUES (?, 'Active')
                        """,
                        (name,)
                    )

                    db().commit()

                    flash(
                        f"Client {name} added.",
                        "success"
                    )

                    return redirect(url_for("clients"))

                except sqlite3.IntegrityError:
                    flash(
                        "A client with that name already exists.",
                        "error"
                    )

        rows = db().execute(
            "SELECT * FROM clients ORDER BY name"
        ).fetchall()

        return render_template(
            "clients.html",
            clients=rows
        )

    # Generate fitness program.
    @app.post("/clients/<int:client_id>/program")
    def generate_program(client_id):

        required = login_required()

        if required:
            return required

        client = db().execute(
            "SELECT * FROM clients WHERE id = ?",
            (client_id,)
        ).fetchone()

        if client is None:
            abort(404)

        program_type = request.form.get(
            "program_type",
            "Beginner"
        )

        if program_type not in PROGRAM_TEMPLATES:
            abort(400)

        program = random.choice(
            PROGRAM_TEMPLATES[program_type]
        )

        db().execute(
            "UPDATE clients SET program = ? WHERE id = ?",
            (program, client_id)
        )

        db().commit()

        flash(
            f"Generated {program} for {client['name']}.",
            "success"
        )

        return redirect(url_for("clients"))

    # Update membership status.
    @app.post("/clients/<int:client_id>/membership")
    def update_membership(client_id):

        required = login_required()

        if required:
            return required

        status = request.form.get("status", "")

        if status not in {
            "Active",
            "Expired",
            "Paused"
        }:
            abort(400)

        cur = db().execute(
            """
            UPDATE clients
            SET membership_status = ?
            WHERE id = ?
            """,
            (status, client_id)
        )

        db().commit()

        if cur.rowcount == 0:
            abort(404)

        flash(
            "Membership status updated.",
            "success"
        )

        return redirect(url_for("clients"))

    # Workout management.
    @app.route(
        "/clients/<int:client_id>/workouts",
        methods=["GET", "POST"]
    )
    def workouts(client_id):

        required = login_required()

        if required:
            return required

        client = db().execute(
            "SELECT * FROM clients WHERE id = ?",
            (client_id,)
        ).fetchone()

        if client is None:
            abort(404)

        if request.method == "POST":

            workout_date = request.form.get("date", "")

            workout_type = request.form.get(
                "workout_type",
                ""
            )

            try:
                duration = int(
                    request.form.get("duration_min", "0")
                )

                date.fromisoformat(workout_date)

                if (
                        duration <= 0
                        or workout_type not in {
                    "Strength",
                    "Hypertrophy",
                    "Cardio",
                    "Mobility"
                }
                ):
                    raise ValueError

            except (TypeError, ValueError):
                flash(
                    "Enter a valid date, workout type, "
                    "and positive duration.",
                    "error"
                )

            else:
                db().execute(
                    """
                    INSERT INTO workouts
                    (client_name, date, workout_type,
                     duration_min, notes)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        client["name"],
                        workout_date,
                        workout_type,
                        duration,
                        request.form.get(
                            "notes", ""
                        ).strip()
                    )
                )

                db().commit()

                flash(
                    "Workout saved.",
                    "success"
                )

                return redirect(
                    url_for(
                        "workouts",
                        client_id=client_id
                    )
                )

        rows = db().execute(
            """
            SELECT * FROM workouts
            WHERE client_name = ?
            ORDER BY date DESC, id DESC
            """,
            (client["name"],)
        ).fetchall()

        return render_template(
            "workouts.html",
            client=client,
            workouts=rows,
            today=date.today().isoformat()
        )

    # 404 error handler.
    @app.errorhandler(404)
    def not_found(error):

        return render_template(
            "error.html",
            message="The requested resource was not found."
        ), 404

    return app
