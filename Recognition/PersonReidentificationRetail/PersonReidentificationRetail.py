import cv2 # type: ignore
import numpy as np # type: ignore
from openvino import Core # type: ignore
from Detection.Toolbox.ImgBox import ImgBox

class PersonReidentificationRetail:
    """
    Person Re-Identification using OpenVINO model person-reidentification-retail-0288.
    Input: ImgBox (cropped person image)
    Output: 256-D normalized embedding
    """

    def __init__(self,
                 model_path="Recognition/PersonReidentificationRetail/person-reidentification-retail-0288.xml",
                 device="CPU"):
        self.ie = Core()
        self.compiled_model = self.ie.compile_model(model=model_path, device_name=device)
        self.input_layer = self.compiled_model.input(0)
        self.output_layer = self.compiled_model.output(0)

        # Model expects NCHW: [1, 3, 256, 128]
        _, self.input_c, self.input_h, self.input_w = self.input_layer.shape
        print(f"[INFO] PersonReidentificationRetail loaded on device: {device}")

    def preprocess(self, img_box: ImgBox):
        """
        Resize person crop and normalize to model expected range.
        Model expects NCHW layout: [1,3,256,128]
        """
        frame = img_box.crop
        # Resize to model input size
        img = cv2.resize(frame, (self.input_w, self.input_h))  # width, height
        img = img.astype(np.float32)
        img = img / 255.0  # normalize 0..1
        # HWC -> CHW
        img = img.transpose((2, 0, 1))
        # Add batch dimension
        img = img[np.newaxis, :, :, :]
        return img

    def extract_embedding(self, img_box: ImgBox) -> np.ndarray:
        """
        Run model and return L2 normalized embedding.
        """
        input_tensor = self.preprocess(img_box)
        results = self.compiled_model([input_tensor])[self.output_layer]

        emb = results.flatten()
        emb_norm = emb / np.linalg.norm(emb)
        return emb_norm
