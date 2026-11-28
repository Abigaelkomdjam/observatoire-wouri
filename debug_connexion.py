from observatoire.db import init_db
from observatoire.navigateur import contexte_navigateur, aller_a

init_db()
with contexte_navigateur(headless=False) as ctx:
    page = ctx.new_page()
    rep = aller_a(page, "/connexion")
    print("Statut :", rep.status if rep else None)
    print("URL    :", page.url)
    print("Titre  :", page.title())
    # Liste tous les champs de saisie de la page
    for el in page.query_selector_all("input, button, form"):
        print(el.evaluate("e => e.outerHTML")[:200])
    page.screenshot(path="debug_connexion.png")
    input("Appuie sur Entrée pour fermer le navigateur...")