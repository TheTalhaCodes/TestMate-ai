"""Interface Streamlit de TestMate-ai (le « frontend »).

Ce fichier ne contient plus aucune logique métier : il affiche l'interface et
délègue tout le travail à l'API REST via api_client.py.

Lancer (l'API doit tourner dans un autre terminal) :
    streamlit run app.py
"""
import streamlit as st
from dotenv import load_dotenv

from api_client import ApiClient, ApiError

# API_URL et API_TOKEN viennent du fichier .env en local, et des « Secrets » sur
# Streamlit Cloud, qui les transforme en variables d'environnement.
load_dotenv()

st.set_page_config(page_title="TestMate-ai", layout="wide")


@st.cache_resource
def get_client() -> ApiClient:
    """Crée le client HTTP une seule fois et le réutilise entre les clics."""
    return ApiClient()


client = get_client()

st.title("🧪 Générateur de tests Python")

# --- État de l'API ----------------------------------------------------------
def get_health() -> dict | None:
    """Renvoie la réponse de /health, ou None si l'API est injoignable."""
    try:
        return client.health()
    except ApiError:
        return None


health = get_health()
if health is None and not client.is_local:
    # API hébergée gratuitement : elle s'endort après quelques minutes sans visite.
    with st.spinner("L'API se réveille, cela peut prendre une minute..."):
        client.wait_until_up()
    health = get_health()

# Si l'API ne répond pas, on laisse le bouton : le clic affichera l'erreur.
sandbox_enabled = health is None or health.get("sandbox_enabled", True)

with st.sidebar:
    st.subheader("Backend")
    st.caption(f"API : `{client.base_url}`")
    if health is not None:
        st.success("API en ligne")
    else:
        st.error("API injoignable")
        if client.is_local:
            st.markdown(
                "Lance-la dans un autre terminal :\n\n"
                "```\nuvicorn api.main:app --reload\n```"
            )
    st.button("🔄 Revérifier")

# --- Upload ---------------------------------------------------------------
uploaded = st.file_uploader("Choisis un fichier .py", type=["py"])
if uploaded:
    source = uploaded.read().decode("utf-8")

    # Nouveau fichier : on oublie les tests du fichier précédent.
    if st.session_state.get("source") != source:
        st.session_state["source"] = source
        st.session_state.pop("tests", None)
        st.session_state.pop("analysis", None)

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Code source")
        st.code(source, language="python")

    if st.button("🚀 Générer les tests", type="primary"):
        with st.spinner("Génération en cours (appel à l'API)..."):
            try:
                result = client.generate(source)
            except ApiError as err:
                st.error(str(err))
            else:
                st.session_state["tests"] = result["tests"]
                st.session_state["analysis"] = result["analysis"]

    if "tests" in st.session_state:
        with col2:
            st.subheader("Tests générés")
            st.code(st.session_state["tests"], language="python")

        with st.expander("Structure détectée (analyse AST)"):
            st.json(st.session_state["analysis"])

        st.download_button(
            "⬇️ Télécharger les tests",
            data=st.session_state["tests"],
            file_name="test_generated.py",
        )

        if not sandbox_enabled:
            st.info(
                "L'exécution des tests est désactivée dans la version en ligne, "
                "car elle demande Docker. Pour les lancer chez toi, enregistre ton "
                "code sous le nom `module_under_test.py` à côté de "
                "`test_generated.py`, puis lance `pytest test_generated.py`."
            )
        elif st.button("▶️ Exécuter dans le sandbox"):
            run_result = None
            with st.spinner("Exécution dans Docker (via l'API)..."):
                try:
                    run_result = client.run(source, st.session_state["tests"])
                except ApiError as err:
                    st.error(str(err))

            if run_result is not None:
                if run_result["success"]:
                    st.success("✅ Tous les tests passent")
                else:
                    st.error("❌ Certains tests échouent")

                st.text(run_result["stdout"])
                if run_result["stderr"]:
                    st.text(run_result["stderr"])
