#!/bin/bash

source ~/yolo_venv/bin/activate

sudo chmod 666 /dev/ttyUSB1

python ~/vision/Yolo_Predict_Anon.py
