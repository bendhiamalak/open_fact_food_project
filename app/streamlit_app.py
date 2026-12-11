"""Welcome Box — l'appli de l'hôte.

Lancer depuis la racine du dépôt :
    app\\.venv\\Scripts\\streamlit run app/streamlit_app.py
"""

import streamlit as st

st.set_page_config(page_title="Welcome Box", page_icon=":material/house:", layout="wide",
                   initial_sidebar_state="collapsed")

st.navigation(
    [st.Page("views/composer.py", title="Mon panier d'accueil", icon=":material/shopping_basket:", default=True)],
    position="hidden",
).run()
