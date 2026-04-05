import re

# MarkdownV2 special characters that must be escaped in plain text
_ESCAPE_RE = re.compile(r"([_\*\[\]()~`>#+\-=|{}.!\\])")

DIVIDER = "━━━━━━━━━━━━━━━━━━━━"
BULLET_ICONS = ["🚩", "⚡", "🔸", "✅", "🎯", "💡", "📌", "🔑"]


def _escape(text: str) -> str:
    return _ESCAPE_RE.sub(r"\\\1", text)


def _inline(text: str) -> str:
    """
    Convert **bold** spans → MarkdownV2 *bold*, escape everything else.
    Strips leftover single-asterisk italic markers.
    Both bold content AND plain text are fully escaped.
    """
    # Strip stray single asterisks before splitting on **
    text = re.sub(r"(?<!\*)\*(?!\*)", "", text)
    parts = re.split(r"\*\*(.+?)\*\*", text)
    result = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            # Bold: escape the inner content, then wrap with *
            result.append(f"*{_escape(part)}*")
        else:
            result.append(_escape(part))
    return "".join(result)


def format_response(text: str) -> str:
    """
    Convert raw API markdown into Premium Digital Brochure style MarkdownV2.

      # Heading        →  🔴 *HEADING*  +  divider
      plain paragraph  →  italic intro line
      **label:** body  →  🚩/⚡/… *label*  (rotating icons)
                          >body  (blockquote on first bullet per section)
                          body   (plain on subsequent bullets)
      plain bullet     →  🚩/⚡/… text
    """
    ESC_DIVIDER = _escape(DIVIDER)
    lines = text.splitlines()
    output = []
    bullet_index = 0      # resets each new section
    first_bullet = True   # first bullet after a heading gets blockquote

    for line in lines:
        stripped = line.strip()
        if not stripped:
            output.append("")
            continue

        # ── Headings ────────────────────────────────────────
        heading = re.match(r"^#{1,3}\s+(.*)", stripped)
        if heading:
            title = _escape(heading.group(1))
            output.append(f"\n🔴 *{title}*")
            output.append(ESC_DIVIDER)
            bullet_index = 0
            first_bullet = True
            continue

        # ── Bullet lines ────────────────────────────────────
        bullet = re.match(r"^[\*\-]\s+(.*)", stripped)
        if bullet:
            content = bullet.group(1)
            icon = BULLET_ICONS[bullet_index % len(BULLET_ICONS)]
            bullet_index += 1

            labeled = re.match(r"^\*\*(.+?)\*\*[:\s]*(.*)", content)
            if labeled:
                label = _escape(labeled.group(1))
                body  = _escape(labeled.group(2))
                output.append(f"{icon} *{label}*")
                if first_bullet:
                    output.append(f">{body}")
                    first_bullet = False
                else:
                    output.append(body)
            else:
                body = _escape(re.sub(r"(?<!\*)\*(?!\*)", "", content))
                if first_bullet:
                    output.append(f"{icon} *{body}*")
                    first_bullet = False
                else:
                    output.append(f"{icon} {body}")

            output.append("")
            continue

        # ── Plain paragraph ─────────────────────────────────
        output.append(_escape(stripped))

    result = re.sub(r"\n{3,}", "\n\n", "\n".join(output))
    return result.strip()


def format_manifesto(data: dict) -> str:
    """
    Convert structured JSON manifesto data into a Premium Digital Brochure
    style Telegram MarkdownV2 message.

    Expected input:
    {
        "category": "യുവജനക്ഷേമം",
        "points": [
            {"title": "...", "description": "..."},
            ...
        ],
        "footer_note": "പുരോഗതിക്കായി എൽ.ഡി.എഫ്"   # optional
    }
    """
    lines = []

    # ── Header ──────────────────────────────────────────────
    category = _escape(data.get("category", ""))
    lines.append(f"🔴 *{category}*")
    lines.append(_escape(DIVIDER))
    lines.append("")

    # ── Points ──────────────────────────────────────────────
    points = data.get("points", [])
    for i, point in enumerate(points):
        icon = BULLET_ICONS[i % len(BULLET_ICONS)]
        title = _escape(point.get("title", ""))
        description = _escape(point.get("description", ""))

        lines.append(f"{icon} *{title}*")

        # First point gets blockquote treatment for emphasis
        if i == 0:
            lines.append(f">{description}")
        else:
            lines.append(description)

        lines.append("")  # blank line between points

    # ── Footer ──────────────────────────────────────────────
    footer = data.get("footer_note")
    if footer:
        lines.append(_escape(DIVIDER))
        lines.append(f"🌟 _{_escape(footer)}_")

    return "\n".join(lines).strip()
