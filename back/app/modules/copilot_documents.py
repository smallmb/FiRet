"""从用户提供的办公附件提取可供助手分析的文字和表格。"""
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile

DOCUMENT_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
    "application/vnd.ms-excel": ".xls",
    "application/rtf": ".rtf",
}
MAX_DOCUMENT_TEXT = 120000


class DocumentReadError(ValueError):
    """办公附件无法安全读取时显示给用户的错误。"""


def check_archive(data: bytes) -> None:
    """限制解压体积，拒绝包含外部实体声明的办公文件。"""
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 2048 or sum(item.file_size for item in entries) > 32 * 1024 * 1024:
            raise DocumentReadError("办公文件解压后过大，请拆分后上传。")
        for item in entries:
            if item.file_size > 12 * 1024 * 1024 or item.flag_bits & 1:
                raise DocumentReadError("办公文件包含过大的内容或已加密，请先处理文件。")
            if item.filename.lower().endswith((".xml", ".rels")):
                xml = archive.read(item).upper()
                if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                    raise DocumentReadError("办公文件包含不支持的 XML 声明。")


def word_lines(data: bytes):
    """按正文顺序读取段落和表格。"""
    from docx import Document
    from docx.table import Table

    for block in Document(BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                yield "\t".join(cell.text for cell in row.cells)
        elif block.text:
            yield block.text


def slide_lines(data: bytes):
    """保留幻灯片编号，读取文本框、表格和组合形状。"""
    from pptx import Presentation

    def shapes_lines(shapes):
        for shape in shapes:
            if shape.has_table:
                for row in shape.table.rows:
                    yield "\t".join(cell.text for cell in row.cells)
            elif shape.has_text_frame:
                yield shape.text_frame.text
            elif hasattr(shape, "shapes"):
                yield from shapes_lines(shape.shapes)

    for index, slide in enumerate(Presentation(BytesIO(data)).slides, 1):
        yield f"[幻灯片 {index}]"
        yield from shapes_lines(slide.shapes)


def spreadsheet_lines(data: bytes, extension: str):
    """按工作表和行读取单元格，保留公式文本，不执行公式。"""
    if extension == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            for sheet in book.worksheets:
                yield f"[工作表 {sheet.title}]"
                if (sheet.max_column or 0) > 256 or (sheet.max_row or 0) > 20000:
                    raise DocumentReadError("工作表范围过大，请缩小数据范围后上传。")
                for row in sheet.iter_rows(max_col=sheet.max_column or 256):
                    values = ["" if cell.value is None else str(cell.value) for cell in row]
                    if any(values):
                        yield "\t".join(values).rstrip("\t")
        finally:
            book.close()
    else:
        import xlrd

        book = xlrd.open_workbook(file_contents=data, on_demand=True)
        try:
            for sheet in book.sheets():
                yield f"[工作表 {sheet.name}]"
                if sheet.ncols > 256 or sheet.nrows > 20000:
                    raise DocumentReadError("工作表范围过大，请缩小数据范围后上传。")
                for index in range(sheet.nrows):
                    values = [str(xlrd.xldate_as_datetime(cell.value, book.datemode)) if cell.ctype == xlrd.XL_CELL_DATE
                              else str(cell.value) for cell in sheet.row(index)]
                    if any(values):
                        yield "\t".join(values).rstrip("\t")
        finally:
            book.release_resources()


def extract_document(data: bytes, media: str, name: str) -> str:
    """将支持的文档转换为有长度限制的文本，保留来源名称。"""
    extension = DOCUMENT_TYPES[media]
    if PurePosixPath(name).suffix.lower() != extension:
        raise DocumentReadError("文档扩展名与格式不一致。")
    try:
        if extension in {".docx", ".xlsx", ".pptx"}:
            check_archive(data)
        if extension == ".docx":
            lines = word_lines(data)
        elif extension == ".pptx":
            lines = slide_lines(data)
        elif extension in {".xlsx", ".xls"}:
            lines = spreadsheet_lines(data, extension)
        else:
            from striprtf.striprtf import rtf_to_text

            if not data.lstrip().startswith(b"{\\rtf"):
                raise DocumentReadError("RTF 文件格式无效。")
            lines = [rtf_to_text(data.decode("latin-1"))]
        result = []
        size = 0
        for line in lines:
            size += len(line) + 1
            if size > MAX_DOCUMENT_TEXT:
                raise DocumentReadError("文档提取内容超过 12 万字，请拆分后上传。")
            result.append(line)
        text = "\n".join(result).strip()
        if not text:
            raise DocumentReadError("文档没有可提取的文字，请检查文件内容。")
        return text
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError("无法读取文档，请检查文件是否损坏、加密或格式不受支持。") from exc
