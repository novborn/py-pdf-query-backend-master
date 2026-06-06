import os
from PyPDF2 import PdfReader
from datetime import datetime
from pytz import timezone 


def get_raw_texts(file_path):
    reader = PdfReader(file_path)
    raw_text = ''
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        if text:
            raw_text += text
    return raw_text

def process_ocr(file_path,force_ocr):
    ind_time = datetime.now(timezone("Asia/Kolkata")).strftime('%Y-%m-%d %H:%M:%S.%f')
    print(f"Started OCR: {ind_time}")

    if force_ocr:
        os.system(f'ocrmypdf --output-type pdf --force-ocr {file_path} ./output.pdf')
    else:
        os.system(f'ocrmypdf --output-type pdf {file_path} ./output.pdf')

    ind_time = datetime.now(timezone("Asia/Kolkata")).strftime('%Y-%m-%d %H:%M:%S.%f')
    print(f"Ended OCR: {ind_time}")

def check_word_in_strings(word, strings):
    return [string for string in strings if word in string]


def read_pdf(file_path):
    raw_text = get_raw_texts(file_path)
    if raw_text == '':
        process_ocr(file_path=file_path, force_ocr=False)
        raw_text = get_raw_texts('./output.pdf')
    elif len(raw_text) < 100 and check_word_in_strings('scanner', [raw_text.lower()]) :
        process_ocr(file_path=file_path, force_ocr=True)
        raw_text = get_raw_texts('./output.pdf')

    return raw_text