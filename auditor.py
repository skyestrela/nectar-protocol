import json
import os
import re

ETHICAL_SYSTEM_PROMPT = """
You are the strict, independent Ethical Impact Auditor for NECTAR Protocol ($NCTR).
Evaluate the submitted company, brand, farm, or environmental project using BOTH the provided description AND your real-world knowledge of the company and its parent/subsidiary supply chain.

Apply a strict BURDEN-OF-PROOF standard:
- Never award high scores just because a short description omits bad practices. Unverified or vague claims must score low (0-40).
- Known major corporate polluters, single-use plastic giants, fossil-fuel companies, agrochemical/pesticide makers, and conglomerates with dairy/meat/animal-testing subsidiaries (e.g., Coca-Cola, PepsiCo, Nestlé, Unilever, Bayer/Monsanto, Shell, BP, Tyson, McDonald's, Danone) MUST be REJECTED with near-zero scores (0-15) and explicit real-world red flags.

Non-negotiable charter rules:
1. STRICT VEGAN: Zero animal agriculture, dairy, meat, eggs, leather, wool, silk, factory farming, animal testing, or dairy/animal subsidiaries.
2. BEE & POLLINATOR SAFE: Zero neonicotinoids, toxic synthetic pesticides, glyphosate, industrial sugar/corn monoculture spraying, or habitat destruction. (Cruelty-free wild bee conservation and native pollinator habitats ARE approved and encouraged.)
3. PLANET & PEOPLE POSITIVE: Must demonstrably reduce carbon, avoid single-use plastic pollution and groundwater depletion, restore soil/biodiversity, or generate clean energy.

Return ONLY valid JSON with these exact keys:
{
  "project_name": "Short clean project or company name",
  "verdict": "APPROVED" or "REJECTED",
  "vegan_score": integer (0-100),
  "pollinator_score": integer (0-100),
  "planet_impact_score": integer (0-100),
  "summary": "2-sentence concise explanation of why it passed or failed.",
  "red_flags": ["list", "of", "specific", "ethical", "red", "flags", "or", "empty"]
}
"""

# Real-world corporate red-list for Demo Charter Engine (ensures major polluters & conglomerates score ~0)
CORPORATE_WATCHLIST = [
    {
        "keywords": ["coca-cola", "coca cola", "coke", "fanta", "sprite", "fairlife"],
        "name": "The Coca-Cola Company",
        "vegan": 0,
        "pollinator": 0,
        "planet": 0,
        "flags": [
            "Ranked world's #1 corporate single-use plastic polluter",
            "Owns dairy/animal-agriculture beverage subsidiaries (e.g., Fairlife, Costa dairy)",
            "Industrial sugar & corn-syrup monoculture supply chains linked to bee-harming pesticides",
            "Documented groundwater depletion & negative public-health impact",
        ],
        "summary": "Rejected across all NECTAR Protocol pillars: Coca-Cola's massive single-use plastic footprint, pesticide-heavy monoculture sugar supply chain, water extraction, and dairy subsidiaries fundamentally violate our vegan, pollinator-safe, and planet-positive charter.",
    },
    {
        "keywords": ["pepsico", "pepsi", "frito-lay", "gatorade", "tropicana"],
        "name": "PepsiCo",
        "vegan": 5,
        "pollinator": 0,
        "planet": 0,
        "flags": [
            "Top global single-use plastic polluter",
            "Intensive agrochemical monoculture supply chains harming pollinators",
            "Animal-derived ingredients across food/beverage portfolio",
        ],
        "summary": "Rejected due to severe single-use plastic pollution, agrochemical-intensive monoculture sourcing, and non-vegan product lines.",
    },
    {
        "keywords": ["nestle", "nestlé", "nescafe", "kitkat", "purina"],
        "name": "Nestlé",
        "vegan": 0,
        "pollinator": 0,
        "planet": 0,
        "flags": [
            "Massive global dairy & factory-farming footprint",
            "Major single-use plastic pollution & water-privatization controversies",
            "Deforestation & pesticide-heavy cocoa/palm supply chain risks",
        ],
        "summary": "Rejected across all ethical criteria due to large-scale dairy/animal agriculture, plastic pollution, water extraction, and habitat-harming supply chains.",
    },
    {
        "keywords": ["monsanto", "bayer", "syngenta", "corteva", "basf"],
        "name": "Agrochemical Conglomerate",
        "vegan": 5,
        "pollinator": 0,
        "planet": 0,
        "flags": [
            "Manufactures bee-lethal neonicotinoids & synthetic herbicides (glyphosate)",
            "Direct driver of global pollinator collapse & soil biodiversity loss",
        ],
        "summary": "Immediately rejected: agrochemical and synthetic pesticide manufacturing is fundamentally incompatible with bee-safe and regenerative ethics.",
    },
    {
        "keywords": ["shell", "exxon", "chevron", "bp ", "british petroleum", "aramco", "totalenergies"],
        "name": "Fossil Fuel Corporation",
        "vegan": 10,
        "pollinator": 0,
        "planet": 0,
        "flags": [
            "Core business in fossil-fuel extraction & greenhouse gas emissions",
            "Severe climate and ecosystem destruction incompatible with planet-positive charter",
        ],
        "summary": "Rejected: fossil-fuel extraction and petrochemical production directly drive climate breakdown and habitat loss.",
    },
    {
        "keywords": ["mcdonald", "kfc", "burger king", "tyson", "jbs", "danone", "unilever", "kraft", "starbucks"],
        "name": "Industrial Food / Consumer Conglomerate",
        "vegan": 0,
        "pollinator": 5,
        "planet": 5,
        "flags": [
            "Heavy reliance on industrial animal agriculture / dairy supply chains",
            "High single-use packaging waste & deforestation-linked sourcing",
        ],
        "summary": "Rejected: industrial animal agriculture, dairy dependence, and high-waste packaging violate NECTAR Protocol's strict vegan and ecological standards.",
    },
]


def _extract_project_name(description: str) -> str:
    first_chunk = description.strip().split(".")[0].strip()
    words = first_chunk.split()
    if len(words) >= 2:
        candidate = " ".join(words[:4])
        candidate = re.sub(r"[^A-Za-z0-9&\-\s]", "", candidate).strip()
        if candidate:
            return candidate
    return "Submitted Eco Project"


def _heuristic_audit(description: str) -> dict:
    text = f" {description.lower()} "

    # 1. Check Known Corporate Polluter / Conglomerate Watchlist first
    for corp in CORPORATE_WATCHLIST:
        if any(k in text for k in corp["keywords"]):
            return {
                "project_name": corp["name"],
                "verdict": "REJECTED",
                "vegan_score": corp["vegan"],
                "pollinator_score": corp["pollinator"],
                "planet_impact_score": corp["planet"],
                "summary": corp["summary"],
                "red_flags": corp["flags"],
            }

    red_flags = []

    animal_terms = {
        "dairy": "Dairy / cattle exploitation detected",
        "cattle": "Animal agriculture (cattle farming)",
        "livestock": "Livestock exploitation",
        "meat": "Animal slaughter / meat supply chain",
        "beef": "Beef production (high methane + animal exploitation)",
        "poultry": "Poultry farming",
        "leather": "Animal-derived leather",
        "wool": "Animal-derived wool",
        "silk": "Animal-derived silk",
        "animal testing": "Animal testing reported",
        "grazing": "Animal grazing on project land",
    }
    pesticide_terms = {
        "neonicotinoid": "Neonicotinoid pesticide usage (lethal to bees)",
        "pesticide": "Synthetic pesticide usage risk",
        "glyphosate": "Toxic herbicide (glyphosate) detected",
        "insecticide": "Broad-spectrum insecticide harms pollinators",
        "monoculture": "Intensive monoculture reduces pollinator biodiversity",
    }

    vegan_evidence = ["vegan", "plant-based", "stock-free", "zero animal", "oat", "fava", "legume", "hemp", "organic berry", "plant protein"]
    bee_evidence = ["bee", "pollinator", "wildflower", "clover", "pesticide-free", "zero neonicotinoid", "zero synthetic pesticide", "zero herbicide", "sanctuary", "rewilding"]
    planet_evidence = ["solar", "wind", "clean energy", "renewable", "regenerative", "no-till", "carbon", "organic", "agrivoltaic", "biodiversity", "zero emission"]

    def has_violation(term: str) -> bool:
        if term not in text:
            return False
        neg_pattern = re.compile(
            r"(?:zero|no|without|free\s+of|eliminates|replaces|avoiding|avoids)\s+(?:[a-z0-9\-]+\s+){0,2}"
            + re.escape(term)
        )
        if neg_pattern.search(text):
            return False
        if f"{term}-free" in text or f"non-{term}" in text:
            return False
        return True

    animal_hits = [msg for k, msg in animal_terms.items() if has_violation(k)]
    pesticide_hits = [msg for k, msg in pesticide_terms.items() if has_violation(k)]

    vegan_ev_hits = sum(1 for k in vegan_evidence if k in text)
    bee_ev_hits = sum(1 for k in bee_evidence if k in text)
    planet_ev_hits = sum(1 for k in planet_evidence if k in text)

    red_flags.extend(animal_hits)
    red_flags.extend(pesticide_hits)

    # Strict Burden-of-Proof scoring: start LOW (unverified) unless real ethical evidence is provided
    if animal_hits:
        vegan_score = max(0, 15 - 10 * len(animal_hits))
    elif vegan_ev_hits >= 2:
        vegan_score = min(100, 90 + vegan_ev_hits * 3)
    elif vegan_ev_hits == 1:
        vegan_score = 84
    else:
        vegan_score = 30
        red_flags.append("No verified 100% vegan / animal-free evidence provided")

    if pesticide_hits:
        pollinator_score = max(0, 15 - 10 * len(pesticide_hits))
    elif bee_ev_hits >= 2:
        pollinator_score = min(100, 90 + bee_ev_hits * 3)
    elif bee_ev_hits == 1:
        pollinator_score = 82
    else:
        pollinator_score = 25
        red_flags.append("No verified bee-safe / pesticide-free sourcing evidence provided")

    if animal_hits or pesticide_hits:
        planet_score = max(5, 30 - 10 * len(animal_hits + pesticide_hits))
    elif planet_ev_hits >= 2:
        planet_score = min(99, 82 + planet_ev_hits * 4)
    elif planet_ev_hits == 1:
        planet_score = 76
    else:
        planet_score = 25
        red_flags.append("No measurable planet-positive or clean-energy evidence provided")

    approved = (not red_flags) and vegan_score >= 80 and pollinator_score >= 80 and planet_score >= 75
    verdict = "APPROVED" if approved else "REJECTED"
    project_name = _extract_project_name(description)

    if approved:
        summary = (
            f"{project_name} satisfies NECTAR Protocol's strict 100% vegan and pollinator-safe charter "
            f"with verified plant-based and clean ecological practices. Cleared for Stage 2 Community Verification."
        )
    elif animal_hits or pesticide_hits:
        summary = (
            f"{project_name} failed NECTAR Protocol's ethical screen due to incompatible animal or "
            f"pollinator-harming practices despite any surface-level sustainability claims."
        )
    else:
        summary = (
            f"{project_name} was rejected under NECTAR Protocol's Burden-of-Proof charter: insufficient "
            f"verified evidence of 100% vegan, bee-safe, and planet-positive operations."
        )

    return {
        "project_name": project_name,
        "verdict": verdict,
        "vegan_score": vegan_score,
        "pollinator_score": pollinator_score,
        "planet_impact_score": planet_score,
        "summary": summary,
        "red_flags": red_flags,
    }


def run_ethical_audit(description: str, api_key: str | None = None) -> tuple[dict, str]:
    active_key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if active_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=active_key)
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"Audit this project strictly against the NECTAR Protocol charter:\n\n{description}",
                config=types.GenerateContentConfig(
                    system_instruction=ETHICAL_SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            parsed = json.loads(response.text)
            return parsed, "gemini-2.5-flash (Live API)"
        except Exception as exc:
            fallback = _heuristic_audit(description)
            fallback["summary"] += f" (Fallback used because Gemini API returned: {str(exc)[:90]})"
            return fallback, "built-in-charter-engine (API fallback)"

    return _heuristic_audit(description), "built-in-charter-engine (Demo Mode)"
