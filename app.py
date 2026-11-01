import streamlit as st
from pathlib import Path
from src.generator import generate_tests
from src.sandbox import run_in_sandbox

st.set_page_config(page_title="Py Test Generator", layout="wide")
st.title("🧪 Générateur de tests Python")

# Upload
uploaded = st.file_uploader("Choisis un fichier .py", type=["py"])
if uploaded:
    source = uploaded.read().decode("utf-8")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Code source")
        st.code(source, language="python")

    if st.button("🚀 Générer les tests", type="primary"):
        with st.spinner("Génération en cours..."):
            result = generate_tests(source)
        st.session_state["tests"] = result["tests"]
        st.session_state["analysis"] = result["analysis"]

    if "tests" in st.session_state:
        with col2:
            st.subheader("Tests générés")
            st.code(st.session_state["tests"], language="python")

        st.download_button(
            "⬇️ Télécharger les tests",
            data=st.session_state["tests"],
            file_name="test_generated.py",
        )

        if st.button("▶️ Exécuter dans le sandbox"):
            with st.spinner("Exécution dans Docker..."):
                run_result = run_in_sandbox(source, st.session_state["tests"])

            if run_result["success"]:
                st.success("✅ Tous les tests passent")
            else:
                st.error("❌ Certains tests échouent")

            st.text(run_result["stdout"])
            if run_result["stderr"]:
                st.text(run_result["stderr"])