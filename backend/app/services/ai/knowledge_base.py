import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

REQUIRED_FIELDS = ("id", "topic", "title", "text", "keywords")


@dataclass(frozen=True)
class KBEntry:
    id: str
    topic: str
    title: str
    text: str
    keywords: tuple[str, ...]

    def searchable_text(self) -> str:
        return " ".join([self.title, self.topic, self.text, *self.keywords])

    def as_prompt_block(self) -> str:
        return f"[{self.id}] {self.title}: {self.text}"


class KnowledgeBaseError(ValueError):
    pass


def corpus_hash(entries: list[KBEntry]) -> str:
    """Changes whenever any entry's content changes; part of every cache key."""
    digest = hashlib.sha256()
    for e in sorted(entries, key=lambda e: e.id):
        digest.update(json.dumps([e.id, e.topic, e.title, e.text, list(e.keywords)]).encode())
    return digest.hexdigest()[:16]


def load_knowledge_base(kb_dir: Path) -> list[KBEntry]:
    paths = sorted(kb_dir.glob("*.json"))
    if not paths:
        raise KnowledgeBaseError(f"No knowledge base files found in {kb_dir}")
    entries: list[KBEntry] = []
    seen: set[str] = set()
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = [f for f in REQUIRED_FIELDS if not data.get(f)]
        if missing:
            raise KnowledgeBaseError(f"{path.name} is missing fields: {', '.join(missing)}")
        if data["id"] in seen:
            raise KnowledgeBaseError(f"Duplicate KB id {data['id']} in {path.name}")
        seen.add(data["id"])
        entries.append(
            KBEntry(
                id=data["id"],
                topic=data["topic"],
                title=data["title"],
                text=data["text"],
                keywords=tuple(data["keywords"]),
            )
        )
    return entries
