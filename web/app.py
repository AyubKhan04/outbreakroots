"""The OutbreakRoots website.

    streamlit run web/app.py

Streamlit runs the search and works out the numbers. The page itself is one custom
component, built from web/frontend into web/assets.
"""

import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from pipeline.collect import DATA  # noqa: E402
from pipeline.extract import read_rows  # noqa: E402
from search.index import Index  # noqa: E402
from search.model import Embedder  # noqa: E402
from search.similar import search, split_state  # noqa: E402
from web import site_data  # noqa: E402

RESULTS = 8
LONGEST_QUERY = 200

st.set_page_config(page_title="OutbreakRoots: how outbreaks begin in India", page_icon=str(HERE / "static" / "icon.svg"),
                   layout="wide", initial_sidebar_state="collapsed")


@st.cache_resource(show_spinner=False)
def page():
    return st.components.v2.component(
        "outbreakroots",
        html='<div id="root"></div>',
        css=(HERE / "assets" / "site.css").read_text(encoding="utf-8"),
        js=(HERE / "assets" / "site.js").read_text(encoding="utf-8"),
        isolate_styles=False,
    )


@st.cache_resource(show_spinner=False)
def index():
    return Index.load()


@st.cache_resource(show_spinner=False)
def embedder():
    return Embedder()


@st.cache_data(show_spinner=False)
def numbers():
    return site_data.build(index().rows, read_rows(DATA / "facts.csv"), read_rows(DATA / "report_index.csv"))


@st.cache_data(show_spinner=False, max_entries=500)
def find(query, state):
    return [site_data.result(match) for match in search(query, index(), embedder(), RESULTS, state)]


def answer():
    """Search for what the visitor typed. The answer is kept until the next search."""
    asked = st.session_state.site.search
    if not asked:
        return
    query, state = str(asked.get("query", "")).strip()[:LONGEST_QUERY], asked.get("state") or None
    if not query:
        return
    known = {row["name"] for row in numbers()["states"]}
    state = state if state in known else split_state(query)[1]
    try:
        found, error = find(query, state), None
    except Exception:  # The search model could not be downloaded or started.
        found, error = [], "The search model did not load. Try again in a minute."
    st.session_state.answer = {"query": query, "state": state, "results": found, "error": error, "id": asked.get("id")}


page()(key="site", data={"site": numbers(), "answer": st.session_state.get("answer")}, on_search_change=answer)
