from openvino import Core # type: ignore
from Detection.Toolbox.ImgBox import ImgBox
import cv2 # type: ignore
import numpy as np # type: ignore
class FaceDetectionRetail:
    def __init__(self, 
                 model_path="Detection/FaceDetectionRetail/face-detection-retail-0005.xml", 
                 device="CPU", 
                 conf_threshold=0.6):
        self.conf_threshold = conf_threshold
        self.ie = Core()
        self.compiled_model = self.ie.compile_model(model=model_path, device_name=device)
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)
        print(f"[INFO] FaceDetectionRetail model loaded on {device} with conf_threshold={conf_threshold}")

    def preprocess(self, frame):
        input_h, input_w = self.input_layer.shape[2:]
        image = cv2.resize(frame, (input_w, input_h))
        image = image.transpose((2, 0, 1))[np.newaxis, :]
        image = image.astype(np.float32)
        return image

    def predict(self, frame):
        """
        Annotate frame with bounding boxes (classic behavior)
        """
        boxes = self.predict_boxes(frame)
        for box in boxes:
            box.draw_on_frame(frame)
        return frame

    def predict_boxes(self, frame):
        """
        Returns a list of ImgBox objects for all detections above threshold.
        """
        input_image = self.preprocess(frame)
        results = self.compiled_model([input_image])[self.output_layer]
        boxes = []

        for det in results[0][0]:
            conf = det[2]
            if conf >= self.conf_threshold:
                xmin = int(det[3] * frame.shape[1])
                ymin = int(det[4] * frame.shape[0])
                xmax = int(det[5] * frame.shape[1])
                ymax = int(det[6] * frame.shape[0])
                box = ImgBox(xmin, ymin, xmax, ymax, frame, conf)
                boxes.append(box)

        return boxes
