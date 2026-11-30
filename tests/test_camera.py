"""Check stereo calibration, frame matching, and the camera compositor."""

from unittest import TestCase
from unittest.mock import patch

from src.camera import CameraPreview, Capture, CaptureMatcher, InfraredFrame, ProjectedHand, camera_ray
from src.gui.camera_view import camera_bitmap
from src.tracking import Hand, Point, _Image, _ImagePair


class CameraTests(TestCase):
    def setUp(self):
        self.capture = Capture(2, 13, 45100)
        self.infrared = InfraredFrame(self.capture, 64, 32, bytes([30]) * 2048, 5)
        self.hand = Hand(3, "right", Point(0, 200, -30))

    def test_sensor_matrix_projects_from_optical_center(self):
        left = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -20, 0, 0, 1)
        self.assertEqual(camera_ray(Point(-20, 200), left), (0, 0))
        self.assertEqual(camera_ray(Point(0, 200, -30), left), (0.1, -0.15))
        self.assertIsNone(camera_ray(Point(0, -10, -30), left))

    def test_rotated_camera_matrix_uses_column_major_poses(self):
        rotated = (0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, -20, 0, 0, 1)
        self.assertEqual(camera_ray(Point(0, 200, -30), rotated), (0.15, 0.1))

    def test_video_pairs_only_identical_frame_and_device_in_either_order(self):
        matcher = CaptureMatcher()
        self.assertIsNone(matcher.pose(Capture(1, 13, 45100), (self.hand,)))
        self.assertIsNone(matcher.pose(Capture(2, 12, 45000), (self.hand,)))
        self.assertIsNone(matcher.image(self.infrared))
        self.assertEqual(matcher.pose(self.capture, (self.hand,)), (self.infrared, (self.hand,)))
        matcher.pose(self.capture, ())
        self.assertEqual(matcher.image(self.infrared), (self.infrared, ()))

    def test_unmatched_image_can_display_without_borrowing_another_frames_pose(self):
        matcher = CaptureMatcher()
        with patch("src.camera.time.monotonic", return_value=1):
            matcher.image(self.infrared)
        self.assertIsNone(matcher.expired_image(1.05))
        self.assertEqual(matcher.expired_image(1.11), (self.infrared, ()))

    def test_compositor_uses_native_image_pixel_coordinates(self):
        hand = ProjectedHand("right", (28, 20), (((31, 16), (36, 10), (43, 8)),))
        frame = CameraPreview(self.infrared, (hand,), 0)
        rendered = camera_bitmap(frame, {"hand_color": "#5ae6cc", "joint_color": "#f8ffff"})
        self.assertEqual(rendered.size, (64, 32))
        self.assertEqual(rendered.getpixel((28, 20)), (90, 230, 204))
        self.assertEqual(rendered.getpixel((43, 8)), (248, 255, 255))
        gray = rendered.getpixel((0, 0))
        self.assertEqual(gray, (gray[0],) * 3)

    def test_x64_camera_event_prefix_sizes(self):
        import ctypes as C
        if C.sizeof(C.c_void_p) != 8:
            self.skipTest("LeapController targets x64")
        self.assertEqual(C.sizeof(_Image), 64)
        self.assertEqual(_Image.data.offset, 52)
        self.assertEqual(C.sizeof(_ImagePair), 152)
