import cv2
import numpy as np
from sklearn.neighbors import KNeighborsClassifier

class FaceRecognition:
    def __init__(self):
        self.face_detector = cv2.CascadeClassifier("haarcascade_frontalface_default.xml")
        self.knn = None
        self.labels = []
        self.is_trained = False

    def reset_model(self):
        self.knn = None
        self.labels = []
        self.is_trained = False
        
    def train_model(self, encodings, labels):
        """Train KNN model with face encodings"""
        if len(encodings) == 0:
            self.reset_model()
            return False
        
        # Flatten encodings for KNN
        X = np.array([enc.flatten() if isinstance(enc, np.ndarray) else enc for enc in encodings])
        y = np.array(labels)
        
        self.knn = KNeighborsClassifier(n_neighbors=min(5, len(X)))
        self.knn.fit(X, y)
        self.labels = labels
        self.is_trained = True
        return True
    
    def detect_face(self, frame):
        """Detect faces in frame"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_detector.detectMultiScale(gray, 1.3, 5)
        return faces, gray
    
    def recognize_face(self, face_roi):
        """Recognize face from ROI"""
        if not self.is_trained or self.knn is None:
            return None
        
        # Resize and flatten
        resized = cv2.resize(face_roi, (50, 50))
        flattened = resized.flatten().reshape(1, -1)
        
        try:
            prediction = self.knn.predict(flattened)
            return str(prediction[0])
        except:
            return None
    
    def extract_face_encoding(self, face_roi):
        """Extract face encoding from ROI"""
        resized = cv2.resize(face_roi, (50, 50))
        return resized.flatten()
