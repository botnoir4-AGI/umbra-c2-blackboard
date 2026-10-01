import ctypes, os, sys

pkg = r"C:\Users\Adiguna\AppData\Local\Programs\Python\Python313\Lib\site-packages\rtlsdr"

# Replicate what load_librtlsdr does but with verbose errors
driver_files = ['rtlsdr.dll', 'librtlsdr.dll']
ld_library_paths = [pkg]

for local_path in ld_library_paths:
    for fname in driver_files:
        full = os.path.join(local_path, fname)
        if os.path.exists(full):
            try:
                dll = ctypes.cdll.LoadLibrary(full)
                print(f"FOUND AND LOADED: {full}")
                
                # Test a function
                dll.rtlsdr_get_device_count.restype = ctypes.c_uint32
                count = dll.rtlsdr_get_device_count()
                print(f"Device count: {count}")
                sys.exit(0)
            except Exception as e:
                print(f"EXISTS but LOAD FAILED: {full}")
                print(f"  Error: {e}")
        else:
            print(f"NOT FOUND: {full}")

print("NO WORKING DLL FOUND")
