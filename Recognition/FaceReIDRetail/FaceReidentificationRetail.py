import cv2 # type: ignore
import numpy as np # type: ignore
from openvino import Core # type: ignore
from Detection.Toolbox.ImgBox import ImgBox  # ImgBox from your Detection folder

class FaceReidentificationRetail:
    """
    Face Re-identification model (face-reidentification-retail-0095).
    Input: ImgBox object (cropped face)
    Output: embedding vector (numpy array)
    """
    def __init__(self, 
                 model_path="Recognition/FaceReIDRetail/face-reidentification-retail-0095.xml",
                 device="CPU"):
        self.ie = Core()
        self.compiled_model = self.ie.compile_model(model=model_path, device_name=device)
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)
        print(f"[INFO] FaceReidentificationRetail model loaded on {device}")

    def preprocess(self, img_box: ImgBox):
        """
        Resize and normalize the cropped face from ImgBox.
        """
        frame = img_box.crop
        input_h, input_w = self.input_layer.shape[2:]  # NCHW
        image = cv2.resize(frame, (input_w, input_h))
        image = image.transpose((2, 0, 1))[np.newaxis, :]  # HWC -> NCHW
        image = image.astype(np.float32)
        return image

    def extract_embedding(self, img_box: ImgBox):
        """
        Run inference and return the embedding vector for a single ImgBox.
        """
        input_image = self.preprocess(img_box)
        embedding = self.compiled_model([input_image])[self.output_layer]
        return embedding.flatten()  # 1D vector

