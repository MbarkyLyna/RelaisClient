"""Evaluation on real Stack Overflow questions (accepted answer links a Compose doc page)."""
import csv, html, re, sys, httpx
from urllib.parse import urlparse
from .agent import graph
from .kb import search

API = "https://api.stackexchange.com/2.3/"
clean = lambda s: html.unescape(re.sub("<[^>]+>", " ", s))[:1500]
path = lambda u: urlparse(u).path.strip("/")

def cases(n):
    for page in range(1, 11):
        qs = httpx.get(API + "questions", params={"tagged": "docker-compose", "site": "stackoverflow", "sort": "votes",
                       "pagesize": 100, "page": page, "filter": "withbody"}).raise_for_status().json()["items"]
        ids = {q["accepted_answer_id"]: q for q in qs if "accepted_answer_id" in q}
        ans = httpx.get(API + "answers/" + ";".join(map(str, ids)), params={"site": "stackoverflow",
                        "pagesize": 100, "filter": "withbody"}).raise_for_status().json()["items"]
        for a in ans:
            gold = {path(u) for u in re.findall(r'href="(https://docs\.docker\.com/[^"#]+)', a["body"])}
            if gold:
                q = ids[a["answer_id"]]
                yield q["link"], html.unescape(q["title"]) + "\n" + clean(q["body"]), gold
                n -= 1
                if not n:
                    return

def main(n=50):
    rows, scored, hits = [], 0, 0
    for link, question, gold in cases(n):
        docs = search(question)
        known = {path(x) for d in docs for x in [d[0], *d[1]]}
        every = {path(x) for d in search(question, 100000) for x in [d[0], *d[1]]}
        if gold & every:  # skip links to pages outside the knowledge base
            scored += 1
            hits += bool(gold & known)
        out = graph.invoke({"question": question})
        rows.append([link, out["escalate"], out["reply"], ""])
    with open("eval_results.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["question", "escalated", "reply", "correct (manual)"], *rows])
    print(f"questions={len(rows)} recall@5={hits}/{scored} escalated={sum(r[1] for r in rows)}")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 50)
