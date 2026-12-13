import struct
import tempfile
import unittest
from pathlib import Path

from urbanscan_gs.image import (
    ImageAssembler,
    compare_pgm,
    decode_image_packet,
    read_pgm,
    save_pgm,
)
from urbanscan_gs.protocol import Frame, FrameType, crc16_ccitt, decode_frames, encode_frame
from urbanscan_gs.telemetry import TELEMETRY, decode_telemetry


class ProtocolTests(unittest.TestCase):
    def test_crc_known_vector(self):
        self.assertEqual(crc16_ccitt(b"123456789"), 0x29B1)

    def test_frame_roundtrip(self):
        frame = Frame(
            version=1,
            type=FrameType.TELEMETRY,
            sequence=0x1234,
            timestamp_ms=123456,
            payload=b"\x01\x02\x03",
        )
        decoded = list(decode_frames(encode_frame(frame)))
        self.assertEqual(len(decoded), 1)
        self.assertEqual(decoded[0].type, FrameType.TELEMETRY)
        self.assertEqual(decoded[0].sequence, 0x1234)
        self.assertEqual(decoded[0].payload, b"\x01\x02\x03")

    def test_corrupt_frame_is_skipped(self):
        good = encode_frame(Frame(1, FrameType.LOG, 1, 1000, b"hello"))
        bad = bytearray(encode_frame(Frame(1, FrameType.LOG, 2, 2000, b"world")))
        bad[-1] ^= 0xFF
        decoded = list(decode_frames(bytes(bad) + good))
        self.assertEqual(len(decoded), 1)
        self.assertEqual(decoded[0].sequence, 1)


class TelemetryTests(unittest.TestCase):
    def test_decode_known_packet(self):
        payload = TELEMETRY.pack(
            7, 1000, 2, 24.0, 90.0, 40.0, 12.0, 21.0,
            1.0, 2.0, 3.0, 0.1, 0.2, 0.3, 0, 0, 5, 0,
        )
        tm = decode_telemetry(payload)
        self.assertEqual(tm.sequence, 7)
        self.assertEqual(tm.mode_name, "NOMINAL")
        self.assertEqual(tm.soc_pct, 90.0)
        self.assertEqual(tm.downlink_packets, 5)
        self.assertEqual(tm.errors, [])

    def test_bad_length(self):
        with self.assertRaises(ValueError):
            decode_telemetry(b"short")


class ImageTests(unittest.TestCase):
    def test_assembly_and_pgm_roundtrip(self, tmp_path=None):
        width, height = 8, 4
        pixels = bytes(range(width * height))
        assembler = ImageAssembler()
        chunk_size = 5
        chunks = [pixels[i:i + chunk_size] for i in range(0, len(pixels), chunk_size)]
        assembled = None
        for index, chunk in enumerate(chunks):
            header = struct.pack("<HHHHHBH", 42, index, len(chunks), width, height, 0, len(chunk))
            packet = decode_image_packet(header + chunk)
            result = assembler.add(packet)
            if result is not None:
                assembled = result
        self.assertIsNotNone(assembled)
        self.assertEqual(assembled.data, pixels)

        with tempfile.TemporaryDirectory() as directory:
            left = Path(directory) / "left.pgm"
            right = Path(directory) / "right.pgm"
            save_pgm(left, assembled)
            save_pgm(right, assembled)
            same, diff, total = compare_pgm(left, right)
            self.assertTrue(same)
            self.assertEqual(diff, 0)
            self.assertEqual(total, width * height)

    def test_read_pgm_handles_crlf_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "crlf.pgm"
            path.write_bytes(b"P5\r\n2 1\r\n255\r\n" + bytes([10, 7]))
            width, height, pixels = read_pgm(path)
        self.assertEqual((width, height), (2, 1))
        self.assertEqual(pixels, bytes([10, 7]))


if __name__ == "__main__":
    unittest.main()
