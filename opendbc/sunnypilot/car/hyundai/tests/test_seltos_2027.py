import unittest

from opendbc.can import CANPacker
from opendbc.car import Bus, gen_empty_fingerprint, structs
from opendbc.car.hyundai.hyundaicanfd import CanBus
from opendbc.car.hyundai.interface import CarInterface
from opendbc.car.hyundai.values import CAR, DBC, HyundaiSafetyFlags
from opendbc.safety.tests.libsafety import libsafety_py
from opendbc.sunnypilot.car.hyundai.lfa_alt import LFA_ALT_MSG
from opendbc.sunnypilot.car.hyundai.values import ANGLE_STEERING_MODEL_BY_CAR, HyundaiFlagsSP, encode_angle_model_id

CCNC = (0x161, 0x162)
MAX_ANGLE = 175  # deg, the MDPS faults above it
MAX_STEP = 2.2  # deg per frame


def get_interface(cam_msgs, alt_buttons=True):
  fingerprint = gen_empty_fingerprint()
  if not alt_buttons:
    fingerprint[0][0x1cf] = 8
  fingerprint[2].update(dict.fromkeys(cam_msgs, 8))
  CP = CarInterface.get_params(CAR.KIA_SELTOS_2027, fingerprint, [], False, False, False)
  CP_SP = CarInterface.get_params_sp(CP, CAR.KIA_SELTOS_2027, fingerprint, [], False, False, False)
  return CarInterface(CP, CP_SP)


class TestSeltos2027(unittest.TestCase):
  def tearDown(self):
    libsafety_py.libsafety.set_current_safety_param_sp(0)

  def test_params(self):
    CI = get_interface((LFA_ALT_MSG, *CCNC))
    self.assertEqual(CI.CP.steerControlType, structs.CarParams.SteerControlType.angle)
    self.assertFalse(CI.CP.dashcamOnly)
    self.assertTrue(CI.CP_SP.flags & HyundaiFlagsSP.CANFD_LFA_ALT_STEER)
    model = encode_angle_model_id(ANGLE_STEERING_MODEL_BY_CAR["KIA_SELTOS_2027"])
    self.assertEqual(CI.CP_SP.safetyParam & encode_angle_model_id(0xF), model)
    for flag in (HyundaiSafetyFlags.CANFD_LDA_BUTTON_ALT, HyundaiSafetyFlags.CAMERA_SCC):
      self.assertTrue(CI.CP.safetyConfigs[-1].safetyParam & flag)

  def test_steering_capped_and_accepted_by_safety(self):
    # ask for far more than the MDPS accepts: the command stays within its limits, and the safety code never blocks it
    for alt_buttons in (True, False):
      for target in (400., -400.):
        with self.subTest(alt_buttons=alt_buttons, target=target):
          self._run_steering(get_interface((LFA_ALT_MSG, *CCNC), alt_buttons), target)

  def _run_steering(self, CI, target):
    CP, CP_SP = CI.CP, CI.CP_SP
    packer = CANPacker(DBC[CP.carFingerprint][Bus.pt])
    safety = libsafety_py.libsafety
    safety.set_current_safety_param_sp(CP_SP.safetyParam)
    safety.set_safety_hooks(structs.CarParams.SafetyModel.hyundaiCanfd, CP.safetyConfigs[-1].safetyParam)
    safety.init_tests()
    CI.update([])

    CC = structs.CarControl()
    CC.enabled = CC.latActive = True
    CC.actuators.steeringAngleDeg = target
    CC_SP = structs.CarControlSP()

    ecan, angle, last, frames = CanBus(CP).ECAN, 0., 0., 0
    for i in range(400):
      safety.set_timer(i * 10000)
      addr, dat, bus = packer.make_can_msg("MDPS", ecan, {"MDPS_EstStrAnglVal": angle, "COUNTER": i % 256})
      safety.safety_rx_hook(libsafety_py.make_CANPacket(addr, bus, dat))
      CI.CS.out.steeringAngleDeg = angle
      safety.set_controls_allowed(True)
      _, can_sends = CI.apply(CC.as_reader(), CC_SP, i * 10_000_000)
      for addr, dat, bus in can_sends:
        if addr != LFA_ALT_MSG:
          self.assertNotEqual(addr, 0x12A)
          continue
        frames += 1
        raw = ((dat[5] & 0x3F) << 8) | dat[4]
        angle = (raw - (1 << 14) if raw & (1 << 13) else raw) / 10
        self.assertLessEqual(abs(angle), MAX_ANGLE)
        self.assertLessEqual(abs(angle - last), MAX_STEP + 0.11)  # 0.1 deg message resolution
        self.assertTrue(safety.safety_tx_hook(libsafety_py.make_CANPacket(addr, bus, dat)), (i, angle, last))
        last = angle
    self.assertEqual(frames, 400)
    self.assertAlmostEqual(abs(last), MAX_ANGLE, delta=0.2)


if __name__ == "__main__":
  unittest.main()
