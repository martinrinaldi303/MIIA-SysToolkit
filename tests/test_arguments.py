import os
import tempfile
import unittest

from miia.core.arguments import ArgumentError, render_argv, validate_args, validate_value

EXCLUDED = ("*/.ssh", "*/.ssh/*")


def check(param, value, exists=lambda d: True):
    errors = []
    out = validate_value(param, value, block_device_exists=exists, excluded=EXCLUDED, errors=errors)
    return out, errors


class BlockDeviceTests(unittest.TestCase):
    p = {"name": "device", "type": "block_device", "required": True}

    def test_valid_names(self):
        for dev in ("/dev/sda", "/dev/sdb1", "/dev/nvme0n1", "/dev/nvme0n1p2", "/dev/mmcblk0", "/dev/vda"):
            with self.subTest(dev=dev):
                self.assertEqual(check(self.p, dev)[0], dev)

    def test_injection_and_odd_names_rejected(self):
        for dev in ("/dev/sda; reboot", "/dev/sda && rm -rf /", "$(reboot)", "/dev/../etc/passwd",
                    "/dev/mapper/ventoy", "/dev/sda\n", "-/dev/sda", "/dev/loop0", "/dev/sr0", "sda"):
            with self.subTest(dev=dev):
                self.assertIsNone(check(self.p, dev)[0])

    def test_must_exist(self):
        out, errors = check(self.p, "/dev/sdz", exists=lambda d: False)
        self.assertIsNone(out)
        self.assertIn("no existe", errors[0])


class TextRulesTests(unittest.TestCase):
    def test_leading_dash_rejected_for_text_types(self):
        for ptype in ("hostname", "enum"):
            p = {"name": "x", "type": ptype, "required": True, "choices": ["-v"]}
            with self.subTest(ptype=ptype):
                self.assertIsNone(check(p, "-v")[0])

    def test_control_chars_rejected(self):
        p = {"name": "h", "type": "hostname", "required": True}
        self.assertIsNone(check(p, "host\x1b[2J")[0])
        self.assertIsNone(check(p, "a\x00b")[0])

    def test_string_requires_pattern(self):
        self.assertIsNone(check({"name": "s", "type": "string", "required": True}, "abc")[0])
        p = {"name": "s", "type": "string", "required": True, "pattern": "[a-z]{1,5}"}
        self.assertEqual(check(p, "abc")[0], "abc")
        self.assertIsNone(check(p, "abcdefg")[0])  # fullmatch, no search


class NumericAndEnumTests(unittest.TestCase):
    def test_integer(self):
        p = {"name": "n", "type": "integer", "required": True, "minimum": 1, "maximum": 10}
        self.assertEqual(check(p, 5)[0], "5")
        self.assertEqual(check(p, "7")[0], "7")
        self.assertIsNone(check(p, 11)[0])
        self.assertIsNone(check(p, True)[0])
        self.assertIsNone(check(p, "5; ls")[0])

    def test_enum(self):
        p = {"name": "m", "type": "enum", "required": True, "choices": ["quick", "full"]}
        self.assertEqual(check(p, "quick")[0], "quick")
        self.assertIsNone(check(p, "QUICK")[0])

    def test_boolean(self):
        p = {"name": "b", "type": "boolean", "required": True}
        self.assertEqual(check(p, True)[0], "true")
        self.assertIsNone(check(p, "yes")[0])


class NetworkTests(unittest.TestCase):
    p = {"name": "target", "type": "ipv4_cidr", "required": True}

    def test_private_ranges_allowed(self):
        for net in ("192.168.1.0/24", "10.0.0.5", "172.16.0.0/22"):
            with self.subTest(net=net):
                self.assertIsNotNone(check(self.p, net)[0])

    def test_public_and_special_rejected(self):
        for net in ("8.8.8.8", "0.0.0.0/8", "127.0.0.1", "169.254.0.0/16", "100.64.0.0/24", "192.0.2.0/24"):
            with self.subTest(net=net):
                self.assertIsNone(check(self.p, net)[0])

    def test_too_large_rejected(self):
        self.assertIsNone(check(self.p, "10.0.0.0/8")[0])

    def test_interface_keeps_the_host_address(self):
        p = {"name": "address", "type": "ipv4_interface", "required": True}
        self.assertEqual(check(p, "192.168.1.50/24")[0], "192.168.1.50/24")  # no se normaliza a la red
        self.assertEqual(check(p, "192.168.1.1")[0], "192.168.1.1/32")
        self.assertEqual(check(p, "172.20.3.4/16")[0], "172.20.3.4/16")
        for bad in ("8.8.8.8/24", "172.32.0.1/24", "192.169.1.1/24", "127.0.0.1/8", "10.0.0.1/4", "-10.0.0.1",
                    "fe80::1/64", "192.168.1.300/24"):
            with self.subTest(bad=bad):
                self.assertIsNone(check(p, bad)[0])

    def test_hostname(self):
        p = {"name": "h", "type": "hostname", "required": True}
        self.assertEqual(check(p, "Example.LOCAL")[0], "example.local")
        self.assertIsNone(check(p, "bad_host;rm")[0])


class PathTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.realpath(self.tmp.name).replace("\\", "/")

    def param(self):
        return {"name": "p", "type": "path", "required": True, "allowed_roots": [self.root]}

    @unittest.skipUnless(os.name == "posix", "rutas absolutas POSIX")
    def test_inside_root(self):
        out, errors = check(self.param(), self.root + "/sub/file.img")
        self.assertIsNotNone(out, errors)

    @unittest.skipUnless(os.name == "posix", "rutas absolutas POSIX")
    def test_traversal_rejected(self):
        self.assertIsNone(check(self.param(), self.root + "/../../etc/shadow")[0])

    def test_relative_rejected(self):
        self.assertIsNone(check(self.param(), "etc/passwd")[0])

    def test_excluded_rejected(self):
        p = {"name": "p", "type": "path", "required": True, "allowed_roots": ["/media"]}
        out, errors = check(p, "/media/u/Ventoy/.SSH/id_ed25519")
        self.assertIsNone(out)
        self.assertIn("excluida", errors[0])

    def test_file_paths_need_a_file_and_say_so_when_given_a_folder(self):
        # ADR 0023: reglas, ejecutables y volcados. La lista ofrece carpetas montadas: elegir una
        # sola tiene que explicar qué falta, no decir que "no existe".
        p = {"name": "p", "type": "path", "path_kind": "file", "required": True, "allowed_roots": ["/media"]}
        files, dirs = {"/media/u/regla.yar"}, {"/media/u"}

        def run(value):
            errors = []
            out = validate_value(p, value, block_device_exists=lambda d: True, excluded=EXCLUDED, errors=errors,
                                 dir_exists=lambda d: posix(d) in dirs, file_exists=lambda f: posix(f) in files)
            return out, errors

        def posix(path):  # en el host Windows, realpath agrega la unidad (C:/media/u)
            return path.split(":", 1)[-1]
        self.assertEqual(posix(run("/media/u/regla.yar")[0]), "/media/u/regla.yar")
        out, errors = run("/media/u")
        self.assertIsNone(out)
        self.assertIn("es una carpeta", errors[0])
        out, errors = run("/media/u/otra.yar")
        self.assertIsNone(out)
        self.assertIn("no existe el archivo", errors[0])

    @unittest.skipUnless(hasattr(os, "symlink") and os.name == "posix", "symlinks POSIX")
    def test_symlink_escape_rejected(self):
        link = os.path.join(self.root, "escape")
        os.symlink("/etc", link)
        self.assertIsNone(check(self.param(), link + "/passwd")[0])


class ValidateArgsTests(unittest.TestCase):
    params = [{"name": "device", "type": "block_device", "required": True},
              {"name": "mode", "type": "enum", "required": False, "choices": ["a", "b"], "default": "a"}]

    def kw(self):
        return {"block_device_exists": lambda d: True, "excluded": EXCLUDED}

    def test_missing_and_default(self):
        values, missing = validate_args(self.params, {}, **self.kw())
        self.assertEqual(missing, ["device"])
        self.assertEqual(values, {"mode": "a"})

    def test_unknown_arg_rejected(self):
        with self.assertRaises(ArgumentError):
            validate_args(self.params, {"device": "/dev/sda", "command": "rm"}, **self.kw())

    def test_required_if_depends_on_the_other_choice(self):
        # ip_config: la IP hace falta para agregar o quitar, no para DHCP (antes no se
        # preguntaba y, desde la TUI, "agregar" fallaba por falta de la IP).
        params = [{"name": "mode", "type": "enum", "required": True, "choices": ["agregar", "quitar", "dhcp"]},
                  {"name": "address", "type": "ipv4_interface", "required": False,
                   "required_if": {"mode": ["agregar", "quitar"]}}]
        self.assertEqual(validate_args(params, {}, **self.kw())[1], ["mode"])  # primero lo que decide
        self.assertEqual(validate_args(params, {"mode": "agregar"}, **self.kw())[1], ["address"])
        self.assertEqual(validate_args(params, {"mode": "dhcp"}, **self.kw())[1], [])
        values, missing = validate_args(params, {"mode": "quitar", "address": "192.168.1.5/24"}, **self.kw())
        self.assertEqual((values["address"], missing), ("192.168.1.5/24", []))


class RenderArgvTests(unittest.TestCase):
    def test_tokens_replaced_whole(self):
        self.assertEqual(render_argv(["--device", "{device}"], {"device": "/dev/sda"}), ["--device", "/dev/sda"])

    def test_optional_missing_drops_flag(self):
        self.assertEqual(render_argv(["-q", "--device", "{device}"], {}), ["-q"])

    def test_value_with_spaces_stays_one_argument(self):
        self.assertEqual(render_argv(["{x}"], {"x": "a b; c"}), ["a b; c"])


if __name__ == "__main__":
    unittest.main()
