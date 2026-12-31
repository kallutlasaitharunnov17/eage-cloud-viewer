import sqlite3
import json
import numpy as np
from pathlib import Path


class NpEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super(NpEncoder, self).default(obj)


DB_PATH = Path(__file__).resolve().parents[2] / "vision2.db"


def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def drop_tables():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS processing_log")
    cursor.execute("DROP TABLE IF EXISTS result_logs")
    cursor.execute("DROP TABLE IF EXISTS result_images")
    cursor.execute("DROP TABLE IF EXISTS face_results")
    cursor.execute("DROP TABLE IF EXISTS pose_results")
    cursor.execute("DROP TABLE IF EXISTS object_results")
    cursor.execute("DROP TABLE IF EXISTS infrared_results")
    cursor.execute("DROP TABLE IF EXISTS scene_change_results")
    cursor.execute("DROP TABLE IF EXISTS received_images")
    conn.commit()
    conn.close()


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # ------------------ RECEIVED IMAGES ------------------
    # Consolidates all images from MQTT and serial port (replaces received_images/ and failed_images/ dirs)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS received_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT UNIQUE NOT NULL,
            source TEXT NOT NULL DEFAULT 'mqtt',  -- mqtt | serial
            path TEXT,
            data BLOB,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            gps_accuracy REAL DEFAULT 0.0,
            status TEXT DEFAULT 'NEW',  -- NEW | PROCESSING | DONE | FAILED
            failed_reason TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # ------------------ RESULT IMAGES ------------------
    # Stores annotated output images from each pipeline
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS result_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            pipeline TEXT NOT NULL,  -- face | pose | object | infrared | scene_change
            output_image_bytes BLOB,
            output_image_path TEXT,
            result_json TEXT,
            status TEXT DEFAULT 'SUCCESS',  -- SUCCESS | FAILED
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # ------------------ FACE RESULTS ------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS face_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            output_image_path TEXT,
            output_image_bytes BLOB,
            faces_detected INTEGER,
            result_json TEXT,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            status TEXT DEFAULT 'SUCCESS',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # ------------------ POSE RESULTS ------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pose_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            output_image_path TEXT,
            output_image_bytes BLOB,
            persons_detected INTEGER,
            distances TEXT,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            status TEXT DEFAULT 'SUCCESS',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # ------------------ OBJECT RESULTS ------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS object_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            output_image_path TEXT,
            output_image_bytes BLOB,
            objects_detected INTEGER,
            result_json TEXT,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            status TEXT DEFAULT 'SUCCESS',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # ------------------ INFRARED RESULTS ------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS infrared_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            output_image_path TEXT,
            output_image_bytes BLOB,
            objects_detected INTEGER,
            result_json TEXT,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            status TEXT DEFAULT 'SUCCESS',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # ------------------ SCENE CHANGE RESULTS ------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scene_change_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            output_image_path TEXT,
            output_image_bytes BLOB,
            change_score REAL DEFAULT 0.0,
            detected_changes INTEGER DEFAULT 0,
            result_json TEXT,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            status TEXT DEFAULT 'SUCCESS',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # ------------------ RESULT LOGS ------------------
    # Stores log entries from each pipeline (replaces results/*.txt files)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS result_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pipeline TEXT NOT NULL,  -- face_recognition | pose_distance | object_detection | infrared_detection | scene_change
            log_level TEXT DEFAULT 'INFO',  -- DEBUG | INFO | WARNING | ERROR | CRITICAL
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
        )
    """)

    # ------------------ PROCESSING LOG ------------------
    # Tracks processing events for each image
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS processing_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            input_image_id INTEGER NOT NULL,
            pipeline TEXT,
            event TEXT NOT NULL,  -- started | completed | failed | skipped
            details_json TEXT,
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (input_image_id) REFERENCES received_images(id)
        )
    """)

    # Run migrations to dynamically add columns if tables already exist
    migrations = [
        ("received_images", "source", "TEXT DEFAULT 'mqtt'"),
        ("received_images", "gps_accuracy", "REAL DEFAULT 0.0"),
        ("received_images", "failed_reason", "TEXT DEFAULT ''"),
        ("received_images", "status", "TEXT DEFAULT 'NEW'"),
        ("received_images", "latitude", "REAL DEFAULT 0.0"),
        ("received_images", "longitude", "REAL DEFAULT 0.0"),
    ]
    for table, col, col_type in migrations:
        try:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}")
        except sqlite3.OperationalError:
            pass

    conn.commit()
    conn.close()


# ==================== RECEIVED IMAGES ====================

def insert_received_image(filename, source="mqtt", path=None, data=None, latitude=0.0, longitude=0.0, gps_accuracy=0.0):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO received_images (filename, source, path, data, latitude, longitude, gps_accuracy, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'), datetime('now', 'localtime'))
    """, (filename, source, path, data, latitude, longitude, gps_accuracy))
    conn.commit()
    conn.close()


def get_new_images():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, filename, source, path, data, latitude, longitude, gps_accuracy
        FROM received_images
        WHERE status = 'NEW'
        ORDER BY created_at ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_image_by_id(image_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, filename, source, path, data, latitude, longitude, gps_accuracy, status
        FROM received_images WHERE id = ?
    """, (image_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def mark_processing(image_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE received_images
        SET status = 'PROCESSING', updated_at = datetime('now', 'localtime')
        WHERE id = ?
    """, (image_id,))
    conn.commit()
    conn.close()


def mark_done(image_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE received_images
        SET status = 'DONE', updated_at = datetime('now', 'localtime')
        WHERE id = ?
    """, (image_id,))
    conn.commit()
    conn.close()


def mark_failed(image_id, reason=""):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE received_images
        SET status = 'FAILED', failed_reason = ?, updated_at = datetime('now', 'localtime')
        WHERE id = ?
    """, (reason, image_id))
    conn.commit()
    conn.close()


def get_all_images(limit=None):
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT id, filename, source, path, latitude, longitude, status, created_at FROM received_images ORDER BY created_at DESC"
    params = []
    if limit is not None:
        query += " LIMIT ?"
        params.append(int(limit))
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_images_by_status(status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, filename, source, path, latitude, longitude, status, created_at
        FROM received_images WHERE status = ? ORDER BY created_at DESC
    """, (status,))
    rows = cursor.fetchall()
    conn.close()
    return rows


# ==================== RESULT IMAGES ====================

def insert_result_image(input_image_id, pipeline, output_image_bytes=None, output_image_path=None, result_json=None, status="SUCCESS"):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO result_images (input_image_id, pipeline, output_image_bytes, output_image_path, result_json, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, pipeline, output_image_bytes, output_image_path,
          json.dumps(result_json, cls=NpEncoder) if result_json else None, status))
    conn.commit()
    conn.close()


def get_result_images(input_image_id=None, pipeline=None):
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT id, input_image_id, pipeline, output_image_path, output_image_bytes, result_json, status, created_at FROM result_images"
    conditions = []
    params = []
    if input_image_id is not None:
        conditions.append("input_image_id = ?")
        params.append(input_image_id)
    if pipeline is not None:
        conditions.append("pipeline = ?")
        params.append(pipeline)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


# ==================== PIPELINE RESULTS ====================

def insert_face_result(input_image_id, output_path, results, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()
    if isinstance(results, dict) and "faces" in results:
        structured_results = results
        faces_len = len(results.get("faces", []))
    else:
        structured_results = {"latitude": latitude, "longitude": longitude, "faces": results}
        faces_len = len(results) if results else 0
    cursor.execute("""
        INSERT INTO face_results (input_image_id, output_image_path, output_image_bytes, faces_detected, result_json, latitude, longitude, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, output_path, output_image_bytes, faces_len,
          json.dumps(structured_results, cls=NpEncoder), latitude, longitude, status))
    conn.commit()
    conn.close()


def insert_pose_result(input_image_id, output_path, persons_detected, distances, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()
    if isinstance(distances, dict) and "distances" in distances:
        structured_distances = distances
    else:
        structured_distances = {"latitude": latitude, "longitude": longitude, "distances": distances}
    cursor.execute("""
        INSERT INTO pose_results (input_image_id, output_image_path, output_image_bytes, persons_detected, distances, latitude, longitude, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, output_path, output_image_bytes, persons_detected,
          json.dumps(structured_distances, cls=NpEncoder), latitude, longitude, status))
    conn.commit()
    conn.close()


def insert_object_result(input_image_id, output_path, objects_detected, results_json, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()
    if isinstance(results_json, dict) and "objects" in results_json:
        structured_results = results_json
    else:
        structured_results = {"latitude": latitude, "longitude": longitude, "objects": results_json}
    cursor.execute("""
        INSERT INTO object_results (input_image_id, output_image_path, output_image_bytes, objects_detected, result_json, latitude, longitude, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, output_path, output_image_bytes, objects_detected,
          json.dumps(structured_results, cls=NpEncoder), latitude, longitude, status))
    conn.commit()
    conn.close()


def insert_infrared_result(input_image_id, output_path, objects_detected, results_json, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()
    if isinstance(results_json, dict) and ("infrared_objects" in results_json or "objects" in results_json):
        structured_results = results_json
    else:
        structured_results = {"latitude": latitude, "longitude": longitude, "infrared_objects": results_json}
    cursor.execute("""
        INSERT INTO infrared_results (input_image_id, output_image_path, output_image_bytes, objects_detected, result_json, latitude, longitude, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, output_path, output_image_bytes, objects_detected,
          json.dumps(structured_results, cls=NpEncoder), latitude, longitude, status))
    conn.commit()
    conn.close()


def insert_scene_change_result(input_image_id, output_path, change_score, detected_changes, result_json, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO scene_change_results (input_image_id, output_image_path, output_image_bytes, change_score, detected_changes, result_json, latitude, longitude, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, output_path, output_image_bytes, change_score, detected_changes,
          json.dumps(result_json, cls=NpEncoder), latitude, longitude, status))
    conn.commit()
    conn.close()


# ==================== RESULT LOGS ====================

def insert_result_log(pipeline, log_level, message):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO result_logs (pipeline, log_level, message, created_at)
        VALUES (?, ?, ?, datetime('now', 'localtime'))
    """, (pipeline, log_level, message))
    conn.commit()
    conn.close()


def get_result_logs(pipeline=None, log_level=None, limit=100):
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT id, pipeline, log_level, message, created_at FROM result_logs"
    conditions = []
    params = []
    if pipeline is not None:
        conditions.append("pipeline = ?")
        params.append(pipeline)
    if log_level is not None:
        conditions.append("log_level = ?")
        params.append(log_level)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


# ==================== PROCESSING LOG ====================

def insert_processing_event(input_image_id, pipeline, event, details=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO processing_log (input_image_id, pipeline, event, details_json, created_at)
        VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
    """, (input_image_id, pipeline, event,
          json.dumps(details, cls=NpEncoder) if details else None))
    conn.commit()
    conn.close()


def get_processing_events(input_image_id=None, pipeline=None, event=None):
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT id, input_image_id, pipeline, event, details_json, created_at FROM processing_log"
    conditions = []
    params = []
    if input_image_id is not None:
        conditions.append("input_image_id = ?")
        params.append(input_image_id)
    if pipeline is not None:
        conditions.append("pipeline = ?")
        params.append(pipeline)
    if event is not None:
        conditions.append("event = ?")
        params.append(event)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY created_at ASC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


# ==================== UTILITY ====================

def clear_all_data():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM processing_log")
    cursor.execute("DELETE FROM result_logs")
    cursor.execute("DELETE FROM result_images")
    cursor.execute("DELETE FROM face_results")
    cursor.execute("DELETE FROM pose_results")
    cursor.execute("DELETE FROM object_results")
    cursor.execute("DELETE FROM infrared_results")
    cursor.execute("DELETE FROM scene_change_results")
    cursor.execute("DELETE FROM received_images")
    conn.commit()
    conn.close()


def get_stats():
    conn = get_connection()
    cursor = conn.cursor()
    stats = {}
    cursor.execute("SELECT COUNT(*) FROM received_images")
    stats["total_images"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM received_images WHERE status = 'NEW'")
    stats["new_images"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM received_images WHERE status = 'PROCESSING'")
    stats["processing_images"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM received_images WHERE status = 'DONE'")
    stats["done_images"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM received_images WHERE status = 'FAILED'")
    stats["failed_images"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM result_images")
    stats["total_result_images"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM result_logs")
    stats["total_log_entries"] = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM processing_log")
    stats["total_processing_events"] = cursor.fetchone()[0]
    conn.close()
    return stats


print("DB PATH:", DB_PATH.resolve())
