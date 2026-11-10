"""Finding Tesseract, which turns photos upright before they are read."""

import pytesseract

from lib import image_prep

INSTALLED = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _machine(monkeypatch, on_path, installed):
    """Tesseract on the PATH, in the installer's folder, both, or neither."""
    monkeypatch.setattr(image_prep, "_TESSERACT_AVAILABLE", None)
    monkeypatch.setattr(image_prep, "_WINDOWS_INSTALLS", (INSTALLED,))
    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract")
    monkeypatch.setattr(image_prep.os.path, "isfile", lambda p: installed and p == INSTALLED)

    def version():
        cmd = pytesseract.pytesseract.tesseract_cmd
        if (cmd == "tesseract" and on_path) or (cmd == INSTALLED and installed):
            return "5.3.3"
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "get_tesseract_version", version)


def test_found_on_the_path(monkeypatch):
    _machine(monkeypatch, on_path=True, installed=False)
    assert image_prep.tesseract_found()


def test_found_in_the_install_folder_when_not_on_the_path(monkeypatch):
    _machine(monkeypatch, on_path=False, installed=True)

    assert image_prep.tesseract_found()
    assert pytesseract.pytesseract.tesseract_cmd == INSTALLED


def test_not_installed_is_reported(monkeypatch):
    _machine(monkeypatch, on_path=False, installed=False)
    assert not image_prep.tesseract_found()
