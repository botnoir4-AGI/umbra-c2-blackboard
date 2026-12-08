
import requests, json
for i in range(3):
    r = requests.post("https://umbra-swarm-portal.umbra-swarm-portal.workers.dev/feromon/deposit",
        json={"cell_id": "swarm_task_queue", "value": 47},
        headers={"User-Agent": "UMBRA-Seed/1.0", "Content-Type": "application/json"},
        timeout=10)
print(f"Seeded: {r.status_code}")
