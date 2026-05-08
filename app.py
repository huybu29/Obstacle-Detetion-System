import os
from flask import Flask, render_template, Response, jsonify, request, redirect, url_for
from database.db_manager import init_db, get_recent_warnings, get_traffic_stats, update_traffic_count, get_traffic_flow_stats, get_danger_stats, reset_session_data
from core.detector import TrafficDetector
from datetime import datetime

app = Flask(__name__)


UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


init_db()


MODEL_PATH = "weights/best.pt"
DEFAULT_VIDEO = os.path.join(UPLOAD_FOLDER, "videoplayback.mp4")


detector = None

def initialize_detector(source):
    """Hàm khởi tạo hoặc làm mới detector với video mới hoặc webcam"""
    global detector
    
 
    if source == 0 or str(source) == "0":
       
        try:
            detector = TrafficDetector(MODEL_PATH, 0) 
         
        except Exception as e:
          
            detector = None
        return

    if os.path.exists(source):
      
        detector = TrafficDetector(MODEL_PATH, source)
       
    else:
       
        detector = None


initialize_detector(DEFAULT_VIDEO)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_video():
    if 'file' not in request.files:
        return redirect(request.url)
    
    file = request.files['file']
    if file.filename == '':
        return redirect(request.url)

    if file:
       
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        
      
        reset_session_data() 
        
       
        global detector
        if detector:
            detector.counted_ids.clear()
            
        
        
        initialize_detector(filepath)
        
        return redirect(url_for('index'))

@app.route('/use_webcam', methods=['POST'])
def use_webcam():
    
   
    reset_session_data()
    
 
    global detector
    if detector:
        detector.counted_ids.clear()
        
   
    initialize_detector(0)
    
    return redirect(url_for('index'))

@app.route('/toggle_pause', methods=['POST'])
def toggle_pause_route():
    if detector:
        status = detector.toggle_pause()
        return jsonify({'paused': status})
    return jsonify({'error': 'No detector'}), 400

@app.route('/video_feed')
def video_feed():
    """Luồng video streaming"""
    global detector
    if detector is None:
        return "No video source"
        
    return Response(detector.generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/warnings')
def api_warnings():
    warnings = get_recent_warnings(limit=50)
    data = [dict(row) for row in warnings]
    return jsonify(data)

@app.route('/api/stats')
def api_stats():
  
    traffic_data = get_traffic_stats()
    labels = []
    values = []
    for row in traffic_data:
        labels.append(row['obj_name'])
        values.append(row['total_count'])

 
    danger_data = get_danger_stats()

    return jsonify({
        'obj_chart': {'labels': labels, 'data': values},
        'danger_chart': danger_data 
    })

@app.route('/api/flow')
def api_flow():
    raw_data = get_traffic_flow_stats(limit_minutes=10)
    if not raw_data:
        now = datetime.now()
        labels = [now.strftime('%H:%M')]
        values = [0]
    else:
        labels = [row[0] for row in raw_data]
        values = [row[1] for row in raw_data]
        
    return jsonify({'labels': labels, 'data': values})

if __name__ == "__main__":
    app.run(debug=True, port=5000)