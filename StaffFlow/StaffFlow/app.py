import hashlib
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.datastructures import UploadFile

from .db import DEMO_PASSWORD, DEMO_USERS, check_password, connect, initialise
from .payroll import MAX_FILE_BYTES, InvalidExport, reconcile

HERE = Path(__file__).resolve().parent
SESSION = "staffflow_session"
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Login(BaseModel):
    email: str = Field(min_length=1, max_length=250)
    password: str = Field(min_length=1, max_length=256)


class Update(BaseModel):
    title: Title
    body: Body


class Task(BaseModel):
    title: Title
    due: date
    assigned_to: int = Field(gt=0)


class Completion(BaseModel):
    done: bool


class Feedback(BaseModel):
    body: Body


def token_hash(raw: str):
    return hashlib.sha256(raw.encode()).hexdigest()


def public_user(row):
    return {key: row[key] for key in ("id", "name", "email", "team", "role", "payroll")}


def create_app(path: Path, *, demo=False):
    @asynccontextmanager
    async def lifespan(_app):
        initialise(path, demo)
        yield

    api = FastAPI(title="StaffFlow", lifespan=lifespan, docs_url=None, redoc_url=None)

    def database():
        db = connect(path)
        try:
            yield db
        finally:
            db.close()

    def signed_in(request: Request, db=Depends(database)):
        raw = request.cookies.get(SESSION, "")
        user = db.execute("""SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id
                             WHERE s.token=? AND s.expires>?""",
                          (token_hash(raw), int(time.time()))).fetchone()
        if not user:
            raise HTTPException(401, "Sign in to StaffFlow.")
        return user

    def manager(user=Depends(signed_in)):
        if user["role"] != "manager":
            raise HTTPException(403, "Only team managers can do that.")
        return user

    def payroll_access(user=Depends(signed_in)):
        if not user["payroll"]:
            raise HTTPException(403, "Payroll access is required.")
        return user

    @api.middleware("http")
    async def same_origin(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if request.headers.get("sec-fetch-site") == "cross-site" or (
                request.headers.get("origin") and request.headers["origin"] != str(request.base_url).rstrip("/")
            ):
                from fastapi.responses import JSONResponse
                return JSONResponse({"detail": "Open StaffFlow to perform this action."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @api.get("/")
    def home():
        return FileResponse(HERE / "static" / "index.html")

    api.mount("/assets", StaticFiles(directory=HERE / "static"), name="assets")

    @api.get("/api/demo")
    def demo_accounts():
        if not demo:
            return []
        return [{"name": name, "email": email, "label": "Payroll" if payroll else role.title(),
                 "password": DEMO_PASSWORD} for name, email, role, payroll in DEMO_USERS]

    @api.post("/api/login")
    def login(payload: Login, request: Request, response: Response, db=Depends(database)):
        row = db.execute("SELECT * FROM users WHERE email=?", (payload.email.strip().lower(),)).fetchone()
        if not row or not check_password(payload.password, row["password"]):
            raise HTTPException(401, "Email or password is incorrect.")
        now = int(time.time())
        raw = secrets.token_urlsafe(32)
        previous = token_hash(request.cookies.get(SESSION, ""))
        with db:
            db.execute("DELETE FROM sessions WHERE expires<=? OR token=?", (now, previous))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (token_hash(raw), row["id"], now + 28800))
        response.set_cookie(SESSION, raw, httponly=True, samesite="strict", max_age=28800,
                            secure=request.url.scheme == "https")
        return public_user(row)

    @api.post("/api/logout", status_code=204)
    def logout(request: Request, response: Response, db=Depends(database)):
        with db:
            db.execute("DELETE FROM sessions WHERE token=?", (token_hash(request.cookies.get(SESSION, "")),))
        response.delete_cookie(SESSION, httponly=True, samesite="strict")

    @api.get("/api/workspace")
    def workspace(user=Depends(signed_in), db=Depends(database)):
        team, uid = user["team"], user["id"]
        is_manager = user["role"] == "manager"
        def rows(query, params):
            return [dict(row) for row in db.execute(query, params)]
        return {
            "user": public_user(user),
            "people": rows("SELECT id,name FROM users WHERE team=? ORDER BY name", (team,)) if is_manager else [],
            "updates": rows("""SELECT a.id,a.title,a.body,a.created,u.name AS author FROM updates a
                JOIN users u ON u.id=a.author WHERE a.team=? ORDER BY a.id DESC""", (team,)),
            "tasks": rows("""SELECT t.id,t.title,t.due,t.done,t.assigned_to,u.name AS assignee FROM tasks t
                JOIN users u ON u.id=t.assigned_to WHERE t.team=? AND (? OR t.assigned_to=?)
                ORDER BY t.done,t.due,t.id""", (team, is_manager, uid)),
            "feedback": rows("""SELECT f.id,f.body,f.created,u.name AS author FROM feedback f
                JOIN users u ON u.id=f.author WHERE f.team=? AND (? OR f.author=?) ORDER BY f.id DESC""",
                (team, is_manager, uid)),
        }

    @api.post("/api/updates", status_code=201)
    def add_update(payload: Update, user=Depends(manager), db=Depends(database)):
        with db:
            db.execute("INSERT INTO updates(team,author,title,body) VALUES(?,?,?,?)",
                       (user["team"], user["id"], payload.title, payload.body))
        return {"saved": True}

    @api.post("/api/tasks", status_code=201)
    def add_task(payload: Task, user=Depends(manager), db=Depends(database)):
        with db:
            member = db.execute("SELECT 1 FROM users WHERE id=? AND team=?", (payload.assigned_to, user["team"])).fetchone()
            if not member:
                raise HTTPException(422, "Choose a member of your team.")
            db.execute("INSERT INTO tasks(team,assigned_to,title,due) VALUES(?,?,?,?)",
                       (user["team"], payload.assigned_to, payload.title, payload.due.isoformat()))
        return {"saved": True}

    @api.patch("/api/tasks/{task_id}")
    def complete(task_id: int, payload: Completion, user=Depends(signed_in), db=Depends(database)):
        with db:
            change = db.execute("""UPDATE tasks SET done=? WHERE id=? AND team=? AND (assigned_to=? OR ?)""",
                                (payload.done, task_id, user["team"], user["id"], user["role"] == "manager"))
            if not change.rowcount:
                raise HTTPException(404, "Task not found.")
        return {"saved": True}

    @api.post("/api/feedback", status_code=201)
    def add_feedback(payload: Feedback, user=Depends(signed_in), db=Depends(database)):
        with db:
            db.execute("INSERT INTO feedback(team,author,body) VALUES(?,?,?)", (user["team"], user["id"], payload.body))
        return {"saved": True}

    @api.get("/api/payroll/examples/{kind}")
    def sample(kind: str, user=Depends(payroll_access)):
        if kind not in {"expected", "payroll", "corrected"}:
            raise HTTPException(404, "Unknown sample.")
        return FileResponse(HERE.parent / "examples" / f"{kind}.csv", media_type="text/csv", filename=kind+".csv")

    @api.post("/api/payroll/reconcile")
    async def compare(request: Request, user=Depends(payroll_access)):
        async with request.form(max_files=2, max_fields=0) as form:
            parts = [form.get("expected"), form.get("payroll")]
            if not all(isinstance(part, UploadFile) for part in parts):
                raise HTTPException(422, "Choose both CSV files.")
            files = [await part.read(MAX_FILE_BYTES + 1) for part in parts]
            try:
                return reconcile(*files)
            except InvalidExport as exc:
                raise HTTPException(422, str(exc)) from exc

    return api
