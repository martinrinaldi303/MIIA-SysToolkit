import json
import shutil
import tempfile
import unittest
from pathlib import Path

from miia.core.paths import TOOLS_DIR
from miia.core.planner import PlanError, plan_for_intent, plan_for_tool
from miia.core.schema import load_schema, validate
from miia.core.tool_registry import RegistryError, load_registry
from tests.helpers import default_config, make_context

PLAN_SCHEMA = load_schema("plan")


class RealRegistry(unittest.TestCase):
    def test_loads_all_tools_and_intents(self):
        reg = load_registry()
        self.assertGreaterEqual(len(reg.tools), 12)
        for intent in reg.intents.values():
            for tool_id in intent["tools"]:
                self.assertIn(tool_id, reg.tools)

    def test_active_and_destructive_tools_are_the_reviewed_ones(self):
        # Alarma: agregar o subir de riesgo una herramienta R2+ obliga a revisarla y anotarla acá.
        reg = load_registry()
        by_risk = {r: sorted(t.id for t in reg.tools.values() if t.risk == r) for r in ("R2", "R3", "R4")}
        self.assertEqual(by_risk["R2"], ["networking.lan_scan", "networking.latency", "networking.route_trace",
                                         "networking.throughput", "networking.wifi_scan", "storage.surface_scan"])
        self.assertEqual(by_risk["R3"], ["forensics.disk_image", "forensics.ewf_image", "networking.ip_config",
                                         "networking.packet_capture", "recovery.backup_files",
                                         "recovery.deleted_files", "recovery.rescue_image", "storage.fs_repair",
                                         "storage.mount", "storage.unmount", "system.desktop_install"])
        self.assertEqual(by_risk["R4"], ["recovery.grub_repair"])
        for tool in reg.tools.values():
            if tool.risk in ("R3", "R4"):
                with self.subTest(tool=tool.id):
                    self.assertEqual(tool.manifest["privilege"], "root")
                    self.assertTrue(tool.parameters, "una herramienta que escribe debe pedir dónde")

    def test_availability_reports_missing(self):
        reg = load_registry()
        ctx = make_context({"bash": "/bin/bash", "lsblk": "/bin/lsblk"})
        self.assertEqual(reg.availability(reg.tools["storage.block_devices"], ctx).status, "available")
        av = reg.availability(reg.tools["storage.smart_health"], ctx)
        self.assertEqual(av.status, "missing_deps")
        self.assertEqual(av.missing, ("smartctl",))

    def test_bash_missing_makes_bash_tools_unavailable(self):
        reg = load_registry()
        ctx = make_context(all_binaries=True)
        ctx["capabilities"]["binaries"]["bash"] = None
        self.assertEqual(reg.availability(reg.tools["storage.block_devices"], ctx).missing, ("bash",))


class BrokenRegistry(unittest.TestCase):
    """Cada corrupción del registro debe detener la carga."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "tools"
        shutil.copytree(TOOLS_DIR, self.dir)

    def edit(self, rel: str, fn):
        path = self.dir / rel
        data = json.loads(path.read_text(encoding="utf-8"))
        fn(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def assert_broken(self):
        with self.assertRaises(RegistryError):
            load_registry(self.dir)

    def test_copy_is_valid(self):
        load_registry(self.dir)

    def test_script_missing(self):
        (self.dir / "storage/disk_usage/run.sh").unlink()
        self.assert_broken()

    def test_argv_refers_to_unknown_param(self):
        self.edit("storage/smart_health/tool.json", lambda m: m.__setitem__("argv", ["--device", "{disk}"]))
        self.assert_broken()

    def test_intent_points_to_unknown_tool(self):
        self.edit("intents.json", lambda c: c["intents"][0]["tools"].append("storage.wipe_disk"))
        self.assert_broken()

    def test_tool_declares_intent_missing_from_catalog(self):
        self.edit("storage/disk_usage/tool.json", lambda m: m["intents"].append("storage.secret_intent"))
        self.assert_broken()

    def test_duplicate_id(self):
        shutil.copytree(self.dir / "storage/disk_usage", self.dir / "storage/disk_usage_copy")
        self.assert_broken()

    def test_r4_without_root(self):
        self.edit("storage/disk_usage/tool.json", lambda m: m.__setitem__("risk", "R4"))
        self.assert_broken()

    def test_invalid_manifest_schema(self):
        self.edit("storage/disk_usage/tool.json", lambda m: m.__setitem__("command", "df -h"))
        self.assert_broken()

    def test_suggest_must_match_the_type(self):
        self.edit("networking/ip_config/tool.json", lambda m: m["parameters"][0].__setitem__("suggest", "disk"))
        self.assert_broken()

    def test_required_if_must_point_to_an_enum_choice(self):
        def bad_value(m):
            m["parameters"][2]["required_if"] = {"mode": ["borrar"]}
        self.edit("networking/ip_config/tool.json", bad_value)
        self.assert_broken()

    def test_ask_if_must_point_to_an_earlier_enum(self):
        # source (último) no puede depender de algo que se pregunta después.
        def later(m):
            names = [p["name"] for p in m["parameters"]]
            m["parameters"][names.index("action")]["ask_if"] = {"source": ["auto"]}
        self.edit("system/desktop_install/tool.json", later)
        self.assert_broken()

    def test_other_disk_than_must_point_to_a_device_or_path(self):
        def bad(m):
            m["parameters"][1]["other_disk_than"] = "name"   # disk_image: name es string
        self.edit("forensics/disk_image/tool.json", bad)
        self.assert_broken()

    def test_mount_mode_only_on_paths(self):
        self.edit("storage/fs_check/tool.json", lambda m: m["parameters"][0].__setitem__("mount_mode", "lectura"))
        self.assert_broken()

    def test_required_if_only_on_optional_params(self):
        self.edit("networking/ip_config/tool.json", lambda m: m["parameters"][2].__setitem__("required", True))
        self.assert_broken()


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.reg = load_registry()
        self.cfg = default_config()

    def test_plan_with_all_tools_available(self):
        ctx = make_context(all_binaries=True)
        plan = plan_for_intent({"intent": "storage.health_check", "args": {"device": "/dev/sda"}, "source": "rules"},
                               self.reg, ctx, self.cfg)
        validate(plan, PLAN_SCHEMA)
        self.assertEqual([s["tool_id"] for s in plan["steps"]], ["storage.block_devices", "storage.smart_health"])
        self.assertEqual(plan["steps"][0]["args"], {})
        self.assertEqual(plan["steps"][1]["args"], {"device": "/dev/sda"})
        self.assertEqual(plan["steps"][0]["decision"]["verdict"], "allow")
        self.assertEqual(plan["steps"][1]["decision"]["verdict"], "confirm")

    def test_missing_tool_goes_to_unavailable(self):
        ctx = make_context(all_binaries=True)
        ctx["capabilities"]["binaries"]["smartctl"] = None
        plan = plan_for_intent({"intent": "storage.health_check", "args": {}, "source": "rules"}, self.reg, ctx, self.cfg)
        self.assertEqual(len(plan["steps"]), 1)
        self.assertEqual(plan["unavailable"][0]["missing"], ["smartctl"])
        validate(plan, PLAN_SCHEMA)

    def test_rules_candidate_args_are_dropped(self):
        ctx = make_context(all_binaries=True)
        plan = plan_for_intent({"intent": "storage.disk_usage", "args": {"device": "/dev/sda"}, "source": "rules"},
                               self.reg, ctx, self.cfg)
        self.assertEqual(plan["steps"][0]["args"], {})

    def test_llm_unknown_args_rejected(self):
        ctx = make_context(all_binaries=True)
        with self.assertRaises(PlanError):
            plan_for_intent({"intent": "storage.disk_usage", "args": {"command": "rm -rf /"}, "source": "llm"},
                            self.reg, ctx, self.cfg)

    def test_unknown_or_non_executable_intent(self):
        ctx = make_context(all_binaries=True)
        for intent in ("storage.wipe", "clarify", "none"):
            with self.subTest(intent=intent), self.assertRaises(PlanError):
                plan_for_intent({"intent": intent, "args": {}, "source": "llm"}, self.reg, ctx, self.cfg)

    def test_expert_mode_plan(self):
        ctx = make_context(all_binaries=True)
        plan = plan_for_tool("hardware.sensors", {}, self.reg, ctx, self.cfg)
        self.assertEqual(len(plan["steps"]), 1)
        with self.assertRaises(PlanError):
            plan_for_tool("../../bin/sh", {}, self.reg, ctx, self.cfg)


if __name__ == "__main__":
    unittest.main()
