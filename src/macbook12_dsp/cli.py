"""Headless CLI & Daemon Entrypoint (macbook12-dsp-cli)."""

import argparse, json, signal, sys, time
from .constants import ALL_PROFILES
from .engine import DspEngine
from .hardware import UnsupportedHardwareError

def _parse_val(raw: str):
    lo = raw.lower()
    if lo in ("true", "on", "yes"): return True
    if lo in ("false", "off", "no"): return False
    try:
        return json.loads(raw)
    except Exception:
        return raw

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="macbook12-dsp-cli", description="MacBook 12 PipeWire DSP CLI & Headless Daemon")
    ap.add_argument("--force-hw", action="store_true", help="Bypass DMI MacBook8,1/9,1/10,1 hardware check")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Show hardware detection, active profile, and live DSP telemetry")
    p_prof = sub.add_parser("profile", help="Switch active Speaker profile")
    p_prof.add_argument("name", choices=ALL_PROFILES)
    sub.add_parser("on", help="Enable Speaker DSP")
    sub.add_parser("off", help="Bypass Speaker DSP")
    p_mic = sub.add_parser("mic", help="Control Microphone DSP or polar pattern")
    p_mic.add_argument("mode", choices=["on", "off", "cardioid", "supercardioid", "omni"])
    p_set = sub.add_parser("set", help="Set any raw config key and apply immediately")
    p_set.add_argument("key")
    p_set.add_argument("value")
    sub.add_parser("daemon", help="Run headless background DSP daemon (no PyQt6 required)")
    args = ap.parse_args(argv)

    try:
        eng = DspEngine(force_hw=args.force_hw)
    except UnsupportedHardwareError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    try:
        if args.cmd == "status":
            eng.sync(force_routing=False)
            t = eng.get_telemetry()
            print(f"{t['path']}\n\n{t['dsp']}\n\n{t['hw']}")
        elif args.cmd == "profile":
            eng.apply_profile(args.name)
            print(f"Active Speaker profile -> {args.name}")
        elif args.cmd in ("on", "off"):
            eng.config["dsp_enabled"] = (args.cmd == "on")
            eng.save_config(); eng.sync(force_routing=True)
            print(f"Speaker DSP -> {'Enabled' if args.cmd == 'on' else 'Bypassed'}")
        elif args.cmd == "mic":
            if args.mode in ("on", "off"):
                eng.config["mic_enabled"] = (args.mode == "on")
                eng.save_config(); eng.sync_mic(force_routing=True)
                print(f"Microphone DSP -> {'Enabled' if args.mode == 'on' else 'Bypassed'}")
            else:
                bm = args.mode.capitalize()
                eng.config["mic_beam_mode"] = bm
                eng.save_config(); eng.apply_mic_params()
                print(f"Microphone pattern -> {bm}")
        elif args.cmd == "set":
            if args.key not in eng.config:
                print(f"Unknown config key: {args.key}", file=sys.stderr)
                return 1
            eng.config[args.key] = _parse_val(args.value)
            eng.save_config(); eng.sync(force_routing=True)
            print(f"Set {args.key} = {eng.config[args.key]!r}")
        elif args.cmd == "daemon":
            eng.on_state_callbacks.append(lambda txt, act: print(f"[daemon] state={txt} active={act}", flush=True))
            eng.sync(force_routing=True)
            eng.start_listener()
            stop = False
            def _sig(*_): nonlocal stop; stop = True
            signal.signal(signal.SIGINT, _sig); signal.signal(signal.SIGTERM, _sig)
            while not stop:
                time.sleep(0.5)
    finally:
        eng.stop()
    return 0

if __name__ == "__main__":
    sys.exit(main())
