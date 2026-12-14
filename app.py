from hashlib import sha256

import streamlit as st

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


# component events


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
        data={"db": data, "answer": st.session_state.get("title_result")},
        on_evaluate_change=score_title,
    )


if __name__ == "__main__":
    main()
