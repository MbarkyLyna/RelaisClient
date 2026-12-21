"""Docker Compose documentation -> pgvector."""
import os, re, subprocess, pathlib, psycopg, yaml
from fastembed import TextEmbedding

DB = os.environ["DATABASE_URL"]
ROOT = pathlib.Path("/tmp/docs")
_model = None

def embed(texts):
    global _model
    _model = _model or TextEmbedding("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    return [str(v.tolist()) for v in _model.embed(texts)]

def url_of(path):
    rel = path.relative_to(ROOT / "content").with_suffix("").as_posix()
    rel = re.sub(r"/_?index$", "", rel.removeprefix("manuals/"))
    return f"https://docs.docker.com/{rel}/"

def ingest():
    if not ROOT.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/docker/docs", str(ROOT)], check=True)
    files = [p for d in ("content/manuals/compose", "content/reference/compose-file")
             for p in (ROOT / d).rglob("*.md")]
    with psycopg.connect(DB) as c:
        c.execute("CREATE EXTENSION IF NOT EXISTS vector")
        c.execute("CREATE SCHEMA IF NOT EXISTS relais")
        c.execute("DROP TABLE IF EXISTS relais.chunk")
        c.execute("CREATE TABLE relais.chunk(url text, aliases text[], body text, emb vector(384))")
        for p in files:
            text = p.read_text(encoding="utf-8")
            meta, m = {}, re.match(r"---\n(.*?)\n---\n", text, re.S)
            if m:
                meta, text = yaml.safe_load(m[1]) or {}, text[m.end():]
            parts = []
            for section in re.split(r"\n(?=##? )", text):
                parts += [section[i:i + 1200] for i in range(0, len(section), 1000) if section[i:i + 1200].strip()]
            title = meta.get("title", p.stem)
            for body, e in zip(parts, embed([f"{title}\n{b}" for b in parts]) if parts else []):
                c.execute("INSERT INTO relais.chunk VALUES (%s,%s,%s,%s)",
                          (url_of(p), meta.get("aliases") or [], f"{title}\n{body}", e))
    print(len(files), "pages indexed")

def search(query, k=5):
    with psycopg.connect(DB) as c:
        return c.execute("SELECT url, aliases, body, emb <=> %s::vector AS d FROM relais.chunk ORDER BY d LIMIT %s",
                         (embed([query])[0], k)).fetchall()

if __name__ == "__main__":
    ingest()
