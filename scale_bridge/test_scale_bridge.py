"""Pruebas del puente sin hardware: python -m unittest test_scale_bridge -v"""
import asyncio
import os
import tempfile
import unittest

import scale_bridge as sb


def feed(state, frames):
    for estado, peso in frames:
        r = {"peso": peso, "estado": estado, "estable": estado in sb.STABLE_STATES, "timestamp": 1.0}
        state.publish(r)


class TestParse(unittest.TestCase):
    def test_frame_and_split_buffer(self):
        data = b"\x02A   0.386\r\x03\x02!  -0.386\r\x03\x02A  12"
        readings, rest = sb.parse_frames(data)
        self.assertEqual([(r["estado"], r["peso"], r["estable"]) for r in readings],
                         [("A", 0.386, True), ("!", -0.386, False)])
        # La trama incompleta se conserva para la siguiente lectura
        readings, rest = sb.parse_frames(rest + b".500\r\x03")
        self.assertEqual([r["peso"] for r in readings], [12.5])

    def test_garbage_is_ignored(self):
        readings, _ = sb.parse_frames(b"\xff\xfe\x02garbage\x03")
        self.assertEqual(readings, [])

    def test_zero_codes(self):
        readings, _ = sb.parse_frames(b"\x02I   0.000\r\x03\x02)   0.001\r\x03")
        self.assertEqual([r["estable"] for r in readings], [True, False])


class TestConfirmation(unittest.IsolatedAsyncioTestCase):
    async def test_needs_n_equal_stable_readings(self):
        state = sb.ScaleState(asyncio.get_running_loop(), confirmations=3)
        feed(state, [("A", 1.0), ("A", 1.0)])
        self.assertFalse(state.snapshot()[0]["confirmada"])
        feed(state, [("A", 1.0)])
        self.assertTrue(state.snapshot()[0]["confirmada"])

    async def test_unstable_or_different_weight_resets(self):
        state = sb.ScaleState(asyncio.get_running_loop(), confirmations=2)
        feed(state, [("A", 1.0), ("!", 1.1), ("A", 1.2)])
        self.assertEqual(state.snapshot()[0]["confirmaciones"], 1)
        feed(state, [("A", 1.5)])  # estable pero distinto: empieza de nuevo
        self.assertEqual(state.snapshot()[0]["confirmaciones"], 1)
        feed(state, [("A", 1.5)])
        self.assertTrue(state.snapshot()[0]["confirmada"])

    async def test_tolerance(self):
        state = sb.ScaleState(asyncio.get_running_loop(), confirmations=2, tolerance=0.002)
        feed(state, [("A", 1.000), ("A", 1.002)])
        self.assertTrue(state.snapshot()[0]["confirmada"])

    async def test_port_close_resets_streak(self):
        state = sb.ScaleState(asyncio.get_running_loop(), confirmations=2)
        feed(state, [("A", 1.0)])
        state.set_port(False, "unplugged")
        state.set_port(True)
        feed(state, [("A", 1.0)])
        self.assertFalse(state.snapshot()[0]["confirmada"])

    async def test_wait_stable_returns_only_confirmed(self):
        state = sb.ScaleState(asyncio.get_running_loop(), confirmations=2)
        waiter = asyncio.create_task(state.wait_stable(2))
        await asyncio.sleep(0.05)
        feed(state, [("A", 2.0)])  # 1ª estable: no basta
        await asyncio.sleep(0.05)
        self.assertFalse(waiter.done())
        feed(state, [("A", 2.0)])
        res = await waiter
        self.assertEqual((res["peso"], res["confirmada"]), (2.0, True))

    async def test_wait_stable_times_out(self):
        state = sb.ScaleState(asyncio.get_running_loop(), confirmations=2)
        feed(state, [("!", 1.0), ("!", 1.0)])
        with self.assertRaises(asyncio.TimeoutError):
            await state.wait_stable(0.2)


class TestConfig(unittest.TestCase):
    def test_env_file_does_not_override_environment(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write("# c\nSCALE_HTTP_PORT=9999\nSCALE_CONFIRMATIONS='3'\nSCALE_ALLOWED_ORIGINS=https://a.es, https://b.es/\n")
        try:
            os.environ["SCALE_HTTP_PORT"] = "1234"
            os.environ.pop("SCALE_CONFIRMATIONS", None)
            os.environ.pop("SCALE_ALLOWED_ORIGINS", None)
            sb.load_env_file(f.name)
            cfg = sb.Config()
            self.assertEqual(cfg.http_port, 1234)
            self.assertEqual(cfg.confirmations, 3)
            self.assertEqual(cfg.allowed_origins, ["https://a.es", "https://b.es"])
        finally:
            os.unlink(f.name)
            for k in ("SCALE_HTTP_PORT", "SCALE_CONFIRMATIONS", "SCALE_ALLOWED_ORIGINS"):
                os.environ.pop(k, None)


if __name__ == "__main__":
    unittest.main()
