#!/usr/bin/env python3
# 2027 Kia Seltos uses the standard hyundai_canfd pt DBC, except GEAR_ALT (0x40) and
# ACCELERATOR_BRAKE_ALT (0x100) carry a 7-bit counter at bit17 (bit16 is a constant flag),
# not the shared 8-bit COUNTER at bit16. Derive a Seltos pt DBC that only patches those two
# and adds the messages only seen on the Seltos (buttons, doors, seatbelt, blinkers, hands on wheel),
# so the shared DBC (every other HKG CAN-FD car) is untouched.
import os

# messages whose COUNTER is 7-bit @ bit17 on this platform
PATCH_MSGS = {"64", "256"}
OLD = " SG_ COUNTER : 16|8@1+ (1,0) [0|255] \"\" XXX"
NEW = " SG_ COUNTER : 17|7@1+ (1,0) [0|127] \"\" XXX"

# steering wheel cruise + LKAS buttons, same layout as CRUISE_BUTTONS shifted by 8 bytes;
# CRUISE_BUTTONS_ALT never changes on this platform
EXTRA_MSGS = """BO_ 267 LDA_BUTTON_ALT: 16 XXX
 SG_ CHECKSUM : 0|16@1+ (1,0) [0|65535] "" XXX
 SG_ COUNTER : 17|7@1+ (1,0) [0|127] "" XXX
 SG_ CRUISE_BUTTONS : 80|3@1+ (1,0) [0|4] "" XXX
 SG_ ADAPTIVE_CRUISE_MAIN_BTN : 83|1@1+ (1,0) [0|1] "" XXX
 SG_ LDA_BTN : 87|1@1+ (1,0) [0|1] "" XXX

BO_ 520 HOD_NEW: 16 XXX
 SG_ CHECKSUM : 0|16@1+ (1,0) [0|65535] "" XXX
 SG_ COUNTER_ALT : 17|7@1+ (1,0) [0|127] "" XXX
 SG_ HANDS_ON_LEVEL : 80|3@1+ (1,0) [0|4] "" XXX
 SG_ PRESSURE_1 : 103|8@0+ (1,0) [0|255] "" XXX
 SG_ PRESSURE_2 : 111|8@0+ (1,0) [0|255] "" XXX

BO_ 992 SEATBELT_NEW: 24 XXX
 SG_ CHECKSUM : 0|16@1+ (1,0) [0|65535] "" XXX
 SG_ COUNTER_ALT : 16|8@1+ (1,0) [0|255] "" XXX
 SG_ DRIVER_SEATBELT : 24|1@1+ (1,0) [0|1] "" XXX
 SG_ PASSENGER_SEATBELT : 28|1@1+ (1,0) [0|1] "" XXX

BO_ 994 DOORS_NEW: 16 XXX
 SG_ CHECKSUM : 0|16@1+ (1,0) [0|65535] "" XXX
 SG_ COUNTER_ALT : 16|8@1+ (1,0) [0|255] "" XXX
 SG_ DRIVER_DOOR : 64|1@1+ (1,0) [0|1] "" XXX
 SG_ PASSENGER_DOOR : 66|1@1+ (1,0) [0|1] "" XXX
 SG_ REAR_LEFT_DOOR : 68|1@1+ (1,0) [0|1] "" XXX
 SG_ REAR_RIGHT_DOOR : 70|1@1+ (1,0) [0|1] "" XXX
 SG_ DRIVER_DOOR_SOMETHING : 74|1@0+ (1,0) [0|1] "" XXX
 SG_ PASSENGER_DOOR_SOMETHING : 76|1@0+ (1,0) [0|1] "" XXX
 SG_ REAR_LEFT_DOOR_SOMETHING : 78|1@0+ (1,0) [0|1] "" XXX
 SG_ REAR_RIGHT_DOOR_SOMETHING : 80|1@0+ (1,0) [0|1] "" XXX

BO_ 995 BLINKERS_NEW: 16 XXX
 SG_ CHECKSUM : 0|16@1+ (1,0) [0|65535] "" XXX
 SG_ COUNTER_ALT : 16|8@1+ (1,0) [0|255] "" XXX
 SG_ LEFT_STALK : 74|1@1+ (1,0) [0|1] "" XXX
 SG_ RIGHT_STALK : 76|1@1+ (1,0) [0|1] "" XXX
 SG_ LEFT_LIGHT_FLASH : 89|2@1+ (1,0) [0|3] "" XXX
 SG_ RIGHT_LIGHT_FLASH : 91|2@1+ (1,0) [0|3] "" XXX
 SG_ LEFT_LIGHT_STATUS : 93|1@0+ (1,0) [0|1] "" XXX
 SG_ RIGHT_LIGHT_STATUS : 95|1@0+ (1,0) [0|1] "" XXX
 SG_ TURN_SIGNAL : 97|1@0+ (1,0) [0|1] "" XXX

"""

EXTRA_VALS = """
VAL_ 520 HANDS_ON_LEVEL 0 "OFF" 1 "LIGHT" 2 "MED" 3 "FIRM" 4 "FULL";
"""


def generate() -> dict[str, str]:
  src = os.path.join(os.path.dirname(__file__), "hyundai_canfd.dbc")
  with open(src, encoding="utf-8") as f:
    lines = f.read().splitlines(keepends=True)

  out, cur = [], None
  for line in lines:
    s = line.strip()
    if s.startswith("BO_ "):
      if cur is None:
        out.append(EXTRA_MSGS)
      cur = s.split()[1]
    if cur in PATCH_MSGS and line.rstrip("\n") == OLD:
      line = NEW + ("\n" if line.endswith("\n") else "")
    out.append(line)

  return {"hyundai_canfd_seltos.dbc": "".join(out) + EXTRA_VALS}


if __name__ == "__main__":
  print(generate()["hyundai_canfd_seltos.dbc"][:500])
