# Your research (for the Daily pick agent)

Put your own research here: Markdown (`.md`), text (`.txt`) or PDF (`.pdf`, needs `pip install pypdf`).
Then run `python main.py playbook` (or **Desk › Daily pick › Playbook › Re-learn**).

- The agent reads every file in this folder, finds the **patterns that at least two documents share**, and keeps the
  ones it can check on market data (its signal catalogue). Each pattern shows the documents and the exact sentences
  it came from.
- Ideas it can't measure (e.g. "a durable moat") are listed as *not checkable*, never guessed.
- While this folder has no documents of your own, the agent uses the five notes in `samples/` (labelled SAMPLE).
- Your files are **not committed to git** (the repository is public). Only `samples/` and this README are.
