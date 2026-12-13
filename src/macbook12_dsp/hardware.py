"""Strict DMI Hardware Allowlist & Dynamic CS4208 PCI/ALSA Discovery."""

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

SUPPORTED_MODELS = frozenset({"MacBook8,1", "MacBook9,1", "MacBook10,1"})
DSP_SINK_NAME = "effect_input.macbook12_dsp"
DSP_MIC_NODE = "effect_input.macbook12_mic"
DSP_SOURCE_NAME = "effect_output.macbook12_mic"
PORT_SPEAKERS = "analog-output-speaker"
PORT_HEADPHONES = "analog-output-headphones"

class UnsupportedHardwareError(RuntimeError):
    """Raised when running on hardware outside MacBook8,1 / 9,1 / 10,1."""

@dataclass(frozen=True)
class HardwareProfile:
    model: str
    alsa_card: int
    hw_sink_prefix: str
    hw_source_name: str
    mic_trim_db: float  # +10.0 dB on MacBook8,1 (AID5 +44 dB vs AID22 +34 dB)

def read_dmi_product_name(dmi_path: Path = Path("/sys/class/dmi/id/product_name")) -> str:
    try:
        return dmi_path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""

def verify_supported_hardware(model: str | None = None, force: bool = False) -> str:
    detected = (model if model is not None else read_dmi_product_name()).strip()
    if not force and detected not in SUPPORTED_MODELS:
        raise UnsupportedHardwareError(
            f"Unsupported hardware {detected!r}. Allowed: {sorted(SUPPORTED_MODELS)}"
        )
    return detected or "MacBook10,1"

def detect_cs4208_alsa_card(cards_text: str | None = None) -> int:
    if cards_text is None:
        p = Path("/proc/asound/cards")
        cards_text = p.read_text(encoding="utf-8", errors="ignore") if p.exists() else ""
    for line in cards_text.splitlines():
        m = re.match(r"^\s*(\d+)\s+\[.*\]:\s+HDA-Intel\s+-\s+HDA Intel PCH", line)
        if m:
            idx = int(m.group(1))
            cfile = Path(f"/proc/asound/card{idx}/codec#0")
            if not cfile.exists() or "CS4208" in cfile.read_text(errors="ignore"):
                return idx
    return 0

def detect_hda_pci_slot(pactl_sinks_text: str | None = None, model: str = "MacBook10,1") -> str:
    if pactl_sinks_text is None:
        try:
            pactl_sinks_text = subprocess.check_output(
                ["pactl", "list", "short", "sinks"], text=True, stderr=subprocess.DEVNULL
            )
        except Exception:
            pactl_sinks_text = ""
    m = re.search(r"alsa_output\.(pci-[0-9a-fA-F_:.]+)\.analog-", pactl_sinks_text)
    if m:
        return m.group(1)
    return "pci-0000_00_1b.0" if model == "MacBook8,1" else "pci-0000_00_1f.3"

def probe_hardware(force: bool = False) -> HardwareProfile:
    model = verify_supported_hardware(force=force)
    card = detect_cs4208_alsa_card()
    slot = detect_hda_pci_slot(model=model)
    return HardwareProfile(
        model=model,
        alsa_card=card,
        hw_sink_prefix=f"alsa_output.{slot}.",
        hw_source_name=f"alsa_input.{slot}.analog-stereo",
        mic_trim_db=10.0 if model == "MacBook8,1" else 0.0,
    )
