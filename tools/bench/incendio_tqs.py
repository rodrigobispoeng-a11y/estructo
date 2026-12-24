"""Placar da verificação em incêndio contra o relatório do TQS (INC.4). O FIRE.HTM fica fora do repositório.

    python -m tools.bench.incendio_tqs FIRE.HTM GLOBAL.pk TRRF

FIRE.HTM: relatório do TQS (ESPACIAL/FIRE.HTM da obra); GLOBAL.pk: pickle de (projeto, ResultadoGlobal) com o detalhamento.
Compara a situação e as grandezas de cada vão de viga, laje e lance de pilar.
"""
from __future__ import annotations

import html
import pickle
import re
import sys

TIPOS = ("Vigas", "Lajes", "Pilares")


def linhas(texto: str, pavimentos: list[str]) -> list[tuple[str, str, list[str]]]:
    """[(pavimento, tipo, células)] do FIRE.HTM; o vão seguinte de uma viga repete o título e o tipo dela."""
    corpo = texto[texto.lower().rfind("pavimentos analisados"):]
    saida, pav, tipo, viga = [], "", "", ["", ""]
    for pedaco in re.split(r"(?i)(?=<tr)|(?<=</table>)", corpo):
        if re.match(r"(?i)<tr", pedaco):
            celulas = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c.partition(">")[2]))).strip()
                       for c in re.split(r"(?i)<t[dh]", pedaco)[1:]]
            if celulas and celulas[0] == "Título" or not tipo:
                continue
            if tipo == "Vigas":
                if len(celulas) > 4 and celulas[0]:             # o vão seguinte vem sem título e tipo, ou com eles em branco
                    viga = celulas[:2]
                celulas = viga + celulas[-4:]
            if any(celulas):
                saida.append((pav, tipo, celulas))
            continue
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", pedaco))).strip()
        achados = [p for p in pavimentos if re.search(rf"(^|\W){re.escape(p)}(\W|$)", t)]
        if achados and any(x in t for x in TIPOS):
            pav = max(achados, key=t.rfind)
        tipo = next((x for x in TIPOS if t.endswith(x)), tipo)
    return saida


def _atende(t: str) -> str:
    return "Não atende" if t.startswith("Não") else "Não verificado" if t.startswith("TRF>") else "Atende"


def main(argv: list[str]) -> int:
    from estructo.incendio import verificacao as vi
    projeto, r = pickle.load(open(argv[1], "rb"))
    e = projeto.edificios[0]
    projeto.incendio.trrf = int(argv[2])
    nosso = vi.verificar_edificio(projeto, e, r)
    nomes = {p.id: p.nome for p in e.pavimentos}
    meus: dict[tuple, list] = {}
    for x in nosso.elementos:
        chave = (nomes[x.pavimento_id], vi.TITULOS[x.grupo], x.nome, x.local.split()[-1] if x.grupo == vi.VIGAS else "")
        meus.setdefault(chave, []).append(x)
    dele = linhas(open(argv[0], "rb").read().decode("cp1252"), list(nomes.values()))
    placar: dict[str, list[int]] = {}
    for pav, tipo, c in dele:
        xs = meus.get((pav, tipo, c[0], c[2] if tipo == "Vigas" else ""), [])
        x = xs[0] if xs else None
        igual = x is not None and x.situacao == _atende(c[-1])
        n = placar.setdefault(tipo, [0, 0])
        n[0] += igual
        n[1] += 1
        if not igual or "-v" in argv:
            print("=" if igual else "≠", pav, tipo, " | ".join(c), "×",
                  "sem par" if x is None else (x.situacao, x.motivo, [(v.grandeza, round(v.valor, 1), round(v.minimo, 1))
                                                                      for v in x.verificacoes], dict(x.dados)))
    for tipo, (iguais, total) in placar.items():
        print(f"{tipo}: {iguais} de {total} com a mesma situação")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
