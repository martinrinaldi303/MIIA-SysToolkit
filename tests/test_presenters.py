"""Vista legible de salidas JSON y salida limpia ante señales."""

import signal
import unittest

from miia.interface.presenters import present

# Forma real de `ip -j` en Kali (VM, 2026-12-09), recortada.
NET = {
    "links": [
        {"ifindex": 1, "ifname": "lo", "flags": ["LOOPBACK", "UP", "LOWER_UP"], "operstate": "UNKNOWN",
         "stats64": {"rx": {"errors": 0, "dropped": 0}, "tx": {"errors": 0, "dropped": 0}}},
        {"ifindex": 2, "ifname": "eth0", "flags": ["BROADCAST", "MULTICAST", "UP", "LOWER_UP"], "operstate": "UP",
         "address": "08:00:27:7e:20:32",
         "stats64": {"rx": {"errors": 0, "dropped": 3}, "tx": {"errors": 0, "dropped": 0}}},
        {"ifindex": 3, "ifname": "wlan0", "flags": ["NO-CARRIER", "BROADCAST", "UP"], "operstate": "DOWN"},
    ],
    "addresses": [
        {"ifname": "lo", "addr_info": [{"family": "inet", "local": "127.0.0.1", "prefixlen": 8}]},
        {"ifname": "eth0", "addr_info": [{"family": "inet", "local": "10.0.2.15", "prefixlen": 24},
                                         {"family": "inet6", "local": "fe80::a6dc", "prefixlen": 64}]},
    ],
    "routes": [{"dst": "default", "gateway": "10.0.2.2", "dev": "eth0"},
               {"dst": "10.0.2.0/24", "dev": "eth0"}],
}


class Network(unittest.TestCase):
    def test_readable_summary(self):
        lines = present("network.interface_diagnostic", NET)
        text = "\n".join(lines)
        self.assertIn("lo: UNKNOWN (loopback)", text)
        self.assertIn("eth0: UP", text)
        self.assertIn("    IPv4 10.0.2.15/24", text)
        self.assertIn("    IPv6 fe80::a6dc/64", text)
        self.assertIn("recepción: 3 descartados", text)
        self.assertIn("wlan0: DOWN (sin cable o sin señal)", text)
        self.assertIn("ruta por defecto: vía 10.0.2.2 por eth0", text)
        self.assertNotIn("08:00:27", text)  # la MAC no se muestra
        self.assertLess(len(lines), 12)

    def test_no_default_route(self):
        text = "\n".join(present("network.interface_diagnostic", {"links": [], "addresses": [], "routes": []}))
        self.assertIn("sin ruta por defecto", text)

    def test_unexpected_shape_falls_back_to_json(self):
        lines = present("network.interface_diagnostic", {"links": "raro"})
        self.assertEqual(lines[0], "{")

    def test_other_tools_get_indented_json(self):
        self.assertEqual(present("storage.block_devices", {"a": [1]}), ["{", '  "a": [', "    1", "  ]", "}"])


class Hangup(unittest.TestCase):
    def test_sigterm_becomes_a_normal_exit(self):
        from miia.__main__ import _exit_on_hangup
        old = signal.getsignal(signal.SIGTERM)
        self.addCleanup(signal.signal, signal.SIGTERM, old)
        _exit_on_hangup()
        handler = signal.getsignal(signal.SIGTERM)
        with self.assertRaises(SystemExit) as cm:
            handler(signal.SIGTERM, None)
        self.assertEqual(cm.exception.code, 128 + signal.SIGTERM)


if __name__ == "__main__":
    unittest.main()
