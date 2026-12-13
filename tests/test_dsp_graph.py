"""Ongoing regression tests for PipeWire graph parity, DMI hardware allowlist, and preset schema."""

import re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from macbook12_dsp.constants import PRESETS
from macbook12_dsp.hardware import UnsupportedHardwareError, detect_hda_pci_slot, verify_supported_hardware

class TestDspIntegrity(unittest.TestCase):
    def test_hardware_allowlist_and_pci_detection(self):
        for m in ("MacBook8,1", "MacBook9,1", "MacBook10,1"):
            self.assertEqual(verify_supported_hardware(m), m)
        for bad in ("MacBookPro15,1", "ThinkPad X1", ""):
            with self.assertRaises(UnsupportedHardwareError):
                verify_supported_hardware(bad)
        self.assertEqual(detect_hda_pci_slot("42\talsa_output.pci-0000_00_1b.0.analog-surround-40\tPipeWire", "MacBook8,1"), "pci-0000_00_1b.0")
        self.assertEqual(detect_hda_pci_slot("", "MacBook8,1"), "pci-0000_00_1b.0")
        self.assertEqual(detect_hda_pci_slot("", "MacBook10,1"), "pci-0000_00_1f.3")

    def test_pipewire_graph_and_preset_parity(self):
        conf = (ROOT / "config/macbook12-dsp.conf").read_text()
        py_src = (ROOT / "src/macbook12_dsp_tray.py").read_text()
        nodes = set(re.findall(r'\{\s*type\s*=\s*\w+\s+label\s*=\s*\w+(?:\s+plugin\s*=\s*\w+)?\s+name\s*=\s*"([^"]+)"', conf))
        ui_words = {"Gain", "Rat", "Scroll", "Split", "Thr", "Top", "color"}
        refs = {n for n, _ in re.findall(r'"([a-zA-Z0-9_]+):([^"]+)"', py_src) if n not in ui_words}
        self.assertEqual(refs - nodes, set(), f"Missing PipeWire nodes in .conf: {sorted(refs - nodes)}")
        base = set(PRESETS["Apple-Like"].keys())
        for name, cfg in PRESETS.items():
            self.assertEqual(set(cfg.keys()), base, f"Preset {name} key mismatch")

if __name__ == "__main__":
    unittest.main()
