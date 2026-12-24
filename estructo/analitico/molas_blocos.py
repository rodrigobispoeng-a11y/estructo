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

SE.3b (ADR-0021): na opção «discretizada» as estacas entram com as molas do solo a cada metro (`interacao.profundas`) e o vínculo recebe
a rigidez do bloco com os termos cruzados; `esforcos_das_estacas` devolve, do resultado do pórtico, os esforços em cada fuste. Nela o que o
engenheiro informou no pilar ou no bloco mantém a base toda dos critérios, com aviso (D-2795). SE.3d: nela o solo é a média das sondagens
do critério `portico_molas_sondagens`, e as estacas dos outros blocos do edifício entram no recalque.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import contrato as ct

NAO, SOLO, PONTA_PRESA, DISCRETIZADA = 0, 1, 2, 3       # critério `portico_molas_dos_blocos`
SONDAGENS = ("duas", "todas", "simples", "proxima")        # critério `portico_molas_sondagens` (`interacao.perfis`)
NOME = {SOLO: "estacas no meio elástico (Mindlin)", PONTA_PRESA: "estacas com a ponta presa (E·A/L)",
        DISCRETIZADA: "estacas discretizadas, com molas a cada metro"}


@dataclass(frozen=True)
class RigidezBloco:
    k: np.ndarray                         # 5 × 5 (`molas.GLS_BLOCO`), eixos locais do bloco, no centro das cabeças
    centro: tuple[float, float]           # m, local: o centro das cabeças
    z: float                              # m, cota das cabeças
    sondagem: str
    distancia: float                      # m, em planta
    avisos: tuple[str, ...] = ()


@dataclass(frozen=True)
class DadosBloco:
    """O bloco, a sondagem e as estacas (iguais e verticais) prontos para o cálculo das molas."""
    centro: tuple[float, float]           # m, local: o centro das cabeças
    planta: tuple[float, float]           # m, o mesmo no edifício
    z: float                              # m, cota das cabeças
    sondagem: object
    camadas: list
    leituras: list
    tipo: str
    diametro: float
    topo: float                           # m, da boca do furo
    comprimento: float
    avisos: tuple[str, ...]


def dados_do_bloco(projeto, edificio, pavimento, bloco) -> DadosBloco:
    """ValueError com o motivo quando falta dado ou o bloco sai do alcance (D-2740)."""
    from estructo.criterios import valor_efetivo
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
    return DadosBloco(centro, planta, z, sond, camadas, leituras, tipo, float(estacas[0].diametro), topo, float(comprimento),
                      tuple(avisos))


def rigidez(projeto, edificio, pavimento, bloco, modelo: int, memoria: dict | None = None) -> RigidezBloco:
    """A rigidez do bloco pela sondagem mais próxima. ValueError com o motivo quando não dá para calcular."""
    from estructo.fundacoes import molas as fm
    from estructo.fundacoes.estacas import calculadora as ce
    dd = dados_do_bloco(projeto, edificio, pavimento, bloco)
    estacas, centro, sond, leituras, avisos = list(bloco.estacas), dd.centro, dd.sondagem, dd.leituras, list(dd.avisos)
    axiais = {e.k_axial() for e in estacas}                # kN/m; None = não informada (E·A/L da estaca do critério)
    if len(axiais) > 1:
        raise ValueError("estacas de rigidez axial diferente")
    axial = axiais.pop() if modelo == PONTA_PRESA else None
    curta = fm.aviso_sondagem_curta(leituras[-1][0], dd.topo + dd.comprimento, dd.diametro)
    if curta and modelo == SOLO:
        avisos.append(curta[0].lower() + curta[1:].rstrip("."))
    pos = [(e.x - centro[0], e.y - centro[1]) for e in estacas]
    chave = (sond.id, modelo, axial, dd.tipo, round(dd.diametro, 6), round(dd.topo, 6), round(dd.comprimento, 6),
             tuple((round(x, 6), round(y, 6)) for x, y in pos))
    memoria = {} if memoria is None else memoria
    if chave not in memoria:
        grupo = fm.grupo_de_estacas(ce.DadosEstacaIsolada(
            nome=bloco.nome, tipo=dd.tipo, diametro=dd.diametro, topo=dd.topo, ponta=dd.topo + dd.comprimento,
            nivel_agua=sond.nivel_agua, camadas=dd.camadas, spt=leituras), pos)
        flex = grupo.flex_solo if modelo == SOLO else grupo.flex_ponta_presa
        if axial:
            flex = np.eye(len(pos)) / axial
        memoria[chave] = fm.rigidez_do_bloco(flex, grupo.cabeca, pos)
    return RigidezBloco(memoria[chave], centro, dd.z, sond.nome, math.dist(dd.planta, (sond.x, sond.y)), tuple(avisos))


@dataclass(frozen=True)
class FundacaoDiscretizada:
    subestrutura: object                  # `interacao.discretizada.Subestrutura`, no nó do apoio
    sondagem: str                         # os furos usados
    distancia: float                      # m, ao mais próximo
    avisos: tuple[str, ...] = ()


@dataclass(frozen=True)
class _EstacasDoBloco:
    dados: DadosBloco
    fonte: object                         # `interacao.fonte.Fonte`: a estaca no perfil médio das sondagens do bloco
    pos: tuple[tuple[float, float], ...]  # m, no edifício
    carga: float                          # kN por estaca: a admissível do solo (D-2795)


def _estacas(projeto, edificio, pavimento, bloco) -> _EstacasDoBloco:
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.interacao import capacidade, padrao, perfis
    from estructo.fundacoes.interacao.fonte import Fonte, na_mesma_boca
    from estructo.modelo import blocos as mb
    dd = dados_do_bloco(projeto, edificio, pavimento, bloco)
    criterio = valor_efetivo("portico_molas_sondagens", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    par, todos, avisos = padrao.parametros(dd.diametro), perfis.do_edificio(edificio), list(dd.avisos)
    while True:                          # a mais próxima tem de servir; outra que não chega à ponta sai da média, com aviso
        furos = perfis.pesos(todos, dd.planta, SONDAGENS[round(float(criterio))])
        boca = furos[0][0].cota_boca
        topo, ruins = max(boca - dd.z, 0.0), []
        for p, _w in furos[1:]:
            try:
                Fonte(na_mesma_boca(p, boca), dd.tipo, dd.diametro, topo, dd.comprimento, par=par)
            except ValueError as erro:
                ruins.append(p)
                avisos.append(f"{p.nome} fora da média ({erro})")
        if not ruins:
            break
        todos = [p for p in todos if not any(p is r for r in ruins)]
    f = Fonte(furos, dd.tipo, dd.diametro, topo, dd.comprimento, par=par)
    if f.resistencia <= 0.0:
        raise ValueError("NSPT zero em toda a estaca")
    if f.comprimento < dd.comprimento - 1e-6:
        avisos.append(f"as estacas param na rocha sã, com {_n(f.comprimento, 2)} m")
    carga = sum(w * capacidade.estaca(p, dd.tipo, dd.diametro, topo, f.comprimento, par=par).solo for p, w in f.perfis)
    return _EstacasDoBloco(replace(dd, avisos=tuple(avisos)), f, tuple(mb.para_planta(bloco, (e.x, e.y)) for e in bloco.estacas), carga)


def _todas_as_estacas(projeto, edificio) -> dict[str, _EstacasDoBloco | tuple[str, str]]:
    """{id do bloco com pilar: as estacas dele, ou (nome, motivo de não dar para calcular)}, de todos os pavimentos."""
    saida = {}
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", ()) or ():
            if b.pilares and b.estacas:
                try:
                    saida[b.id] = _estacas(projeto, edificio, pav, b)
                except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                    saida[b.id] = (b.nome, str(erro))
    return saida


def discretizada(projeto, edificio, pavimento, bloco, no: tuple[float, float, float],
                 memoria: dict | None = None) -> FundacaoDiscretizada:
    """SE.3b: as estacas do bloco com as molas do solo a cada metro, condensadas no ponto `no` (m, no edifício). As molas verticais são
    as do bloco sob carga centrada, com a carga admissível do solo em cada estaca, também nas dos outros blocos do edifício, que entram
    no recalque (D-2795). `memoria`: a mesma nas chamadas de um edifício."""
    from estructo.fundacoes.interacao import discretizada as dz
    from estructo.fundacoes.interacao import profundas
    memoria = {} if memoria is None else memoria
    if not memoria:
        memoria.update(_todas_as_estacas(projeto, edificio))
    e = memoria.get(bloco.id) or _estacas(projeto, edificio, pavimento, bloco)
    if isinstance(e, tuple):
        raise ValueError(e[1])
    dd, f = e.dados, e.fonte
    outros = [v for ident, v in memoria.items() if ident != bloco.id]
    vizinhas = [(x - dd.planta[0], y - dd.planta[1], v.carga, v.fonte) for v in outros if not isinstance(v, tuple) for x, y in v.pos]
    local = [(x - dd.planta[0], y - dd.planta[1]) for x, y in e.pos]
    grupo = profundas.estacas_do_grupo(f.perfis, dd.tipo, dd.diametro, f.topo, f.comprimento, local, e.carga * len(local),
                                       vizinhas=vizinhas, par=f.par)
    sub = dz.Subestrutura([dz.Estaca(x, y, g.fuste) for (x, y), g in zip(e.pos, grupo)], no, dd.z)
    avisos = dd.avisos + grupo[0].avisos + tuple(f"sem o recalque causado pelo bloco {v[0]}: {v[1]}" for v in outros if isinstance(v, tuple))
    return FundacaoDiscretizada(sub, " e ".join(p.nome for p, _w in f.perfis),
                                min(math.dist(dd.planta, (p.x, p.y)) for p, _w in f.perfis), avisos)


def esforcos_das_estacas(projeto, edificio, snapshot, resultados) -> dict[str, dict[str, list]]:
    """SE.3b: {id do bloco: {caso: [`EsforcosFuste` de cada estaca, na ordem do bloco]}} dos blocos com a fundação discretizada em
    `snapshot`. `resultados`: {caso: resultado do pórtico, com `deslocamentos`}."""
    blocos = {b.id: (pav, b) for pav in edificio.pavimentos for b in (getattr(pav, "blocos", ()) or ())}
    pilar_do_bloco = {p: b.id for _pav, b in blocos.values() for p in b.pilares}
    saida, memoria = {}, {}
    for v in snapshot.vinculos:
        bloco = next((pilar_do_bloco[o.elemento_id] for o in v.origem if o.elemento_id in pilar_do_bloco), None)
        if not v.acopladas or bloco is None:
            continue
        n = snapshot.no(v.no)
        sub = discretizada(projeto, edificio, *blocos[bloco], (n.x, n.y, n.z), memoria).subestrutura
        saida[bloco] = {caso: sub.esforcos(r.deslocamentos[v.no]) for caso, r in resultados.items()}
    return saida


def _vinculo_discretizado(gerador, pav, b, membros, i: int, memoria: dict) -> str:
    """Troca o vínculo `i` pela rigidez acoplada da fundação discretizada; devolve o aviso. O giro em torno do eixo vertical é o do grupo; com uma
    estaca só, que não o resiste, fica o do critério da base dos pilares."""
    informado = b.mola_vertical or any(p.mola_base_horizontal is not None or p.base_articulada_portico
                                       or p.mola_base_rotacao is not None or p.mola_base_vertical is not None
                                       or p.mola_base_torcao is not None for p in membros)
    if informado:
        raise ValueError("mola ou articulação informada no pilar ou no bloco")
    if any(e.k_axial() is not None for e in b.estacas):
        raise ValueError("rigidez axial informada na estaca")
    v = gerador.vinculos[i]
    r = discretizada(gerador.projeto, gerador.ed, pav, b, gerador.xyz(v.no), memoria)
    k = r.subestrutura.k
    antes = dict(v.molas)
    molas = {gl: float(k[a, a]) for a, gl in enumerate(ct.GLS)}
    preso = v.restricoes[5] and len(b.estacas) == 1
    if preso:
        molas.pop("RZ")
    elif len(b.estacas) == 1:
        molas["RZ"] += antes.get("RZ", 0.0)
    limite = 1e-9 * float(np.abs(k).max())
    cruzadas = tuple((ct.GLS[a], ct.GLS[c], float(k[a, c])) for a in range(6) for c in range(a + 1, 6) if abs(k[a, c]) > limite
                     and not (preso and c == 5))
    gerador.vinculos[i] = replace(v, restricoes=(False,) * 5 + (preso,), molas=tuple(sorted(molas.items())),
                                  acopladas=cruzadas, unidade_molas="kN/m e kN·m/rad")
    valores = "; ".join(f"{gl} {_n(molas[gl], 0)}" for gl in ct.GLS if gl in molas)
    return (f"bloco {b.nome}: fundação discretizada pela {r.sondagem}, a {_n(r.distancia, 1)} m: {valores} (kN/m, kN·m/rad, com os "
            "termos cruzados; hipótese D-2795)" + "".join(f"; {a}" for a in r.avisos))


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
                if modelo == DISCRETIZADA:
                    gerador.aviso("P12E6-MOLAS", _vinculo_discretizado(gerador, pav, b, membros, i, memoria), b.id)
                    continue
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
