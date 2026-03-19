from flask import Flask, jsonify, send_from_directory
import requests
import mysql.connector
from mysql.connector import Error
from flask_cors import CORS
import os

app = Flask(__name__)
CORS(app)

def get_db():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="pacs_hms",
            raise_on_warnings=True
        )
        return conn
    except Error as e:
        raise RuntimeError(f"MySQL connection failed: {e}")

@app.route("/health")
def health():
    return jsonify({"status": "backend running"})

@app.route("/sync")
def sync_studies():
    orthanc_auth = None

    try:
        res = requests.get("http://localhost:8042/studies", auth=orthanc_auth, timeout=10)
        res.raise_for_status()
        study_ids = res.json()
    except requests.RequestException as e:
        return jsonify({"error": "Cannot reach Orthanc", "details": str(e)}), 503

    if not study_ids:
        return jsonify({"message": "No studies in Orthanc", "saved": 0})

    conn = None
    cursor = None
    saved = 0

    try:
        conn = get_db()
        cursor = conn.cursor()

        for sid in study_ids:
            try:
                detail_res = requests.get(f"http://localhost:8042/studies/{sid}", auth=orthanc_auth, timeout=8)
                detail_res.raise_for_status()
                detail = detail_res.json()

                main_tags = detail.get("MainDicomTags", {})
                patient_tags = detail.get("PatientMainDicomTags", {})

                cursor.execute(
                    """
                    INSERT IGNORE INTO radiology_studies
                    (orthanc_study_id, patient_name, study_date, modality)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        sid,
                        patient_tags.get("PatientName", "Unknown"),
                        main_tags.get("StudyDate", None),
                        main_tags.get("Modality", None)
                    )
                )
                if cursor.rowcount > 0:
                    saved += 1

            except Exception as e:
                print(f"Study {sid} failed: {e}")
                continue

        conn.commit()
        return jsonify({
            "message": "Sync done",
            "orthanc_studies": len(study_ids),
            "newly_added": saved
        })

    except Error as e:
        if conn:
            conn.rollback()
        return jsonify({"error": f"DB error: {str(e)}"}), 500
    finally:
        if cursor: cursor.close()
        if conn and conn.is_connected(): conn.close()

@app.route("/fetch")
def fetch_studies():
    conn = None
    cursor = None
    try:
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT orthanc_study_id, patient_name, study_date, modality
            FROM radiology_studies
            ORDER BY id DESC
        """)
        rows = cursor.fetchall()
        return jsonify(rows)
    except Error as e:
        return jsonify({"error": f"Failed to fetch from MySQL: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"error": f"Unexpected error: {str(e)}"}), 500
    finally:
        if cursor: cursor.close()
        if conn and conn.is_connected(): conn.close()

@app.route("/study-details/<path:uid>")
def get_study_details(uid):
    orthanc_auth = None

    try:
        # Step 1: Get all Orthanc studies
        res = requests.get("http://localhost:8042/studies", auth=orthanc_auth, timeout=10)
        res.raise_for_status()
        study_ids = res.json()

        matched = None

        # Step 2: Find study by StudyInstanceUID
        for sid in study_ids:
            d = requests.get(f"http://localhost:8042/studies/{sid}", auth=orthanc_auth, timeout=10).json()
            main_tags = d.get("MainDicomTags", {})
            if main_tags.get("StudyInstanceUID") == uid:
                matched = d
                break

        if not matched:
            return jsonify({"error": "Study not found in Orthanc"}), 404

        all_details = {}

        patient_tags = matched.get("PatientMainDicomTags", {})
        all_details.update(patient_tags)

        main_tags = matched.get("MainDicomTags", {})
        all_details.update(main_tags)

        all_details["ModalitiesInStudy"] = ", ".join(matched.get("ModalitiesInStudy", []))
        all_details["NumberOfSeries"] = matched.get("NumberOfSeries", "Unknown")
        all_details["NumberOfInstances"] = matched.get("NumberOfInstances", "Unknown")

        return jsonify(all_details)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/")
def serve_index():
    if os.path.exists("index.html"):
        return send_from_directory('.', "index.html")
    return "index.html not found", 404

if __name__ == "__main__":
    print("Flask backend running at http://127.0.0.1:5000")
    app.run(debug=True, port=5000)