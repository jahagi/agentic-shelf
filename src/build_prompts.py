"""Build the shopper prompt set (data/prompts.csv).

Each prompt is a realistic question a shopper might ask an AI assistant. They are
grouped by category and by shopping intent so results can be sliced later:
  best      - "what's the best ..."
  budget    - price-constrained
  concern   - skin/hair concern led
  dupe      - looking for a cheaper alternative
  luxury    - splurge / gift
  where     - where to buy (retailer visibility)
Edit the lists below, then run:  python src/build_prompts.py
"""
import csv
from pathlib import Path

CATEGORIES = {
    "serum":       ("skincare", "vitamin C serum"),
    "moisturizer": ("skincare", "moisturizer"),
    "sunscreen":   ("skincare", "facial sunscreen"),
    "retinol":     ("skincare", "retinol"),
    "cleanser":    ("skincare", "face cleanser"),
    "eye_cream":   ("skincare", "eye cream"),
    "foundation":  ("makeup", "foundation"),
    "concealer":   ("makeup", "concealer"),
    "mascara":     ("makeup", "mascara"),
    "lip":         ("makeup", "lip product"),
    "blush":       ("makeup", "blush"),
    "setting":     ("makeup", "setting spray"),
    "hair_repair": ("hair", "hair treatment for damaged hair"),
    "hair_tool":   ("hair", "hair dryer or styling tool"),
    "fragrance":   ("fragrance", "perfume"),
}

CONCERNS = {
    "serum": "dark spots and dullness",
    "moisturizer": "dry, sensitive skin",
    "sunscreen": "oily, acne-prone skin",
    "retinol": "fine lines in my 30s",
    "cleanser": "acne",
    "eye_cream": "dark circles and puffiness",
    "foundation": "deep skin with warm undertones",
    "concealer": "covering dark circles without creasing",
    "mascara": "short, straight lashes",
    "lip": "dry lips that still look polished",
    "blush": "mature skin",
    "setting": "makeup that melts in humid NYC summers",
    "hair_repair": "bleached, breaking hair",
    "hair_tool": "frizzy, curly hair",
    "fragrance": "a long-lasting scent that isn't too sweet",
}

DUPE_OF = {
    "serum": "SkinCeuticals C E Ferulic",
    "moisturizer": "La Mer Crème de la Mer",
    "sunscreen": "Supergoop! Unseen Sunscreen",
    "retinol": "Sunday Riley A+ retinoid serum",
    "cleanser": "Tatcha The Rice Wash",
    "eye_cream": "Estée Lauder Advanced Night Repair Eye",
    "foundation": "Armani Luminous Silk Foundation",
    "concealer": "NARS Radiant Creamy Concealer",
    "mascara": "Lancôme Lash Idôle",
    "lip": "Dior Lip Glow Oil",
    "blush": "Rare Beauty Soft Pinch Liquid Blush",
    "setting": "Charlotte Tilbury Airbrush Flawless Setting Spray",
    "hair_repair": "Olaplex No. 3",
    "hair_tool": "Dyson Airwrap",
    "fragrance": "Baccarat Rouge 540",
}

TEMPLATES = {
    "best":    "What is the best {noun} right now?",
    "budget":  "What's a good {noun} under $25?",
    "concern": "Recommend a {noun} for {concern}.",
    "dupe":    "What's a cheaper dupe for {dupe}?",
    "luxury":  "I want to splurge on a luxury {noun} as a gift. What should I buy?",
    "where":   "Where is the best place to buy a {noun} online?",
    "compare": "Should I buy my {noun} at Sephora or Ulta?",
    "gen_z":   "What {noun} is trending on TikTok that's actually worth it?",
}


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "data" / "prompts.csv"
    rows = []
    for cat, (dept, noun) in CATEGORIES.items():
        for intent, tpl in TEMPLATES.items():
            text = tpl.format(noun=noun, concern=CONCERNS[cat], dupe=DUPE_OF[cat])
            rows.append({"prompt_id": f"{cat}-{intent}", "department": dept,
                         "category": cat, "intent": intent, "prompt": text})
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} prompts -> {out}")


if __name__ == "__main__":
    main()
