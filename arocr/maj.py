"""JOUR 5 : mettre le programme à jour sans jamais le casser (version, empreinte, sauvegarde, retour arrière)."""

import hashlib
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

PROTEGES = {"settings.json", "apprentissage.db", "drive-service.json", "journal.log"}


def lire_version(dossier):
    """Lit VERSION et retourne un tuple (date, révision)."""
    dossier = Path(dossier)
    if not dossier.exists() or not dossier.is_dir():
        return ("0000-00-00", "")

    chemin = dossier / "VERSION"

    if not chemin.exists():
        subdirs = [d for d in dossier.iterdir() if d.is_dir()]
        if len(subdirs) == 1 and (subdirs[0] / "VERSION").exists():
            chemin = subdirs[0] / "VERSION"
        else:
            return ("0000-00-00", "")

    contenu = chemin.read_text(encoding="utf-8-sig").strip()

    correspondance = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2})([a-z])",
        contenu,
    )

    if correspondance is None:
        raise ValueError(
            f"Version invalide : {contenu!r}. "
            "Format attendu : 2026-10-21h."
        )

    date_version, revision = correspondance.groups()

    from datetime import date
    date.fromisoformat(date_version)

    return (date_version, revision)


def plus_recente(a, b):
    """Indique si la version a est strictement plus récente que b."""
    return a > b


def sha256_fichier(chemin):
    """Calcule l'empreinte du fichier en le lisant par blocs de 1 Mo."""
    empreinte = hashlib.sha256()

    with open(chemin, "rb") as fichier:
        while True:
            bloc = fichier.read(1024 * 1024)

            if not bloc:
                break

            empreinte.update(bloc)

    return empreinte.hexdigest()


def verifier_archive(chemin_zip, sha_attendu):
    """Compare l'empreinte calculée à l'empreinte attendue."""
    calcule = sha256_fichier(chemin_zip)
    attendu = str(sha_attendu).strip().lower()

    return calcule == attendu


def appliquer_maj(chemin_zip, dossier_prog, sha_attendu):
    """Installe une version plus récente, avec sauvegarde et restauration."""
    from pathlib import PureWindowsPath

    archive = Path(chemin_zip).resolve()
    programme = Path(dossier_prog).resolve()

    if not verifier_archive(archive, sha_attendu):
        raise ValueError("Empreinte incorrecte : mise à jour refusée.")

    if programme.exists() and not programme.is_dir():
        raise ValueError("Le chemin du programme doit être un dossier.")

    with tempfile.TemporaryDirectory() as dossier_temp:
        travail = Path(dossier_temp)
        extraction = travail / "extraction"
        extraction.mkdir()

        with zipfile.ZipFile(archive) as fichier_zip:
            for membre in fichier_zip.infolist():
                nom = membre.filename.replace("\\", "/")
                chemin = Path(nom)
                chemin_windows = PureWindowsPath(nom)

                if (
                    chemin.is_absolute()
                    or chemin_windows.drive
                    or ".." in chemin.parts
                    or ":" in nom
                ):
                    raise ValueError(
                        f"Chemin interdit dans l'archive : {nom}"
                    )

                type_fichier = (membre.external_attr >> 16) & 0o170000
                if type_fichier == 0o120000:
                    raise ValueError(
                        f"Lien symbolique interdit dans l'archive : {nom}"
                    )

                destination = (extraction / nom).resolve()

                if not destination.is_relative_to(extraction.resolve()):
                    raise ValueError(
                        f"Chemin hors du dossier d'extraction : {nom}"
                    )

            fichier_zip.extractall(extraction)

        racine_ext = extraction
        if not (racine_ext / "VERSION").is_file():
            subdirs = [d for d in extraction.iterdir() if d.is_dir()]
            if len(subdirs) == 1 and (subdirs[0] / "VERSION").is_file():
                racine_ext = subdirs[0]
            else:
                raise ValueError("L'archive ne contient pas de fichier VERSION.")

        nouvelle_version = lire_version(racine_ext)
        version_actuelle = lire_version(programme)

        if not plus_recente(nouvelle_version, version_actuelle):
            raise ValueError(
                "La version proposée n'est pas strictement plus récente."
            )

        fichiers = sorted(
            p for p in racine_ext.rglob("*") if p.is_file()
        )

        for source in fichiers:
            relatif = source.relative_to(racine_ext)
            destination = programme / relatif
            courant = destination

            while courant != programme:
                if courant.is_symlink():
                    raise ValueError(
                        f"Destination contenant un lien symbolique : {relatif}"
                    )
                courant = courant.parent

        dossier_sauvegarde = Path(
            tempfile.mkdtemp(prefix="pem_sauvegarde_")
        )
        sauvegarde = dossier_sauvegarde / "programme"
        existait = programme.exists()

        try:
            if existait:
                shutil.copytree(programme, sauvegarde, symlinks=True)
        except Exception:
            shutil.rmtree(dossier_sauvegarde, ignore_errors=True)
            raise

        try:
            programme.mkdir(parents=True, exist_ok=True)
            proteges = {nom.lower() for nom in PROTEGES}

            fichiers.sort(
                key=lambda p: p.relative_to(racine_ext) == Path("VERSION")
            )

            for source in fichiers:
                relatif = source.relative_to(racine_ext)
                destination = programme / relatif

                if (
                    destination.name.lower() in proteges
                    and destination.exists()
                ):
                    continue

                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)

        except Exception:
            try:
                if programme.exists():
                    shutil.rmtree(programme)

                if existait:
                    shutil.copytree(
                        sauvegarde,
                        programme,
                        symlinks=True,
                    )
            except Exception as erreur_restauration:
                raise RuntimeError(
                    "La restauration a échoué. "
                    f"Sauvegarde conservée dans : {dossier_sauvegarde}"
                ) from erreur_restauration

            shutil.rmtree(dossier_sauvegarde, ignore_errors=True)
            raise

        shutil.rmtree(dossier_sauvegarde, ignore_errors=True)
        return nouvelle_version
