from Model.Room import Room
from Model.Device import Device
from Model.Button import Button
import os 
def seed():    
    # =========================
    # 1. ROOMS
    # =========================
    r1 = Room.create("Room 1")
    r2 = Room.create("Room 2")
    r3 = Room.create("Room 3")

    rooms = [r1, r2, r3]

    # =========================
    # 2. DEVICES (A0-A5, D2-D7)
    # =========================
    pins = [
        "A0","A1","A2","A3","A4","A5",
        "D2","D3","D4","D5","D6","D7"
    ]

    devices = []
    room_index = 0

    for pin in pins:
        device_id = Device.create(
            pin_name=pin,
            name=f"Device_{pin}",
            room_id=rooms[room_index % 3]
        )
        devices.append(device_id)
        room_index += 1

    # =========================
    # 3. BUTTONS (D8-D13)
    # =========================
    button_pins = ["D8","D9","D10","D11","D12","D13"]

    # simple mapping strategy:
    # each button controls a device (cycle)
    for i, pin in enumerate(button_pins):
        Button.create(
            pin_name=pin,
            room_id=rooms[i % 3],
            action_to_device=devices[i % len(devices)],
            action_type="TOGGLE"
        )

    print("Seeding complete.")


seed()
