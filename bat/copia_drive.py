#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
copia_drive.py

Còpia setmanal a Google Drive amb 35 dies d'historial (6 còpies).

Fa un ZIP per setmana amb la data al nom (COPIA_AAAA-MM-DD.zip) dins la
carpeta COPIA_SETMANAL del Drive. Desa el SHA-256 de cada zip en un fitxer
al costat. Quan la nova còpia està verificada, esborra la setena més
antiga. En mode --check no escriu res i només diu què faria.

Ús:
  python copia_drive.py --config config/ORIGENS.txt [--dest RUTA|auto]
                           [--date AAAA-MM-DD] [--keep 6] [--check] [--subdir COPIA_SETMANAL]

Codis de sortida:
  0  fet (o --check correcte)
  1  error de configuració o de paràmetres
  2  no hi ha cap fitxer a copiar
  3  el zip d'aquesta data ja existeix (no se sobreescriu)
  4  la verificació del zip ha fallat (no es fa rotació)

Només fa servir la biblioteca estàndard de Python 3 (zipfile, hashlib).
No instal·la res. No envia res a la xarxa.
"""

import argparse
import errno
import hashlib
import os
import re
import shutil
import string
import sys
import zipfile
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# Carpetes que no entren mai, a cap regla. Són còpia d'eines o de tercers.
SEMPRE_FORA = (".git", "node_modules", "__pycache__", ".venv", "venv")

# Extensions de document i de codi per a la paraula clau DOCS del config.
DOCS = (
    "pdf,doc,docx,odt,rtf,txt,md,xls,xlsx,ods,csv,ppt,pptx,odp,"
    "json,yml,yaml,toml,ini,cfg,conf,xml,sql,eml,msg,"
    "html,htm,css,js,cjs,mjs,ts,tsx,jsx,py,bat,ps1,sh,ipynb,tex"
)

# Extensions que ja van comprimides: es guarden sense tornar a comprimir.
SENSE_COMPRIMIR = {
    "jpg", "jpeg", "png", "gif", "webp", "heic", "mp4", "mov", "m4v", "webm",
    "mp3", "m4a", "aac", "ogg", "zip", "7z", "rar", "gz", "xz", "bz2",
    "pdf", "docx", "xlsx", "pptx", "odt", "ods", "odp", "jar", "apk", "woff2",
}

RE_ZIP = re.compile(r"^COPIA_(\d{4}-\d{2}-\d{2})\.zip$")
RE_INVALID = re.compile(r"^\.COPIA_\d{4}-\d{2}-\d{2}\.zip\.part\.INVALID$")
EXTLLARG = 240  # a partir d'aquí es fa servir el prefix \\?\ de Windows

# Google Drive per a ordinadors anomena la carpeta segons l'idioma.
# Sempre es compara en minúscules. Aquesta llista és l'única font de noms.
NOMS_DRIVE = ("my drive", "la meva unitat", "mi unidad")


def llarg(p):
    """Ruta llarga de Windows, si cal."""
    if os.name != "nt" or p.startswith("\\\\?\\"):
        return p
    p2 = os.path.abspath(p)
    if len(p2) >= EXTLLARG:
        if p2.startswith("\\\\"):
            return "\\\\?\\UNC\\" + p2[2:]
        return "\\\\?\\" + p2
    return p2


def sha256(ruta):
    h = hashlib.sha256()
    with open(llarg(ruta), "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def humà(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return "%.2f %s" % (n, u)
        n /= 1024.0


TZ_FALLBACK = False
CENS_BLOQUEJATS = []
CENS_ERRORS = []


def ara():
    global TZ_FALLBACK
    try:
        return datetime.now(ZoneInfo("Europe/Madrid"))
    except Exception:
        TZ_FALLBACK = True
        return datetime.now().astimezone()


def fitxer_bloquejat(error):
    return (getattr(error, "winerror", None) in (5, 32, 33)
            or error.errno in (errno.EACCES, errno.EPERM))


def invalids_antics(carpeta, avui):
    """Només fitxers .INVALID reconeguts dins de la subcarpeta de còpia."""
    limit = avui - timedelta(days=14)
    for nom in os.listdir(carpeta):
        if not RE_INVALID.fullmatch(nom):
            continue
        ruta = os.path.join(carpeta, nom)
        if os.path.isfile(llarg(ruta)) and datetime.fromtimestamp(
                os.path.getmtime(llarg(ruta)), tz=avui.tzinfo) < limit:
            yield ruta



class Regla:
    def __init__(self, num, ruta, exts, max_mb):
        self.num = num
        self.ruta = ruta
        self.exts = exts          # None = tot
        self.max_bytes = max_mb * 1024 * 1024 if max_mb else 0

    def __str__(self):
        e = "*" if self.exts is None else "%d ext" % len(self.exts)
        m = "cap" if not self.max_bytes else "%d MB" % (self.max_bytes // (1024 * 1024))
        return "%02d %s | %s | max %s" % (self.num, self.ruta, e, m)


def llegeix_config(ruta_cfg):
    """Retorna (regles, exclusions)."""
    regles = []
    exclou = []
    if not os.path.isfile(ruta_cfg):
        raise SystemExit("[ERROR] No trobo el config: %s" % ruta_cfg)
    with open(ruta_cfg, "r", encoding="utf-8-sig") as fh:
        for n, linia in enumerate(fh, 1):
            s = linia.strip()
            if not s or s.startswith("#"):
                continue
            if s.upper().startswith("EXCLOU "):
                patró = s[7:].strip()
                if patró:
                    exclou.append(patró)
                continue
            parts = [x.strip() for x in s.split("|")]
            if len(parts) < 1 or not parts[0]:
                raise SystemExit("[ERROR] Línia %d del config no té ruta: %s" % (n, s))
            ruta = os.path.expandvars(os.path.expanduser(parts[0]))
            ext_raw = parts[1] if len(parts) > 1 else "*"
            max_raw = parts[2] if len(parts) > 2 else "0"
            if not os.path.isabs(ruta) and not os.path.exists(ruta):
                raise SystemExit("[ERROR] Línia %d: la ruta no és absoluta ni existeix: %s" % (n, ruta))
            if ext_raw.strip().upper() in ("*", "", "TOT"):
                exts = None
            else:
                e = ext_raw.strip()
                if e.upper() == "DOCS":
                    e = DOCS
                exts = {x.strip().lower().lstrip(".") for x in e.split(",") if x.strip()}
                if not exts:
                    exts = None
            try:
                max_mb = int(max_raw)
            except ValueError:
                raise SystemExit("[ERROR] Línia %d: MAX_MB no és un nombre: %s" % (n, max_raw))
            regles.append(Regla(len(regles) + 1, ruta, exts, max_mb))
    if not regles:
        raise SystemExit("[ERROR] El config no té cap regla.")
    return regles, exclou


def fora_per_exclusio(rel, exclou):
    r = rel.replace("\\", "/").lower()
    for patró in exclou:
        p = patró.replace("\\", "/").lower()
        if p in r:
            return True
    return False


def cens(regles, exclou, verbose=True):
    """Llista els fitxers que entren. Retorna (llista, per_regla)."""
    fitxers = []
    per_regla = []
    for r in regles:
        n = 0
        b = 0
        falten = 0
        if not os.path.isdir(r.ruta):
            if verbose:
                print("[FALTA] %s" % r.ruta)
            per_regla.append((r, 0, 0, "FALTA"))
            continue
        base = r.ruta.rstrip("\\/")
        nom = os.path.basename(base) or "ARREL"
        for dp, dn, fn in os.walk(base):
            rel_dir = os.path.relpath(dp, base)
            rel_dir = "" if rel_dir == "." else rel_dir
            fora = [d for d in dn if d in SEMPRE_FORA or fora_per_exclusio(
                os.path.join(rel_dir, d), exclou)]
            dn[:] = [d for d in dn if d not in fora]
            for f in fn:
                ext = os.path.splitext(f)[1].lower().lstrip(".")
                if r.exts is not None and ext not in r.exts:
                    continue
                rel = os.path.join(rel_dir, f) if rel_dir else f
                if fora_per_exclusio(rel, exclou):
                    continue
                p = os.path.join(dp, f)
                arc = "%02d_%s/%s" % (r.num, nom, rel.replace("\\", "/"))
                try:
                    st = os.stat(llarg(p))
                except OSError as e:
                    falten += 1
                    if fitxer_bloquejat(e):
                        CENS_BLOQUEJATS.append((p, arc, str(e)))
                    else:
                        CENS_ERRORS.append((p, str(e)))
                    continue
                if r.max_bytes and st.st_size > r.max_bytes:
                    continue
                fitxers.append((p, arc, st.st_size, ext))
                n += 1
                b += st.st_size
        per_regla.append((r, n, b, "OK"))
    return fitxers, per_regla


def resol_dest(dest):
    """Troba on és el Drive. Retorna la carpeta arrel o None.

    Reconeix el nom en anglès (My Drive), en català (La meva unitat) i en
    castellà (Mi unidad), a qualsevol lletra de disc i sense distingir
    majúscules.
    """
    if dest and dest.lower() != "auto":
        d = os.path.expandvars(os.path.expanduser(dest))
        return d if os.path.isdir(d) else None
    entorn = os.environ.get("COPIA_DRIVE_DEST")
    if entorn and os.path.isdir(os.path.expandvars(entorn)):
        return os.path.expandvars(entorn)
    casa = os.path.expanduser("~")
    for nom in NOMS_DRIVE:
        c = os.path.join(casa, "Google Drive", nom)
        if os.path.isdir(c):
            return c
    c = os.path.join(casa, "Google Drive")
    if os.path.isdir(c):
        return c
    for nom in NOMS_DRIVE:
        c = os.path.join(casa, nom)
        if os.path.isdir(c):
            return c
    for lletra in string.ascii_uppercase:
        arrel = lletra + ":\\"
        if not os.path.exists(arrel):
            continue
        for nom in NOMS_DRIVE:
            c = os.path.join(arrel, nom)
            if os.path.isdir(c):
                return c
        try:
            if os.path.isdir(arrel):
                for d in os.listdir(arrel):
                    if d.lower() in NOMS_DRIVE and os.path.isdir(os.path.join(arrel, d)):
                        return os.path.join(arrel, d)
        except OSError:
            pass
    return None


def llista_zips(carpeta):
    zips = []
    if not os.path.isdir(carpeta):
        return zips
    for f in os.listdir(carpeta):
        m = RE_ZIP.match(f)
        if m:
            zips.append(f)
    return sorted(zips)


def main():
    ap = argparse.ArgumentParser(description="Còpia setmanal a Google Drive")
    ap.add_argument("--config", required=True)
    ap.add_argument("--dest", default="auto")
    ap.add_argument("--subdir", default="COPIA_SETMANAL")
    ap.add_argument("--date", default=None, help="data del zip (AAAA-MM-DD). Per defecte, avui.")
    ap.add_argument("--keep", type=int, default=6, help="Còpies a conservar (per defecte: 6 còpies, 35 dies).")
    ap.add_argument("--check", action="store_true", help="No copia res: només diu què faria.")
    args = ap.parse_args()

    if args.keep < 1:
        print("[ERROR] --keep ha de ser 1 o més.")
        return 1
    try:
        dia = date.fromisoformat(args.date) if args.date else ara().date()
    except ValueError:
        print("[ERROR] --date ha de ser AAAA-MM-DD.")
        return 1

    regles, exclou = llegeix_config(args.config)
    print("=== COPIA SETMANAL v7 · %s ===" % ara().strftime("%Y-%m-%d %H:%M:%S %z"))
    if TZ_FALLBACK:
        print("[AVÍS] Europe/Madrid no disponible; faig servir l'hora local. Es registrarà al log.")
    print("Config: %s" % os.path.abspath(args.config))
    print("Regles: %d" % len(regles))
    for r in regles:
        print("   " + str(r))
    if exclou:
        print("Exclusions: %s" % ", ".join(exclou))

    arrel = resol_dest(args.dest)
    if not arrel:
        print("[FALTA] No trobo cap carpeta de Google Drive (My Drive, La meva unitat o Mi unidad).")
        print("        Passa --dest RUTA o defineix COPIA_DRIVE_DEST.")
        return 1
    carpeta = os.path.join(arrel, args.subdir)
    print("Destí: %s" % carpeta)

    t0 = ara()
    fitxers, per_regla = cens(regles, exclou)
    if CENS_BLOQUEJATS:
        print("[AVÍS] %d fitxers bloquejats durant el cens." % len(CENS_BLOQUEJATS))
    if CENS_ERRORS:
        print("[ERROR] %d fitxers amb error durant el cens." % len(CENS_ERRORS))
    total = sum(f[2] for f in fitxers)
    print("")
    print("--- Què hi entra ---")
    for r, n, b, estat in per_regla:
        print("[%s] %02d %-60s %6d fitxers  %10s" % (estat, r.num, r.ruta, n, humà(b)))
    print("TOTAL: %d fitxers, %s (cens en %.1f s)" % (len(fitxers), humà(total), (ara() - t0).total_seconds()))

    nom = "COPIA_%s.zip" % dia.isoformat()
    final = os.path.join(carpeta, nom)
    shas = final + ".sha256"
    existents = llista_zips(carpeta)

    if args.check:
        print("")
        print("--- --check: no s'escriu res ---")
        print("Zip que es faria: %s" % final)
        print("Ja existeix aquest zip? %s" % ("SI, s'aturaria" if os.path.exists(final) else "NO"))
        print("Zips ara a la carpeta: %s" % (", ".join(existents) if existents else "(cap)"))
        quedarien = sorted(existents + [nom])[-args.keep:]
        fora = [z for z in existents if z not in quedarien]
        print("Es quedarien (%d): %s" % (args.keep, ", ".join(quedarien)))
        print("S'esborrarien: %s" % (", ".join(fora) if fora else "(cap)"))
        print("Espai lliure al destí: %s" % humà(shutil.disk_usage(arrel).free))
        return 0

    if len(fitxers) == 0:
        print("[ERROR] No hi ha cap fitxer a copiar.")
        return 2

    if os.path.exists(final):
        print("[ERROR] Ja existeix %s. No se sobreescriu." % nom)
        return 3

    os.makedirs(carpeta, exist_ok=True)
    tmp = os.path.join(carpeta, "." + nom + ".part")
    print("")
    print("--- Fent el zip ---")
    print("Temporal: %s" % tmp)
    bloquejats = list(CENS_BLOQUEJATS)
    altres_errors = list(CENS_ERRORS)
    with zipfile.ZipFile(llarg(tmp), "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for i, (p, arc, sz, ext) in enumerate(fitxers, 1):
            try:
                if ext in SENSE_COMPRIMIR:
                    z.write(llarg(p), arc, compress_type=zipfile.ZIP_STORED)
                else:
                    z.write(llarg(p), arc, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
            except OSError as e:
                if fitxer_bloquejat(e):
                    bloquejats.append((p, arc, str(e)))
                    print("[BLOQUEJAT] No s'ha pogut llegir %s: %s" % (p, e))
                else:
                    altres_errors.append((p, str(e)))
                    print("[ERROR] No s'ha pogut afegir %s: %s" % (p, e))
            if i % 500 == 0:
                print("   %d/%d" % (i, len(fitxers)))
    if bloquejats:
        print("[AVÍS] %d fitxers bloquejats; es llistaran al log." % len(bloquejats))
    if altres_errors:
        print("[ERROR] %d errors de còpia diferents de fitxers bloquejats." % len(altres_errors))

    print("--- Verificant ---")
    ok = True
    motiu = ""
    try:
        with zipfile.ZipFile(llarg(tmp), "r") as z:
            dolent = z.testzip()
            if dolent is not None:
                ok = False
                motiu = "CRC dolent a %s" % dolent
            noms = set(z.namelist())
        esperats = {f[1].replace("\\", "/") for f in fitxers}
        omesos = {arc for _, arc, _ in bloquejats}
        if ok and altres_errors:
            ok = False
            motiu = "%d errors de còpia no atribuïbles a fitxers bloquejats" % len(altres_errors)
        if ok and noms != esperats - omesos:
            ok = False
            motiu = "diferència de noms: %d falten, %d sobren" % (
                len((esperats - omesos) - noms), len(noms - (esperats - omesos)))
    except Exception as e:
        ok = False
        motiu = "no s'ha pogut obrir el zip: %s" % e

    if not ok:
        dolent = tmp + ".INVALID"
        os.replace(tmp, dolent)
        print("[FALLA] %s" % motiu)
        print("[ATURAT] El zip no val. No es fa rotació. Queda a %s" % dolent)
        return 4

    os.replace(tmp, final)
    h = sha256(final)
    with open(llarg(shas), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%s  %s\n" % (h, nom))
    mida = os.path.getsize(llarg(final))
    print("[OK] Verificat: %d entrades, %s; %d fitxers bloquejats omesos" % (len(noms), humà(mida), len(bloquejats)))
    print("[OK] SHA-256 %s" % h)

    print("")
    print("--- Rotació ---")
    tots = llista_zips(carpeta)
    queden = tots[-args.keep:]
    esborrats = []
    for zi in tots:
        if zi not in queden:
            zp = os.path.join(carpeta, zi)
            try:
                os.remove(llarg(zp))
                esborrats.append(zi)
                if os.path.exists(llarg(zp + ".sha256")):
                    os.remove(llarg(zp + ".sha256"))
                print("[ESBORRAT] %s (verificat el nou abans)" % zi)
            except OSError as e:
                print("[AVÍS] No s'ha pogut esborrar %s: %s" % (zi, e))
    if not esborrats:
        print("(cap: encara no hi ha més de %d còpies)" % args.keep)
    print("Es queden: %s" % ", ".join(queden))

    log = os.path.join(carpeta, "COPIA_SETMANAL_LOG.txt")
    with open(llarg(log), "a", encoding="utf-8", newline="\n") as fh:
        fh.write("%s | %s | %d entrades | %s | SHA-256 %s | esborrats: %s | bloquejats: %d\n" % (
            ara().strftime("%Y-%m-%d %H:%M:%S %z"), nom, len(noms), humà(mida), h,
            ",".join(esborrats) if esborrats else "-", len(bloquejats)))
        if TZ_FALLBACK:
            fh.write("[AVÍS] Europe/Madrid no disponible: hora local utilitzada.\n")
        for ruta, _, error in bloquejats:
            fh.write("[BLOQUEJAT] %s | %s\n" % (ruta, error))
    for ruta in invalids_antics(carpeta, ara()):
        try:
            os.remove(llarg(ruta))
            print("[ESBORRAT] .INVALID antic: %s" % ruta)
        except OSError as e:
            print("[AVÍS] No s'ha pogut esborrar .INVALID: %s" % e)
    print("Log: %s" % log)
    print("FET")
    return 0


if __name__ == "__main__":
    sys.exit(main())
