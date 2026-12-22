"""Run the weekly steps in order as a LangGraph workflow.

    python -m agents.workflow              # everything, starting with new reports
    python -m agents.workflow --offline    # skip the download, use the PDFs already here
    python -m agents.workflow --inbox      # take in the PDFs uploaded to inbox/ instead

Each step is an ordinary program that can also be run alone. The first one that
fails stops the run, so a report is never written from half-finished data, and the
problem is raised as a GitHub Issue when the run is on GitHub.
"""

import argparse
import contextlib
import io
import os
import sys
import traceback
from typing import TypedDict

import requests
from langgraph.graph import END, START, StateGraph

from agents import reviewer
from analysis import report
from pipeline import collect, extract, facts, inbox, label, settle, validate
from search import duplicates, index, patterns

ISSUE_TITLE = "Weekly run stopped"
LABEL_LIMIT = 300  # New comments in one run. The Label workflow handles a large backlog.


class State(TypedDict, total=False):
    offline: bool
    inbox: bool
    log: list
    failed: str  # The name of the step that failed, if one did.
    problem: str


class StepFailed(Exception):
    pass


def collector(state):
    if state.get("offline"):
        print("Skipped, using the PDFs already here")
        return 0
    return inbox.main() if state.get("inbox") else collect.main([])


def embedder(state):
    print(f"Added {index.build(index.outbreaks_to_index())} new sentences to the index")
    return 0


def labeller(state):
    try:
        requests.get(f"{label.OLLAMA}/api/version", timeout=3).raise_for_status()
    except requests.RequestException:
        print("Skipped, because no local model is running. New outbreaks stay unlabelled for now")
        return 0
    return label.main(["--limit", str(LABEL_LIMIT)])


def plain(main):
    return lambda state: main()


STEPS = (
    ("collector", collector),
    ("extractor", plain(extract.main)),
    ("facts", plain(facts.main)),
    ("embedder", embedder),
    ("labeller", labeller),
    ("label_settler", plain(settle.main)),
    ("validator", plain(validate.main)),
    ("duplicate_finder", plain(duplicates.main)),
    ("pattern_finder", plain(patterns.main)),
    ("report_writer", plain(report.main)),
    ("reviewer", plain(reviewer.main)),
)


def node(name, action):
    """Wrap a step so that a failure is recorded instead of ending the program."""

    def run(state):
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
                if action(state):
                    raise StepFailed
            result = {}
        except StepFailed:
            result = {"failed": name, "problem": printed.getvalue()[-3000:]}
        except Exception:  # Any error in a step has to stop the run safely.
            result = {"failed": name, "problem": (printed.getvalue() + traceback.format_exc())[-3000:]}
        output = printed.getvalue().strip()
        print(f"{'FAILED' if result else 'ok'}  {name}: {output.splitlines()[-1] if output else 'done'}", flush=True)
        return {**result, "log": [*state.get("log", []), name]}

    return run


def alert(state):
    """Open an issue about the failure, or add to the one that is already open."""
    repository, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repository or not token:
        print(state["problem"], file=sys.stderr)
        return {}
    run = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repository}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
    # Four spaces make the output a code block that it cannot break out of.
    output = "\n".join(f"    {line}" for line in state["problem"].splitlines())
    text = f"The **{state['failed']}** step failed, so nothing after it ran. [See the run]({run}).\n\n{output}\n"
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    issues = f"https://api.github.com/repos/{repository}/issues"
    found = session.get(issues, params={"state": "open", "per_page": 100}, timeout=30)
    found.raise_for_status()
    same = next((issue for issue in found.json() if issue["title"] == ISSUE_TITLE and "pull_request" not in issue), None)
    sent = session.post(f"{issues}/{same['number']}/comments", json={"body": text}, timeout=30) if same else \
        session.post(issues, json={"title": ISSUE_TITLE, "body": text}, timeout=30)
    sent.raise_for_status()
    return {}


def build(steps=STEPS):
    graph = StateGraph(State)
    for name, action in steps:
        graph.add_node(name, node(name, action))
    graph.add_node("alert", alert)
    graph.add_edge(START, steps[0][0])
    for (name, _), following in zip(steps, [*(n for n, _ in steps[1:]), END]):
        graph.add_conditional_edges(name, lambda state, following=following: "alert" if state.get("failed") else following,
                                    ["alert", following])
    graph.add_edge("alert", END)
    return graph.compile()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the weekly steps in order.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--offline", action="store_true", help="do not look for new reports")
    source.add_argument("--inbox", action="store_true", help="take in the PDFs in inbox/ instead of downloading")
    args = parser.parse_args(argv)
    result = build().invoke({"offline": args.offline, "inbox": args.inbox, "log": []}, {"recursion_limit": len(STEPS) + 5})
    return 1 if result.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
