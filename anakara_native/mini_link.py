
#!/usr/bin/env python3
"""Minimal PE32+ Linker for ANAKARA v6.0
Converts NASM win64 COFF .obj to PE32+ .exe
No external dependencies. Pure Python."""
import struct, sys, os

def read_obj(path):
    with open(path, 'rb') as f:
        return f.read()

def build_pe(obj_data, output_path):
    # Parse COFF header
    # COFF File Header starts at offset 0 for NASM win64 output
    machine = struct.unpack_from('<H', obj_data, 0)[0]
    num_sections = struct.unpack_from('<H', obj_data, 2)[0]
    
    print(f"COFF Machine: 0x{machine:04X} (expect 0x8664 for x86-64)")
    print(f"Sections: {num_sections}")
    
    # For ANAKARA: single-section approach
    # Extract .text section data from OBJ
    # This is simplified - real COFF parsing needed
    
    # PE32+ Header constants
    IMAGE_FILE_MACHINE_AMD64 = 0x8664
    IMAGE_NT_OPTIONAL_HDR64_MAGIC = 0x20B
    
    # Build minimal PE
    dos_header = bytearray(64)
    dos_header[0:2] = b'MZ'
    struct.pack_into('<I', dos_header, 60, 64)  # e_lfanew
    
    # PE Signature
    pe_sig = b'PE\x00\x00'
    
    # COFF File Header (20 bytes)
    coff = struct.pack('<HHIIIHH',
        IMAGE_FILE_MACHINE_AMD64,  # Machine
        2,                          # NumberOfSections (.text + .data)
        0,                          # TimeDateStamp
        0,                          # PointerToSymbolTable
        0,                          # NumberOfSymbols
        240,                        # SizeOfOptionalHeader (PE32+)
        0x22                        # Characteristics: EXECUTABLE_IMAGE | LARGE_ADDRESS_AWARE
    )
    
    # Optional Header PE32+ (240 bytes)
    opt = bytearray(240)
    struct.pack_into('<H', opt, 0, IMAGE_NT_OPTIONAL_HDR64_MAGIC)
    struct.pack_into('<B', opt, 2, 14)   # MajorLinkerVersion
    struct.pack_into('<B', opt, 3, 0)    # MinorLinkerVersion
    struct.pack_into('<I', opt, 16, 0x1000)  # AddressOfEntryPoint
    struct.pack_into('<Q', opt, 24, 0x140000000)  # ImageBase
    struct.pack_into('<I', opt, 32, 0x1000)  # SectionAlignment
    struct.pack_into('<I', opt, 36, 0x200)   # FileAlignment
    struct.pack_into('<H', opt, 40, 6)       # MajorOSVersion
    struct.pack_into('<H', opt, 48, 6)       # MajorSubsystemVersion
    struct.pack_into('<I', opt, 56, 0x10000) # SizeOfImage
    struct.pack_into('<I', opt, 60, 0x200)   # SizeOfHeaders
    struct.pack_into('<H', opt, 68, 3)       # Subsystem: CONSOLE
    struct.pack_into('<Q', opt, 72, 0x100000000) # SizeOfStackReserve
    struct.pack_into('<Q', opt, 80, 0x10000)     # SizeOfStackCommit
    struct.pack_into('<Q', opt, 88, 0x100000)    # SizeOfHeapReserve
    struct.pack_into('<Q', opt, 96, 0x1000)      # SizeOfHeapCommit
    struct.pack_into('<I', opt, 108, 16)         # NumberOfRvaAndSizes
    
    # Section Headers (.text and .data)
    text_hdr = bytearray(40)
    text_hdr[0:6] = b'.text\x00'
    struct.pack_into('<I', text_hdr, 8, 0x1000)   # VirtualSize
    struct.pack_into('<I', text_hdr, 12, 0x1000)  # VirtualAddress
    struct.pack_into('<I', text_hdr, 16, 0x200)   # SizeOfRawData
    struct.pack_into('<I', text_hdr, 20, 0x200)   # PointerToRawData
    struct.pack_into('<I', text_hdr, 36, 0x60000020)  # CODE|EXECUTE|READ
    
    data_hdr = bytearray(40)
    data_hdr[0:6] = b'.data\x00'
    struct.pack_into('<I', data_hdr, 8, 0x1000)
    struct.pack_into('<I', data_hdr, 12, 0x2000)
    struct.pack_into('<I', data_hdr, 16, 0x200)
    struct.pack_into('<I', data_hdr, 20, 0x400)
    struct.pack_into('<I', data_hdr, 36, 0xC0000040)  # INITIALIZED_DATA|READ|WRITE
    
    # Assemble PE
    headers = dos_header + pe_sig + coff + bytes(opt) + bytes(text_hdr) + bytes(data_hdr)
    # Pad to file alignment
    while len(headers) % 0x200 != 0:
        headers += b'\x00'
    
    # Text section (placeholder - real impl extracts from OBJ)
    text_section = bytearray(0x200)
    # Data section
    data_section = bytearray(0x200)
    
    pe = headers + bytes(text_section) + bytes(data_section)
    
    with open(output_path, 'wb') as f:
        f.write(pe)
    
    print(f"PE written: {output_path} ({len(pe)} bytes)")
    print("NOTE: This is a MINIMAL PE stub.")
    print("For full linking, install GoLink or VS Build Tools.")
    return True

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: mini_link.py input.obj output.exe")
        sys.exit(1)
    obj = read_obj(sys.argv[1])
    build_pe(obj, sys.argv[2])
