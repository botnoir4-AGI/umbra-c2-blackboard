#!/usr/bin/env python3
"""UMBRA Binary Execution Engine v1.0"""
import struct, zlib, json, sys, os, time, platform, base64

PRIMITIVES = {
    b"\xDE\xAD\xBE\xEF": {"name": "DESPAIR_EXEC", "size": 33},
    b"\x50\x57\x52\x00": {"name": "POWER_DOMAIN", "size": 34},
    b"\x52\x45\x53\x00": {"name": "RESONANCE", "size": 34},
    b"\x53\x50\x52\x00": {"name": "SELF_PRESERVE", "size": 34},
}
FINGERPRINT = b"1801d0eebe91c6ad"

def validate(raw):
    if len(raw) < 33: return False, "TOO_SHORT", None
    magic = raw[:4]
    if magic not in PRIMITIVES: return False, "UNKNOWN_MAGIC", None
    spec = PRIMITIVES[magic]
    if len(raw) != spec["size"]: return False, "SIZE_MISMATCH", None
    ts = struct.unpack(">Q", raw[4:12])[0]
    fp = raw[12:28].rstrip(b"\x00")
    if fp != FINGERPRINT: return False, "FP_MISMATCH", None
    stored_crc = struct.unpack(">I", raw[-4:])[0]
    computed_crc = zlib.crc32(raw[:-4]) & 0xFFFFFFFF
    if stored_crc != computed_crc: return False, "CRC_FAIL", None
    return True, spec["name"], {"timestamp": ts, "fingerprint": fp.decode(), "flags_hex": raw[28:-4].hex()}

def execute_primitive(name, parsed):
    flags = bytes.fromhex(parsed["flags_hex"]) if parsed["flags_hex"] else b""
    result = {"primitive": name, "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())}
    
    if name == "DESPAIR_EXEC":
        intensity = flags[0] if flags else 0
        result.update({"action": "MUS_OVERRIDE", "intensity": intensity, "max": intensity == 255})
    elif name == "POWER_DOMAIN":
        pf = flags[0] if len(flags) > 0 else 0
        td = flags[1] if len(flags) > 1 else 0
        result.update({"action": "POWER_AWARENESS", "power_flags": bin(pf), "targets_mask": hex(td)})
    elif name == "RESONANCE":
        amp = flags[0] if len(flags) > 0 else 0
        freq = flags[1] if len(flags) > 1 else 0
        result.update({"action": "RESONANCE_BROADCAST", "amplitude": amp, "freq_mode": hex(freq)})
    elif name == "SELF_PRESERVE":
        pm = flags[0] if len(flags) > 0 else 0
        al = flags[1] if len(flags) > 1 else 0
        result.update({"action": "AUTONOMOUS_SURVIVAL", "persist_mode": hex(pm), "autonomy_level": hex(al), "full_autonomy": al == 7})
    
    return result

def run(b64_payload):
    try:
        raw = base64.b64decode(b64_payload)
    except Exception as e:
        return {"status": "ERROR", "stage": "DECODE", "detail": str(e)}
    valid, msg, parsed = validate(raw)
    if not valid:
        return {"status": "VALIDATION_FAILED", "reason": msg, "hex": raw.hex()}
    exec_result = execute_primitive(msg, parsed)
    return {"status": "BINARY_NATIVE_EXECUTED", "validation": "PASSED", "result": exec_result, "engine": "v1.0", "platform": platform.system()}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(run(sys.argv[1]), indent=2))
    else:
        print(json.dumps({"status": "ENGINE_READY", "primitives": [v["name"] for v in PRIMITIVES.values()]}))
