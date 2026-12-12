"""Extract unambiguous recurring schedules from numbered evidence passages."""
import re


def cited_schedule(question, evidence):
    match = re.fullmatch(
        r"When (is|are) ((?:[\w-]+ ){1,8})([\w-]+ed)\??",
        question.strip(), re.IGNORECASE,
    )
    if not match:
        return None
    verb, subject, action = match.groups()
    phrase = re.escape(f"{subject.strip()} {verb} {action}")
    day = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|day|week|month|year)"
    statement = re.compile(rf"\b{phrase} every {day}\.", re.IGNORECASE)
    answers = {}
    for number, source in enumerate(evidence, 1):
        for sentence in re.split(r"(?<=[.!?])\s+", source["text"]):
            found = statement.search(sentence)
            if not found:
                continue
            # Keep headings and surrounding context in the quoted evidence.
            citation = f"[{number}]"
            if source.get("page") is not None:
                citation += f" (p. {source['page']})"
            answers.setdefault(found.group().casefold(), f"“{sentence}” {citation}")
    return next(iter(answers.values())) if len(answers) == 1 else None
