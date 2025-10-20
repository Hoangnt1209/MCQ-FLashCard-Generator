"""Pydantic schemas for todo operations"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TodoItemCreate(BaseModel):
    """Create todo item request"""

    title: str = Field(..., min_length=1)
    notes: Optional[str] = None


class TodoItemUpdate(BaseModel):
    """Update todo item request"""

    title: Optional[str] = None
    notes: Optional[str] = None


class TodoItemResponse(BaseModel):
    """Todo item response"""

    id: str
    title: str
    notes: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
