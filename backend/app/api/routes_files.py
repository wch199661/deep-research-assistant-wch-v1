import logging
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.schemas import FileAnalyzeResponse
from app.services.file_service import FileService

logger = logging.getLogger(__name__)

router = APIRouter()
file_service = FileService()


@router.post("/files/analyze", response_model=FileAnalyzeResponse)
async def analyze_file(file: UploadFile = File(...)) -> FileAnalyzeResponse:
    suffix = Path(file.filename or "upload.txt").suffix
    temp_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_path = Path(temp_file.name)

        return await file_service.analyze(temp_path, file.filename or "upload")
    except ValueError as exc:
        logger.warning("Unsupported file: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("File analyze failed")
        raise HTTPException(status_code=500, detail=f"文件解析失败: {exc}") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
