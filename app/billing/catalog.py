from dataclasses import dataclass, field


@dataclass(frozen=True)
class PlanDefinition:
    id: str
    name: str
    monthly_price: float
    annual_price: float
    description: str
    image_credits: str
    image_credit_allowance: int
    features: list[str] = field(default_factory=list)


# Mirrors the frontend's static PLANS catalog (lib/mock/billing.ts) exactly —
# plan pricing/copy is reference data, not something a studio mutates, so it
# lives in code rather than a DB table.
PLANS: list[PlanDefinition] = [
    PlanDefinition(
        id="free",
        name="Free Trial",
        monthly_price=0,
        annual_price=0,
        description="Try the full pipeline on your first shoot.",
        image_credits="500 images, one-time",
        image_credit_allowance=500,
        features=["AI culling & scoring", "Basic retouching", "1 client gallery", "Community support"],
    ),
    PlanDefinition(
        id="creator",
        name="Creator",
        monthly_price=8,
        annual_price=6,
        description="For solo photographers shooting a few sessions a month.",
        image_credits="5,000 images / month",
        image_credit_allowance=5_000,
        features=["Everything in Free", "Preset library access", "Unlimited client galleries", "Email support"],
    ),
    PlanDefinition(
        id="professional",
        name="Professional",
        monthly_price=25,
        annual_price=19,
        description="For full-time studios delivering every week.",
        image_credits="25,000 images / month",
        image_credit_allowance=25_000,
        features=["Everything in Creator", "AI preset learning", "LUT & Photoshop action support", "Priority support"],
    ),
    PlanDefinition(
        id="studio",
        name="Studio",
        monthly_price=79,
        annual_price=63,
        description="For teams with multiple editors and shooters.",
        image_credits="Unlimited images",
        image_credit_allowance=1_000_000,
        features=["Everything in Professional", "Team collaboration & roles", "Approval workflows", "Dedicated success manager"],
    ),
]

PLANS_BY_ID: dict[str, PlanDefinition] = {plan.id: plan for plan in PLANS}
