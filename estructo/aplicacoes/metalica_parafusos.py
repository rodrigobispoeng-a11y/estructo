"""Os parafusos que passam demais da porca (AS.2y): o aviso e, na obra lida do arquivo, a troca pelo comprimento comercial que basta. Sem Qt."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from types import SimpleNamespace

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_vistas as mv
from estructo.modelo import pecas_detalhadas as pd

ALEM_MM, DEMAIS_MM = 10.0, 20.0          # o que se deixa para fora da porca (Eng. Rodrigo, 01/01/2027); o que já é comprido demais
NO_LUGAR = 1.0                           # mm: o parafuso do arquivo e o da cena são o mesmo


def _alturas(faces) -> list[float]:
    """As cotas do corpo do arquivo ao longo da haste: cabeça, 0, arruela, porca, ponta."""
    return sorted({round(float(q[2]), 1) for f in faces for q in f})


def _acima(faces) -> list[float]:
    """Delas, as da arruela e da porca, sem a ponta."""
    return [z for z in _alturas(faces) if z > 0.1][:-1]


def aperto(b: mc.Parafuso) -> float:
    """mm das peças que ele aperta. A porca do arquivo não conta: ela pode estar solta, longe das peças, ou dentro delas. Nem a peça
    que só encosta no eixo dele, como a barra que acaba no furo da chapa em que é soldada."""
    em_volta = [c for q in b.pecas for c in q.corpos if _em_volta(b, c)]
    return mv._pega(replace(b, pecas=[SimpleNamespace(corpos=em_volta)])) if em_volta else mv.pega(b)


def _em_volta(b: mc.Parafuso, c) -> bool:
    """O corpo passa do eixo do parafuso, para todo lado, pelo menos o raio dele."""
    x = np.cross(b.d, (1.0, 0.0, 0.0) if abs(b.d[0]) < 0.9 else (0.0, 1.0, 0.0))
    x /= np.linalg.norm(x)
    v = (np.vstack(c.faces) - b.p) @ np.column_stack([x, np.cross(b.d, x)])
    return bool((v.min(0) < -b.ø / 2).all() and (v.max(0) > b.ø / 2).all())


def _da_porca(b: mc.Parafuso) -> float:
    """mm da arruela com a porca: as do arquivo ou as da norma do parafuso."""
    acima = _acima(b.forma.faces) if b.forma is not None else []
    return acima[-1] - acima[0] if len(acima) > 1 else ARRUELA_E_PORCA * b.ø


ARRUELA_E_PORCA = 1.12                   # vezes o diâmetro: as espessuras (`metalica_vistas.parafuso`)


def alem(b: mc.Parafuso) -> float:
    """mm da ponta que sobra com a porca apertada contra as peças."""
    return b.mm - aperto(b) - _da_porca(b)


def comprimento_que_basta(b: mc.Parafuso) -> str:
    """O comercial, de 1/4" em 1/4", que deixa perto de `ALEM_MM` para fora da porca."""
    passo = fb.POLEGADA / 4
    return fb.em_quartos(max(1, round((aperto(b) + _da_porca(b) + ALEM_MM) / passo)))


def compridos(cena: mc.Cena) -> list[mc.Parafuso]:
    return [b for b in cena.parafusos if "mm" not in b.comprimento and b.pecas and alem(b) > DEMAIS_MM]


def aviso(cena: mc.Cena, detalhes) -> str:
    """Os detalhes com parafuso comprido demais, o que sobra dele e o comprimento que basta."""
    do_no = {id(b): d for d in detalhes for n in d.nos for b in getattr(n, "todos", n.parafusos)}
    por: dict[tuple, list] = defaultdict(list)
    for b in compridos(cena):
        d = do_no.get(id(b))
        por[(d.numero, d.nome) if d is not None else (0, ""), b.nome, b.comprimento, comprimento_que_basta(b)].append(alem(b))
    textos = [f"{nome + ': ' if nome else ''}{len(v)} de {ø} × {c}, que passa{'m' if len(v) > 1 else ''} {max(v):.0f} mm da porca; basta{'m' if len(v) > 1 else ''} {novo}"
              for ((_n, nome), ø, c, novo), v in sorted(por.items())]
    return f"parafusos compridos demais, que passam muito dos {ALEM_MM:.0f} mm além da porca: " + "; ".join(textos) + "." if textos else ""


def corrigidos(d: pd.DetalhamentoMetalico, cena: mc.Cena) -> pd.DetalhamentoMetalico:
    """O detalhamento com os parafusos compridos demais no comprimento que basta e a porca encostada nas peças. O do arquivo fica em `era`."""
    longos = compridos(cena)
    if not longos:
        return d
    onde, saida = np.array([b.p for b in longos]), []
    for g in d.parafusos:
        por: dict[tuple, list] = defaultdict(list)
        for x in g.lugares:
            perto = np.linalg.norm(onde - np.array(x[:3], float), axis=1)
            k = int(perto.argmin())
            b = longos[k] if perto[k] < NO_LUGAR and (longos[k].nome, longos[k].comprimento) == (g.diametro, g.comprimento) else None
            por[(comprimento_que_basta(b), round(aperto(b), 1)) if b is not None else ()].append(x)
        saida += [replace(g, lugares=v, **(dict(comprimento=k[0], faces=_apertado(g, *k), era=g.era or g.comprimento) if k else {})) for k, v in por.items()]
    return replace(d, parafusos=saida)


def _apertado(g: pd.ParafusoDetalhado, comprimento: str, pega: float) -> list:
    """O corpo do arquivo com a arruela e a porca em `pega` e a ponta no comprimento novo."""
    if not g.faces:
        return []
    ponta, novo = _alturas(g.faces)[-1], fb.polegadas(comprimento)
    acima = _acima(g.faces)
    sobe = pega - acima[0] if acima else 0.0

    def z(v: float) -> float:
        return v if v < 0.1 else novo if v > ponta - 0.1 else v + sobe
    return [[(x, y, z(w)) for x, y, w in f] for f in g.faces]


def nota(parafusos) -> str:
    """O que a lista diz dos corrigidos. `parafusos`: os `ParafusoDetalhado` da obra."""
    trocas = defaultdict(int)
    for g in parafusos:
        if g.era:
            trocas[g.diametro, g.era, g.comprimento] += len(g.lugares)
    return "Comprimento corrigido, no lugar do que o modelo de fabricação traz: " + "; ".join(
        f"{n} de ø{ø} × {c} (no modelo, {era})" for (ø, era, c), n in sorted(trocas.items())) + "." if trocas else ""


__all__ = ["ALEM_MM", "DEMAIS_MM", "alem", "aviso", "comprimento_que_basta", "compridos", "corrigidos", "nota"]
