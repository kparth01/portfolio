"""Regenerate data/resume.pdf from data/resume.md.  Usage: python backend/scripts/build_pdf.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.pdf import build_pdf  # noqa: E402

if __name__ == "__main__":
    s = get_settings()
    print("wrote", build_pdf(s.resume_md, s.resume_pdf))
