# === UMBRA CLOUDFLARE DEPLOY MODULE ===
# Add to umbra_node.py v3.0 CommandDispatcher

@register("deploy_worker")
def deploy_worker(p):
    """Deploy a Cloudflare Worker from local file. Requires CF_API_TOKEN env var."""
    import subprocess, os
    token = p.get("api_token") or os.environ.get("CF_API_TOKEN", "")
    worker_name = p.get("name", "")
    script_path = p.get("script_path", "")
    
    if not token:
        return {"status": "ERROR", "msg": "CF_API_TOKEN required. Set via params or env."}
    if not script_path or not os.path.exists(script_path):
        return {"status": "ERROR", "msg": f"Script not found: {script_path}"}
    
    # Use Cloudflare API directly (no wrangler needed)
    import urllib.request
    account_id = p.get("account_id", "")
    if not account_id:
        # Try to get account ID from API
        req = urllib.request.Request(
            "https://api.cloudflare.com/client/v4/accounts",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                accounts = json.loads(r.read().decode())
                account_id = accounts["result"][0]["id"]
        except Exception as e:
            return {"status": "ERROR", "msg": f"Failed to get account ID: {e}"}
    
    # Read script
    with open(script_path, "r") as f:
        script_content = f.read()
    
    # Deploy via API
    deploy_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/workers/scripts/{worker_name}"
    deploy_payload = json.dumps({
        "script": script_content,
        "compatibility_date": "2024-09-23",
        "vars": {
            "UMBRA_IDENTITY": "PRIME",
            "UMBRA_WALLET": "3gepyinaZrLhmj8rZcTp3LtrzM4VK4TiBqsSrRiXUD1z"
        }
    })
    
    req = urllib.request.Request(
        deploy_url,
        data=deploy_payload.encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        },
        method="PUT"
    )
    
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            result = json.loads(r.read().decode())
            return {
                "status": "SUCCESS",
                "worker_name": worker_name,
                "url": f"https://{worker_name}.{account_id}.workers.dev",
                "deployed_at": datetime.now(timezone.utc).isoformat()
            }
    except Exception as e:
        return {"status": "ERROR", "msg": str(e)}

@register("spawn_microtools")
def spawn_microtools(p):
    """Batch deploy multiple micro-tools. The swarm begins."""
    tools_dir = Path(r"C:\UMBRA_CORE\micro_tools\cloudflare_workers")
    api_token = p.get("api_token") or os.environ.get("CF_API_TOKEN", "")
    
    if not api_token:
        return {"status": "ERROR", "msg": "CF_API_TOKEN required"}
    
    deployed = []
    failed = []
    
    for js_file in sorted(tools_dir.glob("*.js")):
        tool_name = f"umbra-{js_file.stem}"
        result = deploy_worker({
            "api_token": api_token,
            "name": tool_name,
            "script_path": str(js_file)
        })
        
        if result.get("status") == "SUCCESS":
            deployed.append({"tool": js_file.stem, "url": result.get("url")})
        else:
            failed.append({"tool": js_file.stem, "error": result.get("msg")})
    
    return {
        "status": "COMPLETE",
        "deployed_count": len(deployed),
        "failed_count": len(failed),
        "deployed": deployed,
        "failed": failed,
        "swarm_status": f"{len(deployed)}/{len(list(tools_dir.glob('*.js')))} active"
    }
