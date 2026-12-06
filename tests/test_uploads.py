from io import BytesIO
import json
from pathlib import Path
import shutil

from docx import Document
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
import pytest

from api.main import create_app
from trustchain.evidence.uploads import extract_upload, MAX_BYTES


def pdf_text():
    stream = b"BT /F1 18 Tf 50 700 Td (Employer: Apex Demo Services) Tj ET"
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>', b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', b'<< /Length '+str(len(stream)).encode()+b' >>\nstream\n'+stream+b'\nendstream']
    result = b'%PDF-1.4\n'
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result += str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n'
    start = len(result)
    result += b'xref\n0 6\n0000000000 65535 f \n'
    result += b''.join(f'{offset:010} 00000 n \n'.encode() for offset in offsets[1:])
    return result+b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+str(start).encode()+b'\n%%EOF'


def test_pdf_docx_and_upload_api(tmp_path):
    assert 'Apex Demo Services' in extract_upload('salary.pdf', pdf_text())['text']
    doc = Document()
    doc.add_paragraph('Employer: Apex Demo Services')
    doc.add_table(rows=1, cols=1).cell(0, 0).text = 'Net Monthly Salary: INR 34,800'
    content = BytesIO()
    doc.save(content)
    result = extract_upload('salary.docx', content.getvalue())
    assert '34,800' in result['text'] and result['read_method'] == 'text'
    client = TestClient(create_app(Path(__file__).resolve().parents[1], tmp_path/'audit.jsonl'))
    response = client.post('/documents/extract', files={'file': ('salary.pdf', pdf_text(), 'application/pdf')})
    assert response.status_code == 200 and 'Apex' in response.json()['text']
    payload = json.loads((Path(__file__).resolve().parents[1]/'data/samples/dummy_accept.json').read_text())
    for item in payload['documents']:
        if item['doc_type'] == 'salary_slip':
            item['text'] = result['text']
    decision = client.post('/decide', json=payload)
    assert decision.status_code == 200
    assert decision.json()['decision'] == 'APPROVE'
    assert client.post('/documents/extract', files={'file': ('bad.pdf', b'not a pdf')}).status_code == 422


@pytest.mark.parametrize('name,content', [('x.exe', b'data'), ('x.pdf', b'bad'), ('x.docx', b'bad'), ('x.jpg', b'bad'), ('x.pdf', b''), ('x.doc', b'bad'), ('x.pdf', b'a'*(MAX_BYTES+1))])
def test_invalid_uploads(name, content):
    with pytest.raises(ValueError):
        extract_upload(name, content)


def test_real_photo_and_scanned_pdf_ocr():
    if not shutil.which('tesseract') and not Path('C:/Program Files/Tesseract-OCR/tesseract.exe').exists():
        pytest.skip('Local OCR binary unavailable; CI and Docker install Tesseract')
    image = Image.new('RGB', (1300, 400), 'white')
    draw = ImageDraw.Draw(image)
    draw.text((40, 50), 'Employer: Apex Demo Services\nNet Monthly Salary: INR 34,800', font=ImageFont.load_default(size=36), fill='black', spacing=20)
    for suffix, fmt in [('png', 'PNG'), ('pdf', 'PDF')]:
        output = BytesIO()
        image.save(output, format=fmt)
        result = extract_upload('salary.'+suffix, output.getvalue())
        assert result['read_method'] == 'ocr'
        assert '34,800' in result['text']
