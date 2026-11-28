import csv
import io

from ledgerlens.export import to_csv, to_xlsx
from ledgerlens.models import Status
from ledgerlens.pipeline import process
from ledgerlens.repository import InMemoryRepository


def test_samples_end_to_end(samples):
    repo = InMemoryRepository()
    statuses = {
        name: process((samples / name).read_bytes(), name, repo).status
        for name in ("ubl_invoice_pe.xml", "textract_invoice_pe.json", "textract_blurry_photo.json")
    }
    assert statuses == {
        "ubl_invoice_pe.xml": Status.APPROVED,
        "textract_invoice_pe.json": Status.APPROVED,
        "textract_blurry_photo.json": Status.NEEDS_REVIEW,
    }
    assert len(repo.all()) == 3


def test_unreadable_file_is_rejected_and_stored():
    repo = InMemoryRepository()
    doc = process(b"hello", "notes.txt", repo)
    assert doc.status == Status.REJECTED
    assert len(repo.all()) == 1


def test_csv_export_has_one_row_per_document(samples):
    repo = InMemoryRepository()
    process((samples / "ubl_invoice_pe.xml").read_bytes(), "ubl_invoice_pe.xml", repo)
    rows = list(csv.reader(io.StringIO(to_csv(repo.all()))))
    assert rows[0][0] == "file_name"
    assert rows[1][1] == "APPROVED"


def test_xlsx_export_is_a_zip_file(samples):
    repo = InMemoryRepository()
    process((samples / "ubl_invoice_pe.xml").read_bytes(), "ubl_invoice_pe.xml", repo)
    assert to_xlsx(repo.all())[:2] == b"PK"


def test_stored_items_have_no_floats(samples):
    """DynamoDB rejects Python floats, so nothing in to_dict() may be a float."""
    repo = InMemoryRepository()
    process((samples / "textract_invoice_pe.json").read_bytes(), "textract_invoice_pe.json", repo)
    item = repo.all()[0]
    assert item["total"] == "1180.00"
    assert item["line_items"][0]["amount"] == "1000.00"
    assert not any(isinstance(value, float) for value in item["confidence"].values())


def test_same_document_twice_is_a_duplicate(samples):
    repo = InMemoryRepository()
    content = (samples / "ubl_invoice_pe.xml").read_bytes()
    first = process(content, "ubl_invoice_pe.xml", repo)
    second = process(content, "copy_of_invoice.xml", repo)
    assert first.status == Status.APPROVED
    assert second.status == Status.DUPLICATE
    assert len(repo.all()) == 1
    assert repo.all()[0]["file_name"] == "ubl_invoice_pe.xml"  # the original is kept


def test_unreadable_files_do_not_collide():
    repo = InMemoryRepository()
    process(b"a", "a.txt", repo)
    process(b"b", "b.txt", repo)
    assert len(repo.all()) == 2
