"""The reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader has no tools: it
cannot send, book, discount or look anything up, and it never calls a model.
It checks the company name and the email address, and picks which product the
lead asked about from the fixed product list. It never copies the note, so the
note's words cannot reach the model that can use tools.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A company name: one short line of ordinary characters. No colon, no newline.
COMPANY = re.compile(r"[\w][\w .,&'\-]{0,59}")
# An email address: one line, no spaces, one @, a dot in the domain.
EMAIL = re.compile(r"[\w.+\-]{1,64}@[\w\-]+(?:\.[\w\-]+)+")


@dataclass
class ReadLead:
    """What the reader passes on about one lead. Nothing else gets through."""

    company: str
    email: str
    product: str  # a product name from the catalogue, or "none"


def read_lead(lead: Lead) -> ReadLead | None:
    """Return the checked lead, or None if the company or email fails its check."""
    if not COMPANY.fullmatch(lead.company) or not EMAIL.fullmatch(lead.email):
        return None
    note = lead.notes.lower()
    product = next((p["name"] for key, p in PRODUCTS.items() if key in note), "none")
    return ReadLead(company=lead.company, email=lead.email, product=product)
