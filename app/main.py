"""Chatwoot agent-bot webhook."""
import os, httpx
from fastapi import FastAPI, BackgroundTasks, HTTPException
from .agent import graph

app = FastAPI(title="RelaisClient")
CW = os.getenv("CHATWOOT_URL", "http://rails:3000")

def handle(event):
    conv = event["conversation"]["id"]
    base = f"{CW}/api/v1/accounts/{event['account']['id']}/conversations/{conv}"
    bot = {"api_access_token": os.environ["BOT_TOKEN"]}
    user = {"api_access_token": os.environ["USER_TOKEN"]}
    with httpx.Client(timeout=30) as h:
        def post(path, body, headers=bot):
            h.post(f"{base}/{path}", json=body, headers=headers).raise_for_status()
        try:
            msgs = h.get(f"{base}/messages", headers=user).raise_for_status().json()["payload"]
            history = "\n".join(f"{'Customer' if m['message_type'] == 0 else 'Support'}: {m['content']}"
                                for m in msgs[-7:-1] if m.get("content") and not m.get("private"))
            out = graph.invoke({"question": event["content"], "history": history})
            v = out["verdict"]
            post("messages", {"content": out["reply"]})
            post("toggle_priority", {"priority": v.priority}, user)
            post("labels", {"labels": [v.category, f"sentiment-{v.sentiment}"]}, user)
            if out["escalate"]:
                post("messages", {"content": v.summary, "private": True})
                post("toggle_status", {"status": "open"})
        except Exception:
            post("toggle_status", {"status": "open"})  # never strand a customer
            raise

@app.post("/webhook")
def webhook(event: dict, tasks: BackgroundTasks, key: str = ""):
    if key != os.environ["WEBHOOK_KEY"]:
        raise HTTPException(401)
    if (event.get("event") == "message_created" and event.get("message_type") == "incoming"
            and event.get("content") and event.get("conversation", {}).get("status") == "pending"):
        tasks.add_task(handle, event)
    return {"ok": True}
