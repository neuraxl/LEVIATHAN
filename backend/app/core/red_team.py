from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class RedTeamRequest(BaseModel):
    target_title: str = Field(min_length=3, max_length=160)
    objective: str = Field(min_length=5, max_length=2000)
    proposal: str = Field(min_length=10, max_length=5000)
    assumptions: list[str] = Field(default_factory=list, max_length=20)
    claims: list[str] = Field(default_factory=list, max_length=20)
    evidence: list[str] = Field(default_factory=list, max_length=30)
    declared_risks: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_entries(self):
        for field_name in ("assumptions", "claims", "evidence", "declared_risks"):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(f"{field_name} cannot contain blank entries.")
        return self


class Finding(BaseModel):
    id: str
    category: str
    severity: str
    title: str
    detail: str
    recommended_check: str


class RedTeam:
    """Rule-based challenge pass. It flags review gaps; it does not prove a claim false."""

    ABSOLUTE_MARKERS = ("always", "never", "guaranteed", "impossible", "100%", "certainly",
                        "toujours", "jamais", "garanti", "impossible", "100 %", "certain")
    CONTRAST_MARKERS = ("however", "but", "although", "unless", "mais", "cependant",
                        "toutefois", "sauf si", "bien que")

    def review(self, request: RedTeamRequest) -> dict:
        findings: list[Finding] = []

        def add(category: str, severity: str, title: str, detail: str, check: str):
            findings.append(Finding(
                id=str(uuid4()), category=category, severity=severity,
                title=title, detail=detail, recommended_check=check,
            ))

        if not request.assumptions:
            add("assumptions", "high", "Hypothèses non explicitées",
                "Aucune hypothèse n'a été fournie. Des conditions implicites peuvent fragiliser la proposition.",
                "Lister les conditions techniques, humaines, financières et opérationnelles nécessaires.")
        else:
            for assumption in request.assumptions:
                add("assumptions", "medium", "Hypothèse à vérifier", assumption,
                    "Identifier une source, un test ou un responsable capable de confirmer cette hypothèse.")

        if not request.evidence:
            add("evidence", "critical", "Aucun élément probant fourni",
                "La proposition ne contient aucune référence ou preuve déclarée.",
                "Joindre des sources vérifiables, des mesures, des tests ou des résultats reproductibles.")
        elif len(request.evidence) < len(request.claims):
            add("evidence", "high", "Couverture des preuves potentiellement insuffisante",
                f"{len(request.evidence)} élément(s) probant(s) déclaré(s) pour {len(request.claims)} affirmation(s). "
                "Le lien entre chaque affirmation et sa preuve n'est pas établi.",
                "Associer chaque affirmation importante à une preuve précise et vérifiable.")

        for claim in request.claims:
            lowered = claim.casefold()
            if any(marker in lowered for marker in self.ABSOLUTE_MARKERS):
                add("claim_strength", "high", "Affirmation absolue à éprouver", claim,
                    "Chercher un contre-exemple et préciser les conditions, limites et incertitudes.")
            if any(marker in lowered for marker in self.CONTRAST_MARKERS):
                add("consistency", "medium", "Formulation conditionnelle ou contradictoire à clarifier", claim,
                    "Vérifier que les conditions et exceptions sont compatibles avec la conclusion.")

        if not request.declared_risks:
            add("risk_register", "high", "Aucun risque déclaré",
                "L'absence de risque déclaré ne signifie pas l'absence de risque.",
                "Construire un registre des risques avec probabilité, impact, mitigation et propriétaire.")
        if len(request.proposal.strip()) < 80:
            add("scope", "medium", "Description peu détaillée",
                "Le texte est court et peut omettre des contraintes ou des étapes importantes.",
                "Décrire le périmètre, les dépendances, les exclusions et les critères de réussite.")

        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        findings.sort(key=lambda item: (severity_order[item.severity], item.category, item.title))
        counts = {level: sum(1 for item in findings if item.severity == level)
                  for level in ("critical", "high", "medium", "low")}
        if counts["critical"]:
            posture = "blocked_pending_evidence"
        elif counts["high"]:
            posture = "requires_major_revision"
        elif findings:
            posture = "review_recommended"
        else:
            posture = "no_rule_based_flags"

        return {
            "review_id": str(uuid4()),
            "target_title": request.target_title,
            "objective": request.objective,
            "method": "deterministic-rule-review-v1",
            "posture": posture,
            "finding_count": len(findings),
            "severity_counts": counts,
            "findings": [item.model_dump() for item in findings],
            "approval_status": "human_review_required",
            "limitations": [
                "Cette analyse applique des règles explicites; elle ne comprend pas le sens comme un expert humain.",
                "Un signalement est une piste d'audit, pas la preuve qu'une proposition est fausse.",
                "L'absence de signalement ne certifie ni la sécurité ni la validité de la proposition.",
            ],
        }


red_team = RedTeam()
