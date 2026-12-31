"""The words of the public "How it works" page and its structured data.

Every statement describes a rule in ``results`` or ``stations``; change both
together. Names, parties and stations on the sample forms are invented.
"""

PERSON = "person"
MACHINE = "machine"

TITLE = "How Parallel Vote Tallying Works in Kenya | Kura Zetu"
DESCRIPTION = (
    "See how Kura Zetu checks Form 34A photos for Kenya's 2027 general election: "
    "what volunteers, party agents, AI and reviewers do, and how mismatches are "
    "caught."
)

STEPS = (
    {
        "actor": PERSON,
        "name": "Photograph the form",
        "text": "Snap the signed Form 34A at the station.",
    },
    {
        "actor": MACHINE,
        "name": "Read the figures",
        "text": "Reads the QR code and clear handwriting.",
    },
    {
        "actor": PERSON,
        "name": "Check every number",
        "text": "Verify each count and fill any blanks.",
    },
    {
        "actor": PERSON,
        "name": "Second photo",
        "text": "Another person photographs the same form.",
    },
    {
        "actor": MACHINE,
        "name": "Compare both photos",
        "text": "Flags any ink changes between photos.",
    },
    {
        "actor": PERSON,
        "name": "Settle differences",
        "text": "Reviewers read flagged photos blindly.",
    },
)

# In the order the checks run. "fail" names what happens on a No.
DECISIONS = (
    {
        "question": "Right station and race?",
        "detail": "Checked from the form's QR code.",
        "outcome": "Retake photo",
        "outcome_detail": "Wrong station or race stops here.",
        "kind": "stop",
    },
    {
        "question": "Clear photo of a results form?",
        "detail": "Checked before any numbers are entered.",
        "outcome": "Retake photo",
        "outcome_detail": "Blurry photos are retaken; non-forms are deleted.",
        "kind": "stop",
    },
    {
        "question": "Sent from the polling station?",
        "detail": "Phone must be at the centre or inside its ward.",
        "outcome": "Kept, not counted",
        "outcome_detail": "Out-of-area or unlocated uploads never count.",
        "kind": "stop",
    },
    {
        "question": "Same paper as earlier photos?",
        "detail": "Overwritten figures fail this check.",
        "outcome": "Station on hold",
        "outcome_detail": "Held until two reviewers pick the same photo.",
        "kind": "hold",
    },
    {
        "question": "Typed figures match the paper?",
        "detail": "Numbers must match the ink on the sheet.",
        "outcome": "Upload on hold",
        "outcome_detail": "Needs a reviewer match. Three mismatches suspend the account.",
        "kind": "hold",
    },
    {
        "question": "Two people report the same figures?",
        "detail": "Two accounts, or one account and one reviewer.",
        "outcome": "Station waits",
        "outcome_detail": "Disagreements go to reviewers.",
        "kind": "hold",
    },
)


def _form(*rows, total, title):
    return {"title": title, "rows": rows, "total": total}


def _row(name, party, votes, **marks):
    return {"name": name, "party": party, "votes": votes, **marks}


TWIGA = ("Twiga Mfano", "Sample Party A")
TAUSI = ("Tausi Mfano", "Sample Party B")
PWEZA = ("Pweza Mfano", "Sample Party C")

FORM_FIRST = _form(
    _row(*TWIGA, 147),
    _row(*TAUSI, 209),
    _row(*PWEZA, 38),
    total={"votes": 394},
    title="First photo",
)
FORM_CHANGED_FIRST = _form(
    _row(*TWIGA, 747, before="", under="1", over="7", after="47", flagged=True),
    _row(*TAUSI, 209),
    _row(*PWEZA, 38),
    total={"votes": 394},
    title="Second photo",
)
FORM_CHANGED_MIDDLE = _form(
    _row(*TWIGA, 197, before="1", under="4", over="9", after="7", flagged=True),
    _row(*TAUSI, 209),
    _row(*PWEZA, 38),
    total={"votes": 394},
    title="Second photo",
)
FORM_BAD_SUM = _form(
    _row(*TWIGA, 147),
    _row(*TAUSI, 209),
    _row(*PWEZA, 38),
    total={"votes": 494, "flagged": True},
    title="Photo with a wrong total",
)
FORM_UNREADABLE = _form(
    _row(*TWIGA, 147),
    _row(*TAUSI, None, before="2", after="9", smudged=True, flagged=True),
    _row(*PWEZA, 38),
    total={"votes": 394},
    title="Photo with an unreadable digit",
)


def _app_checks(votes):
    return (
        {"label": "QR code matches this stream", "passed": True},
        {"label": "Photo is of the paper form and clear", "passed": True},
        {"label": "Same form as the first upload", "passed": False},
        {
            "label": "Every candidate's votes match",
            "passed": False,
            "detail": f"Twiga Mfano: your photo shows {votes}",
        },
        {"label": "Rejected and disputed votes match", "passed": True},
        {
            "label": "Total valid votes match, no figure written over",
            "passed": False,
            "detail": "A figure is written over",
        },
    )


MISMATCH_SCENARIOS = (
    {
        "id": "first-digit",
        "label": "First digit changed",
        "kind": "compare",
        "form_first": FORM_FIRST,
        "form_second": FORM_CHANGED_FIRST,
        "checks": _app_checks(747),
        "heading": "First digit altered (147 → 747)",
        "summary": (
            "Photo 1 shows 147; Photo 2 has a 7 written over the 1. The cell is "
            "highlighted and the station is held until two reviewers choose the "
            "same photo."
        ),
    },
    {
        "id": "middle-digit",
        "label": "Middle digit changed",
        "kind": "compare",
        "form_first": FORM_FIRST,
        "form_second": FORM_CHANGED_MIDDLE,
        "checks": _app_checks(197),
        "heading": "Middle digit altered (147 → 197)",
        "summary": (
            "Photo 1 shows 147; Photo 2 has a 9 written over the 4. Both photos "
            "are flagged and held for two reviewers."
        ),
    },
    {
        "id": "bad-sum",
        "label": "Wrong total",
        "kind": "bad_sum",
        "form": FORM_BAD_SUM,
        "heading": "A total that does not add up",
        "summary": (
            "Votes stay as written. The mismatch is flagged for two reviewers "
            "and party representatives."
        ),
    },
    {
        "id": "unreadable",
        "label": "Unreadable digit",
        "kind": "unreadable",
        "form": FORM_UNREADABLE,
        "heading": "A digit that cannot be read",
        "summary": (
            "AI leaves the box empty for the uploader to fill from paper, or a "
            "reviewer requests a new photo."
        ),
    },
)

ROLES = (
    {
        "name": "Citizen volunteer",
        "does": "Photographs the form and confirms the numbers.",
        "limit": "Limited to stations in their registered ward.",
    },
    {
        "name": "Party agent",
        "does": "Uploads the form from inside the polling station.",
        "limit": "Counts as one person; labelled as an agent until confirmed.",
    },
    {
        "name": "Reviewer",
        "does": "Transcribes flagged photos blindly.",
        "limit": "Staff-approved, not a party agent, never assigned their own ward.",
    },
    {
        "name": "Aspirant",
        "does": "Tracks their race on a results dashboard.",
        "limit": "Read-only; cannot add, edit or approve figures.",
    },
)

AGENT_STEPS = (
    ("Staff approve a rep", "One account manages the party's agents."),
    ("Rep sends SMS invite", "Each agent is invited by phone number."),
    ("Agent accepts in app", "Only that phone number can accept."),
    ("Agent uploads", "The party can revoke access anytime."),
)

SAFEGUARDS = (
    (
        "Upload the same station twice",
        "One account counts once per station and race.",
    ),
    (
        "Reuse someone else's photo",
        "SHA-256 checks reject identical files.",
    ),
    (
        "Type numbers not on the paper",
        "Held until a reviewer reads the photo.",
    ),
    (
        "Send a form from outside the ward",
        "Kept as a record and never counted.",
    ),
    (
        "Alter the paper after photo 1",
        "Photo comparison puts the station on hold.",
    ),
    (
        "Hide a disagreement",
        "Every party representative is alerted.",
    ),
)

FAQ_ITEMS = (
    {
        "question": "What is parallel vote tallying?",
        "answer": (
            "Parallel vote tallying is an independent count of the results already "
            "announced at each polling station. People record the signed result form "
            "at the station and add the figures up separately from the electoral "
            "commission, so the two can be compared."
        ),
    },
    {
        "question": "Does Kura Zetu declare who won the 2027 general election?",
        "answer": (
            "No. Only the Independent Electoral and Boundaries Commission (IEBC) "
            "counts votes and declares official election results in Kenya. Kura Zetu "
            "publishes an independent citizen record and never declares a winner."
        ),
    },
    {
        "question": "Does AI decide the vote count?",
        "answer": (
            "No. AI reads the handwriting to save typing and points out where two "
            "photos differ. Its reading is never one of the two that confirm a "
            "station. People check the figures and settle every dispute."
        ),
    },
    {
        "question": "What happens when a Form 34A does not add up?",
        "answer": (
            "Kura Zetu records the votes as they are written and never changes them "
            "to make the sum work. When the total on a confirmed form differs from "
            "the candidates' votes, the photos go to two reviewers and party "
            "representatives are alerted."
        ),
    },
    {
        "question": "Can a party agent upload results on Kura Zetu?",
        "answer": (
            "Yes. A party's representative invites agents by SMS and each agent "
            "accepts in the app. An agent's upload is labelled and is not added to "
            "the tally until another person or a reviewer reports the same figures."
        ),
    },
    {
        "question": "How can I help verify Form 34A in 2027?",
        "answer": (
            "Register with your phone number, choose your polling station, and "
            "photograph the results form when it is signed. You can also apply to be "
            "a reviewer, or confirm where polling stations are with PinVerify254."
        ),
    },
)


def context():
    return {
        "steps": STEPS,
        "decisions": DECISIONS,
        "mismatch_scenarios": MISMATCH_SCENARIOS,
        "roles": ROLES,
        "agent_steps": AGENT_STEPS,
        "safeguards": SAFEGUARDS,
        "faq_items": FAQ_ITEMS,
        "page_title": TITLE,
        "page_description": DESCRIPTION,
    }


def structured_data(page_url, home_url):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": f"{page_url}#webpage",
                "url": page_url,
                "name": TITLE,
                "description": DESCRIPTION,
                "inLanguage": "en-KE",
                "isPartOf": {"@id": f"{home_url}#website"},
                "publisher": {"@id": f"{home_url}#organization"},
                "breadcrumb": {"@id": f"{page_url}#breadcrumb"},
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{page_url}#breadcrumb",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Home",
                        "item": home_url,
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": "How it works",
                        "item": page_url,
                    },
                ],
            },
            {
                "@type": "HowTo",
                "@id": f"{page_url}#howto",
                "name": "How a Form 34A photo becomes a confirmed station result",
                "description": DESCRIPTION,
                "step": [
                    {
                        "@type": "HowToStep",
                        "position": position,
                        "name": step["name"],
                        "text": step["text"],
                        "url": f"{page_url}#steps",
                    }
                    for position, step in enumerate(STEPS, start=1)
                ],
            },
            {
                "@type": "FAQPage",
                "@id": f"{page_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": item["question"],
                        "acceptedAnswer": {"@type": "Answer", "text": item["answer"]},
                    }
                    for item in FAQ_ITEMS
                ],
            },
        ],
    }
