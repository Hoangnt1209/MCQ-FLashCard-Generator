"""Todo endpoints (simple task planning)"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.db import get_session

router = APIRouter(prefix="/todo", tags=["Todo"])


# Simple in-memory todo storage (no database table yet)
_todos: dict[str, dict] = {}


class TodoItem(BaseModel):
    """Todo item"""

    id: str
    title: str
    notes: str | None = None
    created_at: str


@router.post("", response_model=TodoItem)
async def create_todo(
    title: str,
    notes: str | None = None,
    session: Session = Depends(get_session),
) -> TodoItem:
    """Create a todo item"""
    todo_id = uuid.uuid4().hex
    todo = {
        "id": todo_id,
        "title": title,
        "notes": notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _todos[todo_id] = todo
    return TodoItem(**todo)


@router.get("", response_model=list[TodoItem])
async def list_todos(
    session: Session = Depends(get_session),
) -> list[TodoItem]:
    """List all todos"""
    return [TodoItem(**todo) for todo in _todos.values()]


@router.delete("/{todo_id}", status_code=204)
async def delete_todo(
    todo_id: str,
    session: Session = Depends(get_session),
) -> None:
    """Delete a todo"""
    if todo_id not in _todos:
        raise HTTPException(status_code=404, detail="Todo not found")
    del _todos[todo_id]
