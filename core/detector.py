import cv2
import time
import os
import numpy as np
import threading
import queue
from datetime import datetime
from collections import deque
from ultralytics import YOLO
from database.db_manager import insert_warning, update_traffic_count, log_vehicle_passage


class VideoStream:
   
    def __init__(self, src=0):
        self.stream = cv2.VideoCapture(src)
        if src == 0:
            self.stream.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.stream.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.stream.set(cv2.CAP_PROP_FPS, 30)
        
        (self.grabbed, self.frame) = self.stream.read()
        self.stopped = False
        self.lock = threading.Lock() # Khóa an toàn luồng

    def start(self):
        threading.Thread(target=self.update, args=(), daemon=True).start()
        return self

    def update(self):
        while not self.stopped:
            if not self.stream.isOpened():
                self.stop()
                return
            (grabbed, frame) = self.stream.read()
            if not grabbed:
                self.stop()
                return

            with self.lock:
                self.grabbed = grabbed
                self.frame = frame

            time.sleep(0.005) 

    def read(self):
        with self.lock:
            return self.frame.copy() if self.grabbed else None

    def stop(self):
        self.stopped = True
        self.stream.release()

class TrafficDetector:
    def __init__(self, model_path, video_source):
        
        self.model = YOLO(model_path)

        self.video_source = 0 if str(video_source) == "0" else video_source
        

        self.my_speed_kmh = 5.0
        self.reaction_time = 1.5
        self.friction_coef = 0.6
        self.g = 9.8

        v_ms = self.my_speed_kmh / 3.6
        d_reaction = v_ms * self.reaction_time
        d_braking = (v_ms ** 2) / (2 * self.friction_coef * self.g)
        self.fixed_safe_dist = d_reaction + d_braking

        self.roi_points = [(0.20, 0.60), (0.80, 0.60), (1.00, 1.00), (0.00, 1.00)]
        
        self.is_paused = False
        self.counted_ids = set()
        self.alert_cooldowns = {}
        self.COOLDOWN_DURATION = 3.0
        
        self.evidence_dir = "static/evidence"
        os.makedirs(self.evidence_dir, exist_ok=True)
        
        # Queue cho DB
        self.db_queue = queue.Queue()
        self.running = True
        self.db_thread = threading.Thread(target=self._db_worker, daemon=True)
        self.db_thread.start()

    def _db_worker(self):
        while self.running:
            try:
                task = self.db_queue.get(timeout=1)
               
                if task['type'] == 'count':
                    update_traffic_count(task['label'])
                    log_vehicle_passage(task['label'])
                elif task['type'] == 'warning':
                    insert_warning(task['time'], task['label'], task['dist'], task['path'])
                self.db_queue.task_done()
            except: pass

    def _save_evidence_async(self, frame_copy, box_id, label, dist):
       
        try:
            timestamp = datetime.now().strftime('%H%M%S')
            img_name = f"ALERT_{box_id}_{timestamp}.jpg"
            full_path = os.path.join(self.evidence_dir, img_name)
            
          
            cv2.imwrite(full_path, frame_copy)
            
            self.db_queue.put({
                'type': 'warning',
                'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'label': label,
                'dist': round(dist, 2),
                'path': f"evidence/{img_name}"
            })
        except Exception as e:
            print(f"Lỗi lưu ảnh: {e}")

    def calculate_distance(self, y_bottom, h_frame):
        norm_y = y_bottom / h_frame
        if norm_y <= 0.55: return 100.0
        return 1.0 / (norm_y - 0.5)

    def is_inside_roi(self, point, roi_poly):
        return cv2.pointPolygonTest(roi_poly, point, False) >= 0

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        return self.is_paused

    def generate_frames(self):
        PROCESS_WIDTH = 640
       
        is_file = isinstance(self.video_source, str)
        
        if is_file:
         
            cap = cv2.VideoCapture(self.video_source)
           
            video_fps = cap.get(cv2.CAP_PROP_FPS)
            if video_fps == 0 or np.isnan(video_fps): video_fps = 40
            frame_duration = 1.0 / video_fps 
            print(f"Chế độ File: Đang phát ở tốc độ gốc {video_fps} FPS")
        else:
            
            vs = VideoStream(self.video_source).start()
            time.sleep(1.0)
            print("Chế độ Webcam: Đang chạy đa luồng Realtime")

        try:
            while True:
                start_time = time.time() 

                if self.is_paused:
                    time.sleep(0.1)
                    continue
                
                if is_file:
                    success, frame = cap.read()
                    if not success: 
                        # Hết video -> Reset về đầu (Loop)
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                else:
                    frame = vs.read()
                    if frame is None: continue

                if not is_file and self.video_source == 0: 
                    frame = cv2.flip(frame, 1)

               
                h_orig, w_orig = frame.shape[:2]
                if w_orig > PROCESS_WIDTH:
                    frame = cv2.resize(frame, (PROCESS_WIDTH, int(h_orig * (PROCESS_WIDTH/w_orig))))
                h, w = frame.shape[:2]
                
                roi_poly = np.array([(int(p[0]*w), int(p[1]*h)) for p in self.roi_points], np.int32).reshape((-1, 1, 2))
                cv2.polylines(frame, [roi_poly], True, (200, 200, 200), 1)

                results = self.model.track(frame, persist=True, conf=0.4, verbose=False, 
                                         tracker="bytetrack.yaml", imgsz=320)
                
                current_timestamp = time.time()

                if results[0].boxes.id is not None:
                    track_ids = results[0].boxes.id.int().cpu().tolist()
                    boxes = results[0].boxes.xyxy.int().cpu().tolist()
                    classes = results[0].boxes.cls.int().cpu().tolist()

                    for box_id, box, cls in zip(track_ids, boxes, classes):
                        x1, y1, x2, y2 = box
                        cx, cy = (x1 + x2) // 2, y2
                        label = self.model.names[cls]

                        if not self.is_inside_roi((cx, cy), roi_poly): continue

                        if box_id not in self.counted_ids:
                            self.counted_ids.add(box_id)
                            self.db_queue.put({'type': 'count', 'label': label})

                        dist = self.calculate_distance(y2, h)

                        color = (0, 255, 0); thickness = 1; should_alert = False
                        if dist < self.fixed_safe_dist:
                            color = (0, 0, 255); thickness = 2; should_alert = True
                        elif dist < self.fixed_safe_dist * 1.5:
                            color = (0, 255, 255); thickness = 2; should_alert = True

                        cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)

                        if should_alert:
                            cv2.putText(frame, f"WARN {dist:.1f}m", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                            last_alert = self.alert_cooldowns.get(box_id, 0)
                            if (current_timestamp - last_alert > self.COOLDOWN_DURATION):
                                frame_to_save = frame.copy()
                                threading.Thread(target=self._save_evidence_async, 
                                               args=(frame_to_save, box_id, label, dist)).start()
                                self.alert_cooldowns[box_id] = current_timestamp
                        else:
                            cv2.putText(frame, f"{label}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

                cv2.putText(frame, f"SPD: {self.my_speed_kmh}", (10, h-30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2)

                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 50])
                if ret: 
                    yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

                if is_file:
                  
                    processing_time = time.time() - start_time
                    delay = frame_duration - processing_time
                    
                    if delay > 0:
                        time.sleep(delay)

        finally:
            if is_file: cap.release()
            else: vs.stop()
            self.running = False