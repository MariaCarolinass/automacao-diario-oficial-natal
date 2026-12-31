from io import BytesIO

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def make_pdf(*page_texts):
    writer = PdfWriter()
    font = writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
    }))
    for text in page_texts:
        page = writer.add_blank_page(width=595, height=842)
        if text is None:
            continue
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        data = text.encode("cp1252").hex().encode("ascii")
        contents = DecodedStreamObject()
        contents.set_data(b"BT /F1 12 Tf 50 750 Td <" + data + b"> Tj ET")
        page[NameObject("/Contents")] = writer._add_object(contents)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()
