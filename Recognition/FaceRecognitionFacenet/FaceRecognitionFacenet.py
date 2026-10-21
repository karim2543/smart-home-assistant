import cv2 # type: ignore
import numpy as np # type: ignore
from openvino import Core # type: ignore
from Detection.Toolbox.ImgBox import ImgBox

class FaceRecognitionFacenet:
    """
    FaceNet OpenVINO wrapper.
    Input: ImgBox (cropped face)
    Output: 512-D normalized embedding
    """

    def __init__(self,
                 model_path="Recognition/FaceRecognitionFacenet/facenet-20180408-102900.xml",
                 device="CPU"):
        self.ie = Core()
        self.compiled_model = self.ie.compile_model(model=model_path, device_name=device)
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)

        print(f"[INFO] FaceRecognitionFacenet loaded on device: {device}")

    def preprocess(self, img_box: ImgBox):
        """
        Resize face crop and normalize to FaceNet expected range.
        FaceNet expects 160x160 images with values in [-1, 1] and NHWC layout.
        """
        frame = img_box.crop
        input_h, input_w = self.input_layer.shape[1:3]  # NHWC
        face = cv2.resize(frame, (input_w, input_h))
        face = face.astype(np.float32)
        face = (face - 127.5) / 128.0
        face = face[np.newaxis, :, :, :]  # batch dimension NHWC
        return face

    def extract_embedding(self, img_box: ImgBox) -> np.ndarray:
        """
        Run FaceNet and return L2 normalized embedding.
        """
        input_tensor = self.preprocess(img_box)
        results = self.compiled_model([input_tensor])[self.output_layer]

        emb = results[0].flatten()
        emb_norm = emb / np.linalg.norm(emb)
        return emb_norm
