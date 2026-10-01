import ctypes, os

pkg = r"C:\Users\Adiguna\AppData\Local\Programs\Python\Python313\Lib\site-packages\rtlsdr"
dlls = [f for f in os.listdir(pkg) if f.endswith(".dll")]
print("DLLs found:", dlls)

for d in dlls:
    full = os.path.join(pkg, d)
    try:
        ctypes.cdll.LoadLibrary(full)
        print(d, "-> LOADED OK")
    except Exception as e:
        print(d, "-> FAIL:", str(e)[:200])

# Check what librtlsdr.py expects
src = os.path.join(pkg, "librtlsdr.py")
with open(src) as f:
    lines = f.readlines()
for i, line in enumerate(lines):
    if any(kw in line for kw in ["LoadLibrary", "cdll", "windll", "find_library", "librtlsdr"]):
        print(f"Line {i}: {line.strip()}")
