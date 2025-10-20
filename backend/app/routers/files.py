"""File upload and management endpoints."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, select

from app.core.config import get_settings
from app.db import get_session
from app.models.entities import SourceFile
from app.schemas.files import FileUploadResponse, SourceFileResponse

router = APIRouter(prefix="/files", tags=["Files"])


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> FileUploadResponse:
    """Upload a source file"""
    settings = get_settings()
    upload_dir = settings.get_upload_dir()

    # Generate file ID and stored filename
    file_id = uuid.uuid4().hex
    original_name = file.filename or "upload"
    suffix = Path(original_name).suffix
    stored_filename = f"{file_id}{suffix}"
    destination = upload_dir / stored_filename

    # Write file
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    size = 0

    try:
        async with aiofiles.open(destination, "wb") as buffer:
            while True:
                chunk = await file.read(1 << 20)  # 1MB chunks
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    destination.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds {settings.max_file_size_mb}MB",
                    )
                await buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500, detail="Failed to store file"
        ) from exc
    finally:
        await file.close()

    # Create database record
    source_file = SourceFile(
        id=file_id,
        original_filename=original_name,
        stored_filename=stored_filename,
        size=size,
        indexed=False,
        chunk_count=0,
    )

    await _persist_source_file(session, source_file)

    return FileUploadResponse(
        file_id=file_id,
        filename=original_name,
        size=size,
        content_type=file.content_type,
    )


async def _persist_source_file(session: Session, source_file: SourceFile) -> None:
    """
    Persist the uploaded file metadata with retries to mitigate SQLite locks.

    SQLite serialises writes; when a concurrent process holds the lock the
    commit can fail. Retrying with exponential backoff keeps the user
    experience responsive without surfacing transient 500 errors.
    """
    max_attempts = 5
    base_delay = 0.1
    lock_phrase = "database is locked"

    for attempt in range(max_attempts):
        try:
            session.add(source_file)
            session.commit()
            return
        except OperationalError as exc:
            session.rollback()
            message = str(exc).lower()
            if lock_phrase not in message:
                raise HTTPException(
                    status_code=500,
                    detail="Failed to save file metadata",
                ) from exc

            if attempt == max_attempts - 1:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Database is busy, please try again shortly",
                ) from exc

            await asyncio.sleep(base_delay * (2**attempt))


@router.get("", response_model=list[SourceFileResponse])
async def list_files(
    session: Session = Depends(get_session),
) -> list[SourceFileResponse]:
    """List all uploaded files"""
    files = session.exec(select(SourceFile)).all()
    return [SourceFileResponse.model_validate(f) for f in files]


@router.get("/{file_id}/download")
async def download_file(
    file_id: str,
    session: Session = Depends(get_session),
) -> FileResponse:
    """Download a file"""
    settings = get_settings()
    upload_dir = settings.get_upload_dir()

    source_file = session.get(SourceFile, file_id)
    if not source_file:
        raise HTTPException(status_code=404, detail="File not found")

    file_path = upload_dir / source_file.stored_filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=file_path,
        filename=source_file.original_filename,
        media_type="application/octet-stream",
    )


@router.delete("/{file_id}", status_code=204)
async def delete_file(
    file_id: str,
    session: Session = Depends(get_session),
) -> None:
    """Delete a file and its chunks"""
    settings = get_settings()
    upload_dir = settings.get_upload_dir()

    source_file = session.get(SourceFile, file_id)
    if not source_file:
        raise HTTPException(status_code=404, detail="File not found")

    # Delete from vector store and database
    from app.rag.index import delete_file_from_index

    delete_file_from_index(session, file_id)

    # Delete physical file
    file_path = upload_dir / source_file.stored_filename
    file_path.unlink(missing_ok=True)

    # Delete database record
    session.delete(source_file)
    session.commit()
