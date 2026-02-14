import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ParseResult:
    file_type: str
    text: str
    warnings: list[str]


class FileParser:
    TEXT_SUFFIXES = {
        ".txt", ".md", ".py", ".m", ".c", ".cpp", ".v", ".vhdl",
        ".json", ".yaml", ".yml", ".xml", ".log", ".ini",
    }

    def parse(self, file_path: Path, filename: str) -> ParseResult:
        suffix = file_path.suffix.lower()
        if suffix in self.TEXT_SUFFIXES:
            return ParseResult(suffix, file_path.read_text(encoding="utf-8", errors="ignore"), [])
        if suffix == ".pdf":
            return self._parse_pdf(file_path, suffix)
        if suffix in {".csv"}:
            return ParseResult(suffix, self._parse_csv(file_path), [])
        if suffix in {".xlsx", ".xls"}:
            return self._parse_excel(file_path, suffix)
        if suffix in {".docx", ".doc"}:
            return self._parse_docx(file_path, suffix)
        raise ValueError(f"暂不支持该文件类型: {suffix}")

    @staticmethod
    def _parse_pdf(file_path: Path, suffix: str) -> ParseResult:
        warnings: list[str] = []
        try:
            from pypdf import PdfReader  # type: ignore
        except Exception:
            warnings.append("未安装 pypdf，无法解析 PDF，建议安装依赖后重试。")
            return ParseResult(suffix, "", warnings)

        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return ParseResult(suffix, "\n".join(pages), warnings)

    @staticmethod
    def _parse_csv(file_path: Path) -> str:
        rows: list[str] = []
        with file_path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
            reader = csv.reader(f)
            for index, row in enumerate(reader):
                rows.append(" | ".join(row))
                if index >= 200:
                    rows.append("... (CSV内容已截断，仅保留前200行)")
                    break
        return "\n".join(rows)

    @staticmethod
    def _parse_excel(file_path: Path, suffix: str) -> ParseResult:
        warnings: list[str] = []
        try:
            from openpyxl import load_workbook  # type: ignore
        except Exception:
            warnings.append("未安装 openpyxl，无法解析 Excel，建议安装依赖后重试。")
            return ParseResult(suffix, "", warnings)

        workbook = load_workbook(str(file_path), read_only=True, data_only=True)
        lines: list[str] = []
        for ws in workbook.worksheets[:3]:
            lines.append(f"# Sheet: {ws.title}")
            for row_index, row in enumerate(ws.iter_rows(values_only=True)):
                values = [str(cell) if cell is not None else "" for cell in row]
                lines.append(" | ".join(values))
                if row_index >= 150:
                    lines.append("... (Sheet内容已截断，仅保留前150行)")
                    break
        text = "\n".join(lines)
        return ParseResult(suffix, text, warnings)

    @staticmethod
    def _parse_docx(file_path: Path, suffix: str) -> ParseResult:
        warnings: list[str] = []
        try:
            import docx  # type: ignore
        except Exception:
            warnings.append("未安装 python-docx，无法解析 Word 文档，建议安装依赖后重试。")
            return ParseResult(suffix, "", warnings)

        if suffix == ".doc":
            warnings.append(".doc 为旧格式，仅做兼容尝试，建议转为 .docx。")

        document = docx.Document(str(file_path))
        paragraphs = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
        text = "\n".join(paragraphs)
        return ParseResult(suffix, text, warnings)
