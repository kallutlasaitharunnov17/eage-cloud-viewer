


import os
import cv2
import numpy as np
import faiss
import logging
import insightface
from insightface.app import FaceAnalysis
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import time
import json
from db.db import get_connection


# ------------------- Configuration ---------------------
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIMILARITY_THRESHOLD = 0.6
KNOWN_FACES_NPZ = os.path.join(APP_ROOT, 'models', 'face_embeddings.npz')  # Should contain 'embeddings' and 'names'
IMAGE_FOLDER = "input"
processed_files = set()

# ------------------- Logging ---------------------
os.makedirs("results", exist_ok=True)
log_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

file_handler = logging.FileHandler('results/recognition_log.txt', mode='a')
file_handler.setFormatter(log_formatter)

console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)

logger = logging.getLogger("InsightFaceMonitor")
logger.setLevel(logging.INFO)
logger.addHandler(file_handler)
logger.addHandler(console_handler)



# ------------------- FAISS Index Load ---------------------
def load_faiss_index(npz_path):
    data = np.load(npz_path)
    embeddings = data['embeddings']
    names = data['names']
    faiss.normalize_L2(embeddings)
    index = faiss.IndexFlatIP(embeddings.shape[1])  # Cosine similarity
    index.add(embeddings)
    return index, names

# ------------------- Face Recognition ---------------------
def recognize_face(embedding, index, names, threshold):
    if len(names) == 0:
        return "Unknown", 0.0
    vec = np.ascontiguousarray(embedding, dtype=np.float32).reshape(1, -1)
    faiss.normalize_L2(vec)
    distances, indices = index.search(vec, 1)
    similarity = float(distances[0][0])
    best_match_idx = int(indices[0][0])
    if best_match_idx >= 0 and similarity > threshold:
        return str(names[best_match_idx]), similarity
    return "Unknown", similarity

# ------------------- Load Models ---------------------
logger.info("Loading InsightFace and FAISS index...")
model = FaceAnalysis(name='buffalo_l', providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
model.prepare(ctx_id=0, det_size=(640, 640))

try:
    faiss_index, known_names = load_faiss_index(KNOWN_FACES_NPZ)
    logger.info(f"Loaded {len(known_names)} known face(s).")
except Exception as e:
    logger.error(f"Failed to load FAISS index: {e}")
    exit(1)

# ------------------- Image Handler ---------------------
def recognize_faces_in_image(image_input):
    if isinstance(image_input, str):
        image = cv2.imread(image_input)
    else:
        image = image_input.copy() if image_input is not None else None

    if image is None:
        logger.warning("Failed to load image")
        return None, []

    rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    faces = model.get(rgb_image)

    results = []

    if not faces:
        return image, results

    for face in faces:
        x1, y1, x2, y2 = face.bbox.astype(int)
        name = "Unknown"
        similarity = None
        color = (0, 0, 255)

        if hasattr(face, "embedding"):
            name, similarity = recognize_face(
                face.embedding,
                faiss_index,
                known_names,
                SIMILARITY_THRESHOLD
            )
            if name != "Unknown":
                color = (0, 255, 0)

        results.append({
            "name": name,
            "similarity": similarity,
            "bbox": [x1, y1, x2, y2]
        })

        label = f"{name} ({similarity:.2f})" if similarity is not None else name
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        cv2.putText(image, label, (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    return image, results





# ------------------- Watchdog Handler ---------------------
class NewImageHandler(FileSystemEventHandler):
    def __init__(self, processed):
        self.processed = processed

    def on_created(self, event):
        if not event.is_directory and event.src_path.lower().endswith(('.jpg', '.jpeg', '.png')):
            image_path = event.src_path
            if image_path not in self.processed:
                logger.info(f"New image detected: {image_path}")
                time.sleep(0.5)  # Allow file to fully write
                recognize_faces_in_image(image_path)
                self.processed.add(image_path)

# ------------------- Start Folder Monitoring ---------------------
# if __name__ == "__main__":
#     logger.info("Starting folder monitoring...")
#     event_handler = NewImageHandler(processed_files)
#     observer = Observer()
#     observer.schedule(event_handler, IMAGE_FOLDER, recursive=False)

#     try:
#         observer.start()
#         while True:
#             time.sleep(1)
#     except KeyboardInterrupt:
#         logger.info("Stopping monitoring...")
#         observer.stop()
#     observer.join()
