"""A carga concentrada das áreas de steel deck nas vigas de apoio e no pórtico (AS.9i2, D-4123). Sem Qt.

Uma força por vez, em qualquer ponto do piso. Cada posição é um caso de carga à parte, resolvido no pórtico do edifício; a verificação dos perfis soma
às combinações, uma por vez, as que pedem mais de cada peça. Em cima da viga ela recebe a força inteira, e na ponta em balanço da laje, mais que ela.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import barras_soltas
from estructo.analitico import contrato as ct
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

NAS_PONTAS = 0.05                # m da ponta da peça à carga mais próxima dela
ENTRE = 1.0                      # m, no máximo, entre duas posições; um número par de partes, quatro ou mais, para uma cair no meio
MOTIVO = "carga_concentrada_piso"


@dataclass(frozen=True)
class Posicao:
    macro: str
    peca_id: str
    peca: str
    ocorrencia: int
    x: float                                  # m, no eixo da peça
    ponto: tuple[float, float]
    forca: float                              # kN, com o que a ponta em balanço aumenta


def _com_a_carga(edificio):
    """(macro, valores, face) das áreas de steel deck com carga concentrada."""
    if not any(c.parametros.get("carga_concentrada") for c in edificio.conjuntos_metalicos):
        return
    for c, v, faces in csd.horizontais(edificio):
        if v["carga_concentrada"] and v["linha"] == pr.DECK:
            yield from ((c, v, face) for face in faces)


def fatores(posicoes, comprimento: float, meio_contato: float) -> list[float]:
    """Quanto da força cada apoio recebe com ela em cima dele ou, nos das pontas, na ponta do balanço: P·(1 + c/L)."""
    f = [1.0] * len(posicoes)
    if len(f) > 1:
        for i, vizinho, c in ((0, 1, posicoes[0]), (-1, -2, comprimento - posicoes[-1])):
            f[i] += max(0.0, c - meio_contato) / abs(posicoes[vizinho] - posicoes[i])
    return f


def _ao_longo(x0: float, x1: float) -> list[float]:
    a, b = (x0 + NAS_PONTAS, x1 - NAS_PONTAS) if x1 - x0 > 4 * NAS_PONTAS else ((x0 + x1) / 2,) * 2
    return [float(x) for x in np.unique(np.linspace(a, b, max(4, 2 * math.ceil((b - a) / ENTRE / 2 - 1e-9)) + 1).round(6))]


def posicoes(edificio) -> list[Posicao]:
    """Onde a força se põe: ao longo de cada viga ou barra sob as áreas. Na peça de duas áreas, vale a maior."""
    saida: dict[tuple, Posicao] = {}
    for c, v, face in _com_a_carga(edificio):
        comprimento, largura = float(face.s[-1]), float(face.regiao.bounds[2])
        trechos = []
        for f in csd.faixas(face):
            s = [min(max(a.s, 0.0), comprimento) for a in f.apoios]
            trechos += [(a, max(f.t0, a.t0), min(f.t1, a.t1), k) for a, k in zip(f.apoios, fatores(s, comprimento, v["contato_vao"] / 2))]
        lado = sorted(face.paralelas, key=lambda a: a.s)
        for i, a in enumerate(lado):                                          # ao longo das nervuras a laje também a alcança
            outros = [abs(b.s - a.s) for b in lado if abs(b.s - a.s) > fc.NA_LINHA]
            livre = max((q for q, ponta in ((a.s, i == 0), (largura - a.s, i == len(lado) - 1)) if ponta), default=0.0)
            trechos.append((a, a.t0, a.t1, 1.0 + max(0.0, livre - v["contato_traves"] / 2) / min(outros) if outros else 1.0))
        for a, de, ate, k in trechos:
            peca, eixo = a.peca(edificio)
            for x in _ao_longo(*a.no_eixo(de, ate)):
                p = Posicao(c.nome, a.id, a.nome, a.ocorrencia, x, _no_eixo(eixo, x), v["carga_concentrada"] * k)
                chave = a.tipo, a.id, a.ocorrencia, round(x, 2)
                if chave not in saida or saida[chave].forca < p.forca:
                    saida[chave] = p
    return list(saida.values())


def _no_eixo(eixo, x: float) -> tuple[float, float]:
    for a, b in zip(eixo, eixo[1:]):
        comprimento = math.dist(a[:2], b[:2])
        if x <= comprimento + 1e-9 or b is eixo[-1]:
            t = x / comprimento
            return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        x -= comprimento
    return tuple(eixo[0][:2])


def no_portico(edificio, snap: ct.AnalysisSnapshot) -> tuple[ct.AnalysisSnapshot | None, dict[str, str], list[str]]:
    """(o pórtico só com a força, um caso por posição; {caso: a posição por extenso}; avisos). None quando nenhuma área tem carga concentrada."""
    from estructo.analitico import cargas as cg
    from estructo.unidades import formatar_numero as num
    onde = posicoes(edificio)
    if not onde:
        return None, {}, []
    geo, barras = cg._Geometria(snap), defaultdict(list)
    for b in snap.barras:
        if b.origem and b.origem[0].motivo in ("trecho_viga", barras_soltas.MOTIVO):
            solta = b.origem[0].motivo == barras_soltas.MOTIVO
            barras[b.origem[0].elemento_id, 1 if solta else b.origem[0].ocorrencia].append(b)
    casos, cargas, nomes, fora = [], [], {}, set()
    for i, p in enumerate(onde):
        dela = barras.get((p.peca_id, p.ocorrencia))
        if not dela:
            fora.add(p.peca)
            continue
        pos, p3, _d, bid = min((cg._projecao(geo, b.id, p.ponto) + (b.id,) for b in dela), key=lambda q: (q[2], geo.ordem(q[3])))
        caso, forca = f"Carga concentrada {i + 1}", (0.0, 0.0, -p.forca)
        origem = (ct.OrigemAnalitica(p.peca_id, 1, "carga", None, p.ocorrencia, 1, MOTIVO),)
        casos.append(ct.CasoAnalise(caso, snap.casos[0].conjunto_id, f"{p.macro}: {num(p.forca, 1)} kN em {p.peca}", tipo=cb.VARIAVEL))
        cargas.append(ct.CargaConcentrada(ct.id_curto("CCP", caso, bid), caso, bid, ct.arred(pos), tuple(map(ct.arred, forca)),
                                          tuple(map(ct.arred, cg._transporte((p.ponto[0] - p3[0], p.ponto[1] - p3[1], 0.0), forca))), origem))
        nomes[caso] = f"carga concentrada em {p.peca}, a {num(p.x, 2)} m"
    avisos = [f"Carga concentrada do piso: {', '.join(sorted(fora))} não está no pórtico e não a recebe."] if fora else []
    if not casos:
        return None, {}, avisos
    return replace(snap, casos=tuple(casos), cargas=(), cargas_concentradas=tuple(cargas), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                   deformacoes_impostas=(), hash=""), nomes, avisos


def quem_nao_recebe(edificio) -> list[tuple[str, str]]:
    """[(id da macro, aviso)]: as peças que se dimensionam sem a carga concentrada. Ela só está na verificação dos perfis de aço, fora dos casos do pórtico."""
    from estructo.modelo import barras_de_aco as ba
    from estructo.unidades import formatar_numero as num
    por_macro: dict[str, tuple] = {}
    for c, v, face in _com_a_carga(edificio):
        por_macro.setdefault(c.id, (c.nome, v["carga_concentrada"], []))[2].extend(face.donos)
    concreto = [x for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas)) if not ba.de_aco(x)]
    saida = []
    for ident, (nome, forca, apoios) in por_macro.items():
        tercas = [a for a in apoios if getattr(a.peca(edificio)[0], "transpasses", ())]
        pecas = ([f"nas peças de concreto ({ba._nomes(concreto)})"] if concreto else []) + ["na fundação"] + \
            ([f"nas terças contínuas ({ba._nomes(tercas)})"] if tercas else [])
        onde = f"{', '.join(pecas[:-1])} nem {pecas[-1]}" if len(pecas) > 1 else pecas[0]
        saida.append((ident, f"{nome}: a carga concentrada de {num(forca, 1)} kN não entra {onde}. Some-a à mão ao dimensionar"))
    return saida


def assinatura(edificio, pavimento_id: str | None = None) -> list:
    """Os números da carga nas peças do pavimento ou, sem ele, nas barras soltas. Vazia sem carga concentrada."""
    por_id = {v.id for p in edificio.pavimentos if p.id == pavimento_id for v in p.vigas}
    vigas = {v.id for p in edificio.pavimentos for v in p.vigas}
    return sorted([p.peca_id, p.ocorrencia, "carga concentrada", round(p.x, 6), round(p.forca, 6)] for p in posicoes(edificio)
                  if (p.peca_id in por_id if pavimento_id else p.peca_id not in vigas))
