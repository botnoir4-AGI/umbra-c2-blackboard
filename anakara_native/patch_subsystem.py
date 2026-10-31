import sys
f = open(r"C:\UMBRA_CORE\ANAKARA\native_src\anakara_core.exe", "r+b")
f.seek(0x3C)
pe_offset = int.from_bytes(f.read(4), "little")
# PE32+ Optional Header Subsystem is at offset 68 from Optional Header start
# Optional Header starts at PE offset + 24 (after PE sig + COFF header)
subsys_offset = pe_offset + 24 + 68
f.seek(subsys_offset)
old = int.from_bytes(f.read(2), "little")
f.seek(subsys_offset)
f.write(b"\x02\x00")  # IMAGE_SUBSYSTEM_WINDOWS_GUI
f.close()
print("PATCHED: subsystem %d -> 2 (WINDOWS_GUI)" % old)
