from observatoire.db import init_db
from observatoire.navigateur import contexte_navigateur, aller_a
from observatoire.espace_client import se_connecter

init_db()
with contexte_navigateur() as ctx:
    page = ctx.new_page()
    se_connecter(page)
    print("Connecté :", page.url)
    print(page.inner_text("main"))