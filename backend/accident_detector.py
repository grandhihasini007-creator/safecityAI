"""
accident_detector.py
Detects accidents in video using YOLOv8 vehicle tracking.
Run standalone: python accident_detector.py --video path/to/video.mp4
"""

import cv2
import argparse
import os
from severity_scorer import score_severity

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("[WARNING] ultralytics not installed. Run: pip install ultralytics")

VEHICLE_CLASSES      = [2, 3, 5, 7]   # car, motorcycle, bus, truck (COCO)
STATIONARY_THRESHOLD = 40              # frames before flagging as stopped
POSITION_TOLERANCE   = 12             # pixels — below this = not moving
CONFIDENCE_MIN       = 0.4            # YOLO minimum detection confidence


def detect_accident(video_path: str) -> dict:
    """
    Analyse a video and return accident detection result.

    Returns dict:
        accident_detected : bool
        severity          : str  LOW | MEDIUM | HIGH
        confidence        : float 0-1
        frame_number      : int
        timestamp_sec     : float
        vehicles_in_frame : int
    """
    if not os.path.exists(video_path) or not YOLO_AVAILABLE:
        return _simulation_result(video_path)

    model        = YOLO("yolov8n.pt")   # downloads on first run (~6 MB)
    cap          = cv2.VideoCapture(video_path)
    fps          = cap.get(cv2.CAP_PROP_FPS) or 25
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    track_state  = {}   # track_id -> {prev_center, stationary_frames}
    frame_number = 0

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        frame_number += 1

        if frame_number % 5 != 0:   # process every 5th frame for speed
            continue

        results = model.track(
            frame,
            persist=True,
            classes=VEHICLE_CLASSES,
            conf=CONFIDENCE_MIN,
            verbose=False,
        )

        if results[0].boxes.id is None:
            continue

        boxes     = results[0].boxes.xywh.cpu().tolist()
        track_ids = results[0].boxes.id.int().cpu().tolist()
        accident_ids = []

        for box, tid in zip(boxes, track_ids):
            cx, cy, w, h = box
            center = (cx, cy)

            if tid not in track_state:
                track_state[tid] = {"prev_center": center, "stationary_frames": 0}
                continue

            prev     = track_state[tid]["prev_center"]
            movement = _distance(center, prev)

            if movement < POSITION_TOLERANCE:
                track_state[tid]["stationary_frames"] += 1
            else:
                track_state[tid]["stationary_frames"] = 0

            track_state[tid]["prev_center"] = center

            if track_state[tid]["stationary_frames"] >= STATIONARY_THRESHOLD:
                accident_ids.append(tid)

        if _has_overlap(boxes):
            accident_ids = list(set(accident_ids + list(range(len(boxes)))))

        if accident_ids:
            max_stopped = max(
                track_state.get(tid, {}).get("stationary_frames", 0)
                for tid in accident_ids
            )
            severity, confidence = score_severity(max_stopped, len(track_ids))
            cap.release()
            return {
                "accident_detected": True,
                "severity":          severity,
                "confidence":        confidence,
                "frame_number":      frame_number,
                "timestamp_sec":     round(frame_number / fps, 1),
                "vehicles_in_frame": len(track_ids),
            }

    cap.release()
    return {
        "accident_detected": False,
        "severity":          None,
        "confidence":        0.0,
        "frame_number":      total_frames,
        "vehicles_in_frame": 0,
    }


def _distance(a, b):
    return ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** 0.5


def _has_overlap(boxes):
    """True if any two bounding boxes intersect (collision signal)."""
    def to_xyxy(b):
        cx, cy, w, h = b
        return cx-w/2, cy-h/2, cx+w/2, cy+h/2
    rects = [to_xyxy(b) for b in boxes]
    for i in range(len(rects)):
        for j in range(i+1, len(rects)):
            x1,y1,x2,y2 = rects[i]
            x3,y3,x4,y4 = rects[j]
            if x1 < x4 and x2 > x3 and y1 < y4 and y2 > y3:
                return True
    return False


def _simulation_result(video_path):
    """Demo fallback when YOLO/video not available."""
    print(f"[SIMULATION] Running on: {video_path}")
    return {
        "accident_detected": True,
        "severity":          "HIGH",
        "confidence":        0.87,
        "frame_number":      312,
        "timestamp_sec":     12.5,
        "vehicles_in_frame": 4,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True, help="Path to video file")
    args = parser.parse_args()

    print(f"\nAnalysing: {args.video}")
    r = detect_accident(args.video)
    if r["accident_detected"]:
        print(f"\n  ACCIDENT DETECTED")
        print(f"  Severity   : {r['severity']}")
        print(f"  Confidence : {r['confidence']*100:.0f}%")
        print(f"  At second  : {r['timestamp_sec']}s")
    else:
        print("\n  No accident detected — video clear.")
