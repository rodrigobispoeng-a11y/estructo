"""Área com que o TQS lança as cargas nas lajes nervuradas (D-2995): lê o GREFOR.LST e o LDF de cada planta.

Uso: python tools/bench/area_lancada_nervurada_tqs.py <pasta do edifício do TQS>
Por laje: a área do LDF (m²), a carga lançada no peso próprio, na permanente e na acidental (tf) e carga / área do LDF.
Com carga uniforme, a razão acima de 1,01 vezes a carga por m² mostra a área que o TQS soma. Só leitura; a saída tem dados
da obra e fica no material privado.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CASOS = {2: "peso próprio", 3: "permanente", 4: "acidental"}


def _tabela(texto: str) -> dict[str, list[str]]:
    return {m[1]: m[2].split() for m in re.finditer(r"^(L\w+)\s+(.*)$", texto, re.M)}


def linhas(planta: Path) -> list[tuple]:
    grefor = next((a for a in planta.iterdir() if a.name.upper() == "GREFOR.LST"), None)
    ldf = next((a for a in planta.iterdir() if a.suffix.upper() == ".LDF"), None)
    if grefor is None or ldf is None:
        return []
    texto = grefor.read_text(encoding="latin-1")
    inicio = texto.find("Laje      Carga")
    if inicio < 0:
        return []
    geometria = re.sub(r" -\r?\n\s*", " ", ldf.read_text(encoding="latin-1"))
    areas = {m[1]: float(m[2]) / 1e4 for m in re.finditer(r"^\s+(L\w+)\s.*?AREA\s+([\d.]+)", geometria, re.M)}
    partes = re.split(r"Caso de carregamento\s+(\d+)\s+=+", texto[inicio:])
    casos = {int(partes[i]): _tabela(partes[i + 1]) for i in range(1, len(partes) - 1, 2)}
    saida = []
    for laje, campos in _tabela(partes[0]).items():
        if laje in areas and len(campos) >= 3:              # só as nervuradas trazem a coluna dos módulos
            cargas = [float((casos.get(k, {}).get(laje) or ["0"])[0]) for k in CASOS]
            saida.append((planta.name, laje, areas[laje], *cargas, *(q / areas[laje] for q in cargas)))
    return saida


def main(argv=None) -> int:
    raiz = Path((sys.argv[1:] if argv is None else argv)[0])
    print("planta;laje;area_ldf;pp;permanente;acidental;pp/A;permanente/A;acidental/A")
    for planta in sorted(p for p in raiz.iterdir() if p.is_dir()):
        for q in linhas(planta):
            print(";".join(x if isinstance(x, str) else f"{x:.4f}" for x in q))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
