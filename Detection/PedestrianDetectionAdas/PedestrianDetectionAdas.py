import cv2 # type: ignore
import numpy as np # type: ignore
from openvino import Core # type: ignore

class PedestrianDetectionAdas:
    def __init__(self, model_path="Detection/PedestrianDetection/pedestrian-detection-adas-0002.xml",
                 device="CPU", conf_threshold=0.3):  # lowered threshold
        self.conf_threshold = conf_threshold
        self.ie = Core()
        self.compiled_model = self.ie.compile_model(model=model_path, device_name=device)
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)
        print(f"[INFO] PedestrianDetection model loaded on {device} with conf_threshold={conf_threshold}")

    def preprocess(self, frame):
        input_h, input_w = self.input_layer.shape[2:]
        image = cv2.resize(frame, (input_w, input_h))
        image = image.transpose((2, 0, 1))[np.newaxis, :]  # HWC → NCHW
        image = image.astype(np.float32)
        return image

    def predict(self, frame):
        input_image = self.preprocess(frame)
        results = self.compiled_model([input_image])[self.output_layer]

        for det in results[0][0]:
            conf = det[2]
            if conf > self.conf_threshold:
                xmin = int(det[3] * frame.shape[1])
                ymin = int(det[4] * frame.shape[0])
                xmax = int(det[5] * frame.shape[1])
                ymax = int(det[6] * frame.shape[0])
                cv2.rectangle(frame, (xmin, ymin), (xmax, ymax), (0, 255, 0), 2)
                cv2.putText(frame, f"{conf:.2f}", (xmin, ymin - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        return frame
