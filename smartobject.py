from sentence_transformers import SentenceTransformer # type: ignore
import torch # type: ignore
import torch.nn.functional as F # type: ignore
from Model.Device import Device

class SmartObject:
    def __init__(self, device,send_func):
        self.device = device
        self.name = device.name
        self.state = bool(device.last_state)
        self.send_func = send_func   # 🔥 NEW

        self.on = []
        self.off = []
        self.toggle = []
        self.check = []

        self.create_phrases()

    def create_phrases(self):
        obj = self.name

        self.on = [f"turn on the {obj}"]
        self.off = [f"turn off the {obj}"]
        self.toggle = [f"toggle the {obj}"]
        self.check = [f"check on the {obj}"]


    def handle_intent(self, intent):
        if intent == "on":
            self.state = True
            Device.update_state(self.device.id, 1)

            cmd = "U"
            self.send_func(f"{self.device.pin_name}-{cmd}")  # 🔥 SEND

            return f"The {self.name} is now ON"

        elif intent == "off":
            self.state = False
            Device.update_state(self.device.id, 0)

            cmd = "D"
            self.send_func(f"{self.device.pin_name}-{cmd}")

            return f"The {self.name} is now OFF"

        elif intent == "toggle":
            self.state = not self.state
            new_state = int(self.state)

            Device.update_state(self.device.id, new_state)

            cmd = "U" if new_state == 1 else "D"
            self.send_func(f"{self.device.pin_name}-{cmd}")

            return f"The {self.name} is now {'ON' if self.state else 'OFF'}"

        elif intent == "check":
            return f"The {self.name} is {'ON' if self.state else 'OFF'}"
class SmartHomeManager:
    def __init__(self,send_func, model_name='paraphrase-multilingual-mpnet-base-v2'):
        self.model = SentenceTransformer(model_name)
        self.objects = []

        # global phrase database
        self.phrases = []
        self.labels = []   # (object, intent)
        self.send_func = send_func   
        self.embeddings = None

    def add_object(self, obj):
        self.objects.append(obj)

        # Add phrases + labels
        for p in obj.on:
            self.phrases.append(p)
            self.labels.append((obj, "on"))

        for p in obj.off:
            self.phrases.append(p)
            self.labels.append((obj, "off"))

        for p in obj.toggle:
            self.phrases.append(p)
            self.labels.append((obj, "toggle"))

        for p in obj.check:
            self.phrases.append(p)
            self.labels.append((obj, "check"))

    def build(self):
        # Encode all phrases once
        self.embeddings = self.model.encode(self.phrases, convert_to_tensor=True)

    def handle_input(self, text, threshold=0.5):
        input_embedding = self.model.encode(text, convert_to_tensor=True)

        scores = F.cosine_similarity(input_embedding, self.embeddings)

        best_idx = torch.argmax(scores).item()
        best_score = scores[best_idx].item()

        if best_score < threshold:
            return "I didn't understand", None, best_score

        obj, intent = self.labels[best_idx]

        response = obj.handle_intent(intent)

        return response, (obj.name, intent), best_score
    
    def load_devices_from_db(self):
        devices = Device.all()

        for device in devices:
            obj = SmartObject(device, self.send_func)  # 🔥 PASS FUNCTION
            self.add_object(obj)

