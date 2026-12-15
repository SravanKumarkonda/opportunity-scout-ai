"""Fictional fixtures for an explicitly selected, offline UI rehearsal."""
import asyncio


async def sample_run(request, emit):
    for agent, title, detail in [
        ("orchestrator", "Sample: planning", "Loading a fictional rehearsal scenario; no model calls or web research."),
        ("research", "Sample: discovery", "Preparing three fictional project cards."),
        ("verification", "Sample: evidence review", "Sample records have no supporting sources and are not verified opportunities."),
        ("sales", "Sample: sales analysis", "Preparing illustrative fit scores and draft next actions."),
    ]:
        await emit(agent, title, detail)
        await asyncio.sleep(0.6)

    def fact(value):
        return {"value": value, "source_ids": []}

    items = []
    for i, (name, owner, summary, score, stage) in enumerate([
        ("Example regional expansion", "Fictional Northstar Group", "A fictional organisation is planning a regional expansion. This card demonstrates an early-stage lead.", 91, "Planning"),
        ("Example operations modernisation", "Fictional Meridian Works", "A fictional operations team is exploring supplier capabilities. This is an illustrative scenario only.", 82, "Feasibility"),
        ("Example infrastructure upgrade", "Fictional Harbour Projects", "A fictional contractor is reviewing infrastructure upgrade options. No procurement is confirmed.", 68, "Project announced"),
    ]):
        items.append({
            "id": f"sample-{i + 1}", "name": fact(name), "summary": fact(summary),
            "owner": fact(owner), "location": fact(request.profile.geography),
            "industry": fact(request.profile.industries or "Illustrative cross-industry project"),
            "contractor": fact(None), "stage": fact(stage),
            "project_budget": fact(None), "procurement_budget": fact(None),
            "deadline": fact(None), "procurement_contact": fact(None),
            "requirements": fact(None), "tender_status": fact(None),
            "opportunity_kind": "Potential lead", "sample": True,
            "uncertainties": ["Fictional sample. Do not contact organisations or make decisions based on this card.", "Scores are fixed illustrations, not a live analysis of your offering."],
            "analysis": {
                "project_id": f"sample-{i + 1}", "relevance": score,
                "relevance_reason": "Illustrative score showing where a live agent would explain offering fit, target market alignment and buying timing.",
                "matched_offerings": [request.profile.offering],
                "buyer_hypothesis": "Illustration: the project owner's procurement team could be a starting point. No buyer has been researched.",
                "next_action": "In live mode, validate procurement timing and identify the responsible purchasing organisation before outreach.",
                "outreach_draft": f"SAMPLE DRAFT — fictional scenario\n\nHello [procurement team],\n\nI’m reaching out from {request.profile.company}. We offer {request.profile.offering}. Could you point us to the appropriate channel to discuss whether our offering might fit an upcoming project?\n\nThank you,\n[Your name]",
            },
        })
    return {"opportunities": items, "sources": [], "plan": {"interpretation": "Offline sample walkthrough", "queries": []}, "research_note": "All projects in this run are fictional. No Azure calls or web searches were made.", "metrics": {"model_requests": 0, "web_search_calls": 0, "tokens": 0}}
