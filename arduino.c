// ================= CONFIG =================

// Device ID (change if needed)
#define DEVICE_ID 1

// Port A → A0–A5 (outputs)
const int portA[] = {A0, A1, A2, A3, A4, A5};

// Port B → D2–D7 (outputs)
const int portB[] = {2, 3, 4, 5, 6, 7};

// Port C → D8–D13 (inputs, buttons)
const int portC[] = {8, 9, 10, 11, 12, 13};

// Button states
bool lastState[6];
unsigned long lastDebounceTime[6];
const unsigned long debounceDelay = 50;

// ================= SETUP =================
void setup() {
  Serial.begin(9600);

  // Port A → OUTPUT
  for (int i = 0; i < 6; i++) {
    pinMode(portA[i], OUTPUT);
    digitalWrite(portA[i], LOW);
  }

  // Port B → OUTPUT
  for (int i = 0; i < 6; i++) {
    pinMode(portB[i], OUTPUT);
    digitalWrite(portB[i], LOW);
  }

  // Port C → INPUT_PULLUP
  for (int i = 0; i < 6; i++) {
    pinMode(portC[i], INPUT_PULLUP);
    lastState[i] = digitalRead(portC[i]);
    lastDebounceTime[i] = 0;
  }
}

// ================= LOOP =================
void loop() {
  handleSerial();
  checkButtons();
}

// ================= SERIAL HANDLER =================
void handleSerial() {
  if (!Serial.available()) return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();

  // -------- HANDSHAKE --------
  if (cmd == "ID-H") {
    Serial.print("ID:");
    Serial.println(DEVICE_ID);
    return;
  }

  // Expected: A0-U / D5-T / D9-S
  int dashIndex = cmd.indexOf('-');
  if (dashIndex == -1) return;

  String pinName = cmd.substring(0, dashIndex);
  char action = cmd.charAt(dashIndex + 1);

  int pin = parsePin(pinName);
  if (pin == -1) return;

  int state = digitalRead(pin);

  switch (action) {
    case 'U': // HIGH
      digitalWrite(pin, HIGH);
      state = HIGH;
      sendResponse(pinName, state, 'R');
      break;

    case 'D': // LOW
      digitalWrite(pin, LOW);
      state = LOW;
      sendResponse(pinName, state, 'R');
      break;

    case 'T': // TOGGLE
      state = !state;
      digitalWrite(pin, state);
      sendResponse(pinName, state, 'R');
      break;

    case 'S': // STATUS
      sendResponse(pinName, state, 'R');
      break;

    default:
      break;
  }
}

// ================= BUTTON HANDLER =================
void checkButtons() {
  for (int i = 0; i < 6; i++) {
    int reading = digitalRead(portC[i]);

    if (reading != lastState[i]) {
      lastDebounceTime[i] = millis();
    }

    if ((millis() - lastDebounceTime[i]) > debounceDelay) {
      if (reading != lastState[i]) {
        lastState[i] = reading;

        // Button pressed
        if (reading == LOW) {
          String name = "D" + String(portC[i]);
          sendResponse(name, 0, 'B');
        }
      }
    }
  }
}

// ================= HELPERS =================
int parsePin(String name) {
  if (name.startsWith("A")) {
    int idx = name.substring(1).toInt();
    if (idx >= 0 && idx < 6) return portA[idx];
  }

  if (name.startsWith("D")) {
    int val = name.substring(1).toInt();
    if ((val >= 2 && val <= 7) || (val >= 8 && val <= 13)) {
      return val;
    }
  }

  return -1;
}

void sendResponse(String pinName, int state, char type) {
  Serial.print(pinName);
  Serial.print(":");
  Serial.print(state);
  Serial.print("-");
  Serial.println(type);
}