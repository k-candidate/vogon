import re
from dataclasses import dataclass


@dataclass(frozen=True)
class MarkdownDocument:
    title: str
    full_text: str
    sections: dict[str, str]


def parse_markdown(text: str, fallback_title: str = "Untitled ADR") -> MarkdownDocument:
    """Split Markdown at level-two headings, retaining each section's body."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    preamble: list[str] = []
    title = fallback_title
    for line in text.splitlines():
        if line.startswith("# ") and title == fallback_title:
            title = line[2:].strip() or fallback_title
        match = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if match:
            current = match.group(1).strip()
            sections.setdefault(current, [])
        elif current is None:
            preamble.append(line)
        else:
            sections[current].append(line)
    return MarkdownDocument(
        title=title,
        full_text=text,
        sections={name: "\n".join(body).strip() for name, body in sections.items()},
    )
