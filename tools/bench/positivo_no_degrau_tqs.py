"""Barras de baixo do TQS nos apoios internos em que o fundo da viga muda de cota (D-2705, 24/12/2026).

Importa a pasta de um edifício do TQS (só leitura) e, em cada apoio entre dois vãos com o fundo em degrau, lista as barras de
baixo do desenho da viga: quanto cada ponta passa da face de chegada (em cm e em φ), a dobra da ponta e se a barra da viga
mais alta fica dentro do concreto. Sem processar o edifício.

Uso: python tools/bench/positivo_no_degrau_tqs.py <pasta do edifício do TQS> [outra pasta ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

DEGRAU_CM = 1.0
PERTO = 0.60                                  # m: a barra que passa mais que isso das duas faces corre pelo apoio


def fundo_cm(ent, s: float) -> float:
    """Profundidade do fundo (cm) abaixo do topo mais alto da viga."""
    return 100 * (ent.desnivel(s) + ent.secao(s)[1])


def degraus(ent):
    """(apoio, fundo à esquerda, fundo à direita) dos apoios internos com o fundo em degrau."""
    for ap in ent.apoios:
        if ap.s0 <= ent.s_inicio + 0.05 or ap.s1 >= ent.s_fim - 0.05:
            continue
        e, d = fundo_cm(ent, ap.s0 - 1e-4), fundo_cm(ent, ap.s1 + 1e-4)
        if abs(e - d) >= DEGRAU_CM:
            yield ap, e, d


def chegadas(barras, ap):
    """(barra, vem da esquerda, cm além da face de chegada, dobra na ponta) das barras de baixo que param no apoio."""
    for b in barras:
        if b.face != "inferior":
            continue
        if b.s0 < ap.s0 - PERTO and b.s1 > ap.s1 + PERTO:
            yield b, None, 0.0, 0.0
        elif b.s0 < ap.s0 - 0.05 and ap.s0 - 0.30 <= b.s1 <= ap.s1 + 2.0:
            yield b, True, 100 * (b.s1 - ap.s0), b.gancho_d
        elif b.s1 > ap.s1 + 0.05 and ap.s0 - 2.0 <= b.s0 <= ap.s1 + 0.30:
            yield b, False, 100 * (ap.s1 - b.s0), b.gancho_e


def medir(pasta: str) -> list[str]:
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs.armadura_vigas import armacao_importada
    from estructo.vigas import entrada as en
    ed, _avisos = ep.importar(ep.ler_pasta(pasta), 25.0)
    linhas = []
    for pav in ed.pavimentos:
        for v in getattr(pav, "vigas", []):
            if not getattr(v, "armadura_tqs", None):
                continue
            try:
                ent = en.entrada_da_viga(ed, pav.id, v.id)
                lista = list(degraus(ent))
                barras = armacao_importada(ent, v.armadura_tqs).barras if lista else []
            except (ValueError, KeyError) as erro:
                linhas.append(f"{pav.nome} {v.nome}: não lida ({erro})")
                continue
            for ap, e, d in lista:
                linhas.append(f"{pav.nome} {v.nome} em {ap.nome} ({ap.tipo}, {100 * ap.largura:.0f} cm): fundo {e:.0f} | {d:.0f}")
                for b, da_esquerda, alem, dobra in chegadas(barras, ap):
                    texto = f"    {b.qtd} ø{b.phi:g} C={b.comprimento}"
                    if da_esquerda is None:
                        linhas.append(texto + " corre pelo apoio")
                        continue
                    alta = (e > d) if da_esquerda else (d > e)
                    fora = alta and alem > 100 * ap.largura
                    linhas.append(f"{texto} da viga {'mais funda' if alta else 'mais rasa'}: {alem:.1f} cm além da face "
                                  f"({10 * alem / b.phi:.1f}φ), dobra {dobra:g} cm{', FORA do concreto' if fora else ''}")
    return linhas


def main(argv: list[str]) -> int:
    for pasta in argv[1:]:
        print(f"== {Path(pasta).name}")
        print("\n".join(medir(pasta)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
