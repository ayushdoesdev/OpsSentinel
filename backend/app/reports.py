from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate


def sections(report):
    return {
        "Incident summary": [report["summary"]],
        "Affected services": report["services"],
        "Timeline": report["timeline"],
        "Probable root cause": [
            f"{h['status']} · {h['cause']} {' '.join(h['citations'])} — {h['reason']}"
            for h in report["hypotheses"]
        ]
        or ["Unresolved"],
        "Contributing factors": [report["factors"]],
        "Remediation": [
            report["action"],
            "Impact: " + report["impact"],
            "Risk: " + report["risk"],
        ],
        "Preventive actions": [report["prevention"]],
        "Open questions": [report["questions"]],
        "Evidence": [
            f"[{e['id']}] {e['source']} — {e['text']}" for e in report["evidence"]
        ],
    }


def reference_text(report):
    """Exclude raw logs and patches when reusing a postmortem as guidance."""
    return "\n".join(
        [report["title"]]
        + [
            f"{label} — {' '.join(lines)}"
            for label, lines in sections(report).items()
            if label not in {"Evidence", "Timeline"}
        ]
    )


def pdf(report):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    title = "OpsSentinel / Postmortem" + (" / DEMO" if report["demo"] else "")
    flow = [
        Paragraph(title, styles["Heading2"]),
        Paragraph(escape(report["title"]), styles["Title"]),
    ]
    for key, values in sections(report).items():
        flow.append(Paragraph(key, styles["Heading2"]))
        flow.extend(
            Paragraph(escape(v), styles["BodyText"])
            for v in values or ["No evidence recorded"]
        )
    SimpleDocTemplate(buffer, title=title).build(flow)
    return buffer.getvalue()
