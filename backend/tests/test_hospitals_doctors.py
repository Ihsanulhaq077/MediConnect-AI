"""Phase 2 tests: hospital approval workflow, specialty catalogue, doctor
management with hospital data isolation."""
from uuid import uuid4

from sqlalchemy import select

from app.core.security import ROLE_HOSPITAL_STAFF, ROLE_PATIENT, ROLE_SUPER_ADMIN


def _register(client, email, role, name="Test User"):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "strong-pass-123", "full_name": name, "role": role},
    )
    assert r.status_code == 201, r.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_hospital(client, admin_headers, name="Mock City Hospital — synthetic data"):
    r = client.post(
        "/api/v1/hospitals",
        json={"name": name, "city": "Peshawar", "area": "University Road"},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    return r.json()


def _link_staff_to_hospital(email: str, hospital_id: str) -> None:
    """Directly link an existing staff user to a hospital (invite flow is later)."""
    import uuid as _uuid

    from app.models.hospital import HospitalStaff
    from app.models.user import User
    from tests.conftest import TestSession

    session = TestSession()
    su = session.scalar(select(User).where(User.email == email))
    session.add(HospitalStaff(user_id=su.id, hospital_id=_uuid.UUID(hospital_id)))
    session.commit()
    session.close()


def _login(client, email):
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_hospital_approval_workflow(client):
    admin = _register(client, "admin@example.com", ROLE_SUPER_ADMIN)
    patient = _register(client, "patient@example.com", ROLE_PATIENT)

    hospital = _create_hospital(client, admin)
    assert hospital["approval_status"] == "pending"

    # Not listed publicly while pending
    r = client.get("/api/v1/hospitals", headers=patient)
    assert r.status_code == 200
    assert all(h["id"] != hospital["id"] for h in r.json())

    # Super Admin approves → visible publicly
    r = client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)
    assert r.status_code == 200
    r = client.get("/api/v1/hospitals", headers=patient)
    assert any(h["id"] == hospital["id"] for h in r.json())

    # Patient cannot approve hospitals
    r = client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "rejected"}, headers=patient)
    assert r.status_code == 403


def test_specialty_catalogue(client):
    admin = _register(client, "admin2@example.com", ROLE_SUPER_ADMIN)
    r = client.post("/api/v1/specialties", json={"name": "Cardiology", "description": "Heart care"}, headers=admin)
    assert r.status_code == 201
    r = client.get("/api/v1/specialties")
    assert r.status_code == 200
    assert any(s["name"] == "Cardiology" for s in r.json())


def test_staff_creates_doctor_and_public_visibility(client):
    admin = _register(client, "admin3@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Hospital A — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    spec = client.post("/api/v1/specialties", json={"name": "Orthopedics"}, headers=admin).json()

    client.post(
        "/api/v1/auth/register",
        json={"email": "staff2@example.com", "password": "strong-pass-123", "full_name": "Staff Two", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital("staff2@example.com", hospital["id"])
    staff = _login(client, "staff2@example.com")

    # Staff creates a doctor inside their own hospital
    r = client.post(
        "/api/v1/doctors",
        json={
            "email": "dr.ahmad@example.test",
            "password": "doctor-pass-123",
            "full_name": "Dr. Ahmad (synthetic)",
            "qualification_text": "MBBS (synthetic record)",
            "specialty_ids": [spec["id"]],
            "primary_specialty_id": spec["id"],
        },
        headers=staff,
    )
    assert r.status_code == 201, r.text
    doctor = r.json()
    assert doctor["hospital_id"] == hospital["id"]
    assert doctor["approval_status"] == "pending"

    # Pending doctor not publicly visible
    patient = _register(client, "patient2@example.com", ROLE_PATIENT)
    r = client.get(f"/api/v1/doctors/{doctor['id']}", headers=patient)
    assert r.status_code == 404

    # Admin approves → is_verified flips to true
    r = client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "approved"}, headers=admin)
    assert r.status_code == 200 and r.json()["is_verified"] is True

    # Public list filtered by specialty finds the doctor
    r = client.get("/api/v1/doctors", params={"specialty_id": spec["id"]}, headers=patient)
    assert any(d["id"] == doctor["id"] for d in r.json())

    # Patient cannot approve doctors
    r = client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "rejected"}, headers=patient)
    assert r.status_code == 403


def test_doctor_data_isolation_between_hospitals(client):
    admin = _register(client, "admin5@example.com", ROLE_SUPER_ADMIN)
    hospital_a = _create_hospital(client, admin, name="Isolation A — synthetic")
    hospital_b = _create_hospital(client, admin, name="Isolation B — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital_a['id']}/status", json={"approval_status": "approved"}, headers=admin)
    client.patch(f"/api/v1/hospitals/{hospital_b['id']}/status", json={"approval_status": "approved"}, headers=admin)

    for email in ("staffa@example.com", "staffb@example.com"):
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "strong-pass-123", "full_name": email, "role": ROLE_HOSPITAL_STAFF},
        )
    _link_staff_to_hospital("staffa@example.com", hospital_a["id"])
    _link_staff_to_hospital("staffb@example.com", hospital_b["id"])
    staff_a = _login(client, "staffa@example.com")
    staff_b = _login(client, "staffb@example.com")

    r = client.post(
        "/api/v1/doctors",
        json={"email": "dr.isolated@example.test", "password": "doctor-pass-123", "full_name": "Dr. Iso"},
        headers=staff_a,
    )
    assert r.status_code == 201, r.text
    doctor = r.json()

    # Hospital B staff cannot see or update hospital A's doctor (404, not 403 — no existence leak)
    assert client.get(f"/api/v1/doctors/{doctor['id']}", headers=staff_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/doctors/{doctor['id']}",
            json={"bio": "attack"},
            headers=staff_b,
        ).status_code
        == 404
    )
    # Own-hospital staff can update
    assert client.patch(f"/api/v1/doctors/{doctor['id']}", json={"bio": "ok"}, headers=staff_a).status_code == 200


def test_unknown_specialty_rejected(client):
    admin = _register(client, "admin4@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Hospital C — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post(
        "/api/v1/auth/register",
        json={"email": "staff3@example.com", "password": "strong-pass-123", "full_name": "S3", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital("staff3@example.com", hospital["id"])
    staff = _login(client, "staff3@example.com")

    r = client.post(
        "/api/v1/doctors",
        json={"email": "dr.x@example.test", "password": "doctor-pass-123", "full_name": "Dr. X", "specialty_ids": [str(uuid4())]},
        headers=staff,
    )
    assert r.status_code == 400
