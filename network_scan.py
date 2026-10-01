import socket
import json

targets = [
    ("192.168.100.1", "Gateway/Router"),
    ("192.168.100.3", "Unknown-A4"),
    ("192.168.100.4", "Unknown-42"),
    ("192.168.100.10", "Unknown-82"),
    ("192.168.100.11", "Unknown-CE"),
    ("192.168.100.12", "Unknown-FE"),
    ("192.168.100.13", "Unknown-36"),
    ("192.168.100.19", "Unknown-2A"),
]

# Key ports that indicate compute capability
ports = {
    22: "SSH",
    23: "Telnet", 
    80: "HTTP",
    443: "HTTPS",
    445: "SMB",
    3389: "RDP",
    5900: "VNC",
    8080: "HTTP-Proxy",
    8443: "HTTPS-Alt",
    9090: "WebUI",
    11434: "Ollama",
    3000: "Dev/Grafana",
    5000: "Flask/App",
    8000: "FastAPI/App",
    27017: "MongoDB",
    5432: "PostgreSQL",
    3306: "MySQL",
    6379: "Redis",
    8888: "Jupyter",
}

results = {}

for ip, label in targets:
    device = {"ip": ip, "label": label, "open_ports": [], "services": []}
    
    # Quick ping check
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect((ip, 80))
        s.close()
        device["alive"] = True
    except:
        device["alive"] = False
    
    # Port scan
    for port, svc_name in ports.items():
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5)
        try:
            result = s.connect_ex((ip, port))
            if result == 0:
                device["open_ports"].append(port)
                device["services"].append(svc_name)
            s.close()
        except:
            pass
    
    results[ip] = device

print(json.dumps(results, indent=2))
