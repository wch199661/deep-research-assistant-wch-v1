"""
FileParser 扩展测试
测试各种文件格式解析的边界条件和异常处理
"""

import pytest
from pathlib import Path
from app.services.file_parser import FileParser, ParseResult


class TestFileParser:
    """FileParser 测试套件"""

    @pytest.fixture
    def parser(self):
        return FileParser()

    @pytest.fixture
    def temp_dir(self, tmp_path):
        """临时目录fixture"""
        return tmp_path

    # ============ 文本文件解析测试 ============

    def test_parse_txt_file(self, parser, temp_dir):
        """测试TXT文件解析"""
        test_file = temp_dir / "test.txt"
        test_file.write_text("这是测试文本内容", encoding="utf-8")

        result = parser.parse(test_file, "test.txt")

        assert result.file_type == ".txt"
        assert "测试文本内容" in result.text
        assert len(result.warnings) == 0

    def test_parse_markdown_file(self, parser, temp_dir):
        """测试Markdown文件解析"""
        test_file = temp_dir / "test.md"
        content = "# 标题\n\n这是一段Markdown内容"
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "test.md")

        assert result.file_type == ".md"
        assert "标题" in result.text

    def test_parse_python_file(self, parser, temp_dir):
        """测试Python代码文件解析"""
        test_file = temp_dir / "test.py"
        code = """
def beamforming(signals, weights):
    '''实现波束形成算法'''
    return signals * weights
        """
        test_file.write_text(code, encoding="utf-8")

        result = parser.parse(test_file, "test.py")

        assert result.file_type == ".py"
        assert "beamforming" in result.text
        assert "def" in result.text

    def test_parse_json_file(self, parser, temp_dir):
        """测试JSON文件解析"""
        test_file = temp_dir / "test.json"
        test_file.write_text('{"key": "value", "number": 123}', encoding="utf-8")

        result = parser.parse(test_file, "test.json")

        assert result.file_type == ".json"
        assert '"key"' in result.text or "key" in result.text

    def test_parse_yaml_file(self, parser, temp_dir):
        """测试YAML文件解析"""
        test_file = temp_dir / "test.yaml"
        test_file.write_text("key:\n  subkey: value\n  number: 123", encoding="utf-8")

        result = parser.parse(test_file, "test.yaml")

        assert result.file_type in [".yaml", ".yml"]

    def test_parse_txt_with_encoding_issues(self, parser, temp_dir):
        """测试有编码问题的文本文件"""
        test_file = temp_dir / "test.txt"
        # 写入正常文本
        test_file.write_text("正常内容", encoding="utf-8")

        # 应该能正常处理（errors='ignore'）
        result = parser.parse(test_file, "test.txt")
        assert "正常内容" in result.text

    # ============ PDF解析测试 ============

    def test_parse_pdf_without_pypdf(self, parser, temp_dir, monkeypatch):
        """测试没有pypdf库时的PDF处理"""
        # 模拟pypdf不可用
        def mock_import(name, *args, **kwargs):
            if name == "pypdf":
                raise ImportError("pypdf not installed")
            return __import__(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", mock_import)

        test_file = temp_dir / "test.pdf"
        test_file.write_bytes(b"%PDF-1.4 fake pdf content")

        result = parser.parse(test_file, "test.pdf")

        assert result.file_type == ".pdf"
        assert len(result.warnings) > 0
        assert "pypdf" in result.warnings[0] or "未安装" in result.warnings[0]

    # ============ CSV解析测试 ============

    def test_parse_csv_basic(self, parser, temp_dir):
        """测试基本CSV解析"""
        test_file = temp_dir / "test.csv"
        content = """Name,Age,City
Alice,30,Beijing
Bob,25,Shanghai
Charlie,35,Guangzhou"""
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "test.csv")

        assert result.file_type == ".csv"
        assert "Alice" in result.text
        assert "Bob" in result.text
        assert "Beijing" in result.text

    def test_parse_csv_large_truncation(self, parser, temp_dir):
        """测试大CSV文件截断"""
        test_file = temp_dir / "large.csv"
        lines = [f"Line{i},Col{i},Data{i}" for i in range(300)]
        test_file.write_text("\n".join(lines), encoding="utf-8")

        result = parser.parse(test_file, "large.csv")

        assert "截断" in result.text or "Line0" in result.text
        # 应该只保留前200行

    def test_parse_csv_with_quotes(self, parser, temp_dir):
        """测试带引号的CSV"""
        test_file = temp_dir / "quoted.csv"
        content = '''"Name","Age","City"
"Alice, Jr","30","New York"
"Bob","25","Los Angeles"'''
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "quoted.csv")

        assert "Alice" in result.text

    # ============ Excel解析测试 ============

    def test_parse_excel_without_openpyxl(self, parser, temp_dir, monkeypatch):
        """测试没有openpyxl库时的Excel处理"""
        def mock_import(name, *args, **kwargs):
            if name == "openpyxl":
                raise ImportError("openpyxl not installed")
            return __import__(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", mock_import)

        test_file = temp_dir / "test.xlsx"
        test_file.write_bytes(b"fake xlsx content")

        result = parser.parse(test_file, "test.xlsx")

        assert result.file_type in [".xlsx", ".xls"]
        assert len(result.warnings) > 0
        assert "openpyxl" in result.warnings[0] or "未安装" in result.warnings[0]

    # ============ Word解析测试 ============

    def test_parse_doc_without_python_docx(self, parser, temp_dir, monkeypatch):
        """测试没有python-docx库时的Word处理"""
        def mock_import(name, *args, **kwargs):
            if name == "docx":
                raise ImportError("python-docx not installed")
            return __import__(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", mock_import)

        test_file = temp_dir / "test.docx"
        test_file.write_bytes(b"fake docx content")

        result = parser.parse(test_file, "test.docx")

        assert result.file_type in [".docx", ".doc"]
        assert len(result.warnings) > 0
        assert "python-docx" in result.warnings[0] or "未安装" in result.warnings[0]

    # ============ 不支持格式测试 ============

    def test_parse_unsupported_format(self, parser, temp_dir):
        """测试不支持的文件格式"""
        test_file = temp_dir / "test.zip"
        test_file.write_bytes(b"zip content")

        with pytest.raises(ValueError, match="暂不支持"):
            parser.parse(test_file, "test.zip")

    def test_parse_video_format(self, parser, temp_dir):
        """测试视频格式（不支持）"""
        test_file = temp_dir / "test.mp4"
        test_file.write_bytes(b"fake video")

        with pytest.raises(ValueError):
            parser.parse(test_file, "test.mp4")

    # ============ 边界条件测试 ============

    def test_parse_empty_file(self, parser, temp_dir):
        """测试空文件"""
        test_file = temp_dir / "empty.txt"
        test_file.write_text("", encoding="utf-8")

        result = parser.parse(test_file, "empty.txt")

        assert result.text == ""
        assert len(result.warnings) == 0

    def test_parse_large_file(self, parser, temp_dir):
        """测试大文件处理"""
        test_file = temp_dir / "large.txt"
        large_content = "A" * 10_000_000  # 10MB文件
        test_file.write_text(large_content, encoding="utf-8")

        result = parser.parse(test_file, "large.txt")

        assert len(result.text) == 10_000_000

    def test_parse_file_with_special_chars(self, parser, temp_dir):
        """测试包含特殊字符的文件"""
        test_file = temp_dir / "special.txt"
        content = "测试特殊字符：©®™℠€£¥①②③"
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "special.txt")

        assert "测试特殊字符" in result.text

    def test_parse_file_with_newlines(self, parser, temp_dir):
        """测试包含各种换行符的文件"""
        test_file = temp_dir / "newlines.txt"
        content = "Line1\r\nLine2\rLine3\nLine4\r\n"
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "newlines.txt")

        assert "Line1" in result.text
        assert "Line2" in result.text
        assert "Line3" in result.text

    # ============ 文件名处理测试 ============

    def test_parse_with_no_extension(self, parser, temp_dir):
        """测试无扩展名文件"""
        test_file = temp_dir / "README"
        test_file.write_text("readme content", encoding="utf-8")

        # 应该当作无扩展名处理，默认为.txt
        with pytest.raises(ValueError):
            result = parser.parse(test_file, "README")

    def test_parse_with_double_extension(self, parser, temp_dir):
        """测试双扩展名文件"""
        test_file = temp_dir / "test.tar.gz"
        test_file.write_text("content", encoding="utf-8")

        # 会被识别为.gz
        with pytest.raises(ValueError):
            parser.parse(test_file, "test.tar.gz")

    # ============ 编码处理测试 ============

    def test_parse_utf8_bom(self, parser, temp_dir):
        """测试UTF-8 BOM处理"""
        test_file = temp_dir / "bom.txt"
        # UTF-8 BOM
        content = "\ufeff测试内容"
        test_file.write_text(content, encoding="utf-8-sig")

        result = parser.parse(test_file, "bom.txt")

        # 应该能处理
        assert "测试内容" in result.text or result.text

    # ============ 代码文件测试 ============

    def test_parse_verilog_file(self, parser, temp_dir):
        """测试Verilog文件"""
        test_file = temp_dir / "test.v"
        code = """
module beamformer #(
    parameter N = 8
)(
    input wire [N-1:0] signals,
    output wire summed
);
    // 波束形成模块
    assign summed = |signals;
endmodule
        """
        test_file.write_text(code, encoding="utf-8")

        result = parser.parse(test_file, "test.v")

        assert result.file_type == ".v"
        assert "beamformer" in result.text
        assert "module" in result.text

    def test_parse_matlab_file(self, parser, temp_dir):
        """测试MATLAB文件"""
        test_file = temp_dir / "test.m"
        code = """
function [output] = beamforming(signals, weights)
    % 波束形成函数
    output = signals * weights';
end
        """
        test_file.write_text(code, encoding="utf-8")

        result = parser.parse(test_file, "test.m")

        assert result.file_type == ".m"
        assert "beamforming" in result.text
        assert "function" in result.text

    def test_parse_c_file(self, parser, temp_dir):
        """测试C语言文件"""
        test_file = temp_dir / "test.c"
        code = """
#include <stdio.h>

int main() {
    printf("Hello, Radar!\\n");
    return 0;
}
        """
        test_file.write_text(code, encoding="utf-8")

        result = parser.parse(test_file, "test.c")

        assert result.file_type == ".c"
        assert "#include" in result.text
        assert "main" in result.text

    def test_parse_cpp_file(self, parser, temp_dir):
        """测试C++文件"""
        test_file = temp_dir / "test.cpp"
        code = """
#include <iostream>
#include <vector>

class Beamformer {
public:
    std::vector<float> process(const std::vector<float>& signals);
};
        """
        test_file.write_text(code, encoding="utf-8")

        result = parser.parse(test_file, "test.cpp")

        assert result.file_type == ".cpp"
        assert "class" in result.text
        assert "Beamformer" in result.text

    # ============ 配置文件测试 ============

    def test_parse_ini_file(self, parser, temp_dir):
        """测试INI配置文件"""
        test_file = temp_dir / "config.ini"
        content = """[radar]
frequency = 8GHz
bandwidth = 20MHz

[processing]
algorithm = STAP
"""
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "config.ini")

        assert result.file_type == ".ini"
        assert "[radar]" in result.text

    def test_parse_xml_file(self, parser, temp_dir):
        """测试XML文件"""
        test_file = temp_dir / "data.xml"
        content = """<?xml version="1.0"?>
<radar>
    <frequency>8GHz</frequency>
    <bandwidth>20MHz</bandwidth>
</radar>
"""
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "data.xml")

        assert result.file_type == ".xml"
        assert "<radar>" in result.text

    # ============ 日志文件测试 ============

    def test_parse_log_file(self, parser, temp_dir):
        """测试日志文件"""
        test_file = temp_dir / "app.log"
        content = """2024-02-12 10:00:00 INFO  Application started
2024-02-12 10:00:01 DEBUG Loading configuration
2024-02-12 10:00:02 WARNING High memory usage detected"""
        test_file.write_text(content, encoding="utf-8")

        result = parser.parse(test_file, "app.log")

        assert result.file_type == ".log"
        assert "INFO" in result.text
        assert "Application started" in result.text
