from pathlib import Path

from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "app" / "templates" / "legal"


def test_templates_render_without_optional_fields():
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))
    ctx = {
        "today": "January 1, 2026",
        "full_name": "Test User",
        "contact_email": "test@example.invalid",
        "contact_phone": None,
        "current_address": None,
        "identity_lines": ["Full name: Test User", "Email: test@example.invalid"],
        "broker_name": "Example Broker",
        "broker_website": None,
        "opt_out_url": None,
        "listing_url": None,
        "profile_display_name": "Test User",
    }
    for name in ("ccpa.txt.j2", "gdpr.txt.j2", "generic.txt.j2"):
        text = env.get_template(name).render(**ctx)
        assert "Test User" in text
        assert "Example Broker" in text
        assert len(text) > 200
