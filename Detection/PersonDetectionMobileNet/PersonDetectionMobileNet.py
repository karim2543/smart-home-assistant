import cv2 # type: ignore
import numpy as np # type: ignore
from openvino import Core # type: ignore
from Detection.Toolbox.ImgBox import ImgBox

class PersonDetectionMobileNet:
    """
    Person detection using OpenVINO model person-detection-0201 (MobileNet-based).
    """

    def __init__(self,
                 model_path="Detection/PersonDetectionMobileNet/person-detection-0201.xml",
                 device="CPU",
                 conf_threshold=0.5):
        self.conf_threshold = conf_threshold
        self.ie = Core()
        self.compiled_model = self.ie.compile_model(model=model_path, device_name=device)
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)

        print(f"[INFO] PersonDetectionMobileNet loaded on {device} with conf_threshold={conf_threshold}")

    def preprocess(self, frame):
        """
        Resize frame to model input size (preserve aspect ratio if needed).
        """
        input_h, input_w = self.input_layer.shape[2:]  # NCHW
        image = cv2.resize(frame, (input_w, input_h))
        image = image.transpose((2, 0, 1))[np.newaxis, :]  # HWC -> NCHW
        image = image.astype(np.float32)
        return image

    def predict_boxes(self, frame):
        """
        Run inference and return list of ImgBox objects for each detected person above threshold.
        """
        input_image = self.preprocess(frame)
        results = self.compiled_model([input_image])[self.output_layer]

        boxes = []
        for det in results[0][0]:
            conf = det[2]
            if conf > self.conf_threshold:
                xmin = int(det[3] * frame.shape[1])
                ymin = int(det[4] * frame.shape[0])
                xmax = int(det[5] * frame.shape[1])
                ymax = int(det[6] * frame.shape[0])

                box = ImgBox(xmin, ymin, xmax, ymax, frame, conf)
                boxes.append(box)

        return boxes

    def predict(self, frame, annotate=True):
        """
        Run inference, optionally annotate frame, and return annotated frame + boxes.
        """
        boxes = self.predict_boxes(frame)
        if annotate:
            for box in boxes:
                cv2.rectangle(frame, (box.xmin, box.ymin), (box.xmax, box.ymax), (0, 255, 0), 2)
                cv2.putText(frame, f"{box.confidence:.2f}", (box.xmin, box.ymin - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        return frame, boxes


# ---------------- TEST ----------------
if __name__ == "__main__":
    cap = cv2.VideoCapture(0)  # Or your MJPEG URL
    model = PersonDetectionMobileNet(conf_threshold=0.6)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        annotated_frame, boxes = model.predict(frame)
        cv2.imshow("Person Detection MobileNet", annotated_frame)

        if cv2.waitKey(1) & 0xFF == 27:  # ESC
            break

    cap.release()
    cv2.destroyAllWindows()
