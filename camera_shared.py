"""Single OpenCV camera for capture + attendance (avoid device conflicts)."""
import threading
import cv2

_lock = threading.Lock()
_camera = None


def get_camera():
    global _camera
    if _camera is None or not _camera.isOpened():
        try:
            from settings_models import get_setting
            camera_index = int(get_setting('camera_index', '0') or 0)
        except Exception:
            camera_index = 0
        _camera = cv2.VideoCapture(camera_index)
    return _camera


def read_frame():
    with _lock:
        cam = get_camera()
        return cam.read()


def release_camera():
    global _camera
    with _lock:
        if _camera is not None:
            _camera.release()
            _camera = None
