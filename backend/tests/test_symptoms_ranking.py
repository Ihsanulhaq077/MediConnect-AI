"""Tests for Phase 4 (ranking engine) + Phase 5 (symptom analysis)."""
from app.core.security import ROLE_PATIENT, ROLE_SUPER_ADMIN
from app.services.ranking import rank_doctors
from app.services.symptoms import MockSymptomProvider, detect_emergency
from tests.test_hospitals_doctors import _create_hospital, _link_staff_to_hospital, _login, _register


def test_ranking_deterministic_and_missing_data_not_negative():
    """docs/05 §3.2–3.3: deterministic order; missing data never penalizes."""
    a = dict(
        doctor_id="d1", full_name="Dr. Alpha",
        years_experience=10, open_slots_next_7d=5,
        hospital_city="Peshawar", hospital_area="University Road",
        consultation_fee=3000, avg_rating=4.5, rating_count=20,
    )
    b = dict(doctor_id="d2", full_name="Dr. Beta",
        years_experience=None, open_slots_next_7d=0,
        hospital_city="Peshawar", hospital_area="Hayatabad",
        consultation_fee=None, avg_rating=None, rating_count=0,
    )
    results = rank_doctors([_cand(a), _cand(b)], wanted_city="Peshawar", wanted_area=None)

    # deterministic ordering
    results2 = rank_doctors([_cand(a), _cand(b)], wanted_city="Peshawar", wanted_area=None)
    assert [r.candidate.full_name for r in results] == [r.candidate.full_name for r in results2]

    # New/less-data doctor (Beta) must not be penalized below Alpha solely due to NULL fields
    names = [r.candidate.full_name for r in results]
    assert names[0] == "Dr. Alpha", names  # Alpha has more distinguishing signal
    assert names[1] == "Dr. Beta"
    beta = [r for r in results if r.candidate.full_name == "Dr. Beta"][0]
    assert beta.score > 0
    fee_note = [c.note for c in beta.criteria if c.criterion == "fee"][0]
    assert "not considered" in fee_note


def test_ranking_weights_tunable():
    c = [
        _cand(dict(doctor_id="x", full_name="X", years_experience=30, open_slots_next_7d=0,
                   hospital_city="Peshawar", hospital_area=None,
                   consultation_fee=None, avg_rating=None, rating_count=0)),
        _cand(dict(doctor_id="y", full_name="Y", years_experience=1, open_slots_next_7d=20,
                   hospital_city="Peshawar", hospital_area=None,
                   consultation_fee=None, avg_rating=None, rating_count=0)),
    ]
    r1 = rank_doctors(c)
    r2 = rank_doctors(c, weights={"experience": 0.9, "availability": 0.05})
    assert r1[0].candidate.full_name != r2[0].candidate.full_name  # weights change the order


def _cand(d: dict):
    from app.services.ranking import DoctorCandidate
    return DoctorCandidate(**d)


def test_detect_emergency_recall_over_precision():
    """docs/05 §2.3: red-flag scan recalls emergencies; false alarms acceptable."""
    flagged, reasons = detect_emergency("Chest pain and shortness of breath")
    assert flagged is True and "breathing difficulty" in reasons

    flagged2, reasons2 = detect_emergency("I have a slight headache")
    assert flagged2 is False

    flagged3, reasons3 = detect_emergency("Heavy uncontrolled bleeding after an accident")
    assert flagged3 is True and "major trauma" in reasons3


def test_mock_provider_emergency_banner():
    provider = MockSymptomProvider()
    result = provider.analyze("Crushing chest pain since morning", emergency_hits=["chest pain"])
    assert result.emergency_flag is True
    assert result.mode == "mock"
    assert "emergency" in result.rationale.lower() or "urgent" in result.rationale.lower()


def test_symptoms_analyze_endpoint(client):
    admin = _register(client, "admin-sx@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Symptoms Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post("/api/v1/auth/register", json={"email": "staff-sx@example.com", "password": "strong-pass-123", "full_name": "SX", "role": "hospital_staff"})
    _link_staff_to_hospital("staff-sx@example.com", hospital["id"])
    staff = _login(client, "staff-sx@example.com")
    spec = client.post("/api/v1/specialties", json={"name": "Dermatology"}, headers=admin).json()
    client.post("/api/v1/auth/register", json={"email": "dr-skin@example.test", "password": "p1234567", "full_name": "Dr. Skin", "specialty_ids": [spec["id"]], "primary_specialty_id": spec["id"]}, headers=staff)
    r = client.post("/api/v1/doctors", json={"email": "dr-skin@example.test", "password": "p1234567", "full_name": "Dr. Skin", "specialty_ids": [spec["id"]], "primary_specialty_id": spec["id"]}, headers=staff)
    doctor = r.json()
    client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "approved"}, headers=admin)

    patient = _register(client, "patient-sx@example.com", ROLE_PATIENT)
    r = client.post(
        "/api/v1/symptoms/analyze",
        params={"text": "Itchy rash on my arms for three days"},
        headers=patient,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["emergency_flag"] is False
    assert body["mode"] == "mock"
    assert body["primary_specialty"] == "Dermatology"  # validated against real DB specialty
    assert body["guidance"]
    assert "Dermatology" in body["rationale"]

    # log persisted
    from app.models.scheduling import SymptomsAnalysisLog
    from tests.conftest import TestSession
    from sqlalchemy import select
    session = TestSession()
    logs = list(session.scalars(select(SymptomsAnalysisLog)))
    session.close()
    assert len(logs) == 1
    assert logs[0].mode == "mock"
    assert logs[0].is_emergency_flag is False


def test_symptoms_emergency_path(client):
    patient = _register(client, "patient-em@example.com", ROLE_PATIENT)
    r = client.post(
        "/api/v1/symptoms/analyze",
        params={"text": "Severe chest pain and cannot breathe"},
        headers=patient,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["emergency_flag"] is True
    assert "emergency" in body["rationale"].lower()
