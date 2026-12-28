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
do critério `portico_molas_sondagens` ou a escolhida no bloco (SE.7b), e as estacas dos outros blocos do edifício entram no recalque.

SE.3e: `com_reacoes` refaz essas molas com as reações verticais do pórtico já carregado (critério `portico_molas_iteracoes`), e
`envoltoria_das_estacas` resolve os dois modelos, de molas mínimas e máximas, e dá os esforços extremos de cada fuste (D-2797).

SE.3f: as sapatas entram por `molas_sapatas`, com o critério `portico_sapatas_no_solo`.

SE.3c: o critério `portico_bloco_das_estacas` põe o bloco em malha entre os pilares e as estacas (`interacao.bloco_flexivel`, D-2880).
SE.3f3: o bloco flexível com vários pilares tem um nó por pilar, no lugar do apoio único (D-2881), e os termos entre dois deles vão em `Vinculo.entre_nos`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from itertools import combinations

import numpy as np

from estructo.analitico import contrato as ct

NAO, SOLO, PONTA_PRESA, DISCRETIZADA = 0, 1, 2, 3       # critério `portico_molas_dos_blocos`
SONDAGENS = ("duas", "todas", "simples", "proxima")        # critério `portico_molas_sondagens` (`interacao.perfis`)
NOME = {SOLO: "estacas no meio elástico (Mindlin)", PONTA_PRESA: "estacas com a ponta presa (E·A/L)",
        DISCRETIZADA: "estacas discretizadas, com molas a cada metro"}
PORTICO, MINIMO, MAXIMO = "portico", "minimo", "maximo"     # fim do nome dos critérios `portico_molas_vertical_…` e `…_horizontal_…`
CODIGO = "P12E6-MOLAS"
CARGA = "molas_carga:"                    # parâmetro do snapshot: kN por estaca do bloco, da reação do pórtico
TOLERANCIA = 0.01                         # da carga por estaca, entre duas voltas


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
    from estructo.fundacoes.interacao import perfis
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
    sond, boca = sondagem_mais_proxima(edificio, *planta, bloco)
    if sond is None:
        raise ValueError("a sondagem escolhida não existe mais no edifício" if perfis.da_fundacao(bloco, "")[1] else "sem sondagem lançada no edifício")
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
    subestrutura: object                  # `interacao.discretizada.Subestrutura`, nos nós do apoio
    sondagem: str                         # os furos usados
    distancia: float                      # m, ao mais próximo
    avisos: tuple[str, ...] = ()


@dataclass(frozen=True)
class _EstacasDoBloco:
    dados: DadosBloco
    fonte: object                         # `interacao.fonte.Fonte`: a estaca no perfil médio das sondagens do bloco
    pos: tuple[tuple[float, float], ...]  # m, no edifício
    carga: float                          # kN por estaca: a admissível do solo (D-2795) ou a da reação do pórtico (SE.3e)


def _estacas(projeto, edificio, pavimento, bloco) -> _EstacasDoBloco:
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.interacao import capacidade, padrao, perfis
    from estructo.fundacoes.interacao.fonte import fonte_no_ponto
    from estructo.modelo import blocos as mb
    dd = dados_do_bloco(projeto, edificio, pavimento, bloco)
    criterio = valor_efetivo("portico_molas_sondagens", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    par = padrao.parametros(dd.diametro)
    regra, furo = perfis.da_fundacao(bloco, SONDAGENS[round(float(criterio))])
    f, novos = fonte_no_ponto(perfis.do_edificio(edificio), dd.planta, regra, dd.z, dd.tipo, dd.diametro,
                              dd.comprimento, par=par, sondagem=furo)
    avisos = [*dd.avisos, *novos]
    carga = sum(w * capacidade.estaca(p, dd.tipo, dd.diametro, f.topo, f.comprimento, par=par).solo for p, w in f.perfis)
    return _EstacasDoBloco(replace(dd, avisos=tuple(avisos)), f, tuple(mb.para_planta(bloco, (e.x, e.y)) for e in bloco.estacas), carga)


def todas_as_estacas(projeto, edificio) -> dict[str, _EstacasDoBloco | tuple[str, str]]:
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


def fatores(projeto, edificio, modelo: str = PORTICO) -> tuple[float, float]:
    """(sobre o CRV, sobre o CRH) no `modelo`: o pórtico do edifício, as molas mínimas ou as máximas."""
    from estructo.criterios import valor_efetivo
    return tuple(float(valor_efetivo(f"portico_molas_{lado}_{modelo}", projeto.criterios, edificio.norma, edificio=edificio.id).valor)
                 for lado in ("vertical", "horizontal"))


def discretizada(projeto, edificio, pavimento, bloco, no,
                 memoria: dict | None = None, modelo: str = PORTICO) -> FundacaoDiscretizada:
    """SE.3b: as estacas do bloco com as molas do solo a cada metro, condensadas no ponto `no` (m, no edifício) ou,
    no bloco flexível, num ponto por pilar dele: `no` é então a sequência deles. As molas verticais são
    as do bloco sob carga centrada, com a carga admissível do solo em cada estaca, também nas dos outros blocos do edifício, que entram
    no recalque (D-2795). `memoria`: a mesma nas chamadas de um edifício; a de `_com_cargas` traz as cargas das reações. `modelo`: os
    fatores sobre as molas."""
    from estructo.fundacoes.interacao import discretizada as dz
    from estructo.fundacoes.interacao import profundas
    memoria = {} if memoria is None else memoria
    if not memoria:
        memoria.update(todas_as_estacas(projeto, edificio))
    e = memoria.get(bloco.id) or _estacas(projeto, edificio, pavimento, bloco)
    if isinstance(e, tuple):
        raise ValueError(e[1])
    dd, f = e.dados, e.fonte
    outros = [v for ident, v in memoria.items() if ident != bloco.id]
    vizinhas = [(x - dd.planta[0], y - dd.planta[1], v.carga, v.fonte) for v in outros if not isinstance(v, tuple) for x, y in v.pos]
    local = [(x - dd.planta[0], y - dd.planta[1]) for x, y in e.pos]
    grupo = profundas.estacas_do_grupo(f.perfis, dd.tipo, dd.diametro, f.topo, f.comprimento, local, e.carga * len(local),
                                       vizinhas=vizinhas, par=f.par)
    crv, crh = fatores(projeto, edificio, modelo)
    nos = [tuple(no)] if np.ndim(no) == 1 else [tuple(q) for q in no]
    malha, do_bloco = _malha_do_bloco(projeto, edificio, pavimento, bloco, e, nos)
    if malha is None and len(nos) > 1:
        raise ValueError("o bloco rígido tem um apoio só")
    sub = dz.Subestrutura([dz.Estaca(x, y, g.fuste.com_fatores(crv, crh)) for (x, y), g in zip(e.pos, grupo)], nos[0], dd.z, malha)
    avisos = dd.avisos + do_bloco + grupo[0].avisos + tuple(f"sem o recalque causado pelo bloco {v[0]}: {v[1]}" for v in outros if isinstance(v, tuple))
    return FundacaoDiscretizada(sub, " e ".join(p.nome for p, _w in f.perfis),
                                min(math.dist(dd.planta, (p.x, p.y)) for p, _w in f.perfis), avisos)


def _secoes_do_flexivel(projeto, edificio, pavimento, bloco) -> list | None:
    """As seções dos pilares (m, no edifício), na ordem do bloco, se ele é flexível pelo critério `portico_bloco_das_estacas` (D-2880); None no rígido."""
    from estructo.criterios import valor_efetivo
    from estructo.modelo import blocos as mb
    from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
    escolha = str(valor_efetivo("portico_bloco_das_estacas", projeto.criterios, edificio.norma, edificio=edificio.id, elemento=bloco.id).valor)
    if len(bloco.estacas) < 2 or escolha == "rígido":
        return None
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    secoes = [mb.secao_no_bloco(edificio, por_id[i], pavimento.id, bloco) for i in bloco.pilares if i in por_id]
    if escolha != "flexível" and float(bloco.altura) >= mb.altura_rigida(
            bloco.estacas, [[mb.para_local(bloco, q) for q in s] for s in secoes], list(bloco.contorno)) - 1e-9:
        return None
    return secoes


def _malha_do_bloco(projeto, edificio, pavimento, bloco, e: _EstacasDoBloco, nos) -> tuple[object, tuple[str, ...]]:
    """SE.3c: (a `bloco_flexivel.Malha` do bloco, None no bloco rígido; avisos). `nos`: um por pilar do bloco ou um só para todos."""
    from estructo.fundacoes.blocos.bielas import modulo_ecs
    from estructo.fundacoes.interacao import bloco_flexivel as bf
    from estructo.modelo import blocos as mb
    secoes = _secoes_do_flexivel(projeto, edificio, pavimento, bloco)
    if secoes is None:
        return None, ()
    fck = float(bloco.fck if bloco.fck is not None else edificio.fck_fundacoes)
    try:
        malha = bf.malha([mb.para_planta(bloco, q) for q in bloco.contorno], float(bloco.altura), modulo_ecs(fck), nos, secoes,
                         [(x, y, e.dados.diametro) for x, y in e.pos], e.dados.z)
    except ValueError as erro:
        return None, (f"calculado como bloco rígido: {erro}",)
    juntos = "" if len(secoes) < 2 else "; os pilares do bloco ligados entre si por trechos rígidos" if len(nos) < 2 else ", com um nó por pilar"
    return malha, (f"bloco flexível, em malha de {malha.divisoes[0]} × {malha.divisoes[1]} divisões{juntos}",)


def _com_cargas(memoria: dict, cargas: dict[str, float]) -> dict:
    """A memória de `discretizada` com a carga por estaca (kN) dos blocos de `cargas` no lugar da admissível."""
    return {i: replace(e, carga=cargas[i]) if i in cargas and not isinstance(e, tuple) else e for i, e in memoria.items()}


def cargas_usadas(snapshot) -> dict[str, float]:
    """{id do bloco: carga por estaca (kN) com que as molas dele foram refeitas}; vazio com a carga admissível."""
    return {p.chave[len(CARGA):]: float(p.valor) for p in snapshot.parametros if p.chave.startswith(CARGA)}


def apoios_discretizados(edificio, snapshot) -> list[tuple[tuple[int, ...], object, object]]:
    """[(índices dos vínculos, pavimento, bloco)], um vínculo ou, no flexível, um por pilar, na ordem do bloco, dos blocos com a fundação discretizada em `snapshot`."""
    return _apoios(edificio, snapshot, "blocos")


def tubuloes_discretizados(edificio, snapshot) -> list[tuple[tuple[int, ...], object, object]]:
    """[(o índice do vínculo, pavimento, tubulão)], do mesmo jeito (SE.6b2)."""
    return _apoios(edificio, snapshot, "tubuloes")


def _apoios(edificio, snapshot, lista: str) -> list[tuple[tuple[int, ...], object, object]]:
    do_pilar = {o.elemento_id: i for i, v in enumerate(snapshot.vinculos) if v.acopladas for o in v.origem}
    saida = []
    for pav in edificio.pavimentos:
        for b in getattr(pav, lista, ()) or ():
            indices = tuple(dict.fromkeys(do_pilar[p] for p in b.pilares if p in do_pilar))
            if indices:
                saida.append((indices, pav, b))
    return sorted(saida, key=lambda x: x[0])


def _pontos(snapshot, indices) -> list[tuple[float, float, float]]:
    return [(n.x, n.y, n.z) for n in (snapshot.no(snapshot.vinculos[i].no) for i in indices)]


def nos_do_apoio(snapshot, indices, valores) -> np.ndarray:
    """Os seis valores de `valores` ({nó: os seis}) nos nós dos vínculos `indices`, em seguida."""
    return np.concatenate([np.asarray(valores[snapshot.vinculos[i].no], dtype=float) for i in indices])


def fundacoes_do_snapshot(projeto, edificio, snapshot, modelo: str = PORTICO) -> dict[str, tuple[tuple[int, ...], FundacaoDiscretizada]]:
    """{id do bloco ou do tubulão: (índices dos vínculos, a fundação com as cargas usadas em `snapshot` e os fatores do `modelo`)}."""
    from estructo.analitico import molas_tubuloes as mtb
    apoios, saida = apoios_discretizados(edificio, snapshot), {}
    memoria = _com_cargas(todas_as_estacas(projeto, edificio), cargas_usadas(snapshot)) if apoios else {}
    for indices, pav, b in apoios:
        saida[b.id] = indices, discretizada(projeto, edificio, pav, b, _pontos(snapshot, indices), memoria, modelo)
    for indices, pav, t in tubuloes_discretizados(edificio, snapshot):
        saida[t.id] = indices, mtb.fundacao(mtb.dados_do_tubulao(projeto, edificio, pav, t), *_pontos(snapshot, indices), fatores(projeto, edificio, modelo))
    return saida


def esforcos_das_estacas(projeto, edificio, snapshot, resultados) -> dict[str, dict[str, list]]:
    """SE.3b: {id do bloco: {caso: [`EsforcosFuste` de cada estaca, na ordem do bloco]}} dos blocos com a fundação discretizada em
    `snapshot`. `resultados`: {caso: resultado do pórtico, com `deslocamentos`}."""
    return {bloco: {caso: f.subestrutura.esforcos(nos_do_apoio(snapshot, i, r.deslocamentos)) for caso, r in resultados.items()}
            for bloco, (i, f) in fundacoes_do_snapshot(projeto, edificio, snapshot).items()}


def _com_rigidez(v, k: np.ndarray, uma_estaca: bool, antes: float | None = None):
    """O vínculo discretizado `v` com a rigidez `k`. Na estaca única, o giro em torno do eixo vertical é o do critério, que `v` já tem somado
    ao dela: `antes` é essa parcela na rigidez de onde `v` veio (a mesma de `k`, por padrão)."""
    molas = {gl: float(k[a, a]) for a, gl in enumerate(ct.GLS)}
    preso = v.restricoes[5] and uma_estaca
    if uma_estaca:
        molas.pop("RZ")
        giro = 0.0 if antes is None else float(k[5, 5]) - antes
        molas |= {gl: m + giro for gl, m in v.molas if gl == "RZ"}
    limite = 1e-9 * float(np.abs(k).max())
    cruzadas = tuple((ct.GLS[a], ct.GLS[c], float(k[a, c])) for a in range(6) for c in range(a + 1, 6) if abs(k[a, c]) > limite
                     and not (preso and c == 5))
    return replace(v, restricoes=(False,) * 5 + (preso,), molas=tuple(sorted(molas.items())), acopladas=cruzadas,
                   unidade_molas="kN/m e kN·m/rad")


def _com_fundacao(vinculos, k: np.ndarray, uma_estaca: bool, antes: float | None = None) -> list:
    """Os `vinculos` de um apoio discretizado com a rigidez `k`, de seis graus por nó. `uma_estaca` e `antes`: os de `_com_rigidez`."""
    from estructo.analitico import molas_sapatas
    return [_com_rigidez(*vinculos, k, uma_estaca, antes)] if len(vinculos) == 1 else molas_sapatas.vinculos_da_malha(vinculos, k)


def peso_do_bloco(b) -> float:
    from estructo.fundacoes.blocos.contrato import GAMA_CONCRETO_ARMADO, area_centroide
    return GAMA_CONCRETO_ARMADO * abs(area_centroide(b.contorno)[0]) * float(b.altura)


def _texto_do_bloco(b, r: FundacaoDiscretizada, vinculos, carga: str = "", tipo: str = "bloco", hipotese: str = "D-2795") -> str:
    if len(vinculos) == 1:
        molas = dict(vinculos[0].molas)
    else:                                        # as translações do bloco inteiro: a soma dos termos dos nós dos pilares
        k = r.subestrutura.k
        molas = {gl: float(k[a::6, a::6].sum()) for a, gl in enumerate(ct.GLS[:3])}
    valores = "; ".join(f"{gl} {_n(molas[gl], 0)}" for gl in ct.GLS if gl in molas)
    return (f"{tipo} {b.nome}: fundação discretizada pela {r.sondagem}, a {_n(r.distancia, 1)} m{carga}: {valores} (kN/m, kN·m/rad, com os "
            f"termos cruzados; hipótese {hipotese})" + "".join(f"; {a}" for a in r.avisos))


def com_reacoes(projeto, edificio, snap):
    """SE.3e: o pórtico com as cargas verticais e as molas das fundações discretizadas refeitas com as reações dele, como no programa de
    referência: na primeira volta as reações são as da base engastada; nas outras, as da volta anterior, até a carga das estacas mudar
    menos de `TOLERANCIA`. A carga de cada estaca é a reação característica (permanentes mais variáveis) e o peso do bloco, dividida
    igualmente. O bloco com reação de tração fica com a carga admissível. Sem fundação discretizada, o próprio `snap`."""
    from estructo.analitico import estabilidade as es
    from estructo.analitico.solver import nucleo
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from estructo.criterios import valor_efetivo
    voltas = round(float(valor_efetivo("portico_molas_iteracoes", projeto.criterios, edificio.norma, edificio=edificio.id).valor))
    apoios = apoios_discretizados(edificio, snap) if voltas else []
    casos = es.casos_verticais(snap) if apoios else []
    if not casos:
        return snap
    base = todas_as_estacas(projeto, edificio)
    vinculos, cargas, fundacoes, tracionados = list(snap.vinculos), {}, {}, set()
    for indices, _pav, _b in apoios:
        for i in indices:
            vinculos[i] = replace(vinculos[i], restricoes=(True,) * 6, molas=(), acopladas=(), entre_nos=())
    mudou = math.inf
    for volta in range(1, voltas + 1):
        atual, resolver = replace(snap, vinculos=tuple(vinculos)), ResolvedorDeCasos()
        reacoes = [resolver(atual, c).reacoes for c in casos]
        nucleo.esquecer_fatores()                # a volta seguinte tem outra rigidez
        novas, antes, tracionados = {}, tracionados, set()
        for indices, _pav, b in apoios:
            n = sum(r[snap.vinculos[i].no][2] for r in reacoes for i in indices)
            if n > 0.0:
                novas[b.id] = (n + peso_do_bloco(b)) / len(b.estacas)
            else:
                tracionados.add(b.id)
        mudou = max((abs(q / cargas[i] - 1.0) for i, q in novas.items() if i in cargas), default=0.0)
        if volta == 1 or tracionados != antes:
            mudou = math.inf
        if mudou <= TOLERANCIA:                  # as molas da volta anterior já são as destas reações
            break
        cargas, memoria = novas, _com_cargas(base, novas)
        for indices, pav, b in apoios:
            fundacoes[b.id] = discretizada(projeto, edificio, pav, b, _pontos(snap, indices), memoria)
            for i, v in zip(indices, _com_fundacao([snap.vinculos[i] for i in indices], fundacoes[b.id].subestrutura.k, len(b.estacas) == 1)):
                vinculos[i] = v
    textos = {}
    for indices, _pav, b in apoios:
        carga = (f", reação de tração: molas com a carga admissível ({_n(base[b.id].carga, 0)} kN por estaca)" if b.id in tracionados
                 else f", com {_n(cargas[b.id], 0)} kN por estaca, da reação do pórtico (hipótese D-2797)")
        textos[b.id] = _texto_do_bloco(b, fundacoes[b.id], [vinculos[i] for i in indices], carga)
    if voltas > 1 and mudou > TOLERANCIA:
        for ident in textos:
            textos[ident] += f"; as reações não se repetiram em {voltas} voltas"
    diag = tuple(replace(d, mensagem=textos[d.elemento_id]) if d.codigo == CODIGO and d.elemento_id in textos else d
                 for d in snap.diagnosticos)
    parametros = snap.parametros + tuple(ct.Parametro(CARGA + i, round(q, 6), "reação do pórtico (SE.3e)") for i, q in sorted(cargas.items()))
    novo = replace(snap, vinculos=tuple(vinculos), diagnosticos=diag, parametros=parametros)
    return ct.com_hash(novo) if snap.hash else novo


def refeitas(projeto, edificio, snap, quem: str) -> tuple[object, list[str]]:
    """(o pórtico com as molas dos blocos, SE.3e, e as das estacas do radier, SE.5d, refeitas com as reações dele, avisos). O que falha fica com a
    carga admissível, sem levar o outro junto."""
    from estructo.fundacoes import radier_estacas
    avisos = []
    for nome, conta in (("das estacas", com_reacoes), ("das estacas do radier", radier_estacas.com_reacoes)):
        try:
            snap = conta(projeto, edificio, snap)
        except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
            avisos.append(f"{quem} com as molas {nome} pela carga admissível, sem as reações do pórtico ({str(erro)[:120]})")
    return snap, avisos


def modelo_com_fatores(projeto, edificio, snapshot, modelo: str):
    """(o pórtico com as fundações nos fatores do `modelo`, {id do bloco: (índices dos vínculos, fundação)}, {id da sapata: `SapataNoPortico`}). Fatores iguais
    aos do pórtico do edifício: o próprio `snapshot`."""
    from estructo.analitico import molas_sapatas
    fundacoes, sapatas = fundacoes_do_snapshot(projeto, edificio, snapshot, modelo), molas_sapatas.do_snapshot(projeto, edificio, snapshot, modelo)
    if not (fundacoes or sapatas) or fatores(projeto, edificio, modelo) == fatores(projeto, edificio):
        return snapshot, fundacoes, sapatas
    vinculos, antes = list(snapshot.vinculos), fundacoes_do_snapshot(projeto, edificio, snapshot)
    for bloco, (indices, f) in fundacoes.items():
        for i, v in zip(indices, _com_fundacao([vinculos[i] for i in indices], f.subestrutura.k, len(f.subestrutura.estacas) == 1,
                                               float(antes[bloco][1].subestrutura.k[5, 5]))):
            vinculos[i] = v
    for s in sapatas.values():
        for i, v in zip(s.indices, molas_sapatas.vinculos_da_malha([vinculos[i] for i in s.indices], s.malha.k)):
            vinculos[i] = v
    return ct.com_hash(replace(snapshot, vinculos=tuple(vinculos))), fundacoes, sapatas


def deslocamentos_das_fundacoes(projeto, edificio, portico) -> dict[str, tuple[dict, dict, dict]]:
    """{modelo: ({id do bloco: (`FundacaoDiscretizada`, {caso: os deslocamentos dos nós dela, seis por nó})}, {id da sapata: (`SapataNoPortico`, {caso: n × 6 de todos
    os nós da malha})}, {combinação: parcelas} das que têm tirantes que afrouxam (MET.39d), com os casos deles)} nos modelos de molas mínimas e máximas, cada um com o pórtico inteiro resolvido. Com os fatores dos dois iguais, só o de
    mínimas; iguais aos do pórtico, não resolve nada."""
    from estructo.aco import tirantes_na_fundacao as tn
    from estructo.analitico import combinacoes as cm
    snap, resultados = portico[:2]
    saida = {}
    for modelo in (MINIMO, MAXIMO) if fatores(projeto, edificio, MINIMO) != fatores(projeto, edificio, MAXIMO) else (MINIMO,):
        outro, fundacoes, sapatas = modelo_com_fatores(projeto, edificio, snap, modelo)
        res = resultados if outro is snap else cm.resolver_casos(outro) if fundacoes or sapatas else {}
        combs = [c for c in portico[2] if all(k in res for k, _g in c.parcelas)]
        res, novas, _mapa = tn.no_portico(edificio, outro, res, combs)
        saida[modelo] = ({bloco: (f, {caso: nos_do_apoio(snap, i, r.deslocamentos) for caso, r in res.items()})
                          for bloco, (i, f) in fundacoes.items()},
                         {ident: (s, {caso: s.malha.deslocamentos([r.deslocamentos[snap.vinculos[i].no] for i in s.indices]) for caso, r in res.items()})
                          for ident, s in sapatas.items()},
                         {c.nome: n.parcelas for c, n in zip(combs, novas) if n.parcelas != c.parcelas})
    return saida


def envoltoria_das_estacas(projeto, edificio, portico, combinacoes=None) -> dict[str, list[dict]]:
    """SE.3e: {id do bloco: [{esforço: (mínimo, máximo) ao longo do fuste} de cada estaca]}, nas `combinacoes` (todas as do pórtico, por
    padrão) e nos dois modelos (`deslocamentos_das_fundacoes`). `portico`: o `PorticoResolvido`. Não traz o peso do bloco nem o das
    estacas, que não são carga do pórtico, nem a majoração da 2ª ordem global (D-2797)."""
    from estructo.fundacoes.interacao import discretizada as dz
    combinacoes = list(portico[2] if combinacoes is None else combinacoes)
    por_estaca: dict[str, list[list]] = {}
    for blocos, _sapatas, com_tirantes in deslocamentos_das_fundacoes(projeto, edificio, portico).values():
        for bloco, (f, por_caso) in blocos.items():
            for c in combinacoes:
                parcelas = com_tirantes.get(c.nome, c.parcelas)
                if any(caso not in por_caso for caso, _g in parcelas):
                    continue
                u = sum(g * por_caso[caso] for caso, g in parcelas)
                for n, e in enumerate(f.subestrutura.esforcos(u)):
                    por_estaca.setdefault(bloco, [[] for _ in f.subestrutura.estacas])[n].append(e)
    return {bloco: [dz.envoltoria(casos) for casos in estacas] for bloco, estacas in por_estaca.items()}


def base_informada(p) -> bool:
    """O engenheiro deu ao pilar mola ou articulação na base."""
    return bool(p.base_articulada_portico) or any(m is not None for m in (p.mola_base_horizontal, p.mola_base_rotacao, p.mola_base_vertical,
                                                                          p.mola_base_torcao))


def _informada(b, membros) -> str:
    """O que o engenheiro informou e mantém a base dos critérios no apoio discretizado."""
    if b.mola_vertical or any(base_informada(p) for p in membros):
        return "mola ou articulação informada no pilar ou no bloco"
    return "rigidez axial informada na estaca" if any(e.k_axial() is not None for e in b.estacas) else ""


def um_no_por_pilar(gerador, pavimento, bloco, membros, nos) -> bool:
    """SE.3f3: se o bloco de vários pilares sai flexível na fundação discretizada, com um nó por pilar no lugar do apoio único (D-2881). `membros`: os pilares;
    `nos`: (x, y, z) da base de cada um, na ordem do bloco. A conta é feita aqui: se ela falha, o bloco ainda pode ficar com o apoio único."""
    from estructo.fundacoes.interacao import bloco_flexivel as bf
    projeto, edificio = gerador.projeto, gerador.ed
    if round(gerador.p("portico_molas_dos_blocos")) != DISCRETIZADA or min(math.dist(a, c) for a, c in combinations(nos, 2)) < 0.01:
        return False                                                           # pilares no mesmo ponto: um apoio só
    try:
        if _informada(bloco, membros) or bf.retangulo(bloco.contorno) is None or _secoes_do_flexivel(projeto, edificio, pavimento, bloco) is None:
            return False
        discretizada(projeto, edificio, pavimento, bloco, nos, gerador.memoria_das_molas)
    except (ValueError, KeyError, ZeroDivisionError, IndexError):
        return False
    return True


def _vinculo_discretizado(gerador, pav, b, membros, indices, memoria: dict) -> str:
    """Troca os vínculos `indices` pela rigidez acoplada da fundação discretizada; devolve o aviso. O giro em torno do eixo vertical é o do grupo; com uma
    estaca só, que não o resiste, fica o do critério da base dos pilares."""
    motivo = _informada(b, membros)
    if motivo:
        raise ValueError(motivo)
    antes = [gerador.vinculos[i] for i in indices]
    r = discretizada(gerador.projeto, gerador.ed, pav, b, [gerador.xyz(v.no) for v in antes], memoria)
    novos = _com_fundacao(antes, r.subestrutura.k, len(b.estacas) == 1, 0.0)
    for i, v in zip(indices, novos):
        gerador.vinculos[i] = v
    return _texto_do_bloco(b, r, novos)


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


def com_pilar_metalico(edificio) -> set[str]:
    """Os ids das fundações com pilar treliçado, barra «Pilar» ou montante: o apoio deles só existe depois das barras de aço (D-3550)."""
    from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
    pilares = pilares_da_fundacao(edificio)
    metalicos = set() if pilares is edificio.pilares else {p.id for p in pilares} - {p.id for p in edificio.pilares}
    return {f.id for pav in edificio.pavimentos if metalicos for lista in ("blocos", "sapatas", "tubuloes") for f in getattr(pav, lista, ()) or ()
            if metalicos.intersection(f.pilares)}


def da_vez(gerador, fundacoes, metalicos) -> list:
    """As `fundacoes`, por nome, desta passada: sem `metalicos`, as só de pilares da planta; com eles, as outras."""
    return sorted((f for f in fundacoes or () if (f.id in gerador.fundacoes_metalicas) == (metalicos is not None)), key=lambda f: (f.nome, f.id))


def apoios_por_pilar(gerador, motivos) -> dict[str, set[int]]:
    """{pilar: os índices dos vínculos com uma origem dele por um dos `motivos`}."""
    saida: dict[str, set[int]] = {}
    for i, v in enumerate(gerador.vinculos):
        for o in v.origem:
            if o.motivo in motivos:
                saida.setdefault(o.elemento_id, set()).add(i)
    return saida


def aplicar(gerador, metalicos: dict | None = None) -> None:
    """Troca a base dos critérios pelas molas do bloco nos vínculos do pórtico (depois do apoio único, D-1964). `metalicos`: {id: o pilar metálico da
    fundação}, na segunda passada, com as barras de aço já apoiadas."""
    from estructo.analitico import molas_sapatas, molas_tubuloes
    from estructo.fundacoes import molas as fm
    from estructo.modelo import blocos as mb
    modelo = round(gerador.p("portico_molas_dos_blocos"))
    if modelo == NAO:
        return
    pilares = {**{p.id: p for p in gerador.ed.pilares}, **(metalicos or {})}
    por_pilar = apoios_por_pilar(gerador, ("base_pilar", "base_bloco", ct.BASE_TRELICADO))
    molas_tubuloes.aplicar(gerador, modelo, pilares, por_pilar, metalicos)
    molas_sapatas.aplicar(gerador, modelo, pilares, por_pilar, metalicos)
    memoria = gerador.memoria_das_molas
    for pav in gerador.ed.pavimentos:
        for b in da_vez(gerador, getattr(pav, "blocos", ()), metalicos):
            membros = sorted((pilares[i] for i in b.pilares if i in pilares), key=lambda p: (p.nome, p.id))
            if not membros:
                continue
            nos = set().union(*(por_pilar.get(p.id, set()) for p in membros))
            # SE.3f3: um vínculo por pilar, na ordem do bloco
            indices = [i for ident in b.pilares if ident in pilares for i in por_pilar.get(ident, ())]
            separados = b.id in gerador.blocos_flexiveis
            if not separados and len(nos) != 1 or any(p.id not in por_pilar for p in membros):
                gerador.aviso(CODIGO, f"bloco {b.nome}: sem um apoio só para os pilares dele; base pelos critérios, "
                              "sem as molas da sondagem", b.id)
                continue
            i = min(nos)
            try:
                if modelo == DISCRETIZADA:
                    gerador.aviso(CODIGO, _vinculo_discretizado(gerador, pav, b, membros, indices if separados else [i], memoria), b.id)
                    continue
                r = rigidez(gerador.projeto, gerador.ed, pav, b, modelo, memoria)
            except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                gerador.aviso(CODIGO, f"bloco {b.nome}: sem as molas da sondagem, base pelos critérios ({erro})", b.id)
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
            gerador.aviso(CODIGO, f"bloco {b.nome}: molas da {r.sondagem}, a {_n(r.distancia, 1)} m, {NOME[modelo]}: "
                          f"{valores} (kN/m e kN·m/rad; hipótese D-2740)" + "".join(f"; {a}" for a in r.avisos), b.id)


def _n(v: float, casas: int) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, casas)
