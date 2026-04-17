from flask import Blueprint, render_template, redirect, url_for, flash, jsonify, Response
from auth import login_required, get_current_teacher
from student_models import get_student_by_roll, save_face_encoding, get_face_encodings
from face_recognition import FaceRecognition
import cv2
import camera_shared
from settings_models import get_setting

capture_bp = Blueprint('capture', __name__)

face_rec = FaceRecognition()
capture_mode = None
current_roll_no = None
captured_count = 0
last_capture_time = 0
AUTO_CAPTURE_INTERVAL = 0.5  # Capture every 0.5 seconds when face detected


def get_target_images():
    try:
        return max(10, int(get_setting('target_face_samples', '50') or 50))
    except ValueError:
        return 50

@capture_bp.route('/capture_images/<roll_no>')
@login_required
def capture_images(roll_no):
    student = get_student_by_roll(roll_no)
    if not student:
        flash('Student not found!', 'danger')
        return redirect(url_for('student.students_list'))
    
    user = get_current_teacher()
    return render_template('capture_images.html', roll_no=roll_no, user=user, student=student, target_images=get_target_images())

@capture_bp.route('/start_capture/<roll_no>', methods=['POST'])
@login_required
def start_capture(roll_no):
    global capture_mode, current_roll_no, captured_count, last_capture_time
    import time
    capture_mode = 'capture'
    current_roll_no = roll_no
    captured_count = 0
    last_capture_time = time.time()
    return jsonify({'success': True})

@capture_bp.route('/stop_capture', methods=['POST'])
@login_required
def stop_capture():
    global capture_mode, current_roll_no, captured_count, last_capture_time
    capture_mode = None
    count = captured_count
    roll_no = current_roll_no
    current_roll_no = None
    captured_count = 0
    last_capture_time = 0
    
    # Final model retrain
    if count > 0:
        encodings, labels = get_face_encodings()
        face_rec.train_model(encodings, labels)

    camera_shared.release_camera()
    
    return jsonify({'success': True, 'captured': count, 'roll_no': roll_no})

@capture_bp.route('/get_capture_status')
@login_required
def get_capture_status():
    """Get current capture status"""
    return jsonify({
        'success': True,
        'count': captured_count,
        'target': get_target_images(),
        'complete': captured_count >= get_target_images()
    })

def generate_capture_frames():
    """Generate video frames for capture mode with auto-capture"""
    global face_rec, capture_mode, current_roll_no, captured_count, last_capture_time
    import time

    while True:
        ret, frame = camera_shared.read_frame()
        if not ret:
            break
        
        frame_resized = cv2.resize(frame, (640, 480))

        # Label preview when not yet capturing (same camera feed as capture)
        if capture_mode != 'capture':
            cv2.putText(
                frame_resized,
                'Live preview — click Start to begin saving faces',
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 255, 255),
                2,
                cv2.LINE_AA,
            )
        
        target_images = get_target_images()
        if capture_mode == 'capture' and current_roll_no and captured_count < target_images:
            faces, gray = face_rec.detect_face(frame_resized)
            current_time = time.time()
            
            if len(faces) > 0:
                x, y, w, h = faces[0]
                # Draw rectangle around face
                cv2.rectangle(frame_resized, (x, y), (x+w, y+h), (0, 255, 0), 2)
                
                # Auto-capture if enough time has passed
                if current_time - last_capture_time >= AUTO_CAPTURE_INTERVAL:
                    face_roi = frame_resized[y:y+h, x:x+w]
                    encoding = face_rec.extract_face_encoding(face_roi)
                    
                    from student_models import get_student_by_roll, save_face_encoding, get_face_encodings
                    student = get_student_by_roll(current_roll_no)
                    if student:
                        save_face_encoding(student['id'], encoding)
                        captured_count += 1
                        last_capture_time = current_time
                        
                        # Retrain model periodically (every 5 images)
                        if captured_count % 5 == 0:
                            encodings, labels = get_face_encodings()
                            face_rec.train_model(encodings, labels)
                
                # Display status
                status_color = (0, 255, 0) if captured_count < target_images else (0, 165, 255)
                cv2.putText(frame_resized, f"Captured: {captured_count}/{target_images}", 
                           (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
            else:
                cv2.putText(frame_resized, "Position face in front of camera", 
                           (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        
        # Show completion message
        if captured_count >= target_images:
            cv2.putText(frame_resized, f"COMPLETE! {captured_count}/{target_images} images captured", 
                       (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        
        ret, buffer = cv2.imencode('.jpg', frame_resized)
        frame = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

@capture_bp.route('/capture_video_feed')
@login_required
def capture_video_feed():
    return Response(
        generate_capture_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={
            'Cache-Control': 'no-cache, no-store, must-revalidate',
            'Pragma': 'no-cache',
            'X-Accel-Buffering': 'no',
        },
    )
