from hashlib import sha256

import streamlit as st

from code_exp.visualize_subgraph import REFERENCE, graph_data
from dashboard.pkm_engine import PKMEngine, TitleEvaluator, signature
from dashboard.ui_components import evaluate, load_ui, snapshot

st.set_page_config(
    page_title="PKMGraph · PIMNAS Analytics", layout="wide", initial_sidebar_state="collapsed"
)


# cached resources


@st.cache_resource(max_entries=2, show_spinner=False)
def engine(version):
    return PKMEngine()


@st.cache_resource(max_entries=2, show_spinner=False)
def title_model(version):
    return TitleEvaluator(engine(version))


@st.cache_data(max_entries=2, show_spinner=False)
def dashboard_data(version):
    return {"version": sha256(repr(version).encode()).hexdigest(), **snapshot(engine(version))}


@st.cache_data(max_entries=5, show_spinner=False)
def annual_graph(version, year, alignment_version):
    return graph_data(engine(version), [year])


# component events


def load_graph():
    event = st.session_state["pkm_workspace"].graph
    if not isinstance(event, dict):
        return
    year = event.get("year")
    try:
        version = signature()
        if year not in engine(version).cohorts.Year.values:
            raise ValueError("Unknown graph year")
        payload = annual_graph(version, int(year), REFERENCE.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError) as error:
        payload = {"error": str(error)}
    st.session_state["graph_result"] = {"year": year, **payload}


def score_title():
    request = st.session_state["pkm_workspace"].evaluate
    if not isinstance(request, dict):
        return
    try:
        result = evaluate(title_model(signature()), request)
    except (OSError, ValueError, KeyError) as error:
        result = {"error": str(error)}
    st.session_state["title_result"] = {"id": request.get("id"), **result}


def main():
    mount = load_ui()
    try:
        data = dashboard_data(signature())
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not load the PKMGraph data. Check the repository and notebook export. {error}")
        return
    mount(
        key="pkm_workspace",
        data={
            "db": data,
            "answer": st.session_state.get("title_result"),
            "graph": st.session_state.pop("graph_result", None),
        },
        on_evaluate_change=score_title,
        on_graph_change=load_graph,
    )


if __name__ == "__main__":
    main()
