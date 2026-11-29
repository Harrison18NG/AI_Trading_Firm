"""Versioned agent prompts: prompts/agents/<name>_<version>.md (versioned like code; the original prompts are v1).

    load("research", "v2")  -> the exact prompt text (str.format placeholders such as {max_ideas} intact)

Which version an agent uses in production comes from config.prompt_version(agent) (Model lab "Promote").
"""
from functools import lru_cache
from pathlib import Path

DIR = Path(__file__).resolve().parent / "prompts" / "agents"

# agent -> the prompt files it uses (one version number covers them all)
AGENT_PROMPTS = {
    "research": ("research",),
    "analyst": ("analyst_interpret", "analyst_thesis"),
    "debate": ("debate_opening", "debate_rebuttal", "debate_judge", "debate_case_schema"),
}


@lru_cache(maxsize=64)
def load(name, version="v1"):
    """Prompt text; falls back to v1 for files a version doesn't override (e.g. analyst_v2 may change one step)."""
    p = DIR / f"{name}_{version}.md"
    if not p.exists():
        if version == "v1":
            raise FileNotFoundError(f"Missing prompt file {p.name}")
        return load(name, "v1")
    return p.read_text(encoding="utf-8")


def versions(agent):
    """Versions available for an agent (from the first prompt file's name), e.g. ['v1', 'v2']."""
    first = AGENT_PROMPTS[agent][0]
    return sorted(p.stem[len(first) + 1:] for p in DIR.glob(f"{first}_v*.md"))
