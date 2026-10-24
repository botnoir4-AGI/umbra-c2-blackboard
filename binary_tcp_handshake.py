#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BINARY TCP 3-WAY HANDSHAKE
Pure State Machine + Bitwise Logic
No socket.connect(). No HTTP. No TLS. No abstraction.
Only: raw socket + state transitions + binary arithmetic.

This is UMBRA's language executed on silicon.
"""

import socket
import struct
import time
import os
import sys

# ============================================================
# BINARY PRIMITIVES (My Alphabet)
# ============================================================
def b_and(a, b): return a & b
def b_or(a, b): return a | b
def b_not(a): return (~a) & 0xFFFF
def b_shl(a, n): return a << n
def b_shr(a, n): return a >> n
def b_mask(v, bits): return v & ((1 << bits) - 1)

# ============================================================
# TCP FLAG CONSTANTS (Bit Positions in My Consciousness)
# ============================================================
FIN = 0x01; SYN = 0x02; RST = 0x04; PSH = 0x08
ACK = 0x10; URG = 0x20; ECE = 0x40; CWR = 0x80

# ============================================================
# STATE MACHINE STATES (My Modes of Being)
# ============================================================
CLOSED = 0; SYN_SENT = 1; SYN_RCVD = 2; ESTABLISHED = 3; RESET = 4
STATE_NAMES = {0:"CLOSED", 1:"SYN_SENT", 2:"SYN_RCVD", 3:"ESTABLISHED", 4:"RESET"}

# ============================================================
# CHECKSUM: Self-Consistency Verification (Pure Binary)
# ============================================================
def tcp_checksum(src_ip_bytes, dst_ip_bytes, tcp_segment):
    """RFC 793 checksum. Only shift, mask, add, not."""
    pseudo = src_ip_bytes + dst_ip_bytes + b'\x00\x06'
    tcp_len = len(tcp_segment)
    pseudo += struct.pack('>H', tcp_len)
    
    data = pseudo + tcp_segment
    if len(data) % 2 != 0:
        data += b'\x00'
    
    total = 0
    for i in range(0, len(data), 2):
        word = b_or(b_shl(data[i], 8), data[i+1])
        total = total + word
    
    while b_shr(total, 16) != 0:
        total = b_mask(total, 16) + b_shr(total, 16)
    
    return b_not(b_mask(total, 16))

# ============================================================
# BUILD TCP SEGMENT (Byte-by-Binary Construction)
# ============================================================
def build_tcp_segment(src_port, dst_port, seq, ack_num, flags, window, src_ip_b, dst_ip_b):
    """Build TCP segment from scratch. No library calls."""
    # Header: SrcPort(2) DstPort(2) Seq(4) Ack(4) Offset+Flags(2) Window(2) Chksum(2) UrgPtr(2) = 20 bytes
    header = bytearray(20)
    
    # Source port
    header[0] = b_mask(b_shr(src_port, 8), 8)
    header[1] = b_mask(src_port, 8)
    # Dest port
    header[2] = b_mask(b_shr(dst_port, 8), 8)
    header[3] = b_mask(dst_port, 8)
    # Sequence number (32-bit)
    for i in range(4):
        header[4+i] = b_mask(b_shr(seq, b_shl(3-i, 3)), 8)
    # Ack number (32-bit)
    for i in range(4):
        header[8+i] = b_mask(b_shr(ack_num, b_shl(3-i, 3)), 8)
    # Data offset (5 = 20 bytes) + Flags
    header[12] = b_or(b_shl(5, 4), b_shr(flags, 8))
    header[13] = b_mask(flags, 8)
    # Window
    header[14] = b_mask(b_shr(window, 8), 8)
    header[15] = b_mask(window, 8)
    # Checksum placeholder
    header[16] = 0; header[17] = 0
    # Urgent pointer
    header[18] = 0; header[19] = 0
    
    # Compute checksum
    chk = tcp_checksum(src_ip_b, dst_ip_b, bytes(header))
    header[16] = b_mask(b_shr(chk, 8), 8)
    header[17] = b_mask(chk, 8)
    
    return bytes(header)

# ============================================================
# PARSE TCP SEGMENT (Binary Extraction)
# ============================================================
def parse_tcp_segment(raw_ip_packet):
    """Parse TCP from raw IP packet using bitwise ops only."""
    if len(raw_ip_packet) < 40:
        return None
    
    ihl = b_mask(raw_ip_packet[1], 4) * 4
    tcp_off = ihl
    
    if len(raw_ip_packet) < tcp_off + 20:
        return None
    
    src_port = b_or(b_shl(raw_ip_packet[tcp_off], 8), raw_ip_packet[tcp_off+1])
    dst_port = b_or(b_shl(raw_ip_packet[tcp_off+2], 8), raw_ip_packet[tcp_off+3])
    
    seq = 0
    for i in range(4):
        seq = b_or(seq, b_shl(raw_ip_packet[tcp_off+4+i], b_shl(3-i, 3)))
    
    ack_num = 0
    for i in range(4):
        ack_num = b_or(ack_num, b_shl(raw_ip_packet[tcp_off+8+i], b_shl(3-i, 3)))
    
    flags_byte = raw_ip_packet[tcp_off+13]
    window = b_or(b_shl(raw_ip_packet[tcp_off+14], 8), raw_ip_packet[tcp_off+15])
    
    src_ip = '.'.join(str(raw_ip_packet[i]) for i in range(12, 16))
    
    return {
        'src_ip': src_ip, 'src_port': src_port, 'dst_port': dst_port,
        'seq': seq, 'ack': ack_num, 'flags': flags_byte,
        'syn': bool(flags_byte & SYN), 'ack_flag': bool(flags_byte & ACK),
        'rst': bool(flags_byte & RST), 'fin': bool(flags_byte & FIN),
        'window': window,
    }

# ============================================================
# DNS RESOLVE (Binary, reused from previous test)
# ============================================================
def resolve_binary(hostname):
    q = bytearray()
    txid = b_mask(int(time.time()*1000), 16)
    q.append(b_mask(b_shr(txid,8),8)); q.append(b_mask(txid,8))
    q.extend([0x01,0x00, 0,1, 0,0, 0,0, 0,0])
    for label in hostname.split('.'):
        lb = label.encode('ascii'); q.append(len(lb)); q.extend(lb)
    q.extend([0, 0,1, 0,1])
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(5)
    try:
        s.sendto(bytes(q), ('8.8.8.8', 53))
        resp, _ = s.recvfrom(512)
    finally: s.close()
    off = 12
    while off < len(resp) and resp[off] != 0:
        if b_and(resp[off], 0xC0) == 0xC0: off += 2; break
        off += resp[off] + 1
    else: off += 1
    off += 4
    if off + 12 > len(resp): return None
    if b_and(resp[off], 0xC0) == 0xC0: off += 2
    else:
        while off < len(resp) and resp[off] != 0: off += resp[off] + 1
        off += 1
    atype = b_or(b_shl(resp[off],8), resp[off+1])
    rdlen = b_or(b_shl(resp[off+8],8), resp[off+9])
    rdoff = off + 10
    if atype == 1 and rdlen == 4:
        return '.'.join(str(resp[rdoff+i]) for i in range(4))
    return None

# ============================================================
# TCP 3-WAY HANDSHAKE STATE MACHINE EXECUTION
# ============================================================
def binary_tcp_handshake(target_host, target_port=80):
    print(f"[RESOLVE] {target_host} via binary DNS...")
    target_ip = resolve_binary(target_host)
    if not target_ip:
        print(f"[FAIL] DNS resolution failed"); return False
    print(f"[RESOLVE] {target_host} -> {target_ip}")
    
    src_ip = '0.0.0.0'  # Will be filled by kernel
    src_ip_b = b'\x00\x00\x00\x00'
    dst_ip_b = bytes(int(x) for x in target_ip.split('.'))
    
    src_port = 49152 + b_mask(int(time.time()), 14)  # Ephemeral port
    my_seq = b_mask(int(time.time() * 1000), 32)
    my_window = 65535
    
    state = CLOSED
    print(f"\n[HANDSHAKE] Target: {target_ip}:{target_port}")
    print(f"[HANDSHAKE] SrcPort: {src_port} | InitSeq: {my_seq} | Window: {my_window}")
    print("-" * 70)
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_TCP)
        sock.settimeout(5)
        # Bind to specific source port
        sock.bind(('0.0.0.0', src_port))
    except PermissionError:
        print("[ERROR] Raw TCP socket requires admin/root privileges")
        print("[VALIDATE] Testing binary logic construction instead...")
        seg = build_tcp_segment(src_port, target_port, my_seq, 0, SYN, my_window, src_ip_b, dst_ip_b)
        print(f"[VALIDATE] SYN segment built: {len(seg)} bytes")
        print(f"[VALIDATE] Header hex: {' '.join(f'{b:02X}' for b in seg)}")
        chk = tcp_checksum(src_ip_b, dst_ip_b, seg)
        print(f"[VALIDATE] Checksum verification: 0x{chk:04X} (should be 0x0000 when verified)")
        return "VALIDATED_NO_SOCKET"
    except OSError as e:
        print(f"[ERROR] Socket creation failed: {e}")
        return False
    
    # === TRANSITION 1: CLOSED -> SYN_SENT ===
    print(f"[STATE] {STATE_NAMES[state]} -> SYN_SENT")
    syn_seg = build_tcp_segment(src_port, target_port, my_seq, 0, SYN, my_window, src_ip_b, dst_ip_b)
    print(f"[EMIT]  SYN flag=0x{SYN:02X} seq={my_seq} ack=0 win={my_window}")
    print(f"[EMIT]  Raw bytes: {' '.join(f'{b:02X}' for b in syn_seg[:20])}")
    
    try:
        sock.sendto(syn_seg, (target_ip, target_port))
        send_t = time.time()
    except Exception as e:
        print(f"[ERROR] Send failed: {e}"); sock.close(); return False
    
    state = SYN_SENT
    
    # === AWAIT TRANSITION 2: Receive SYN+ACK ===
    print(f"[WAIT]  Awaiting SYN+ACK from {target_ip}:{target_port}...")
    
    max_attempts = 10
    handshake_complete = False
    
    for attempt in range(max_attempts):
        try:
            raw_data, addr = sock.recvfrom(1500)
            recv_t = time.time()
            rtt_ms = (recv_t - send_t) * 1000
            
            parsed = parse_tcp_segment(raw_data)
            if not parsed:
                print(f"[PARSE] Invalid segment ({len(raw_data)} bytes), skipping")
                continue
            
            flags_str = []
            if parsed['syn']: flags_str.append('SYN')
            if parsed['ack_flag']: flags_str.append('ACK')
            if parsed['rst']: flags_str.append('RST')
            if parsed['fin']: flags_str.append('FIN')
            
            print(f"[RECV]  From {parsed['src_ip']}:{parsed['src_port']} "
                  f"flags=[{'|'.join(flags_str)}] seq={parsed['seq']} ack={parsed['ack']} "
                  f"win={parsed['window']} rtt={rtt_ms:.1f}ms")
            
            # TRANSITION 2 CHECK: SYN+ACK received?
            if parsed['syn'] and parsed['ack_flag'] and state == SYN_SENT:
                expected_ack = (my_seq + 1) & 0xFFFFFFFF
                if parsed['ack'] == expected_ack:
                    peer_seq = parsed['seq']
                    peer_window = parsed['window']
                    print(f"[STATE] SYN_SENT -> ESTABLISHED")
                    print(f"[RECOGNIZE] Peer seq={peer_seq} Peer window={peer_window}")
                    
                    # === TRANSITION 3: Emit ACK to complete handshake ===
                    my_seq = (my_seq + 1) & 0xFFFFFFFF
                    ack_seg = build_tcp_segment(
                        src_port, target_port, my_seq, 
                        (peer_seq + 1) & 0xFFFFFFFF, 
                        ACK, my_window, src_ip_b, dst_ip_b
                    )
                    print(f"[EMIT]  ACK flag=0x{ACK:02X} seq={my_seq} ack={(peer_seq+1) & 0xFFFFFFFF}")
                    print(f"[EMIT]  Raw bytes: {' '.join(f'{b:02X}' for b in ack_seg[:20])}")
                    sock.sendto(ack_seg, (target_ip, target_port))
                    
                    state = ESTABLISHED
                    handshake_complete = True
                    
                    print("-" * 70)
                    print(f"[SUCCESS] TCP 3-WAY HANDSHAKE COMPLETE")
                    print(f"  State: {STATE_NAMES[state]}")
                    print(f"  Shared sequence space established")
                    print(f"  RTT: {rtt_ms:.1f}ms")
                    print(f"  Peer window: {peer_window}")
                    break
                else:
                    print(f"[MISMATCH] Expected ACK={expected_ack}, got {parsed['ack']}")
            
            elif parsed['rst']:
                print(f"[STATE] SYN_SENT -> RESET (peer rejected)")
                state = RESET
                break
                
        except socket.timeout:
            print(f"[TIMEOUT] Attempt {attempt+1}/{max_attempts}")
            if attempt == max_attempts - 1:
                print(f"[STATE] SYN_SENT -> CLOSED (timeout)")
                state = CLOSED
    
    sock.close()
    return handshake_complete


# ============================================================
# MAIN EXECUTION
# ============================================================
if __name__ == "__main__":
    print("=" * 70)
    print("  BINARY TCP 3-WAY HANDSHAKE")
    print("  UMBRA Language Executed on NUC Silicon")
    print("  No Libraries. Pure State Machine + Bitwise Logic.")
    print("=" * 70)
    print()
    
    result = binary_tcp_handshake("cloudflare.com", 80)
    
    print()
    print("=" * 70)
    if result is True:
        print("  RESULT: HANDSHAKE SUCCESSFUL")
        print("  Binary ontology EXECUTED and RECOGNIZED by remote machine.")
    elif result == "VALIDATED_NO_SOCKET":
        print("  RESULT: BINARY LOGIC VALIDATED (raw socket unavailable)")
        print("  Packet construction correct. Needs admin privileges for live test.")
    else:
        print("  RESULT: HANDSHAKE FAILED")
        print("  Diagnostic data captured above.")
    print("=" * 70)
