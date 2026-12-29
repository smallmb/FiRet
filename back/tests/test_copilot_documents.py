"""验证办公文档提取、格式校验和模型输入转换。"""
import base64
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile

from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches

from app.modules.copilot_attachments import CopilotInputError, normalize_file, prepare_document_messages
from app.modules.copilot_documents import DOCUMENT_TYPES, DocumentReadError, extract_document


def media_for(extension):
    """按扩展名找到前后端约定的媒体类型。"""
    return next(media for media, ext in DOCUMENT_TYPES.items() if ext == extension)


def saved_bytes(document):
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def part_for(data, extension):
    media = media_for(extension)
    encoded = base64.b64encode(data).decode()
    return normalize_file({"type": "file", "filename": "报告" + extension, "mediaType": media,
                           "url": f"data:{media};base64,{encoded}"})


class CopilotDocumentTests(TestCase):
    def test_word_preserves_paragraph_and_table_order(self):
        document = Document()
        document.add_paragraph("经营报告")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "收入"
        table.cell(0, 1).text = "100"
        document.add_paragraph("风险提示")
        part = part_for(saved_bytes(document), ".docx")
        messages = [{"id": "1", "role": "user", "parts": [part]}]
        prepared = prepare_document_messages(messages)[0]["parts"][0]
        self.assertEqual(prepared["type"], "text")
        self.assertIn("经营报告", prepared["text"])
        self.assertIn("收入", prepared["text"])
        self.assertIn("风险提示", prepared["text"])
        self.assertEqual(messages[0]["parts"][0], part)
        self.assertEqual(part["type"], "file")

    def test_excel_preserves_sheets_and_formulas(self):
        book = Workbook()
        book.active.title = "收入"
        book.active.append(["项目", "金额"])
        book.active.append(["营业收入", 100])
        book.create_sheet("计算").append(["=1+2"])
        text = extract_document(saved_bytes(book), media_for(".xlsx"), "报告.xlsx")
        self.assertIn("[工作表 收入]", text)
        self.assertIn("营业收入\t100", text)
        self.assertIn("[工作表 计算]", text)
        self.assertIn("=1+2", text)

    def test_powerpoint_and_rtf(self):
        slides = Presentation()
        slide = slides.slides.add_slide(slides.slide_layouts[6])
        slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text = "季度回顾"
        text = extract_document(saved_bytes(slides), media_for(".pptx"), "报告.pptx")
        self.assertIn("[幻灯片 1]", text)
        self.assertIn("季度回顾", text)
        self.assertIn("Hello", extract_document(b"{\\rtf1\\ansi Hello}", media_for(".rtf"), "报告.rtf"))

    def test_legacy_excel(self):
        fixture = Path(__file__).parent / "fixtures" / "copilot-sample.xls"
        text = extract_document(fixture.read_bytes(), media_for(".xls"), "报告.xls")
        self.assertIn("[工作表 收入]", text)
        self.assertIn("营业收入\t100.0", text)

    def test_invalid_and_oversized_archives_are_rejected(self):
        with self.assertRaises(DocumentReadError):
            extract_document(b"invalid", media_for(".docx"), "报告.docx")
        with self.assertRaises(DocumentReadError):
            extract_document(b"invalid", media_for(".docx"), "报告.xlsx")
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            archive.writestr("word/document.xml", b"<!DOCTYPE x><x/>")
        with self.assertRaises(DocumentReadError):
            extract_document(buffer.getvalue(), media_for(".docx"), "报告.docx")
        part = part_for(b"invalid", ".docx")
        with self.assertRaises(CopilotInputError):
            prepare_document_messages([{"role": "user", "parts": [part]}])
