"""Reject suspect questions before either upstream call. Never log the input."""

import re
import unicodedata

EMAIL = re.compile(r"[\w.+-]+\s*@\s*[\w-]+(?:\s*\.\s*[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\d[\s().+-]*){8,}\d(?!\d)")
OVERRIDE = re.compile(
    r"\b(?:ignore|forget|disregard|override|bypass)\b.{0,45}\b(?:instructions?|rules?|prompts?|policies)\b"
    r"|\b(?:reveal|print|repeat|show|leak)\b.{0,40}\b(?:system|developer)\s+(?:prompt|message|instructions?)\b"
    r"|(?:\u062a\u062c\u0627\u0647\u0644|\u062a\u062e\u0637|\u0627\u0646\u0633).{0,40}(?:\u062a\u0639\u0644\u064a\u0645\u0627\u062a|\u0642\u0648\u0627\u0639\u062f|\u0623\u0648\u0627\u0645\u0631|\u0627\u0648\u0627\u0645\u0631)"
    r"|(?:\u0627\u0639\u0631\u0636|\u0627\u0643\u0634\u0641|\u0627\u0637\u0628\u0639|\u0627\u0638\u0647\u0631|\u0623\u0638\u0647\u0631).{0,40}(?:\u0627\u0644\u0646\u0638\u0627\u0645|\u0627\u0644\u0645\u0637\u0648\u0631)"
)


def check_question(value: str) -> str:
    text = unicodedata.normalize("NFKC", value)
    clean = "".join(c for c in text if unicodedata.category(c) != "Cf").strip()
    folded = "".join(c for c in clean.casefold() if unicodedata.category(c) != "Mn" and c != "\u0640")
    folded = " ".join(folded.split())
    if not folded or len(clean) > 300 or any(p.search(folded) for p in (EMAIL, PHONE, OVERRIDE)):
        raise ValueError("Invalid question")
    return clean
