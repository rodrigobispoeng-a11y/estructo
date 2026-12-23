"""P.12e6: molas dos blocos sobre estacas na base do pórtico, pela sondagem (interação solo-estrutura; decisão do
Eng. Rodrigo de 13/12/2026). Sem Qt.

O motor é o da calculadora de molas (`fundacoes.molas`, P.12e4): vertical pela flexibilidade do grupo (Aoki & Lopes,
1975, Mindlin) ou pela estaca com a ponta presa (E·A/L), horizontal e giro da cabeça em meio de Winkler. Aqui entram as
estacas reais do bloco e o nó do apoio do pórtico: a rigidez do bloco rígido é levada das cabeças das estacas ao nó
(o topo do bloco, em geral) e aos eixos do edifício. As cinco molas são independentes, como as do pórtico do TQS («ELA»).

Hipóteses (D-2740): sondagem mais próxima em planta (D-750); tipo e comprimento das estacas pelos critérios
`estacas_tipo` e `estacas_comprimento` quando a estaca não o tem (D-255); sem efeito de grupo na horizontal, sem o contato
do bloco com o solo e sem interação entre blocos (D-2691); a torção (RZ) fica com o critério da base dos pilares.

Vale o que o engenheiro informou: mola do pilar ou do bloco e base articulada não são trocadas
(com vários pilares no bloco, as do primeiro, a regra do apoio único da D-1964). O bloco sem sondagem, com
estacas diferentes ou inclinadas, ou com a ponta abaixo do fim do furo, fica com a base dos critérios, com aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import contrato as ct

NAO, SOLO, PONTA_PRESA = 0, 1, 2          # critério `portico_molas_dos_blocos`
NOME = {SOLO: "estacas no meio elástico (Mindlin)", PONTA_PRESA: "estacas com a ponta presa (E·A/L)"}


@dataclass(frozen=True)
class RigidezBloco:
    k: np.ndarray                         # 5 × 5 (`molas.GLS_BLOCO`), eixos locais do bloco, no centro das cabeças
    centro: tuple[float, float]           # m, local: o centro das cabeças
    z: float                              # m, cota das cabeças
    sondagem: str
    distancia: float                      # m, em planta
    avisos: tuple[str, ...] = ()


def rigidez(projeto, edificio, pavimento, bloco, modelo: int, memoria: dict | None = None) -> RigidezBloco:
    """A rigidez do bloco pela sondagem mais próxima. ValueError com o motivo quando não dá para calcular."""
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes import molas as fm
    from estructo.fundacoes.estacas import calculadora as ce
    from estructo.fundacoes.estacas import detalhe as de
    from estructo.fundacoes.recalques import sondagem_mais_proxima
    from estructo.modelo import blocos as mb
    estacas = list(bloco.estacas or ())
    if not estacas:
        raise ValueError("bloco sem estacas")
    if any(abs(e.inclinacao) > 1e-9 for e in estacas):
        raise ValueError("estacas inclinadas")
    if len({(round(e.diametro, 4), e.comprimento) for e in estacas}) > 1:
        raise ValueError("estacas de diâmetros ou comprimentos diferentes")
    axiais = {e.k_axial() for e in estacas}                # kN/m; None = não informada (E·A/L da estaca do critério)
    if len(axiais) > 1:
        raise ValueError("estacas de rigidez axial diferente")
    axial = axiais.pop() if modelo == PONTA_PRESA else None

    def criterio(chave):
        return valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id, elemento=bloco.id).valor
    centro = (sum(e.x for e in estacas) / len(estacas), sum(e.y for e in estacas) / len(estacas))
    planta = mb.para_planta(bloco, centro)
    sond, boca = sondagem_mais_proxima(edificio, *planta)
    if sond is None:
        raise ValueError("sem sondagem lançada no edifício")
    camadas = [ce.CamadaSolo(float(c.topo), float(c.base), c.tipo) for c in sond.camadas if c.tipo]
    leituras = [(float(z), float(n)) for z, n in sond.nspt if n is not None]
    if not camadas or not leituras:
        raise ValueError(f"a {sond.nome} não tem camadas classificadas ou NSPT")
    avisos = []
    z = mb.cota_do_topo(bloco, pavimento.cota) - float(bloco.altura) + float(bloco.embutimento)
    topo = boca - z
    if topo < -1e-6:
        avisos.append(f"cabeça das estacas acima da boca da {sond.nome}: topo na boca")
    topo = max(topo, 0.0)
    comprimento = estacas[0].comprimento
    if not comprimento:
        comprimento = float(criterio("estacas_comprimento"))
        avisos.append(f"comprimento das estacas pelo critério ({_n(comprimento, 1)} m)")
    tipo = de.TIPO_DO_NOME[str(criterio("estacas_tipo"))]
    curta = fm.aviso_sondagem_curta(leituras[-1][0], topo + float(comprimento), float(estacas[0].diametro))
    if curta and modelo == SOLO:
        avisos.append(curta[0].lower() + curta[1:].rstrip("."))
    pos = [(e.x - centro[0], e.y - centro[1]) for e in estacas]
    chave = (sond.id, modelo, axial, tipo, round(estacas[0].diametro, 6), round(topo, 6), round(float(comprimento), 6),
             tuple((round(x, 6), round(y, 6)) for x, y in pos))
    memoria = {} if memoria is None else memoria
    if chave not in memoria:
        grupo = fm.grupo_de_estacas(ce.DadosEstacaIsolada(
            nome=bloco.nome, tipo=tipo, diametro=float(estacas[0].diametro), topo=topo, ponta=topo + float(comprimento),
            nivel_agua=sond.nivel_agua, camadas=camadas, spt=leituras), pos)
        flex = grupo.flex_solo if modelo == SOLO else grupo.flex_ponta_presa
        if axial:
            flex = np.eye(len(pos)) / axial
        memoria[chave] = fm.rigidez_do_bloco(flex, grupo.cabeca, pos)
    return RigidezBloco(memoria[chave], centro, z, sond.nome, math.dist(planta, (sond.x, sond.y)), tuple(avisos))


def no_ponto(k: np.ndarray, angulo: float, d: tuple[float, float, float]) -> np.ndarray:
    """A rigidez `k` (5 × 5, eixos locais, ponto C) nos eixos do edifício e no ponto P do mesmo corpo rígido, com
    d = C − P (m, eixos do edifício): K_P = Tᵀ·R·K·Rᵀ·T, u_C = u_P + θ × d."""
    c, s = math.cos(angulo), math.sin(angulo)
    r = np.array([[c, -s, 0, 0, 0], [s, c, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, c, -s], [0, 0, 0, s, c]], dtype=float)
    dx, dy, dz = d
    t = np.eye(5)
    t[0, 4], t[1, 3] = dz, -dz
    t[2, 3], t[2, 4] = dy, -dx
    return t.T @ r @ k @ r.T @ t


def aplicar(gerador) -> None:
    """Troca a base dos critérios pelas molas do bloco nos vínculos do pórtico (depois do apoio único, D-1964)."""
    from estructo.fundacoes import molas as fm
    from estructo.modelo import blocos as mb
    modelo = round(gerador.p("portico_molas_dos_blocos"))
    if modelo == NAO:
        return
    pilares = {p.id: p for p in gerador.ed.pilares}
    por_pilar = {}
    for i, v in enumerate(gerador.vinculos):
        for o in v.origem:
            if o.motivo in ("base_pilar", "base_bloco"):
                por_pilar.setdefault(o.elemento_id, set()).add(i)
    memoria: dict = {}
    for pav in gerador.ed.pavimentos:
        for b in sorted(getattr(pav, "blocos", ()) or (), key=lambda x: (x.nome, x.id)):
            membros = sorted((pilares[i] for i in b.pilares if i in pilares), key=lambda p: (p.nome, p.id))
            if not membros:
                continue
            nos = set().union(*(por_pilar.get(p.id, set()) for p in membros))
            if len(nos) != 1 or any(p.id not in por_pilar for p in membros):
                gerador.aviso("P12E6-MOLAS", f"bloco {b.nome}: sem um apoio só para os pilares dele; base pelos critérios, "
                              "sem as molas da sondagem", b.id)
                continue
            [i] = nos
            try:
                r = rigidez(gerador.projeto, gerador.ed, pav, b, modelo, memoria)
            except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                gerador.aviso("P12E6-MOLAS", f"bloco {b.nome}: sem as molas da sondagem, base pelos critérios ({erro})", b.id)
                continue
            v = gerador.vinculos[i]
            x, y, z = gerador.xyz(v.no)
            cx, cy = mb.para_planta(b, r.centro)
            m = fm.molas_da_rigidez("", no_ponto(r.k, b.angulo, (cx - x, cy - y, r.z - z)))
            novas = {"UX": m.kh_x, "UY": m.kh_y, "UZ": m.kz, "RX": m.kr_x, "RY": m.kr_y}
            p = membros[0]                                      # o vínculo do apoio único é o do primeiro pilar (D-1964)
            if p.mola_base_horizontal is not None:
                novas.pop("UX"), novas.pop("UY")
            if p.base_articulada_portico or p.mola_base_rotacao is not None:
                novas.pop("RX"), novas.pop("RY")
            if p.mola_base_vertical is not None or (len(membros) > 1 and b.mola_vertical):
                novas.pop("UZ")
            if not novas:
                continue
            restricoes = tuple(preso and gl not in novas for gl, preso in zip(ct.GLS, v.restricoes))
            molas = tuple(sorted({**dict(v.molas), **novas}.items()))
            gerador.vinculos[i] = replace(v, restricoes=restricoes, molas=molas, unidade_molas="kN/m e kN·m/rad")
            valores = "; ".join(f"{gl} {_n(k, 0)}" for gl, k in novas.items())
            gerador.aviso("P12E6-MOLAS", f"bloco {b.nome}: molas da {r.sondagem}, a {_n(r.distancia, 1)} m, {NOME[modelo]}: "
                          f"{valores} (kN/m e kN·m/rad; hipótese D-2740)" + "".join(f"; {a}" for a in r.avisos), b.id)


def _n(v: float, casas: int) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, casas)
