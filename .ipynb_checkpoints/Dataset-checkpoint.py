import cv2
import numpy as np
import os  #reading and writing the file in os
import pickle  #pickle package is for saving data set

video=cv2.VideoCapture(0)  #0 for webcamg
facedetector = cv2.CascadeClassifier("haarcascade_frontalface_default.xml") #CascadeClassifier is used to detect our faces

face_data=[]
i=0
name = input("Enter your name: ")

while True:
    ret, frame = video.read()  # read the webcam
    gray= cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)  #BGR2GRAY converting colourful image to black&white
    faces = facedetect.detectMultiScale(gray, 1.3 , 5) #scaling function is using for reading our erbcam video

    for (x,y,w,h) in faces:
        crop_img = frame[y:y+h,x:x+w,:]
        resized_img=cv2.resize(crop_img,(50,50))
        if len(face_data) <=100 and i%10 == 0:
            cv2.putText(frame,str(len(face_data)), (50,50),cv2.FONT_HERSHEY_COMPLEX,1,(50,50.255),1)
            cv2.rectangle()