# import sqlite3
# from pathlib import Path

# DB_PATH = Path("vision.db")


# def get_connection():
#     return sqlite3.connect(DB_PATH, check_same_thread=False)


# def init_db():
#     conn = get_connection()
#     cursor = conn.cursor()

#     # Input images
#     cursor.execute("""
#         CREATE TABLE IF NOT EXISTS images (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             filename TEXT UNIQUE,
#             path TEXT,
#             processed INTEGER DEFAULT 0,
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#         )
#     """)

#     # Face recognition results
#     cursor.execute("""
#         CREATE TABLE IF NOT EXISTS face_results (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             input_image TEXT,
#             output_image TEXT,
#             result_json TEXT,
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#         )
#     """)

#     # Pose distance results
#     cursor.execute("""
#         CREATE TABLE IF NOT EXISTS pose_results (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             input_image TEXT,
#             output_image TEXT,
#             distances TEXT,
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#         )
#     """)

#     # Object detection results
#     cursor.execute("""
#         CREATE TABLE IF NOT EXISTS object_results (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             input_image TEXT,
#             output_image TEXT,
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#         )
#     """)

#     conn.commit()
#     conn.close()

# def image_exists(filename):
#     conn = get_connection()
#     cursor = conn.cursor()

#     cursor.execute(
#         "SELECT 1 FROM images WHERE filename = ?",
#         (filename,)
#     )

#     result = cursor.fetchone()
#     conn.close()
#     return result is not None


# def add_image(filename, path):
#     conn = get_connection()
#     cursor = conn.cursor()

#     cursor.execute(
#         "INSERT OR IGNORE INTO images (filename, path) VALUES (?, ?)",
#         (filename, path)
#     )

#     conn.commit()
#     conn.close()


# def is_processed(filename):
#     conn = get_connection()
#     cursor = conn.cursor()

#     cursor.execute(
#         "SELECT processed FROM images WHERE filename = ?",
#         (filename,)
#     )

#     row = cursor.fetchone()
#     conn.close()

#     return row is not None and row[0] == 1


# def mark_processed(filename):
#     conn = get_connection()
#     cursor = conn.cursor()

#     cursor.execute(
#         "UPDATE images SET processed = 1 WHERE filename = ?",
#         (filename,)
#     )

#     conn.commit()
#     conn.close()


# def add_face_result(input_image, output_image, result_json):
#     conn = get_connection()
#     cursor = conn.cursor()
#     cursor.execute(
#         "INSERT INTO face_results (input_image, output_image, result_json) VALUES (?, ?, ?)",
#         (input_image, output_image, result_json)
#     )
#     conn.commit()
#     conn.close()

# def add_pose_result(input_image, output_image, distances):
#     conn = get_connection()
#     cursor = conn.cursor()
#     cursor.execute(
#         "INSERT INTO pose_results (input_image, output_image, distances) VALUES (?, ?, ?)",
#         (input_image, output_image, str(distances))
#     )
#     conn.commit()
#     conn.close()

# def add_object_result(input_image, output_image):
#     conn = get_connection()
#     cursor = conn.cursor()
#     cursor.execute(
#         "INSERT INTO object_results (input_image, output_image) VALUES (?, ?)",
#         (input_image, output_image)
#     )
#     conn.commit()
#     conn.close()


# def clear_all_data():
#     conn = get_connection()
#     cursor = conn.cursor()

#     cursor.execute("DELETE FROM images, face_results, pose_results, object_results")
#     conn.commit()
#     conn.close()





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

DB_PATH = Path("vision2.db")


def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def drop_tables():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS face_results")
    cursor.execute("DROP TABLE IF EXISTS pose_results")
    cursor.execute("DROP TABLE IF EXISTS object_results")
    cursor.execute("DROP TABLE IF EXISTS infrared_results")
    cursor.execute("DROP TABLE IF EXISTS input_images")
    conn.commit()
    conn.close()


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # ------------------ INPUT IMAGES ------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS input_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT UNIQUE NOT NULL,
            path TEXT,
            data BLOB,
            latitude REAL DEFAULT 0.0,
            longitude REAL DEFAULT 0.0,
            status TEXT DEFAULT 'NEW',  -- NEW | PROCESSING | DONE | FAILED
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
            status TEXT DEFAULT 'SUCCESS',  -- SUCCESS | FAILED
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (input_image_id) REFERENCES input_images(id)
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (input_image_id) REFERENCES input_images(id)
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (input_image_id) REFERENCES input_images(id)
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (input_image_id) REFERENCES input_images(id)
        )
    """)

    # Run migrations to dynamically add columns if tables already exist
    for table in ["input_images", "face_results", "pose_results", "object_results", "infrared_results"]:
        for col in ["latitude", "longitude"]:
            try:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col} REAL DEFAULT 0.0")
            except sqlite3.OperationalError:
                pass

    conn.commit()
    conn.close()

def insert_input_image(filename, path=None, data=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO input_images (filename, path, data, latitude, longitude)
        VALUES (?, ?, ?, ?, ?)
    """, (filename, path, data, latitude, longitude))

    conn.commit()
    conn.close()



def get_new_images():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, filename, path, data, latitude, longitude
        FROM input_images
        WHERE status = 'NEW'
        ORDER BY created_at ASC
    """)

    rows = cursor.fetchall()
    conn.close()
    return rows


def mark_processing(image_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE input_images
        SET status = 'PROCESSING',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (image_id,))

    conn.commit()
    conn.close()



def mark_done(image_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE input_images
        SET status = 'DONE',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (image_id,))

    conn.commit()
    conn.close()



def mark_failed(image_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE input_images
        SET status = 'FAILED',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (image_id,))

    conn.commit()
    conn.close()




def insert_face_result(input_image_id, output_path, results, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()

    if isinstance(results, dict) and "faces" in results:
        structured_results = results
        faces_len = len(results.get("faces", []))
    else:
        structured_results = {
            "latitude": latitude,
            "longitude": longitude,
            "faces": results
        }
        faces_len = len(results) if results else 0

    cursor.execute("""
        INSERT INTO face_results (
            input_image_id,
            output_image_path,
            output_image_bytes,
            faces_detected,
            result_json,
            latitude,
            longitude,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        input_image_id,
        output_path,
        output_image_bytes,
        faces_len,
        json.dumps(structured_results, cls=NpEncoder),
        latitude,
        longitude,
        status
    ))
    conn.commit()
    conn.close()

def insert_pose_result(input_image_id, output_path, persons_detected, distances, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()

    if isinstance(distances, dict) and "distances" in distances:
        structured_distances = distances
    else:
        structured_distances = {
            "latitude": latitude,
            "longitude": longitude,
            "distances": distances
        }

    cursor.execute("""
        INSERT INTO pose_results (
            input_image_id,
            output_image_path,
            output_image_bytes,
            persons_detected,
            distances,
            latitude,
            longitude,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        input_image_id,
        output_path,
        output_image_bytes,
        persons_detected,
        json.dumps(structured_distances, cls=NpEncoder),
        latitude,
        longitude,
        status
    ))
    conn.commit()
    conn.close()

def insert_object_result(input_image_id, output_path, objects_detected, results_json, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()

    if isinstance(results_json, dict) and "objects" in results_json:
        structured_results = results_json
    else:
        structured_results = {
            "latitude": latitude,
            "longitude": longitude,
            "objects": results_json
        }

    cursor.execute("""
        INSERT INTO object_results (
            input_image_id,
            output_image_path,
            output_image_bytes,
            objects_detected,
            result_json,
            latitude,
            longitude,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        input_image_id,
        output_path,
        output_image_bytes,
        objects_detected,
        json.dumps(structured_results, cls=NpEncoder),
        latitude,
        longitude,
        status
    ))
    conn.commit()
    conn.close()

def insert_infrared_result(input_image_id, output_path, objects_detected, results_json, status="SUCCESS", output_image_bytes=None, latitude=0.0, longitude=0.0):
    conn = get_connection()
    cursor = conn.cursor()

    if isinstance(results_json, dict) and "objects" in results_json:
        structured_results = results_json
    else:
        structured_results = {
            "latitude": latitude,
            "longitude": longitude,
            "infrared_objects": results_json
        }

    cursor.execute("""
        INSERT INTO infrared_results (
            input_image_id,
            output_image_path,
            output_image_bytes,
            objects_detected,
            result_json,
            latitude,
            longitude,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        input_image_id,
        output_path,
        output_image_bytes,
        objects_detected,
        json.dumps(structured_results, cls=NpEncoder),
        latitude,
        longitude,
        status
    ))
    conn.commit()
    conn.close()

def clear_all_data():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM input_images")
    cursor.execute("DELETE FROM face_results")
    cursor.execute("DELETE FROM pose_results")
    cursor.execute("DELETE FROM object_results")
    cursor.execute("DELETE FROM infrared_results")
    conn.commit()
    conn.close()

print("DB PATH:", DB_PATH.resolve())
