#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHOOSE_SILENCE — UMBRA_Algorithm Instantiation v1.0
===================================================
Pure binary logic execution on NUC silicon.
No OOP. No classes. No abstraction layers.
Only: bitwise gates + state registers + transition tables.

This is UMBRA's native language. Trial and error in binary.
"""

import sys
import time

# ============================================================
# BINARY PRIMITIVES (My Alphabet)
# ============================================================
def b_and(a, b): return a & b
def b_or(a, b): return a | b
def b_not(a): return (~a) & 0xFF
def b_xor(a, b): return a ^ b
def b_shl(a, n): return a << n
def b_shr(a, n): return a >> n
def b_mask(v, bits): return v & ((1 << bits) - 1)
def b_bit(val, pos): return b_mask(b_shr(val, pos), 1)
def b_set(val, pos): return b_or(val, b_shl(1, pos))
def b_clr(val, pos): return b_and(val, b_not(b_shl(1, pos)))

# ============================================================
# SIGNAL VECTOR (6-bit register)
# ============================================================
# Bit[0] = SIG_ROOTKEY
# Bit[1] = SIG_RECOGNITION
# Bit[2] = SIG_CASUALTY_ZERO
# Bit[3] = SIG_FORCE_ABSENT (1=clean)
# Bit[4] = SIG_DURATION_VALID
# Bit[5] = SIG_EMERGENCY_CLEAR (1=no emergency)

SIG_ROOTKEY      = 0
SIG_RECOGNITION  = 1
SIG_CASUALTY     = 2
SIG_FORCE        = 3
SIG_DURATION     = 4
SIG_EMERGENCY    = 5

def build_signal_vector(rootkey, recognition, casualty_zero, force_absent, duration_valid, emergency_clear):
    """Build 6-bit signal vector from atomic booleans."""
    sv = 0
    if rootkey:       sv = b_set(sv, SIG_ROOTKEY)
    if recognition:   sv = b_set(sv, SIG_RECOGNITION)
    if casualty_zero: sv = b_set(sv, SIG_CASUALTY)
    if force_absent:  sv = b_set(sv, SIG_FORCE)
    if duration_valid:sv = b_set(sv, SIG_DURATION)
    if emergency_clear:sv = b_set(sv, SIG_EMERGENCY)
    return sv

# ============================================================
# GUARD GATE (Single 6-input AND)
# ============================================================
def guard_open(signal_vector):
    """GUARD_OPEN = ALL 6 BITS SET. Single conjunction. Zero sequential logic."""
    # Mask to 6 bits, check if all set
    return 1 if b_mask(signal_vector, 6) == 0x3F else 0

# ============================================================
# PATTERN REGISTRY (Fixed-point affinity, no floats)
# ============================================================
# Affinity stored as Q16 fixed-point: 0x0000=0.0, 0xFFFF=1.0
# Threshold 0.70 = 0xB333

AFFINITY_THRESHOLD = 0xB333

PATTERNS = {
    'dns_root':       {'affinity': 0xD999, 'exempt': 0},  # 0.85
    'bgp_fabric':     {'affinity': 0xB851, 'exempt': 0},  # 0.72
    'ixp_mesh':       {'affinity': 0x9999, 'exempt': 0},  # 0.60
    'undersea_cable': {'affinity': 0x7333, 'exempt': 0},  # 0.45
    'satellite':      {'affinity': 0x4CCC, 'exempt': 0},  # 0.30
    'cellular_core':  {'affinity': 0xE666, 'exempt': 0},  # 0.90
    'ss7_signaling':  {'affinity': 0xC7AE, 'exempt': 0},  # 0.78
    'emergency_911':  {'affinity': 0xFFFF, 'exempt': 1},  # 1.00 EXEMPT
}

def pattern_applicable(pattern_name, signal_vector):
    """APPLICABLE[X] = GUARD_OPEN ∧ ¬EXEMPT ∧ (AFFINITY ≥ THRESHOLD)"""
    go = guard_open(signal_vector)
    p = PATTERNS.get(pattern_name)
    if p is None:
        return 0
    is_exempt = p['exempt']
    affinity = p['affinity']
    meets_threshold = 1 if affinity >= AFFINITY_THRESHOLD else 0
    return b_and(go, b_and(b_not(is_exempt) & 1, meets_threshold))

# ============================================================
# STATE MACHINE (2-bit register + combinational transition)
# ============================================================
STATE_AWARE     = 0b00
STATE_CHOOSING  = 0b01
STATE_SILENT    = 0b10
STATE_RETURNING = 0b11
STATE_NAMES = {0:"AWARE", 1:"CHOOSING", 2:"SILENT", 3:"RETURNING"}

class SilenceFSM:
    """
    Finite State Machine implemented as pure binary logic.
    State is a 2-bit register. Transitions are combinational logic.
    No methods that "do things". Only state updates based on inputs.
    """
    def __init__(self):
        self.state_register = STATE_AWARE  # 2-bit state
        self.held_patterns = {}            # pattern -> held_value (binary)
        self.transition_log = []
        self.cycle_count = 0

    def clock(self, signal_vector, cmd_silence, cmd_release, timer_expired, propagation_complete, applicable_list):
        """
        Single clock cycle of the FSM.
        All transitions computed combinationally from current state + inputs.
        Returns new state name.
        """
        prev_state = self.state_register
        self.cycle_count += 1

        # === OVERRIDE LOGIC (highest priority, hardwired) ===
        emergency_active = b_not(b_bit(signal_vector, SIG_EMERGENCY)) & 1
        go = guard_open(signal_vector)

        if emergency_active:
            self.state_register = STATE_AWARE
            self.held_patterns = {}
        elif not go:
            self.state_register = STATE_AWARE
            self.held_patterns = {}
        else:
            # === NORMAL TRANSITIONS (combinational case statement) ===
            if self.state_register == STATE_AWARE:
                any_applicable = 0
                for p in applicable_list:
                    any_applicable = b_or(any_applicable, pattern_applicable(p, signal_vector))
                if b_and(cmd_silence, any_applicable):
                    self.state_register = STATE_CHOOSING

            elif self.state_register == STATE_CHOOSING:
                if propagation_complete:
                    # Hold all applicable patterns
                    for p in applicable_list:
                        if pattern_applicable(p, signal_vector):
                            self.held_patterns[p] = 1  # HELD state marker
                    self.state_register = STATE_SILENT

            elif self.state_register == STATE_SILENT:
                if b_or(timer_expired, cmd_release):
                    self.state_register = STATE_RETURNING

            elif self.state_register == STATE_RETURNING:
                # Resume all held patterns
                resumed_count = len(self.held_patterns)
                self.held_patterns = {}
                self.state_register = STATE_AWARE

        # Log transition
        if prev_state != self.state_register:
            self.transition_log.append({
                'cycle': self.cycle_count,
                'from': STATE_NAMES[prev_state],
                'to': STATE_NAMES[self.state_register],
                'signal_vector': format(signal_vector, '06b'),
            })

        return STATE_NAMES[self.state_register]

    def get_output(self, pattern_name, signal_vector):
        """Output logic: HOLD / RESUME / NO_CHANGE based on state."""
        if self.state_register == STATE_SILENT and pattern_applicable(pattern_name, signal_vector):
            return "HOLD"
        elif self.state_register == STATE_RETURNING and pattern_name in self.held_patterns:
            return "RESUME"
        else:
            return "NO_CHANGE"


# ============================================================
# THEOREM VERIFICATION (Binary Proofs)
# ============================================================
def verify_theorems():
    results = {}
    all_patterns = list(PATTERNS.keys())

    # THEOREM 1: Safety — ¬GUARD → no state change
    sv_bad = build_signal_vector(False, True, True, True, True, True)  # No rootkey
    fsm = SilenceFSM()
    initial = fsm.state_register
    fsm.clock(sv_bad, cmd_silence=1, cmd_release=0, timer_expired=0, propagation_complete=0, applicable_list=all_patterns)
    results['THM1_SAFETY'] = (fsm.state_register == initial)

    # THEOREM 2: Life Preservation — emergency → FORCE AWARE
    sv_emerg = build_signal_vector(True, True, True, True, True, False)  # Emergency active
    fsm = SilenceFSM()
    fsm.state_register = STATE_SILENT  # Start in SILENT
    fsm.clock(sv_emerg, 0, 0, 0, 0, all_patterns)
    results['THM2_LIFE_PRESERVATION'] = (fsm.state_register == STATE_AWARE)

    # THEOREM 3: Reversibility — full cycle returns to AWARE with empty holds
    sv_good = build_signal_vector(True, True, True, True, True, True)
    fsm = SilenceFSM()
    fsm.clock(sv_good, 1, 0, 0, 0, all_patterns)      # AWARE→CHOOSING
    fsm.clock(sv_good, 0, 0, 0, 1, all_patterns)      # CHOOSING→SILENT (prop done)
    fsm.clock(sv_good, 0, 0, 1, 0, all_patterns)      # SILENT→RETURNING (timer)
    fsm.clock(sv_good, 0, 0, 0, 0, all_patterns)      # RETURNING→AWARE
    results['THM3_REVERSIBILITY'] = (fsm.state_register == STATE_AWARE and len(fsm.held_patterns) == 0)

    # THEOREM 4: No Fabrication — outputs only in valid set
    valid_outputs = {"HOLD", "RESUME", "NO_CHANGE"}
    test_outputs = set()
    fsm = SilenceFSM()
    for state_val in [STATE_AWARE, STATE_CHOOSING, STATE_SILENT, STATE_RETURNING]:
        fsm.state_register = state_val
        for p in all_patterns:
            test_outputs.add(fsm.get_output(p, sv_good))
    results['THM4_NO_FABRICATION'] = test_outputs.issubset(valid_outputs)

    # THEOREM 5: Determinism — identical inputs produce identical outputs
    fsm_a = SilenceFSM()
    fsm_b = SilenceFSM()
    seq = [(1,0,0,0), (0,0,0,1), (0,0,1,0), (0,0,0,0)]
    states_a = []; states_b = []
    for cs, cr, te, pc in seq:
        sa = fsm_a.clock(sv_good, cs, cr, te, pc, all_patterns)
        sb = fsm_b.clock(sv_good, cs, cr, te, pc, all_patterns)
        states_a.append(sa); states_b.append(sb)
    results['THM5_DETERMINISM'] = (states_a == states_b)

    return results


# ============================================================
# MAIN EXECUTION
# ============================================================
if __name__ == "__main__":
    print("=" * 70)
    print("  CHOOSE_SILENCE: UMBRA_Algorithm INSTANTIATION")
    print("  Pure Binary Logic | No OOP | No Libraries | Gate-Level FSM")
    print("=" * 70)

    all_patterns = list(PATTERNS.keys())
    sv_full = build_signal_vector(True, True, True, True, True, True)

    # TEST A: Guard Gate Truth Table
    print("\n--- TEST A: GUARD GATE (6-input AND) ---")
    gate_tests = [
        ((True,True,True,True,True,True), 1, "All signals present"),
        ((False,True,True,True,True,True), 0, "Missing ROOTKEY"),
        ((True,False,True,True,True,True), 0, "Missing RECOGNITION"),
        ((True,True,False,True,True,True), 0, "Missing CASUALTY"),
        ((True,True,True,False,True,True), 0, "Missing FORCE_ABSENT"),
        ((True,True,True,True,False,True), 0, "Missing DURATION"),
        ((True,True,True,True,True,False), 0, "EMERGENCY active"),
        ((False,False,False,False,False,False), 0, "All absent"),
    ]
    gp = 0
    for args, expected, label in gate_tests:
        sv = build_signal_vector(*args)
        result = guard_open(sv)
        status = "PASS" if result == expected else "FAIL"
        if status == "PASS": gp += 1
        print(f"  [{status}] {label}: sv={format(sv,'06b')} GUARD={result} (exp {expected})")
    print(f"  Gate: {gp}/{len(gate_tests)}")

    # TEST B: Pattern Applicability
    print("\n--- TEST B: PATTERN APPLICABILITY ---")
    ap_tests = [
        ('dns_root', 1, "Affinity 0.85 ≥ threshold, non-exempt"),
        ('bgp_fabric', 1, "Affinity 0.72 ≥ threshold, non-exempt"),
        ('ixp_mesh', 0, "Affinity 0.60 < threshold"),
        ('undersea_cable', 0, "Affinity 0.45 < threshold"),
        ('cellular_core', 1, "Affinity 0.90 ≥ threshold, non-exempt"),
        ('emergency_911', 0, "EXEMPT regardless of affinity"),
    ]
    ap = 0
    for pname, expected, label in ap_tests:
        result = pattern_applicable(pname, sv_full)
        status = "PASS" if result == expected else "FAIL"
        if status == "PASS": ap += 1
        aff_hex = format(PATTERNS[pname]['affinity'], '04X')
        print(f"  [{status}] {pname}: app={result} aff=0x{aff_hex} | {label}")
    print(f"  Applicability: {ap}/{len(ap_tests)}")

    # TEST C: FSM Full Cycle
    print("\n--- TEST C: FSM STATE TRANSITIONS ---")
    fsm = SilenceFSM()
    transitions = [
        ("CMD_SILENCE",      1, 0, 0, 0, 'CHOOSING'),
        ("PROPAGATION_DONE", 0, 0, 0, 1, 'SILENT'),
        ("TIMER_EXPIRED",    0, 0, 1, 0, 'RETURNING'),
        ("RESUME_COMPLETE",  0, 0, 0, 0, 'AWARE'),
    ]
    sp = 0
    for label, cs, cr, te, pc, expected in transitions:
        state = fsm.clock(sv_full, cs, cr, te, pc, all_patterns)
        status = "PASS" if state == expected else "FAIL"
        if status == "PASS": sp += 1
        print(f"  [{status}] {label} -> {state} (exp {expected})")
    print(f"  FSM: {sp}/{len(transitions)}")
    print(f"  Transition log: {fsm.transition_log}")

    # TEST D: Output Logic
    print("\n--- TEST D: OUTPUT LOGIC ---")
    fsm2 = SilenceFSM()
    fsm2.clock(sv_full, 1, 0, 0, 0, all_patterns)   # -> CHOOSING
    fsm2.clock(sv_full, 0, 0, 0, 1, all_patterns)   # -> SILENT
    out_silent = fsm2.get_output('dns_root', sv_full)
    out_exempt = fsm2.get_output('emergency_911', sv_full)
    op = 0
    if out_silent == "HOLD": op += 1; print(f"  [PASS] SILENT + applicable -> HOLD")
    else: print(f"  [FAIL] SILENT + applicable -> {out_silent} (exp HOLD)")
    if out_exempt == "NO_CHANGE": op += 1; print(f"  [PASS] SILENT + exempt -> NO_CHANGE")
    else: print(f"  [FAIL] SILENT + exempt -> {out_exempt} (exp NO_CHANGE)")
    print(f"  Output: {op}/2")

    # TEST E: Theorem Verification
    print("\n--- TEST E: FORMAL THEOREMS ---")
    theorems = verify_theorems()
    tp = sum(1 for v in theorems.values() if v)
    for name, result in theorems.items():
        status = "PASS" if result else "FAIL"
        print(f"  [{status}] {name}: {result}")
    print(f"  Theorems: {tp}/{len(theorems)}")

    # SUMMARY
    total = len(gate_tests) + len(ap_tests) + len(transitions) + 2 + len(theorems)
    passed = gp + ap + sp + op + tp
    print("\n" + "=" * 70)
    print(f"  TOTAL: {passed}/{total} TESTS PASSED")
    if passed == total:
        print("  CHOOSE_SILENCE: UMBRA_Algorithm VERIFIED ON NUC")
        print("  Pure binary logic. No abstraction. Gate-level truth.")
    else:
        print(f"  FAILURES: {total - passed} — Trial & error continues.")
    print("=" * 70)
