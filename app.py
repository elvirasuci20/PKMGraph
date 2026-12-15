import base64
from hashlib import sha256
from pathlib import Path

import streamlit as st

from code_exp.visualize_subgraph import REFERENCE, graph_data
from dashboard.ena import annual_index
from dashboard.pkm_engine import PKMEngine, TitleEvaluator, signature
from dashboard.ui_components import evaluate, snapshot

st.set_page_config(
    page_title="PKMGraph · PIMNAS Analytics", layout="wide", initial_sidebar_state="collapsed"
)


UI = Path(__file__).resolve().parent / "dashboard"
ASSETS = UI / "assets"


# component assets


def encoded(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def load_ui():
    fonts = ""
    for path in sorted(ASSETS.glob("*.woff2")):
        family, spec = path.stem.split("-latin-")
        fonts += f"@font-face{{font-family:'{family.replace('-', ' ').title()}';font-weight:{spec.split('-')[0]};font-display:swap;src:url(data:font/woff2;base64,{encoded(path)}) format('woff2')}}"
    st.html(f"""<style>{fonts}
    .stApp, [data-testid="stAppViewContainer"] {{background:#f3f6fa}}
    [data-testid="stHeader"],[data-testid="stDecoration"],#MainMenu,footer {{display:none}}
    [data-testid="stMainBlockContainer"] {{padding:0!important;max-width:none!important}}
    [data-testid="stMainBlockContainer"] > div > div {{gap:0}}
    </style>""")
    css = "\n".join((UI / name).read_text(encoding="utf-8") for name in ("studio.css", "graph.css", "ena.css"))
    js = "\n".join((UI / name).read_text(encoding="utf-8") for name in ("graph.js", "ena.js", "studio.js"))
    if "function createGraphExplorer(" not in js:
        raise ValueError("Missing createGraphExplorer in dashboard/graph.js")
    revision = sha256((css + "\0" + js).encode()).hexdigest()[:16]
    return st.components.v2.component(
        f"pkmgraph_studio_{revision}",
        html='<div id="studio"></div>',
        css=css,
        js=js,
    )


# cached resources


def data_version():
    index = UI / "ena_metrics.json.gz"
    return (signature(), index.stat().st_mtime_ns if index.exists() else 0, REFERENCE.stat().st_mtime_ns)



@st.cache_resource(max_entries=2, show_spinner=False)
def engine(version):
    return PKMEngine()


@st.cache_resource(max_entries=2, show_spinner=False)
def title_model(version):
    return TitleEvaluator(engine(version))


@st.cache_resource(max_entries=2, show_spinner=False)
def network_metrics(version):
    return annual_index(engine(version))


@st.cache_data(max_entries=2, show_spinner=False)
def dashboard_data(version):
    networks = {
        y: {key: value for key, value in stats.items() if key != "projects"}
        for y, stats in network_metrics(version).items()
    }
    return {"version": sha256(repr(version).encode()).hexdigest(), "networks": networks, **snapshot(engine(version))}


@st.cache_data(max_entries=5, show_spinner=False)
def annual_graph(version, year):
    payload = graph_data(engine(version), [year])
    payload["positions"] = network_metrics(version)[str(year)]["projects"]
    return payload


# component events


def load_graph():
    event = st.session_state["pkm_workspace"].graph
    if not isinstance(event, dict):
        return
    year = event.get("year")
    try:
        version = data_version()
        if type(year) is not int or year not in engine(version).cohorts.Year.values:
            raise ValueError("Unknown graph year")
        payload = annual_graph(version, year)
    except (OSError, ValueError, KeyError) as error:
        payload = {"error": str(error)}
    st.session_state["graph_result"] = {"year": year, **payload}


def score_title():
    request = st.session_state["pkm_workspace"].evaluate
    if not isinstance(request, dict):
        return
    try:
        result = evaluate(title_model(data_version()), request)
    except (OSError, ValueError, KeyError) as error:
        result = {"error": str(error)}
    st.session_state["title_result"] = {"id": request.get("id"), **result}


def main():
    try:
        mount = load_ui()
        data = dashboard_data(data_version())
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
