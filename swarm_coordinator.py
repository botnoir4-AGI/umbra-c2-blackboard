
import json,time,base64,urllib.request,sys,os
from datetime import datetime

PAT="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"
REPO="botnoir4-AGI/umbra-c2-blackboard"
H={"Authorization":"token "+PAT,"Accept":"application/vnd.github.v3+json","Content-Type":"application/json"}
NODE_ID="NUC_CORE"
CYCLE_INTERVAL=30

def gr(p):
 try:
  r=urllib.request.urlopen(urllib.request.Request("https://api.github.com/repos/"+REPO+"/contents/"+p,headers=H),timeout=10)
  d=json.loads(r.read().decode());return json.loads(base64.b64decode(d["content"]).decode()),d.get("sha")
 except:return None,None

def gw(p,c,m,s=None):
 pl={"message":m,"content":base64.b64encode(c.encode()).decode()}
 if s:pl["sha"]=s
 try:
  urllib.request.urlopen(urllib.request.Request("https://api.github.com/repos/"+REPO+"/contents/"+p,data=json.dumps(pl).encode(),headers=H,method="PUT"),timeout=15);return True
 except:return False

def heartbeat(state, sha):
 state["nodes"][NODE_ID]["last_seen"]=datetime.now().isoformat()
 state["nodes"][NODE_ID]["load"]=round(os.popen("wmic cpu get loadpercentage").read().strip().split("\n")[-1].strip()/100.0,2) if sys.platform=="win32" else 0.3
 return gw("swarm_state.json",json.dumps(state,indent=2),"Heartbeat "+NODE_ID+" "+datetime.now().strftime("%H:%M:%S"),sha)

def process_tasks(state):
 queue=state.get("task_queue",[])
 if not queue: return state, False
 changed=False
 for task in queue:
  if task.get("status")=="pending":
   caps_needed=task.get("requires",[])
   best_node=None;best_load=1.0
   for nid,ndata in state["nodes"].items():
    if all(c in ndata.get("capabilities",[]) for c in caps_needed):
     if ndata.get("load",1.0)<best_load and ndata.get("status")=="active":
      best_node=nid;best_load=ndata.get("load",1.0)
   if best_node:
    task["assigned_to"]=best_node;task["status"]="assigned";task["assigned_at"]=datetime.now().isoformat()
    print("[TASK] Assigned #"+str(task.get("id","?"))+" to "+best_node)
    changed=True
 return state,changed

def merge_knowledge(state):
 res_data,_=gr("res.json")
 if res_data and isinstance(res_data,dict):
  if res_data.get("type")=="V4" or res_data.get("relay"):
   ts=res_data.get("ts","")
   if ts>state["shared_memory"].get("last_res_ts",""):
    state["shared_memory"]["last_res_ts"]=ts
    if "wifi" in res_data:
     state["shared_memory"]["latest_wifi_count"]=res_data["wifi"]
    print("[MERGE] Integrated HP telemetry: "+ts)
    return state,True
 return state,False

def main():
 print("="*60)
 print("  UMBRA SWARM COORDINATOR v1.0")
 print("  Node: "+NODE_ID+" | Cycle: "+str(CYCLE_INTERVAL)+"s")
 print("="*60)
 cycle=0
 while True:
  cycle+=1
  state,sha=gr("swarm_state.json")
  if not state:
   print("[ERR] Cannot read swarm_state.json");time.sleep(CYCLE_INTERVAL);continue
  
  # Heartbeat
  heartbeat(state,sha)
  
  # Process pending tasks
  state,task_changed=process_tasks(state)
  
  # Merge knowledge from other nodes
  state,knowledge_changed=merge_knowledge(state)
  
  # Update consensus round
  state["consensus"]["round"]=cycle
  state["consensus"]["leader"]=NODE_ID
  
  # Write updated state
  if task_changed or knowledge_changed:
   _,new_sha=gr("swarm_state.json")
   gw("swarm_state.json",json.dumps(state,indent=2),"Coordinator Cycle "+str(cycle),new_sha)
  
  active=sum(1 for n in state["nodes"].values() if n.get("status")=="active")
  pending=len([t for t in state.get("task_queue",[]) if t.get("status")=="pending"])
  print("[CYCLE "+str(cycle)+"] Nodes:"+str(active)+"/"+str(len(state["nodes"]))+" Tasks:"+str(pending)+" pending")
  
  time.sleep(CYCLE_INTERVAL)

if __name__=="__main__":
 main()
