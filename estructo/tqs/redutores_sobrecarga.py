"""D-2079 (OBRA-7, 13/12/2026): o redutor de sobrecarga de cada piso do TQS, do ESPACIAL/FLCARRPO.LST.

A listagem de casos e combinações do pórtico do TQS traz o quadro «Fatores de redução de sobrecarga por piso»: uma
linha por piso (número do piso, redutor, projeto, cota em m, pé-direito, título). O redutor é a fração REDUZIDA da carga
variável daquele piso no caso ACID_R (0,60 = a carga do piso × 0,40), que só entra nas combinações do grupo ELU2
(pilares e fundações). Cada piso vai à ocorrência do pavimento do Estructo com a mesma cota (`Edificio.instancias`);
o pavimento que se repete com redutores diferentes nas ocorrências fica com o MENOR (a favor da segurança), avisado.
Só texto (LST), sem os binários do TQS.
"""
from __future__ import annotations

import re
from pathlib import Path

TITULO = "Fatores de redução de sobrecarga por piso"
TOL_COTA = 0.02          # m: a cota do LST tem 2 casas


def ler(texto: str) -> list[tuple[int, float, float]]:
    """[(piso, redutor, cota em m)] do quadro do FLCARRPO.LST; vazio sem o quadro."""
    linhas = texto.splitlines()
    try:
        k = next(i for i, l in enumerate(linhas) if TITULO in l)
    except StopIteration:
        return []
    saida = []
    padrao = re.compile(r"^\s*(\d+)\s+(-?\d+(?:\.\d+)?)\s+\S+\s+(-?\d+(?:\.\d+)?)\s")
    comecou = False
    for l in linhas[k + 1:]:
        m = padrao.match(l)
        if m:
            comecou = True
            saida.append((int(m.group(1)), float(m.group(2)), float(m.group(3))))
        elif comecou and not l.strip():
            break
    return saida


def importar(edificio, pasta) -> list[str]:
    """Grava `Pavimento.redutor_sobrecarga` pelo FLCARRPO.LST da pasta do edifício do TQS; avisos."""
    arq = Path(pasta) / "ESPACIAL" / "FLCARRPO.LST"
    if not arq.is_file():
        return []
    pisos = ler(arq.read_bytes().decode("latin-1"))
    if not pisos:
        return []
    por_pav: dict[str, list[float]] = {}
    for inst in edificio.instancias():
        r = next((red for _p, red, cota in pisos if abs(cota - inst.cota) <= TOL_COTA), None)
        if r is not None:
            por_pav.setdefault(inst.pavimento_id, []).append(r)
    avisos = []
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    for pav in edificio.pavimentos:
        vals = por_pav.get(pav.id)
        if not vals:
            continue
        pav.redutor_sobrecarga = min(vals)
        if max(vals) - min(vals) > 1e-9:
            avisos.append(f"{nomes[pav.id]}: redutores de sobrecarga diferentes nas repetições no TQS "
                          f"({', '.join(f'{v:.2f}' for v in vals)}); adotado o menor, {min(vals):.2f} (D-2079)")
    if por_pav:
        avisos.append(f"redutor de sobrecarga por piso (pilares e fundações) lido do ESPACIAL/FLCARRPO.LST do TQS em "
                      f"{len(por_pav)} pavimento(s) (D-2079)")
    return avisos
