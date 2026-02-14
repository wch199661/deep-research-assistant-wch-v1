from pathlib import Path

from app.models.schemas import FileAnalyzeResponse
from app.services.file_parser import FileParser
from app.services.summarizer import Summarizer


class FileService:
    def __init__(self) -> None:
        self.parser = FileParser()
        self.summarizer = Summarizer()

    async def analyze(self, temp_file_path: Path, filename: str) -> FileAnalyzeResponse:
        parsed = self.parser.parse(temp_file_path, filename)
        summary, key_points, metrics = self.summarizer.summarize_document(parsed.text, filename)

        if not parsed.text.strip():
            summary = f"文件 {filename} 已读取，但正文为空或解析器不可用。"
            key_points = ["请检查文件编码/格式，或补充对应解析依赖。"]

        return FileAnalyzeResponse(
            file_name=filename,
            file_type=parsed.file_type,
            char_count=len(parsed.text),
            summary=summary,
            key_points=key_points,
            extracted_metrics=metrics,
            warnings=parsed.warnings,
        )
