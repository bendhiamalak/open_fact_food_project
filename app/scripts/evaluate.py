"""La preuve, pour l'équipe et le jury (pas dans l'appli des hôtes).

Compose les paniers de N réservations fictives et revérifie chaque produit à partir des données.

    app\\.venv\\Scripts\\python app\\scripts\\evaluate.py            # 20 réservations
    app\\.venv\\Scripts\\python app\\scripts\\evaluate.py -n 50 --seed 7 --csv preuve.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from welcome_box.data import load_catalog  # noqa: E402
from welcome_box.evaluation import evaluate, make_bookings  # noqa: E402

CHECKS = ["Taille 6–8", "Contrôle allergies", "Contrôle régime", "Sans alcool", "Format et données", "Sans doublon", "Sportif"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-n", type=int, default=20, help="nombre de réservations (20 par défaut)")
    parser.add_argument("--seed", type=int, default=42, help="graine : mêmes réservations à chaque fois")
    parser.add_argument("--csv", type=Path, help="enregistrer le détail dans un fichier CSV")
    args = parser.parse_args()

    df, pools = load_catalog()
    res = evaluate(df, pools, make_bookings(args.n, args.seed))
    familiar, total = res["_familiar"].sum(), res["_familiar_total"].sum()

    print(f"Paniers qui respectent toutes les contraintes : {res['Tout respecté'].sum()} / {len(res)}")
    print(f"Produits familiers vendus dans les deux pays  : {familiar} / {total} ({familiar / max(total, 1):.0%})")
    print(f"Paniers avec un emplacement manquant          : {(res['Manquants'] != '—').sum()} / {len(res)}")
    for check in CHECKS:
        print(f"  {check:20} {res[check].sum():>3} / {len(res)}")

    if args.csv:
        res.drop(columns=["_familiar", "_familiar_total"]).to_csv(args.csv, index=False)
        print(f"Détail enregistré dans {args.csv}")


if __name__ == "__main__":
    main()
