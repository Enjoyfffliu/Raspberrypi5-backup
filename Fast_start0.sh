#!/bin/bash

source ~/yolo_venv/bin/activate

sudo chmod 666 /dev/ttyUSB0

python ~/vision/Remote_Control.py
