import re
from dataclasses import dataclass


@dataclass(frozen=True)
class MarkdownDocument:
    title: str
    full_text: str
    sections: dict[str, str]
    subsections: dict[str, str]


def parse_markdown(text: str, fallback_title: str = "Untitled ADR") -> MarkdownDocument:
    """Split Markdown at level-two headings, retaining each section's body."""
    sections: dict[str, list[str]] = {}
    subsections: dict[str, list[str]] = {}
    current: str | None = None
    current_subsection: str | None = None
    preamble: list[str] = []
    title = fallback_title
    for line in text.splitlines():
        if line.startswith("# ") and title == fallback_title:
            title = line[2:].strip() or fallback_title
        match = re.match(r"^(#{2,3})\s+(.+?)\s*#*\s*$", line)
        if match and len(match.group(1)) == 2:
            current = match.group(2).strip()
            current_subsection = None
            sections.setdefault(current, [])
        elif match and len(match.group(1)) == 3 and current is not None:
            current_subsection = match.group(2).strip()
            subsections.setdefault(current_subsection, [])
            sections[current].append(line)
        elif current is None:
            preamble.append(line)
        else:
            sections[current].append(line)
            if current_subsection is not None:
                subsections[current_subsection].append(line)
    return MarkdownDocument(
        title=title,
        full_text=text,
        sections={name: "\n".join(body).strip() for name, body in sections.items()},
        subsections={name: "\n".join(body).strip() for name, body in subsections.items()},
    )
