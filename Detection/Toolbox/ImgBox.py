import cv2 # type: ignore
import numpy as np # type: ignore

class ImgBox:
    """
    Represents a detected object in a frame.
    Contains bounding box coordinates, original frame size, confidence, and cropped image.
    """
    def __init__(self, xmin, ymin, xmax, ymax, frame, confidence):
        """
        Args:
            xmin, ymin, xmax, ymax: bounding box coordinates
            frame: original full frame (numpy array)
            confidence: model prediction confidence
        """
        self.xmin = int(max(0, xmin))
        self.ymin = int(max(0, ymin))
        self.xmax = int(min(frame.shape[1], xmax))
        self.ymax = int(min(frame.shape[0], ymax))
        self.frame_width = frame.shape[1]
        self.frame_height = frame.shape[0]
        self.confidence = float(confidence)
        self.crop = frame[self.ymin:self.ymax, self.xmin:self.xmax].copy()

    def get_center(self):
        """Returns the center of the box (x, y)"""
        return ((self.xmin + self.xmax) // 2, (self.ymin + self.ymax) // 2)

    def get_size(self):
        """Returns width and height of the box"""
        return (self.xmax - self.xmin, self.ymax - self.ymin)

    def draw_on_frame(self, frame, color=(255,0,0)):
        """Draw the box and confidence on a frame"""
        cv2.rectangle(frame, (self.xmin, self.ymin), (self.xmax, self.ymax), color, 2)
        cv2.putText(frame, f"{self.confidence:.2f}", (self.xmin, self.ymin - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
