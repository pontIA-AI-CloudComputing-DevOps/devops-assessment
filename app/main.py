import os
from typing import Dict, List

import secrets

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

# Autenticación básica. Valores por defecto de la práctica; en despliegue real
# se sobreescriben con las variables AUTH_USER / AUTH_PASSWORD (secretos).
AUTH_USER = os.getenv("AUTH_USER", "admin")
AUTH_PASSWORD = os.getenv("AUTH_PASSWORD", "12345678")
_security = HTTPBasic()


def require_auth(credentials: HTTPBasicCredentials = Depends(_security)) -> str:
    user_ok = secrets.compare_digest(credentials.username.encode(), AUTH_USER.encode())
    pass_ok = secrets.compare_digest(credentials.password.encode(), AUTH_PASSWORD.encode())
    if not (user_ok and pass_ok):
        raise HTTPException(
            status_code=401,
            detail="Credenciales incorrectas",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


app = FastAPI(title="Devops", version=os.getenv("APP_VERSION", "dev"))

_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

_tasks: Dict[int, dict] = {}
_next_id = 1


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


class Task(TaskIn):
    id: int


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/tasks", dependencies=[Depends(require_auth)], response_model=List[Task])
def list_tasks():
    return list(_tasks.values())


@app.post("/tasks", dependencies=[Depends(require_auth)], response_model=Task, status_code=201)
def create_task(task: TaskIn):
    global _next_id
    item = {"id": _next_id, **task.dict()}
    _tasks[_next_id] = item
    _next_id += 1
    return item


@app.get("/tasks/{task_id}", dependencies=[Depends(require_auth)], response_model=Task)
def get_task(task_id: int):
    if task_id not in _tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    return _tasks[task_id]


@app.put("/tasks/{task_id}", dependencies=[Depends(require_auth)], response_model=Task)
def update_task(task_id: int, task: TaskIn):
    if task_id not in _tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    _tasks[task_id] = {"id": task_id, **task.dict()}
    return _tasks[task_id]


@app.delete("/tasks/{task_id}", dependencies=[Depends(require_auth)], status_code=204)
def delete_task(task_id: int):
    if _tasks.pop(task_id, None) is None:
        raise HTTPException(status_code=404, detail="Task not found")
