"""Firma del runtime (ADR 0014): Ed25519, manifiesto, verificación y copia a RAM."""

import dataclasses
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from miia.core import ed25519, integrity
from miia.core.executor import Interpreters, execute
from miia.core.policy_engine import decide
from tests.helpers import PYTHON, default_config, make_context, python_tool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import build_bundle  # noqa: E402
import signing_key  # noqa: E402

SECRET = bytes(range(32))


class Rfc8032(unittest.TestCase):
    # RFC 8032, sección 7.1, TEST 1 y TEST 2.
    VECTORS = [
        ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
         "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
         "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
        ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
         "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
         "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
    ]

    def test_vectors(self):
        for sk, pk, msg, sig in self.VECTORS:
            sk, pk, msg, sig = (bytes.fromhex(x) for x in (sk, pk, msg, sig))
            self.assertEqual(ed25519.public_key(sk), pk)
            self.assertEqual(ed25519.sign(sk, msg), sig)
            self.assertTrue(ed25519.verify(pk, msg, sig))
            self.assertFalse(ed25519.verify(pk, msg + b"x", sig))
            bad = bytearray(sig)
            bad[5] ^= 1
            self.assertFalse(ed25519.verify(pk, msg, bytes(bad)))
            self.assertFalse(ed25519.verify(pk, msg, sig[:32] + (2 ** 255).to_bytes(32, "little")))


class Tmp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def runtime(self):
        root = self.base / "MIIA" / "runtime"
        python_tool(root / "tools" / "system" / "eco", "system.eco", "print('hola desde la copia')")
        (root / "tools" / "_lib").mkdir(parents=True)
        (root / "tools" / "_lib" / "common.sh").write_text("# lib\n", encoding="utf-8")
        (root / "miia").mkdir()
        (root / "miia" / "x.py").write_text("X = 1\n", encoding="utf-8")
        (root.parent / "miia.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        return root


class RuntimeCheck(Tmp):
    def test_signed_runtime_verifies(self):
        root = self.runtime()
        fp = integrity.sign_runtime(root, SECRET, "0.test")
        self.assertTrue(integrity.is_bundle(root))
        res = integrity.check(root, required=True)
        self.assertEqual(res.status, "ok")
        self.assertEqual(res.fingerprint, fp)
        self.assertIn("tools/system/eco/run.py", res.files)
        self.assertEqual(len(fp.split()), 8)

    def test_tampering_is_detected(self):
        cases = {
            "modificado: miia/x.py": lambda r: (r / "miia" / "x.py").write_text("X = 2\n", encoding="utf-8"),
            "falta: miia/x.py": lambda r: (r / "miia" / "x.py").unlink(),
            "agregado: miia/evil.py": lambda r: (r / "miia" / "evil.py").write_text("", encoding="utf-8"),
        }
        for problem, tamper in cases.items():
            with self.subTest(problem=problem):
                root = self.runtime()
                integrity.sign_runtime(root, SECRET, "0.test")
                tamper(root)
                res = integrity.check(root, required=True)
                self.assertEqual(res.status, "failed")
                self.assertIn(problem, res.problems)
                self.assertFalse(res.trusted)
            shutil.rmtree(self.base / "MIIA")

    def test_manifest_edited_or_key_swapped(self):
        root = self.runtime()
        integrity.sign_runtime(root, SECRET, "0.test")
        manifest = root / integrity.MANIFEST_NAME
        manifest.write_bytes(manifest.read_bytes().replace(b"0.test", b"0.evil"))
        self.assertIn("la firma del manifiesto no es válida", integrity.check(root, required=True).problems)
        # Cambiar todo (manifiesto, firma y clave) pasa la verificación, pero cambia la huella:
        # por eso hay que compararla con una anotada fuera de la unidad.
        other = bytes(range(1, 33))
        fp = integrity.sign_runtime(root, other, "0.evil")
        res = integrity.check(root, required=True)
        self.assertEqual(res.status, "ok")
        self.assertNotEqual(res.fingerprint, integrity.fingerprint(ed25519.public_key(SECRET)))
        self.assertEqual(res.fingerprint, fp)

    def test_unsigned(self):
        root = self.runtime()
        self.assertEqual(integrity.check(root, required=False).status, "unsigned")
        res = integrity.check(root, required=True)   # en la unidad, borrar la firma no sirve
        self.assertEqual(res.status, "failed")


class Guard(Tmp):
    def test_tool_runs_from_a_verified_copy(self):
        root = self.runtime()
        integrity.sign_runtime(root, SECRET, "0.test")
        res = integrity.check(root, required=True)
        guard = integrity.RuntimeGuard(root, res.files)
        tool = python_tool(root / "tools" / "system" / "eco", "system.eco", "print('hola desde la copia')")
        interp = Interpreters(bash=None, python=PYTHON)
        out = execute(tool, {}, plan_id="0a1b2c3d4e5f", step=1, elevate=False, interpreters=interp,
                      default_max_bytes=65536, guard=guard)
        self.assertEqual(out["status"], "ok", out["stderr"])
        self.assertIn("hola desde la copia", out["stdout"])
        self.assertNotIn(str(root), out["argv"][-2])      # corre la copia, no el archivo de la unidad
        self.assertFalse(Path(out["argv"][-2]).exists())  # y la copia se borra al terminar

        # Si el archivo cambia después de verificar al arrancar, no se ejecuta.
        (root / "tools" / "system" / "eco" / "run.py").write_text("print('cambiado')", encoding="utf-8")
        out = execute(tool, {}, plan_id="0a1b2c3d4e5f", step=2, elevate=False, interpreters=interp,
                      default_max_bytes=65536, guard=guard)
        self.assertEqual(out["status"], "error")
        self.assertIn("no coincide con el manifiesto firmado", out["stderr"])

    def test_the_copy_knows_where_the_real_drive_is(self):
        # 2026-12-10, Arch: "descargar al USB" bajó los paquetes a /tmp/miia-tool-*/MIIA/packages.
        root = self.runtime()
        script = ("import pathlib, sys\n"
                  "print(pathlib.Path(sys.argv[0]).resolve().parents[4].joinpath('unidad').read_text())")
        tool = python_tool(root / "tools" / "system" / "eco", "system.eco", script)
        integrity.sign_runtime(root, SECRET, "0.test")
        drive = root.parent
        guard = integrity.RuntimeGuard(root, integrity.check(root, required=True).files, drive)
        out = execute(tool, {}, plan_id="0a1b2c3d4e5f", step=1, elevate=False,
                      interpreters=Interpreters(bash=None, python=PYTHON), default_max_bytes=65536, guard=guard)
        self.assertEqual(out["status"], "ok", out["stderr"])
        self.assertEqual(out["stdout"].strip(), str(drive))
        self.assertNotIn(str(drive), out["argv"][-2])   # el script sigue corriendo desde la copia

    def test_tool_outside_the_manifest_is_refused(self):
        root = self.runtime()
        integrity.sign_runtime(root, SECRET, "0.test")
        guard = integrity.RuntimeGuard(root, integrity.check(root, required=True).files)
        with self.assertRaises(integrity.IntegrityError):
            guard.stage(root / "tools" / "system" / "nueva", root / "tools" / "system" / "nueva" / "run.py")


class Policy(unittest.TestCase):
    def test_untrusted_runtime_allows_only_unprivileged_reads(self):
        cfg = dataclasses.replace(default_config(allow_destructive=True), runtime_trusted=False)
        ctx = make_context({"sudo": "/usr/bin/sudo"})
        cases = [("R0", "user", "allow"), ("R1", "user", "confirm"), ("R1", "root", "deny"),
                 ("R2", "user", "deny"), ("R3", "root", "deny"), ("R4", "root", "deny")]
        for risk, priv, verdict in cases:
            with self.subTest(risk=risk, priv=priv):
                m = {"risk": risk, "privilege": priv, "domain": "system"}
                self.assertEqual(decide(m, ctx, cfg, "manual").verdict, verdict)


class Deploy(Tmp):
    def test_bundle_is_signed(self):
        files = build_bundle.build(self.base / "MIIA", SECRET)
        self.assertIn(str(Path("runtime") / "MANIFEST.sig"), files)
        root = self.base / "MIIA" / "runtime"
        res = integrity.check(root, required=integrity.is_bundle(root))
        self.assertEqual(res.status, "ok", res.problems)
        self.assertFalse(any("key" in f for f in files))   # la clave privada nunca va al bundle

    def test_key_file(self):
        path = self.base / "clave" / "miia-firma.key"
        fp = signing_key.new_key(path)
        self.assertEqual(signing_key.key_fingerprint(path), fp)
        with self.assertRaises(FileExistsError):
            signing_key.new_key(path)
        with self.assertRaises(ValueError):
            signing_key.new_key(signing_key.REPO / "miia-firma.key")


if __name__ == "__main__":
    unittest.main()
