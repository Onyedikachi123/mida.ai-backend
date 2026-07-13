"""Reference data mirrored byte-for-byte from the frontend's
`frontend/lib/mock/constants.ts` and `frontend/lib/mock/projects.ts`, so the
seeded demo studio looks like the same 14 projects/catalogs the frontend's
mock layer has always shown — same names, same rough distributions."""

STUDIO_NAME = "Amber & Ash Studio"

PHOTOGRAPHER_NAMES = [
    "Maren Ostrom",
    "Devon Cole",
    "Priya Vasan",
    "Theo Marchetti",
    "Naomi Sagal",
    "Idris Whitfield",
    "Lena Kowalczyk",
    "Sam Okafor",
]

CLIENT_NAMES = [
    "Harper & Lin Chen",
    "Isabelle Marsh",
    "Devon Presley Group",
    "The Okonkwo Family",
    "Reyes Bridal",
    "Kestrel Apparel Co.",
    "Marchetti & Sons",
    "Ada & Julien Bertrand",
    "Southbank Realty",
    "Willowmere Events",
    "The Halloran Wedding",
    "Ferro Fashion House",
]

LOCATIONS = [
    "Big Sur, CA",
    "Charleston, SC",
    "Lake Como, Italy",
    "Brooklyn, NY",
    "Marfa, TX",
    "Napa Valley, CA",
    "Santorini, Greece",
    "Asheville, NC",
    "Portland, OR",
    "Savannah, GA",
]

PRESET_NAMES = [
    "Golden Hour Editorial",
    "Moody Film 400",
    "Quiet Portrait",
    "Coastal Fade",
    "Amber Wedding",
    "Slate & Ash",
    "Sunbleached",
    "Studio Clean",
    "Vintage Kodachrome",
    "Editorial Contrast",
]

PRESET_DESCRIPTIONS = {
    "Golden Hour Editorial": "Warm highlight roll-off with lifted amber shadows for backlit ceremonies.",
    "Moody Film 400": "Desaturated push with deep blacks, modeled after pushed Portra 400.",
    "Quiet Portrait": "Neutral skin tones, gentle contrast — built for studio headshots.",
    "Coastal Fade": "Cool highlights, soft matte blacks for beach and coastal light.",
    "Amber Wedding": "Signature warm-toned wedding grade with soft highlight bloom.",
    "Slate & Ash": "Desaturated blue-grey grade for overcast editorial work.",
    "Sunbleached": "High-key, airy grade with lifted whites for daylight sessions.",
    "Studio Clean": "Flat, accurate color for product and catalog delivery.",
    "Vintage Kodachrome": "Punchy reds and deep greens modeled on classic slide film.",
    "Editorial Contrast": "Crushed blacks and clarity boost for fashion campaigns.",
}

LUT_NAMES = [
    "Copper Patina",
    "Midnight Teal",
    "Warm Newsprint",
    "Faded Polaroid",
    "Cinematic Rec709",
    "Desert Bloom",
    "Nordic Frost",
    "Terracotta",
]

LUT_MOODS = ["Warm & Nostalgic", "Cool & Cinematic", "Muted Editorial", "High Contrast", "Soft Pastel"]

PHOTOSHOP_ACTION_NAMES = [
    "Frequency Separation Retouch",
    "Dodge & Burn Portrait",
    "Soft Glow Bridal",
    "High-End Skin Smooth",
    "Teeth & Eye Pop",
    "Editorial B&W Convert",
    "Golden Hour Glow",
    "Studio Backdrop Clean",
]

ACTION_CATEGORIES = ["Retouching", "Color", "Skin", "Effects", "Cleanup"]

# (index, project_type, name, image_count) — exact 14-project seed table from
# frontend/lib/mock/projects.ts's PROJECT_SEEDS.
PROJECT_SEEDS = [
    (0, "wedding", "Reyes × Halloran Wedding", 642),
    (1, "wedding", "Bertrand Vineyard Wedding", 588),
    (2, "portrait", "Marsh Family Portraits", 96),
    (3, "portrait", "Okonkwo Studio Session", 74),
    (4, "fashion", "Kestrel Apparel — SS26 Lookbook", 210),
    (5, "fashion", "Ferro Editorial Campaign", 268),
    (6, "event", "Southbank Realty Gala", 340),
    (7, "event", "Willowmere Corporate Summit", 412),
    (8, "content", "Marchetti Product Content", 158),
    (9, "wedding", "Chen-Lin Garden Wedding", 705),
    (10, "portrait", "Presley Group Headshots", 52),
    (11, "content", "Kestrel Social Content Batch", 190),
    (12, "event", "Ada & Julien Engagement Party", 128),
    (13, "fashion", "Ferro Resort Capsule", 224),
]

PROJECT_STATUSES = ["importing", "culling", "editing", "delivered"]

PERSON_LABELS = [
    "Bride",
    "Groom",
    "Guest — Front Row",
    "Subject A",
    "Subject B",
    "Model",
    "Best Man",
    "Maid of Honor",
]

GALLERY_STATUS_POOL = ["draft", "shared", "viewed", "finalized"]

NOTIFICATION_TEMPLATES = [
    ("ai-complete", "AI culling finished", lambda p: f"Culling complete for {p} — recommendations are ready to review."),
    ("gallery-viewed", "Client viewed gallery", lambda p: f"A client opened the delivery gallery for {p}."),
    ("export-complete", "Export finished", lambda p: f"Batch export for {p} finished and is ready to download."),
    ("team-invite", "Team member joined", lambda _p: "An editor accepted your workspace invitation."),
    ("billing", "Invoice paid", lambda _p: "Your Studio plan invoice was paid successfully."),
]

DEMO_PASSWORD = "demo-password-123"
