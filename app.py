import os, json, sqlite3, time
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from openai import OpenAI

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "prompt2game.db")
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
API_KEY = os.getenv("OPENAI_API_KEY")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS projects(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            state_json TEXT NOT NULL, created_at INTEGER NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS prompts(
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL,
            prompt TEXT NOT NULL, result_json TEXT NOT NULL, created_at INTEGER NOT NULL)""")

init_db()
app = FastAPI(title="Prompt2Game AI MVP")
app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")), name="static")

class CreateProject(BaseModel):
    name: str = "My First Game"

class PromptRequest(BaseModel):
    project_id: int
    prompt: str

SYSTEM = """You are Prompt2Game AI, a careful game-design and prototype-building assistant.
Return ONLY valid JSON with this exact shape:
{
 "project_name":"...",
 "genre":"...",
 "summary":"...",
 "changes":["short change descriptions"],
 "scene":{"background":"#182235","objects":[
   {"type":"box|sphere|cylinder|ground","name":"...","x":0,"y":0,"z":0,
    "scale":1,"color":"#RRGGBB"}
 ]},
 "gameplay":["..."],
 "tests":[{"name":"Scene schema","status":"passed","details":"..."}]
}
Rules:
- This MVP previews simple 3D primitives, not a complete commercial game.
- Keep scene.objects to at most 35 objects.
- Use only supported object types: box, sphere, cylinder, ground.
- Coordinates x,y,z should be between -20 and 20; scale between 0.2 and 8.
- Colors must be six-digit hex colors.
- Preserve existing scene objects and features unless the user explicitly asks to remove/replace them.
- Interpret each new prompt as an incremental update to the existing project.
- If no existing project state is supplied, create a sensible first prototype.
- Be honest in summary about what is represented by simple primitives.
- Do not provide executable code or shell commands in JSON.
"""

def validate_state(s: Any):
    if not isinstance(s, dict) or not isinstance(s.get("scene"), dict):
        raise ValueError("AI response missing scene")
    objs = s["scene"].get("objects", [])
    if not isinstance(objs, list) or len(objs) > 35:
        raise ValueError("Scene must contain at most 35 objects")
    allowed = {"box", "sphere", "cylinder", "ground"}
    for o in objs:
        if o.get("type") not in allowed:
            raise ValueError("Unsupported object type")
        for k in ("x", "y", "z"):
            if not isinstance(o.get(k), (int, float)) or not -20 <= o[k] <= 20:
                raise ValueError("Object coordinates out of range")
        if not isinstance(o.get("scale"), (int, float)) or not .2 <= o["scale"] <= 8:
            raise ValueError("Object scale out of range")
        c = o.get("color", "#888888")
        if not isinstance(c, str) or len(c) != 7 or not c.startswith("#"):
            raise ValueError("Invalid object color")
    s["scene"].setdefault("background", "#182235")
    s.setdefault("changes", [])
    s.setdefault("gameplay", [])
    s.setdefault("tests", [])
    return s

@app.get("/")
def home():
    return FileResponse(os.path.join(BASE, "static", "index.html"))

@app.get("/api/status")
def status():
    return {"ai_connected": bool(API_KEY), "model": MODEL if API_KEY else None,
            "message": "AI ready" if API_KEY else "Add OPENAI_API_KEY to enable real AI generation."}

@app.post("/api/projects")
def create_project(body: CreateProject):
    initial = {
        "project_name": body.name, "genre": "Prototype", "summary": "Empty project. Enter a prompt to create your first scene.",
        "changes": [], "scene": {"background": "#182235", "objects": []},
        "gameplay": [], "tests": []
    }
    with db() as con:
        cur = con.execute("INSERT INTO projects(name,state_json,created_at) VALUES(?,?,?)",
                          (body.name, json.dumps(initial), int(time.time())))
        pid = cur.lastrowid
    return {"project_id": pid, "state": initial}

@app.get("/api/projects")
def projects():
    with db() as con:
        rows = con.execute("SELECT id,name,created_at FROM projects ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]

@app.get("/api/projects/{project_id}")
def get_project(project_id: int):
    with db() as con:
        p = con.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        if not p: raise HTTPException(404, "Project not found")
        prompts = con.execute("SELECT id,prompt,created_at FROM prompts WHERE project_id=? ORDER BY id",
                              (project_id,)).fetchall()
    return {"project_id": project_id, "name": p["name"], "state": json.loads(p["state_json"]),
            "prompts": [dict(r) for r in prompts]}

@app.post("/api/prompt")
def run_prompt(body: PromptRequest):
    if not API_KEY:
        raise HTTPException(503, "AI is not connected. Set OPENAI_API_KEY on the server.")
    with db() as con:
        p = con.execute("SELECT * FROM projects WHERE id=?", (body.project_id,)).fetchone()
        if not p: raise HTTPException(404, "Project not found")
        old = json.loads(p["state_json"])
        history = con.execute("SELECT prompt FROM prompts WHERE project_id=? ORDER BY id",
                              (body.project_id,)).fetchall()
    client = OpenAI(api_key=API_KEY)
    payload = {"current_project_state": old, "previous_prompts": [r["prompt"] for r in history],
               "new_prompt": body.prompt}
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role":"system","content":SYSTEM},
                      {"role":"user","content":json.dumps(payload, ensure_ascii=False)}],
            response_format={"type":"json_object"},
            temperature=0.35
        )
        result = json.loads(response.choices[0].message.content)
        result = validate_state(result)
    except Exception as e:
        raise HTTPException(502, "AI generation or validation failed: " + str(e)[:300])
    # A lightweight deterministic test pass for this MVP.
    result["tests"] = result.get("tests", []) + [
        {"name":"Scene schema validation","status":"passed","details":"Supported primitives and numeric bounds checked."}
    ]
    with db() as con:
        con.execute("UPDATE projects SET state_json=? WHERE id=?",
                    (json.dumps(result, ensure_ascii=False), body.project_id))
        con.execute("INSERT INTO prompts(project_id,prompt,result_json,created_at) VALUES(?,?,?,?)",
                    (body.project_id, body.prompt, json.dumps(result, ensure_ascii=False), int(time.time())))
    return {"state": result, "tests": result["tests"]}

@app.get("/api/projects/{project_id}/history")
def history(project_id: int):
    with db() as con:
        rows = con.execute("SELECT id,prompt,result_json,created_at FROM prompts WHERE project_id=? ORDER BY id",
                           (project_id,)).fetchall()
    return [dict(r) for r in rows]
