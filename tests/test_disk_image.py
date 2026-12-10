"""Reglas de la copia forense que no dependen de Linux (tools/forensics/disk_image/run.py)."""
import importlib.util
import unittest
from pathlib import Path

RUN = Path(__file__).resolve().parents[1] / "tools" / "forensics" / "disk_image" / "run.py"
spec = importlib.util.spec_from_file_location("disk_image_run", RUN)
disk_image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(disk_image)

PARENT = {"sdb1": "sdb", "sdb2": "sdb", "sda1": "sda"}.get


class MountedSourceTests(unittest.TestCase):
    """Encontrado en la VM el 2026-12-10: copiar sdb2 se negaba porque sdb1 estaba montada."""

    def test_another_partition_of_the_same_disk_does_not_block(self):
        self.assertFalse(disk_image.overlaps({"sdb1"}, {"sdb2"}, PARENT))

    def test_the_same_partition_blocks(self):
        self.assertTrue(disk_image.overlaps({"sdb2"}, {"sdb2"}, PARENT))

    def test_a_mounted_partition_blocks_copying_its_whole_disk(self):
        self.assertTrue(disk_image.overlaps({"sdb1"}, {"sdb"}, PARENT))

    def test_a_mounted_whole_disk_blocks_copying_its_partition(self):
        self.assertTrue(disk_image.overlaps({"sdb"}, {"sdb2"}, PARENT))

    def test_other_disks_do_not_block(self):
        self.assertFalse(disk_image.overlaps({"sda1"}, {"sdb"}, PARENT))


if __name__ == "__main__":
    unittest.main()
