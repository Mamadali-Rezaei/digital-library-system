from dataclasses import dataclass

from pypdf import PdfReader


@dataclass(frozen=True)
class PDFExtractionJob:
    input_path: str
    output_path: str
    max_pages: int
    max_text_size: int


def _extract_pdf_text_worker(job, connection):
    """استخراج متن PDF در یک Process مستقل."""

    try:
        reader = PdfReader(job.input_path, strict=True)

        if reader.is_encrypted:
            raise ValueError("فایل PDF رمزگذاری شده است.")

        page_count = len(reader.pages)

        if page_count == 0:
            raise ValueError("فایل PDF فاقد صفحه است.")

        if page_count > job.max_pages:
            raise ValueError("تعداد صفحات PDF بیش از حد مجاز است.")

        extracted_pages = []
        total_text_size = 0

        for page in reader.pages:
            page_text = page.extract_text() or ""

            if not page_text.strip():
                continue

            page_text = page_text.strip()
            page_size = len(page_text.encode("utf-8"))
            separator_size = 2 if extracted_pages else 0

            total_text_size += page_size + separator_size

            if total_text_size > job.max_text_size:
                raise ValueError(
                    "حجم متن استخراج‌شده از PDF بیش از حد مجاز است."
                )

            extracted_pages.append(page_text)

        extracted_text = "\n\n".join(extracted_pages).strip()

        with open(job.output_path, "w", encoding="utf-8") as output_file:
            output_file.write(extracted_text)

        connection.send(("success", None))

    except Exception as error:
        connection.send(("error", str(error)))

    finally:
        connection.close()
