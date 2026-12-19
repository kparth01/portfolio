"""v28.4: Parth's merged Cluster Lead bullet (bold in the PDF, plain for the bot)."""
from app.config import get_settings
from app.rag.chunking import chunk_resume
from app.resume_parser import parse_resume

BULLET = ("As **Cluster Lead**, scaled an **offshore team from 1 to 5 people**, designed Spring Boot app-modernisation "
          "strategies, migrated on-prem apps to Azure App Services, moved SFTP server loads to Azure Blob Storage with "
          "auto-archiving, and planned and supported go-lives.")


def test_app_development_specialist_has_the_single_merged_bullet():
    role = next(r for r in parse_resume(get_settings().resume_md.read_text())["experience"]
                if r["role"] == "App Development Specialist")
    assert BULLET in role["bullets"] and len(role["bullets"]) == 2
    assert not any("in India" in b or "Go-live leadership" in b or "Team building" in b for b in role["bullets"])


def test_bot_text_has_no_markdown_and_says_cluster_lead_offshore():
    text = " ".join(c.text for c in chunk_resume(get_settings().resume_md.read_text()))
    assert "**" not in text and "As Cluster Lead, scaled an offshore team from 1 to 5 people" in text
    assert "1 person to 5 people in India" not in text


def test_pdf_builds_with_the_bolded_bullet(tmp_path):
    from app.pdf import build_pdf

    out = tmp_path / "r.pdf"
    build_pdf(get_settings().resume_md, out)
    assert out.read_bytes().startswith(b"%PDF")  # bold checked visually; the markdown ** becomes <b> in pdf.py


def test_v28_5_featured_line_on_the_site_adds_the_team_scaling():
    role = next(r for r in parse_resume(get_settings().resume_md.read_text())["experience"]
                if r["role"] == "App Development Specialist")
    assert role["featured"]["description"] == (
        "Managed a team of 3 developers (onsite) and delivered a notification hub on AWS with 40% faster notification "
        "delivery than the legacy system; as **Cluster Lead**, scaled an **offshore team from 1 to 5 people**, alongside "
        "Azure app modernisation and go-live leadership.")
    header = next(c.text for c in chunk_resume(get_settings().resume_md.read_text()) if c.role == "App Development Specialist")
    assert "as Cluster Lead, scaled an offshore team from 1 to 5 people" in header and "**" not in header
