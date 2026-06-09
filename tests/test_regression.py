import io
from datetime import datetime, timedelta
from io import BytesIO

import pytest
from flask import session
from flask.testing import FlaskClient
from werkzeug.security import check_password_hash, generate_password_hash

import routes
from app import app, db
from model import Admin, Placement, Student, PlacementApplication


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    app.config["MAIL_SERVER"] = "smtp.example.com"
    app.config["MAIL_PORT"] = 587
    app.config["MAIL_USERNAME"] = "test@example.com"
    app.config["MAIL_PASSWORD"] = "testpass"
    app.config["MAIL_DEFAULT_SENDER"] = "test@example.com"

    with app.app_context():
        db.session.remove()
        try:
            db.engine.dispose()
        except Exception:
            pass
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def set_csrf(client: FlaskClient, token: str = "test-csrf-token"):
    with client.session_transaction() as sess:
        sess["csrf_token"] = token
    return token


def create_student(email="student@example.com", password="SecurePass123!", st_id=1):
    student = Student(
        st_id=st_id,
        register_number=f"CEC23CS{st_id:03d}",
        name="Test Student",
        email=email,
        password=generate_password_hash(password),
        cgpa=8.5,
        department="Computer Science",
        year=3,
        number_of_arrears=0,
        programming_languages="Python",
        technical_skills="Flask",
        tools_technologies="Git",
    )
    db.session.add(student)
    db.session.commit()
    return student


def create_admin(email="admin@example.com", password="AdminPass123!", ad_id=1):
    admin = Admin(
        ad_id=ad_id,
        email=email,
        name="Test Admin",
        password=generate_password_hash(password),
    )
    db.session.add(admin)
    db.session.commit()
    return admin


def create_placement(admin_id=1, placeid=1):
    placement = Placement(
        placeid=placeid,
        cmpname="TestCorp",
        jobreq="Software Intern",
        package=5.0,
        date=datetime.utcnow() + timedelta(days=30),
        venue="On Campus",
        min_cgpa=7.0,
        department="Computer Science",
        allowed_year=3,
        max_arrears=1,
        required_programming_languages="Python, Java",
        required_technical_skills="Flask, REST",
        required_tools="Git",
        admin_id=admin_id,
    )
    db.session.add(placement)
    db.session.commit()
    return placement


class TestAuthenticationFlows:
    def test_student_login_success(self, client):
        create_student()
        token = set_csrf(client)

        response = client.post(
            "/student/login",
            data={"email": "student@example.com", "password": "SecurePass123!", "csrf_token": token},
            follow_redirects=False,
        )

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/studentdash")

    def test_student_login_csrf_protected(self, client):
        create_student()
        response = client.post(
            "/student/login",
            data={"email": "student@example.com", "password": "SecurePass123!"},
        )
        assert response.status_code == 400

    def test_admin_login_success(self, client):
        create_admin()
        token = set_csrf(client)

        response = client.post(
            "/admin/login",
            data={"email": "admin@example.com", "password": "AdminPass123!", "csrf_token": token},
            follow_redirects=False,
        )

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/admin_dashboard")

    def test_admin_login_csrf_protected(self, client):
        create_admin()
        response = client.post(
            "/admin/login",
            data={"email": "admin@example.com", "password": "AdminPass123!"},
        )
        assert response.status_code == 400


class TestPlacementApplication:
    def test_apply_placement_as_student(self, client):
        student = create_student()
        create_admin()
        placement = create_placement()
        token = set_csrf(client)

        client.post(
            "/student/login",
            data={"email": student.email, "password": "SecurePass123!", "csrf_token": token},
        )

        response = client.post(
            f"/apply/{placement.placeid}",
            data={"csrf_token": token},
            follow_redirects=False,
        )

        assert response.status_code == 302
        application = PlacementApplication.query.filter_by(student_id=student.st_id, placement_id=placement.placeid).first()
        assert application is not None
        assert application.status == "Applied"


class TestPasswordResetFlow:
    def test_password_reset_request_and_change(self, client, monkeypatch):
        student = create_student()
        monkeypatch.setattr(routes, "_send_html_email", lambda *args, **kwargs: (True, ""))
        token = set_csrf(client)

        response = client.post(
            "/student/forgot-password",
            data={"email": student.email, "csrf_token": token},
            follow_redirects=False,
        )
        assert response.status_code == 302
        student = Student.query.filter_by(email=student.email).first()
        assert student.password_reset_token is not None

        reset_response = client.post(
            f"/student/reset-password/{student.password_reset_token}",
            data={
                "password": "NewSecurePass123!",
                "confirm_password": "NewSecurePass123!",
                "csrf_token": token,
            },
            follow_redirects=False,
        )
        assert reset_response.status_code == 302
        student = Student.query.filter_by(email=student.email).first()
        assert check_password_hash(student.password, "NewSecurePass123!")
        assert student.password_reset_token is None

    def test_password_reset_csrf_required(self, client, monkeypatch):
        student = create_student()
        monkeypatch.setattr(routes, "_send_html_email", lambda *args, **kwargs: (True, ""))

        response = client.post(
            "/student/forgot-password",
            data={"email": student.email},
        )
        assert response.status_code == 400


class TestResumeUploadValidation:
    def test_resume_upload_rejects_invalid_pdf(self, client):
        student = create_student()
        token = set_csrf(client)
        client.post(
            "/student/login",
            data={"email": student.email, "password": "SecurePass123!", "csrf_token": token},
        )

        invalid_pdf = BytesIO(b"NOT_A_PDF_FILE")
        invalid_pdf.name = "resume.pdf"
        response = client.post(
            "/resume_enhancer",
            data={"resume_file": (invalid_pdf, "resume.pdf"), "target_role": "Developer", "csrf_token": token},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        assert response.status_code == 200
        assert b"Uploaded file is not a valid PDF" in response.data

    def test_resume_upload_requires_csrf(self, client):
        student = create_student()
        client.post(
            "/student/login",
            data={"email": student.email, "password": "SecurePass123!", "csrf_token": set_csrf(client)},
        )

        invalid_pdf = BytesIO(b"NOT_A_PDF_FILE")
        invalid_pdf.name = "resume.pdf"
        response = client.post(
            "/resume_enhancer",
            data={"resume_file": (invalid_pdf, "resume.pdf"), "target_role": "Developer"},
            content_type="multipart/form-data",
        )
        assert response.status_code == 400
