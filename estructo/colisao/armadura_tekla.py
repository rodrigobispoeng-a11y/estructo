"""TK.4c (D-3650): as barras que o detalhe recebeu do Tekla, no 3D dele. Sem Qt.

`DocumentoDesenho.armadura_tekla` guarda, por posição, o que veio: a bitola e o aço e, se as barras mudaram de lugar ou de quantidade, o eixo de
cada uma no sistema do detalhe. A posição que foi editada depois à mão volta ao 3D de antes: a `assinatura` dela no desenho não confere mais.

    {"2": {"assinatura": [[bitola, quantidade, comprimento em cm], …], "bitola": 10.0, "aco": "50A", "barras": [[barra modelo, [[x, y, z], …]], …]}}
"""
from __future__ import annotations

from dataclasses import replace


def assinatura(doc, marca: int) -> list:
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import relacao_ferros as rf
    return sorted([round(float(f.bitola), 2), fdz.quantidade_total(f), fdz.comprimento_cm(f)] for _i, f in rf._ferros(doc) if f.marca == marca)


def vindas_do_tekla(doc) -> dict[int, dict]:
    """As posições que ainda estão como vieram do Tekla."""
    return {int(m): v for m, v in (doc.armadura_tekla or {}).items() if assinatura(doc, int(m)) == [list(q) for q in v["assinatura"]]}


def aplicar(doc, colocacao):
    """A colocação com as posições que vieram do Tekla."""
    vindas = vindas_do_tekla(doc)
    if not vindas:
        return colocacao
    por_id, usados, saida = {b.id: b for b in colocacao.barras}, set(), []
    for b in colocacao.barras:
        v = vindas.get(b.marca)
        if v is None:
            saida.append(b)
        elif not v.get("barras"):
            saida.append(replace(b, bitola=v["bitola"], aco=v["aco"], pino=None, envolvente=None))
    for m, v in vindas.items():
        for k, (modelo, pontos) in enumerate(v.get("barras") or ()):
            b = por_id.get(modelo) or por_id.get(modelo.rpartition(".")[0])
            if b is None:                                   # o detalhe foi refeito com outras barras
                continue
            ident = modelo if modelo not in usados else f"{modelo}.{k}"
            usados.add(ident)
            colocacao.grupos.setdefault(ident, colocacao.grupos.get(modelo, ()))
            saida.append(replace(b, id=ident, pontos=tuple(tuple(q) for q in pontos), bitola=v["bitola"], aco=v["aco"], pino=None, envolvente=None,
                                 fechada=False))
    colocacao.barras = saida
    return colocacao
