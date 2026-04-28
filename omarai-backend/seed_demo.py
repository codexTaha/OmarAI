from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from models.schemas import ClientCreate
from services.firebase_service import create_client_doc, ensure_user, list_client_docs, replace_demo_emails, update_client_context, upsert_client_doc


OMAR_EMAIL = "omar@example.com"


def _email(email_id: str, day_offset: int, subject: str, sender: str, recipient: str, body: str) -> dict[str, Any]:
    date = (datetime.now(UTC) + timedelta(days=day_offset)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    return {
        "id": email_id,
        "subject": subject,
        "from": sender,
        "to": recipient,
        "date": date,
        "body_text": body,
    }


def build_neon_agency_emails() -> list[dict[str, Any]]:
    sender = "Sara Khan <sara@neonagency.co>"
    return [
        _email("neon-01", -70, "Website sprint kickoff", sender, OMAR_EMAIL, "Let's start the landing page refresh and analytics setup this week."),
        _email("neon-02", -66, "Re: Website sprint kickoff", OMAR_EMAIL, sender, "Confirmed. The full sprint fee is PKR 85,000 with delivery in two weeks."),
        _email("neon-03", -60, "Copy and brand assets", sender, OMAR_EMAIL, "Sharing the brand assets and copy notes for the campaign page."),
        _email("neon-04", -55, "First preview ready", OMAR_EMAIL, sender, "The first preview is ready. I included hero, pricing, and analytics tags."),
        _email("neon-05", -53, "Looks good", sender, OMAR_EMAIL, "This looks good. Please make the CTA stronger and prepare final handoff."),
        _email("neon-06", -50, "Final handoff", OMAR_EMAIL, sender, "Final files, analytics events, and deployment notes are attached."),
        _email("neon-07", -48, "Invoice #104", OMAR_EMAIL, sender, "Invoice #104 for PKR 85,000 is due on receipt."),
        _email("neon-08", -40, "Re: Invoice #104", sender, OMAR_EMAIL, "Finance has it queued. I will nudge them."),
        _email("neon-09", -25, "Payment follow-up", OMAR_EMAIL, sender, "Following up on invoice #104 for PKR 85,000."),
        _email("neon-10", -7, "Still pending", sender, OMAR_EMAIL, "Sorry, payment is still pending internally."),
        _email("neon-11", -1, "Final follow-up", OMAR_EMAIL, sender, "The invoice is now 47 days overdue. Can you confirm payment timing?"),
    ]


def build_dubai_saas_emails() -> list[dict[str, Any]]:
    sender = "Mariam Al Noor <mariam@dubaisaas.co>"
    return [
        _email("dubai-01", -28, "Onboarding flow project", sender, OMAR_EMAIL, "We need a revised onboarding scope for the investor demo."),
        _email("dubai-02", -26, "Draft scope", OMAR_EMAIL, sender, "I will prepare a scope document with flows, milestones, and timeline."),
        _email("dubai-03", -20, "Scope questions", sender, OMAR_EMAIL, "Please include admin invite flows and billing email states."),
        _email("dubai-04", -17, "Scope v1 attached", OMAR_EMAIL, sender, "Scope v1 is ready for approval before implementation starts."),
        _email("dubai-05", -13, "Re: Scope v1 attached", sender, OMAR_EMAIL, "Looks close. Legal is reviewing payment wording."),
        _email("dubai-06", -9, "Approval needed", OMAR_EMAIL, sender, "Can you approve the scope this week so the deadline stays safe?"),
        _email("dubai-07", -7, "Pending approval", sender, OMAR_EMAIL, "Approval is still pending from the founder."),
        _email("dubai-08", -5, "Deadline check", OMAR_EMAIL, sender, "The implementation deadline is next week, so I need approval soon."),
        _email("dubai-09", -3, "Founder review", sender, OMAR_EMAIL, "Founder review moved to tomorrow morning."),
        _email("dubai-10", -1, "Urgent: approval today", OMAR_EMAIL, sender, "The deadline is tomorrow. Please confirm the scope today."),
    ]


def build_karachi_fintech_emails() -> list[dict[str, Any]]:
    sender = "Bilal Ahmed <bilal@karachifintech.co>"
    return [
        _email("khi-01", -45, "Risk dashboard milestone", sender, OMAR_EMAIL, "We want the reporting dashboard milestone delivered this month."),
        _email("khi-02", -42, "Milestone estimate", OMAR_EMAIL, sender, "I can deliver the dashboard milestone in three weeks."),
        _email("khi-03", -35, "Data fields", sender, OMAR_EMAIL, "Include risk tier, daily transaction count, and exceptions."),
        _email("khi-04", -30, "Prototype ready", OMAR_EMAIL, sender, "Prototype is ready for internal review."),
        _email("khi-05", -28, "Prototype feedback", sender, OMAR_EMAIL, "The prototype works. Add CSV export and better filters."),
        _email("khi-06", -24, "Filters added", OMAR_EMAIL, sender, "Filters and CSV export have been added."),
        _email("khi-07", -22, "Approved", sender, OMAR_EMAIL, "Approved. Please push the final milestone."),
        _email("khi-08", -21, "Milestone delivered", OMAR_EMAIL, sender, "The dashboard milestone is delivered with deployment notes."),
        _email("khi-09", -14, "Thanks", sender, OMAR_EMAIL, "Team confirmed the dashboard is working well."),
        _email("khi-10", -5, "Next phase?", sender, OMAR_EMAIL, "Can we discuss phase two next week?"),
        _email("khi-11", -2, "Re: Next phase?", OMAR_EMAIL, sender, "Yes. I also need to close billing for the delivered milestone."),
    ]


def demo_context_summaries() -> dict[str, str]:
    return {
        "Neon Agency": """## AGREED DELIVERABLES
Landing page refresh, pricing/CTA improvements, analytics tags, final handoff, and deployment notes.

## OPEN ITEMS
Payment confirmation remains open. Last email was Omar following up.

## PAYMENT STATUS (flag anything >30 days unpaid)
Invoice #104 for PKR 85,000 is 47 days overdue.

## MISSED BILLINGS (completed work with no invoice)
No missed billing; invoice was sent.

## RELATIONSHIP HEALTH
Work was accepted, but payment responsiveness is weak.

## WHAT OMAR SHOULD DO NEXT (top 2 actions)
1. Send a firm payment follow-up today.
2. Ask for a concrete payment date from finance.""",
        "Dubai SaaS Co": """## AGREED DELIVERABLES
Scope document for onboarding, admin invite flows, billing email states, milestones, and timeline.

## OPEN ITEMS
Scope document approval has been pending since last week. The deadline is tomorrow.

## PAYMENT STATUS (flag anything >30 days unpaid)
No unpaid invoice found in the email history.

## MISSED BILLINGS (completed work with no invoice)
No completed implementation work is shown yet, so no missed billing.

## RELATIONSHIP HEALTH
Positive but blocked by internal approval delays.

## WHAT OMAR SHOULD DO NEXT (top 2 actions)
1. Request immediate approval today.
2. Warn that the deadline will move if approval does not arrive.""",
        "Karachi Fintech": """## AGREED DELIVERABLES
Risk reporting dashboard milestone with filters, CSV export, risk tiers, transaction count, and exception views.

## OPEN ITEMS
Phase two discussion is open for next week.

## PAYMENT STATUS (flag anything >30 days unpaid)
No invoice is visible for the delivered milestone.

## MISSED BILLINGS (completed work with no invoice)
The dashboard milestone was delivered 3 weeks ago and appears not to have been invoiced.

## RELATIONSHIP HEALTH
Strong. The client confirmed the dashboard is working well.

## WHAT OMAR SHOULD DO NEXT (top 2 actions)
1. Send the invoice for the completed milestone.
2. Schedule phase two after billing is closed.""",
    }


def seed_demo_clients(user_id: str = "demo") -> list[str]:
    if user_id == "demo":
        ensure_user({"id": "demo", "email": "demo@omarai.local", "name": "Demo User", "picture": None})
    demo_data = [
        ("Neon Agency", "sara@neonagency.co", build_neon_agency_emails()),
        ("Dubai SaaS Co", "mariam@dubaisaas.co", build_dubai_saas_emails()),
        ("Karachi Fintech", "bilal@karachifintech.co", build_karachi_fintech_emails()),
    ]
    summaries = demo_context_summaries()
    existing_by_name = {client.name: client for client in list_client_docs(user_id)}
    ids: list[str] = []

    for name, email, emails in demo_data:
        existing = existing_by_name.get(name)
        if existing:
            client = upsert_client_doc(user_id, existing.id, name, email, summaries[name])
        else:
            client = create_client_doc(user_id, ClientCreate(name=name, email=email))
        replace_demo_emails(user_id, client.id, emails)
        update_client_context(user_id, client.id, summaries[name])
        ids.append(client.id)

    return ids


def main() -> None:
    ids = seed_demo_clients()
    print(f"Seeded {len(ids)} demo clients.")
    print("Demo workspace user: demo@omarai.local")
    print("Seeded client IDs:")
    for client_id in ids:
        print(f"- {client_id}")
    print("For the real app flow, sign in with Google and use the optional Load Demo Data button from onboarding.")


if __name__ == "__main__":
    main()
