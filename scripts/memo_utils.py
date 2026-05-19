import re
import yaml
from pathlib import Path
from datetime import datetime


def load_config():
    """Load config.yaml from the repo's config/ folder."""
    here = Path(__file__).resolve().parent
    config_path = here.parent / "config" / "config.yaml"
    if not config_path.is_file():
        raise FileNotFoundError(
            f"config.yaml not found at {config_path}. "
            f"Copy config/config.yaml.example to config/config.yaml and fill it in."
        )
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _format_to_strftime(fmt: str) -> str:
    """Convert Obsidian date format tokens to Python strftime format."""
    return (
        fmt
        .replace("YYYY", "%Y")
        .replace("MM", "%m")
        .replace("DD", "%d")
        .replace("dddd", "%A")
        .replace("ddd", "%a")
    )


def _apply_template(template_content: str, date: datetime) -> str:
    """Replace Templater {{date:...}} tokens with actual values."""
    def replace_token(m):
        fmt = m.group(1)
        fmt = re.sub(r'\[([^\]]+)\]', r'\1', fmt)
        fmt = (fmt
            .replace("GGGG", "%G")
            .replace("YYYY", "%Y")
            .replace("MM", "%m")
            .replace("DD", "%d")
            .replace("WW", "%V")
            .replace("dddd", "%A")
            .replace("ddd", "%a")
        )
        return date.strftime(fmt)

    return re.sub(r'\{\{date:([^}]+)\}\}', replace_token, template_content)


def find_daily_note(date: datetime, config: dict) -> Path:
    """Return the Path for the daily note on the given date (may not exist yet)."""
    fmt = _format_to_strftime(config["daily_note_format"])
    relative = date.strftime(fmt) + config["daily_note_extension"]
    vault = Path(config["vault_path"])
    folder = config.get("daily_note_folder", "")
    if folder:
        return vault / folder / relative
    return vault / relative


def _create_from_template(note_path: Path, date: datetime, config: dict):
    """Create a new daily note. If journal_template points at an existing file
    inside the vault, use it (with Templater {{date:...}} tokens expanded);
    otherwise fall back to a minimal frontmatter-only file."""
    vault = Path(config["vault_path"])
    template_rel = config.get("journal_template", "") or ""

    content = None
    if template_rel:
        template_path = vault / template_rel
        if template_path.is_file():
            raw = template_path.read_text(encoding="utf-8")
            content = _apply_template(raw, date)

    if content is None:
        date_str = date.strftime("%Y-%m-%d")
        content = f"---\ndate: {date_str}\n---\n"

    note_path.parent.mkdir(parents=True, exist_ok=True)
    note_path.write_text(content, encoding="utf-8")


def write_memo(text: str, config: dict, timestamp: datetime = None,
               header_suffix: str = "") -> Path:
    """Append a timestamped memo to today's daily note under the configured
    section header. Creates the daily note (from journal_template if set) if
    it doesn't exist. Returns the path of the daily note that was written."""
    if timestamp is None:
        timestamp = datetime.now()

    note_path = find_daily_note(timestamp, config)
    time_str = timestamp.strftime("%H:%M")

    body = text.rstrip()
    indented_body = "\n  ".join(body.split("\n"))
    suffix = (" " + header_suffix.strip()) if header_suffix.strip() else ""
    entry = f"- `{time_str}`{suffix}\n  {indented_body}"

    header = config["memo_section_header"]

    if not note_path.exists():
        _create_from_template(note_path, timestamp, config)

    content = note_path.read_text(encoding="utf-8")
    lines = content.splitlines()

    memo_start = None
    for i, line in enumerate(lines):
        if line.strip() == header:
            memo_start = i
            break

    if memo_start is None:
        stripped = content.rstrip("\n")
        new_content = stripped + f"\n\n{header}\n\n{entry}\n"
    else:
        section_end = len(lines)
        for i in range(memo_start + 1, len(lines)):
            if re.match(r'^#{1,6} ', lines[i]):
                section_end = i
                break

        before = lines[:section_end]
        after = lines[section_end:]

        while before and before[-1].strip() == "":
            before.pop()

        new_lines = before + ["", entry]
        if after:
            new_lines = new_lines + [""] + after

        new_content = "\n".join(new_lines)

    new_content = new_content.rstrip("\n") + "\n"
    note_path.write_text(new_content, encoding="utf-8")
    return note_path
