"""Isolated local preview for presentation screenshots; never calls Azure."""
from pathlib import Path
from backend.db import Database
from backend.main import create_app

db = Database(Path(__file__).resolve().parent.parent / "presentation" / ".preview" / "preview.db")
db.put("preferences", "profile", {
    "company": "OpportunityIQ demo company",
    "offering": "AI automation, computer vision inspection, and custom software development",
    "geography": "Australia", "industries": "Telecom, manufacturing, infrastructure",
})
app = create_app(db)
