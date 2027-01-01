"""Production d'une vague de l'EPHC trimestrielle pour le lab, hors de ~/data (LAB-23).

Construit les tables d'entrée (persona, hogar, familia) d'un trimestre avec ``build_input_dataframes(store=False)``, puis
les écrit, avec une fiche de provenance (``fiche.json``, ``PROVENANCE.md``) et leurs empreintes SHA256, dans ::

    <racine>/ephc/paraguay-<période>/<AAAAMMJJ-HHMM>_<commit>/

La racine est ``$PUBLIC_POLICY_LABS_DATA`` ou, à défaut, ``~/.local/share/public-policy-labs`` (même rangement que les
productions EHCVM du lab). Rien n'est écrit sous ``~/data`` : la commande refuse une racine qui s'y trouve. Le fichier
source (tableur EPHC déclaré dans ``raw_data.ini``, section ``[paraguay]``, clé ``ehpc``) n'est que lu.

Usage ::

    python -m openfisca_paraguay_data.produire --period 2025-Q3
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import os
import shutil
import subprocess
from importlib import metadata
from pathlib import Path

import click

from openfisca_paraguay_data.builder import build_input_dataframes
from openfisca_paraguay_data.tools import get_ephc_file_path, get_latest_period

logger = logging.getLogger(__name__)

RACINE_PAR_DEFAUT = Path.home() / ".local/share/public-policy-labs"
DONNEES_EN_LECTURE_SEULE = Path.home() / "data"
POIDS = {"persona": "peso_persona", "hogar": "peso_hogar", "familia": "peso_familia"}

PROVENANCE = """# EPHC trimestrielle {periode} — tables d'entrée d'openfisca-paraguay pour le lab PROTÉGÉ (LAB-23)

- Produit le {date} par `python -m openfisca_paraguay_data.produire --period {periode}`, openfisca-paraguay-data
  {version_data} (commit {commit}), openfisca-paraguay {version_modele}.
- Source (lecture seule) : `{source}` ({octets} octets, SHA256 {sha_source}), feuille `{feuille}`.
  Ce tableur est une **copie transmise et retraitée** (Ernesto Rodríguez), pas une diffusion de l'INE : provenance non
  documentée, colonnes de revenu lues par inférence faute de dictionnaire (guide paraguay,
  docs/notes/enquetes-genealogie.md).
- Sorties ({n_sorties}) et SHA256 : voir `fiche.json`. Effectifs : {effectifs}. Population pondérée (persona) :
  {population:,.0f}.
- Limites : trimestre annualisé (salaire répété sur douze mois, pas d'aguinaldo) ; seuls les salariés ont un revenu ;
  pas de calage.
- Diffusion : lab protégé seulement (Keycloak, Q246 b), jamais une instance publique ; licence à confirmer tant que la
  provenance du tableur n'est pas établie (les microdonnées publiées par l'INE sont sous licence de données ouvertes).
"""


def sha256(path: Path) -> str:
    """Empreinte SHA256 d'un fichier."""
    digest = hashlib.sha256()
    with path.open("rb") as flux:
        for bloc in iter(lambda: flux.read(1 << 20), b""):
            digest.update(bloc)
    return digest.hexdigest()


def commit_du_paquet() -> str:
    """Commit court du dépôt d'openfisca-paraguay-data (``nogit`` hors d'un checkout, ``+modifie`` si sale)."""
    dossier = Path(__file__).resolve().parent
    git = shutil.which("git")
    if git is None:
        return "nogit"
    try:
        commit = subprocess.run(  # noqa: S603
            [git, "-C", str(dossier), "rev-parse", "--short=7", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        sale = subprocess.run(  # noqa: S603
            [git, "-C", str(dossier), "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "nogit"
    return f"{commit}+modifie" if sale else commit


def version(paquet: str) -> str:
    """Version installée d'un paquet (``absent`` sinon)."""
    try:
        return metadata.version(paquet)
    except metadata.PackageNotFoundError:
        return "absent"


def racine_des_sorties(racine: Path | None = None) -> Path:
    """Racine des productions ; refuse ~/data (lecture seule)."""
    racine = (
        Path(racine or os.environ.get("PUBLIC_POLICY_LABS_DATA") or RACINE_PAR_DEFAUT)
        .expanduser()
        .resolve()
    )
    if racine.is_relative_to(DONNEES_EN_LECTURE_SEULE.resolve()):
        msg = f"racine sous ~/data refusée (lecture seule) : {racine}"
        raise ValueError(msg)
    return racine


def feuille_de(periode: str) -> str:
    """``2025-Q3`` → ``25-III`` (nom de feuille du tableur)."""
    annee, trimestre = periode.split("-Q")
    return f"{annee[2:]}-{'I' * int(trimestre) if int(trimestre) < 4 else 'IV'}"


def produire(
    periode: str | None = None,
    racine: Path | None = None,
    maintenant: dt.datetime | None = None,
) -> Path:
    """Construit une vague et l'écrit avec sa fiche ; rend le dossier de production."""
    periode = periode or get_latest_period()
    racine = racine_des_sorties(racine)
    maintenant = maintenant or dt.datetime.now().astimezone().replace(microsecond=0)
    commit = commit_du_paquet()
    source = Path(get_ephc_file_path())
    tables = build_input_dataframes(period=periode, store=False)

    annee = periode.split("-")[0]
    dossier = (
        racine
        / "ephc"
        / f"paraguay-{periode}"
        / f"{maintenant:%Y%m%d-%H%M}_{commit.split('+')[0]}"
    )
    dossier.mkdir(parents=True, exist_ok=False)
    sorties = {}
    for entite, table in tables.items():
        chemin = dossier / f"{entite}_{annee}.parquet"
        table.to_parquet(chemin, index=False)
        sorties[chemin.name] = sha256(chemin)

    effectifs = {entite: len(table) for entite, table in tables.items()}
    persona = tables.get("persona")
    population = (
        float(persona[POIDS["persona"]].sum())
        if persona is not None and POIDS["persona"] in persona
        else 0.0
    )
    fiche = {
        "date": maintenant.isoformat(),
        "enquete": {
            "pays": "paraguay",
            "nom": "EPHC trimestrielle",
            "periode": periode,
        },
        "source": {
            "chemin": str(source),
            "sha256": sha256(source),
            "octets": source.stat().st_size,
            "feuille": feuille_de(periode),
            "diffusion_ine": False,
        },
        "openfisca_paraguay_data": {
            "version": version("openfisca-paraguay-data"),
            "commit": commit,
        },
        "openfisca_paraguay": version("openfisca-paraguay"),
        "provisoire": True,
        "instance": "lab protégé seulement (Keycloak)",
        "sorties": sorties,
        "effectifs": effectifs,
        "population_ponderee_persona": round(population),
    }
    (dossier / "fiche.json").write_text(
        json.dumps(fiche, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (dossier / "PROVENANCE.md").write_text(
        PROVENANCE.format(
            periode=periode,
            date=f"{maintenant:%d/%m/%Y %H:%M}",
            version_data=fiche["openfisca_paraguay_data"]["version"],
            commit=commit,
            version_modele=fiche["openfisca_paraguay"],
            source=source,
            octets=fiche["source"]["octets"],
            sha_source=fiche["source"]["sha256"],
            feuille=fiche["source"]["feuille"],
            n_sorties=len(sorties),
            effectifs=", ".join(f"{k} {v}" for k, v in effectifs.items()),
            population=population,
        ),
        encoding="utf-8",
    )
    logger.info("production écrite : %s", dossier)
    return dossier


@click.command()
@click.option(
    "-p",
    "--period",
    default=None,
    help="Trimestre (ex. 2025-Q3) ; défaut : le plus récent du tableur.",
)
@click.option(
    "--racine",
    type=click.Path(path_type=Path),
    default=None,
    help="Racine des productions (défaut : $PUBLIC_POLICY_LABS_DATA ou ~/.local/share/public-policy-labs).",
)
def main(period, racine):
    """Produit une vague EPHC (tables parquet + fiche de provenance) hors de ~/data."""
    logging.basicConfig(level=logging.INFO)
    click.echo(produire(period, racine))


if __name__ == "__main__":
    main()
