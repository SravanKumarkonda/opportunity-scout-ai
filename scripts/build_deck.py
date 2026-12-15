"""Fill the supplied hackathon template without changing its brand/layout."""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SOURCE = next(ROOT.glob("Nalora*Team Name*.pptx"))
OUT = ROOT / "presentation" / "Nalora_Forge_Hackathon26_Demo_Deck_OpportunityIQ.pptx"
prs = Presentation(SOURCE)
PURPLE = "6D4CF0"
TEAL = "139D90"
INK = "30284D"


def write(slide, index, text, size=19, color=INK, bold=False):
    shape = prs.slides[slide - 1].shapes[index]
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.margin_top = Inches(.025)
    frame.margin_bottom = Inches(.025)
    frame.margin_left = Inches(.025)
    frame.margin_right = Inches(.025)
    for i, line in enumerate(text.split("\n")):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.space_after = Pt(6 if size >= 18 else 4)
        paragraph.line_spacing = 1.05
        for run in paragraph.runs:
            run.font.name = "Roboto"
            run.font.size = Pt(size)
            run.font.color.rgb = RGBColor.from_string(color)
            run.font.bold = bold
    return shape


def text_box(slide, x, y, w, h, text, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(.02)
    tf.margin_top = tf.margin_bottom = Inches(.02)
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.space_after = Pt(3)
        p.font.name = "Roboto"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = RGBColor.from_string(color)
    return shape


def box(slide, x, y, w, h, title, subtitle, color=PURPLE):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string("FFFFFF")
    shape.line.color.rgb = RGBColor.from_string(color)
    shape.line.width = Pt(1.2)
    shape.adjustments[0] = .08
    text_box(slide, x + .1, y + .08, w - .2, .3, title, 16, color, True, PP_ALIGN.CENTER)
    text_box(slide, x + .1, y + .41, w - .2, h - .45, subtitle, 12, INK, False, PP_ALIGN.CENTER)
    return shape


def arrow(slide, x1, y1, x2, y2, color=PURPLE):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = RGBColor.from_string(color)
    line.line.width = Pt(1.6)
    end = OxmlElement("a:tailEnd")
    end.set("type", "triangle")
    line._element.spPr.get_or_add_ln().append(end)
    return line


title = write(1, 6, "OpportunityScout AI", 32, "1A0F4D", True)
title.height = Inches(1.15)
write(1, 7, "Find relevant projects. Know who may buy.\nGive B2B sales a clear next step.", 20)
team = write(1, 8, "Team: OpportunityIQ\nPresented by: [Add presenter names]", 16)
team.top = Inches(4.65)
team.height = Inches(.85)

write(2, 9, "Sales opportunities are scattered across tenders, company announcements and contractor websites.\nA project announcement rarely tells a supplier what to sell, who may buy or whether procurement is still open.", 20)
write(2, 13, "B2B sales and business development teams selling products or services into large projects.\nDemo focus: an AI/software services company targeting Australian infrastructure and industrial organisations.", 20)
write(2, 17, "Manual research takes time before a lead can be qualified.\nLate or irrelevant outreach wastes sales effort.\nUnverified budgets, buyers and deadlines can misdirect the team.", 20)

write(3, 8, "An agentic sales research assistant that matches a company’s offering to public projects and recommends evidence-based next actions.", 21)
write(3, 12, "Explains offering fit, potential buyer and timing—not just search results.\nSeparates confirmed procurement from potential leads.", 20)
write(3, 16, "Plan → Research → Verify → Match\nSpecialist AI roles choose search queries, review evidence, follow up on gaps and produce ranked sales briefs with sources, next actions and editable outreach drafts.", 20)

write(4, 2, "Local prototype: a three-step walkthrough, with sample mode available for rehearsal", 15, "6E6A8C")
write(4, 8, "1. Define the sales goal", 18, "1A0F4D", True)
write(4, 9, "Enter your offering and region, then describe the projects you want to find.", 17)
write(4, 12, "2. Watch the research", 18, "1A0F4D", True)
write(4, 13, "Follow agent activity, evidence checks, token usage and estimated USD cost.", 17)
write(4, 16, "3. Review and act", 18, "1A0F4D", True)
write(4, 17, "Check sources, save leads, export CSV and edit an outreach draft.", 17)
slide = prs.slides[3]
slide.shapes[5].text_frame.clear()
slide.shapes.add_picture(str(ROOT / "presentation" / "prototype-ui.png"), Inches(.86), Inches(2.10), width=Inches(6.28))
text_box(slide, .92, 6.31, 6.15, .25, "Actual local interface · demo company profile · no live search in this capture", 10, "6E6A8C")

write(5, 9, "Azure GPT-6 Luna\nResponses API + web search", 17)
write(5, 13, "React · FastAPI · SQLite\nLocal browser interface", 17)
write(5, 17, "Public project sources\nLabelled fictional sample mode", 17)
slide = prs.slides[4]
slide.shapes[5].text_frame.clear()
box(slide, 1.0, 2.12, 6.6, .73, "Company profile + sales request", "Offering, market and search objective", TEAL)
arrow(slide, 4.3, 2.86, 4.3, 3.03)
box(slide, 1.0, 3.06, 6.6, .72, "Python orchestrator", "Plans work, shares evidence, bounds requests and handles rate limits")
arrow(slide, 4.3, 3.79, 4.3, 4.0)
box(slide, 1.0, 4.03, 1.98, 1.0, "Research", "Search public\nsources")
box(slide, 3.3, 4.03, 1.98, 1.0, "Verify", "Check facts +\nrequest follow-up")
box(slide, 5.6, 4.03, 1.98, 1.0, "Sales analysis", "Match, rank +\nrecommend action")
arrow(slide, 3.0, 4.52, 3.26, 4.52)
arrow(slide, 5.30, 4.52, 5.56, 4.52)
text_box(slide, 1.0, 5.14, 6.6, .35, "One shared Azure deployment · optional targeted follow-up search", 12, "6E6A8C", False, PP_ALIGN.CENTER)
box(slide, 1.0, 5.60, 6.6, .72, "Opportunity brief + local shortlist", "Source-linked facts · buyer hypothesis · next action · USD estimate", TEAL)
arrow(slide, 6.59, 5.05, 6.59, 5.57, TEAL)

write(6, 2, "Expected business benefits; impact still needs a sales-team pilot", 15, "6E6A8C")
write(6, 8, "Combine discovery and qualification in one workflow.\nTime savings remain unmeasured.", 18)
write(6, 12, "Review source-linked facts and explicit unknowns before taking action.", 18)
write(6, 16, "Help salespeople prioritise outreach and identify potential buyers.", 18)
write(6, 20, "Adapt the company profile to different offerings and markets without model training.\nNext: pilot with sales teams and measure research time, lead relevance and cost per useful lead.", 19)

write(7, 8, "Azure rate limits\nAdded request pacing, bounded retries and visible wait messages.\nIncomplete evidence\nUnknown facts stay unknown; closed tenders cannot be labelled open.\nCost visibility\nRecord usage; flag missing billing data.", 17)
write(7, 12, "An announcement does not prove a tender is open.\nThe owner and purchasing contractor may differ.\nRelevance is not win probability.\nSearch actions differ from billable requests.", 19)
write(7, 16, "Pilot with sales teams; measure time-to-shortlist and relevance.\nImprove deduplication and source coverage.\nAdd recurring alerts and CRM export.\nSave a live demo and backup recording.", 19)

write(8, 2, "Thank you! Let’s turn project signals into useful sales conversations.", 15, "6E6A8C")
write(8, 9, "Team OpportunityIQ\n[Add presenter / team member names]\n[Add roles or departments]\nPrototype: OpportunityScout AI", 21)
links = write(8, 13, "Local demo: http://127.0.0.1:8000\nRequires the local backend to be running.\nGit repository: [Add link]\nDemo recording: [Add link]\nTeams deck location: [Add link]", 18)
links.height = Inches(3.8)
links.text_frame.paragraphs[0].runs[0].hyperlink.address = "http://127.0.0.1:8000"

notes = [
    "Opening (20 seconds): We are OpportunityIQ. OpportunityScout AI helps B2B sales teams connect what they sell to public project signals, potential buyers and next actions. The prototype is configurable across industries; our example is AI/software services in Australia. Add presenter names before submission. The demo date is retained from the supplied template: 16 December 2026.",
    "Problem (30 seconds): A salesperson may find a new plant or infrastructure announcement but still needs to establish whether their offering fits, which organisation buys it and whether purchasing is open. We have not measured hours saved or market-size impact. The claims here describe the problem and intended users, not validated business outcomes.",
    "Solution (35 seconds): The profile drives product-to-opportunity matching. The model chooses research queries and can request one targeted follow-up to resolve a material evidence gap. Distinct application roles share the same Azure deployment; Python coordinates them. Verification is AI-assisted, not a guarantee. Users should inspect sources before acting.",
    "Demo (2–3 minutes): 1) Show Company profile and the Australian inspection-automation request. 2) Start research or open a pre-run live result to avoid waiting through Azure latency. Expand the activity and usage panels. 3) Open a result, inspect citations and uncertainty, save it, add a note/status, and show CSV export or the editable outreach draft. A full live run may take several minutes and can encounter rate limits. Sample walkthrough is explicitly fictional and must be labelled as such. This slide's screenshot is from the actual interface with an isolated demo profile; no Azure calls were made to create it. No recording has yet been supplied. Outreach is drafted only and never sent automatically.",
    "Architecture (40 seconds): React talks to local FastAPI. The Python orchestrator invokes Azure GPT-6 Luna (deployment gpt-6-luna, supplied version 2026-09-22) via Responses. Research uses hosted web search; Verification checks sources and extracts structured facts; Sales Analysis scores fit and drafts actions. SQLite stores runs, evidence, shortlist entries and usage. One follow-up cycle and bounded requests limit work. The credential stays in local backend configuration and is never displayed. The application runs locally but live research uses Azure and internet access. No model training was required.",
    "Impact (30 seconds): These are expected benefits, not measured ROI. The current implementation has 51 passing automated checks and a successful frontend build as of 14 December 2026. These checks cover software behavior, including evidence handling, accounting, retries and persistence; they do not establish real-world lead quality or model accuracy. Pilot measures should include manual versus assisted time-to-shortlist, reviewer-rated relevance, citation validity and cost per useful lead.",
    "Lessons (35 seconds): An actual run reached an Azure HTTP 429 limit after earlier research steps. We added pacing, server-directed retry delays and explicit wait status. We also separate confirmed procurement from inferred sales potential and separate total project budget from procurement budget. Usage is recorded on each response, retained on later failure, and priced with a saved USD rate card. Search billing uses Azure tool_usage.web_search.num_requests rather than the count of visible tool actions. Costs remain estimates, and missing usage remains unknown. Roadmap items are not yet implemented.",
    "Closing (15 seconds): Our goal is a practical research-to-action workflow for sales. Team name supplied: OpportunityIQ. Member names, roles, repository, recording and Teams location were not supplied; replace the marked placeholders. The local URL only works on the machine running the backend. Start in an activated environment with: python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000. Then open http://127.0.0.1:8000. Preparation: confirm Azure connection, save a genuine live result, verify its sources, and record a backup demo.",
]
for slide, note in zip(prs.slides, notes):
    slide.notes_slide.notes_text_frame.text = note

prs.core_properties.title = "OpportunityScout AI | OpportunityIQ | Nalora Forge Hackathon 2026"
prs.core_properties.subject = "Agentic B2B sales intelligence prototype"
prs.core_properties.author = "OpportunityIQ"
prs.core_properties.keywords = "OpportunityScout AI, OpportunityIQ, B2B, sales, agentic AI, hackathon"
OUT.parent.mkdir(exist_ok=True)
prs.save(OUT)
assert len(Presentation(OUT).slides) == 8
print(OUT)
