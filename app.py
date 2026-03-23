from flask import Flask, jsonify, render_template, request
import requests
import time
import os
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)

API_KEY = os.getenv("API_KEY")
BASE_URL = os.getenv("BASE_URL")

HEADERS = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json"
}

CACHE_TTL_SECONDS = 60

dashboard_cache = {
    "timestamp": 0,
    "data": None
}


# Function that makes sure the API retries if there are temporary errors
def make_request(method, url, **kwargs):
    no_of_retries = 5
    delay = 1

    for attempt in range(no_of_retries):
        try:
            response = requests.request(
                method,
                url,
                headers=HEADERS,
                timeout=15,
                **kwargs
            )

            if response.status_code in (429, 500, 503):
                if attempt < no_of_retries - 1:
                    time.sleep(delay)
                    delay *= 2
                    continue

            response.raise_for_status()
            return response

        except requests.RequestException:
            if attempt == no_of_retries - 1:
                raise
            time.sleep(delay)
            delay *= 2


# Function to fetch all the patients
def fetch_all():
    patients = []
    page = 1
    limit = 20

    while True:
        url = f"{BASE_URL}/patients?page={page}&limit={limit}"
        response = make_request("GET", url)
        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Invalid API response format: expected a JSON object")

        data = payload.get("data", [])
        pagination = payload.get("pagination", {})

        if not isinstance(data, list):
            data = []

        if not isinstance(pagination, dict):
            pagination = {}

        for patient in data:
            if isinstance(patient, dict):
                patients.append(patient)

        if not pagination.get("hasNext", False):
            break

        page += 1
        time.sleep(0.2)

    return patients


# Function to implement Blood Pressure Parsing
def parse_bp(bp_value):
    if bp_value is None:
        return None, None, True

    if not isinstance(bp_value, str):
        bp_value = str(bp_value)

    bp_value = bp_value.strip()
    if not bp_value or "/" not in bp_value:
        return None, None, True

    parts = bp_value.split("/")
    if len(parts) != 2:
        return None, None, True

    systolic_str = parts[0].strip()
    diastolic_str = parts[1].strip()

    if not systolic_str or not diastolic_str:
        return None, None, True

    if not systolic_str.isdigit() or not diastolic_str.isdigit():
        return None, None, True

    return int(systolic_str), int(diastolic_str), False


# Function to calculate the BP risk
def bp_score(bp_value):
    systolic, diastolic, invalid = parse_bp(bp_value)

    if invalid:
        return 0, True

    if systolic >= 140 or diastolic >= 90:
        return 4, False
    elif 130 <= systolic <= 139 or 80 <= diastolic <= 89:
        return 3, False
    elif 120 <= systolic <= 129 and diastolic < 80:
        return 2, False
    elif systolic < 120 and diastolic < 80:
        return 1, False

    return 0, True


# Function to implement temperature parsing and scoring
def temp_score(temp_value):
    if temp_value is None or temp_value == "":
        return 0, True, None

    try:
        temp = float(temp_value)
    except (ValueError, TypeError):
        return 0, True, None

    if temp <= 99.5:
        return 0, False, temp
    elif 99.6 <= temp <= 100.9:
        return 1, False, temp
    elif temp >= 101.0:
        return 2, False, temp

    return 0, False, temp


# Function to implement the age scoring and parsing
def age_score(age_value):
    if age_value is None or age_value == "":
        return 0, True, None

    try:
        age = int(age_value)
    except (ValueError, TypeError):
        return 0, True, None

    if age > 65:
        return 2, False, age
    elif age >= 0:
        return 1, False, age

    return 0, True, None


# Function to evaluate the report of a single patient
def evaluate_patient(patient):
    patient_id = patient.get("patient_id")

    bp_points, bp_invalid = bp_score(patient.get("blood_pressure"))
    temp_points, temp_invalid, parsed_temp = temp_score(patient.get("temperature"))
    age_points, age_invalid, parsed_age = age_score(patient.get("age"))

    total_score = bp_points + temp_points + age_points

    has_data_issue = bp_invalid or temp_invalid or age_invalid
    has_fever = parsed_temp is not None and parsed_temp >= 99.6
    is_high_risk = total_score >= 4

    return {
        "patient_id": patient_id,
        "age": patient.get("age"),
        "blood_pressure": patient.get("blood_pressure"),
        "temperature": patient.get("temperature"),
        "total_score": total_score,
        "high_risk": is_high_risk,
        "fever": has_fever,
        "data_quality_issue": has_data_issue
    }


# Function to process all the patients
def process_patients(patients):
    high_risk_patients = []
    fever_patients = []
    data_quality_issues = []
    enriched_patients = []

    for patient in patients:
        result = evaluate_patient(patient)
        pid = result["patient_id"]

        enriched_patients.append(result)

        if result["high_risk"]:
            high_risk_patients.append(pid)

        if result["fever"]:
            fever_patients.append(pid)

        if result["data_quality_issue"]:
            data_quality_issues.append(pid)

    return {
        "patients": enriched_patients,
        "summary": {
            "high_risk_patients": high_risk_patients,
            "fever_patients": fever_patients,
            "data_quality_issues": data_quality_issues
        }
    }


# Function to send POST request
def submit(payload):
    url = f"{BASE_URL}/submit-assessment"
    response = make_request("POST", url, json=payload)
    return response.json()


def get_dashboard_data(force_refresh=False):
    global dashboard_cache

    now = time.time()
    cache_valid = (
        dashboard_cache["data"] is not None
        and (now - dashboard_cache["timestamp"] < CACHE_TTL_SECONDS)
    )

    if not force_refresh and cache_valid:
        return dashboard_cache["data"]

    patients = fetch_all()
    dashboard_data = process_patients(patients)

    dashboard_cache["timestamp"] = now
    dashboard_cache["data"] = dashboard_data

    return dashboard_data


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/dashboard-data", methods=["GET"])
def dashboard_data():
    try:
        refresh = request.args.get("refresh") == "1"
        data = get_dashboard_data(force_refresh=refresh)
        return jsonify(data)
    except Exception as e:
        return jsonify({
            "error": "Failed to load dashboard data",
            "details": str(e)
        }), 500


@app.route("/submit-assessment", methods=["POST"])
def submit_assessment():
    try:
        refresh = request.args.get("refresh") == "1"
        dashboard_data_result = get_dashboard_data(force_refresh=refresh)
        payload = dashboard_data_result["summary"]

        result = submit(payload)

        return jsonify({
            "message": "Assessment submitted successfully",
            "submitted_payload": payload,
            "api_response": result
        })
    except Exception as e:
        return jsonify({
            "error": "Failed to submit assessment",
            "details": str(e)
        }), 500


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "cache_active": dashboard_cache["data"] is not None,
        "cache_age_seconds": round(time.time() - dashboard_cache["timestamp"], 2)
        if dashboard_cache["data"] is not None else None
    })


if __name__ == "__main__":
    app.run(debug=True)