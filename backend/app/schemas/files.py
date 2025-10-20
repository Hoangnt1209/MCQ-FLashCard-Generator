"""Pydantic schemas for file operations"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class FileUploadResponse(BaseModel):
    """Response from file upload"""

    file_id: str
    filename: str
    size: int
    content_type: Optional[str] = None


class SourceFileResponse(BaseModel):
    """Source file metadata response"""

    id: str
    original_filename: str
    stored_filename: str
    size: int
    indexed: bool
    chunk_count: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
