"""Carga do pilar que nasce em viga (pilar de transição) na grelha da planta em que ele nasce (D-995). Sem Qt.

Rodada FRONTEIRA da ponte TQS × Estructo (29/11/2026): o P7 nasce na V2 do Piso 1 e a grelha do Piso 1 não recebia a
carga dele (a V2 ficava só com a laje: Mk+ 64,8 kN·m na grelha contra 180,1 do TQS). O gerador (`grelha.nascimentos_nas_
vigas`) já punha o nó do pilar na viga; faltava a carga, anunciada no aviso K3-CARGA-PILAR.

Carga: o acúmulo das cargas dos pisos de cima com a viga indeformável, como a TQS descreve o que os projetistas adotam
para o pilar de transição (docs.tqs.com.br, «Pórtico Espacial», id 3150: a normal com a viga «indeformável (acúmulo total
das cargas dos pisos acima da viga)»; «Modelo Estrutural IV», id 3328: a carga «da ordem da carga que ele obtinha no
pavimento x número de pavimentos»). Por caso de carga:

    F = Σ (reação vertical do pilar na grelha de cada nível que ele apoia, do primeiro lance para cima)
        + γc · (volume dos lances do pilar)                       (só no caso PP)

A reação de cada grelha de cima já tem as cargas que chegam a ela (inclusive a de outro pilar que nasce nela, pela
mesma regra, recursivamente). Equilíbrio do corpo livre do pilar (ação e reação: Beer e Johnston, *Mecânica Vetorial
para Engenheiros: Estática*, 9.ª ed., seção 4.1). A força vai à barra da viga da grelha no ponto do eixo mais próximo
do centro da seção (o nó do pilar nascendo), com o momento do transporte do centro até ele (seção 3.16).

Hipóteses (D-995, a favor da segurança na viga de transição):
- só a força vertical; os momentos na base do pilar (pórtico) não entram na grelha, como a carga pontual (D-461);
- IP.2 (D-1371): o pilar que nasce em LAJE também leva a carga à grelha, na barra de laje mais perto do centro da
  seção (a até `ALCANCE_LAJE`); no pórtico a base dele só tem o apoio vertical da laje, então essa carga também vai ao
  pórtico pela transferência (`transferencia._com_pilares_em_laje`, pela descida), ao contrário do que nasce em viga;
- caso de carga que não existe na grelha de baixo fica fora, com aviso.

Esta carga NÃO vai ao pórtico pela transferência (S.3b): no pórtico o pilar é barra e a carga dele já chega à viga de
transição pelo nó comum (D-20). Por isso entra em `vigas.processamento.resolver_grelha` (vigas, lajes, punção e flechas)
e não em `cargas.carregar_grelha`, que a transferência também usa.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.analitico import aco
from estructo.analitico import cargas as cg
from estructo.analitico import contrato as ct
from estructo.cargas import somatorios as som
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos as sol
from estructo.geometria.solidos import caixa_do_pilar
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.apoio_no_lado import preso_no_lado
from estructo.modelo.elementos import APOIOS_PILAR, TRABALHO_PILAR, TRANSICAO_VIGA, pendura_a_viga, so_compatibiliza, trechos_do_pilar
from estructo.modelo.ids import ordem_estavel

MOTIVO = "pilar_nascendo"
# IP.2 (D-1371): o pilar que nasce em laje também leva a carga dele à grelha da planta, na barra de laje mais perto
NASCE_EM = ("Viga", "Laje")
# D-1624/D-1847: modos de trabalho do pilar que pendura a viga em que nasce (TRACAO e TIRANTE do LDF do TQS)
TRABALHO_PENDURA = ("Tração e compressão", "Só tração (tirante)")
TRABALHO_COMPATIBILIZA = "Compatibilização"          # D-2994: «NAS COMPAT» do LDF do TQS
ALCANCE_LAJE = 0.50        # m: a malha da grelha das lajes é de 0,50 m ou menos (K.3); fora disso, aviso


def nascendo_na_planta(edificio, pavimento_id: str, ocorrencia: int = 1, tipos=NASCE_EM) -> list:
    """Pilares que nascem em viga ou, IP.2 (D-1371), em laje nesta ocorrência da planta (a base do primeiro lance é
    ela, D-590), menos os que penduram a viga, que a apoiam (D-3853). Com «Viga» nos tipos, também os que nascem ao lado do pilar de baixo (`ao_lado_do_de_baixo`, D-3150)."""
    saida = []
    for pilar in sorted(edificio.pilares, key=ordem_estavel):
        if getattr(pilar, "nasce_em", "") not in tipos and not ("Viga" in tipos and ao_lado_do_de_baixo(edificio, pilar)):
            continue
        if pendura_a_viga(pilar):
            continue
        trechos = trechos_do_pilar(edificio, pilar)
        if trechos and (trechos[0].base.pavimento_id, trechos[0].base.indice) == (pavimento_id, ocorrencia):
            saida.append(pilar)
    return saida


def apoia_a_planta(edificio, pavimento, pilar, nasce: bool, morre: bool) -> bool:
    """D-3917: o pilar segura as vigas da planta, como a grelha escolhe os apoios dela. O que nasce em viga ou laje é carga (menos o que
    pendura a viga); o de compatibilização e o pendurado que morrem ali não apoiam (D-3133, D-3853)."""
    if nasce:
        return pilar.nasce_em not in ("Viga", "Laje") or pendura_a_viga(pilar)
    return not morre or not (so_compatibiliza(pavimento, pilar) or pendurado_na_viga(edificio, pavimento, pilar))


def pendurado_na_viga(edificio, pavimento, pilar) -> bool:
    """D-3853: `pilar` trabalha à tração, nasce em viga e morre nesta planta sobre uma viga dela: carrega a viga, não a
    apoia, a não ser que uma viga da planta o declare como apoio (`Viga.apoios`). No TQS, o LDF e a grelha:
    - OBRA-9, tirante P201: «P201» na V201 do Superior, em que nasce, com apoio na grelha; «3RP201» na V301 da Cobertura,
      sem apoio e com a força do tirante no nó;
    - OBRA-13, P902 «TRACAO»: «P902» na V10, com apoio; «RP902» na V206, sem apoio e sem força."""
    if not pendura_a_viga(pilar) or pilar.morre_pavimento_id != pavimento.id or \
            any(pilar.id in (v.apoios or ()) for v in pavimento.vigas):
        return False
    c = centro_da_base(edificio, pilar)
    return c is not None and any(len(v.pontos) >= 2 and _distancia_ao_eixo([tuple(map(float, q)) for q in v.pontos], c)
                                 <= float(v.b) / 2 + 1e-3 for v in pavimento.vigas)


def tirantes_na_planta(edificio, pavimento_id: str, ocorrencia: int = 1) -> list:
    """D-3853: os tirantes que morrem nesta ocorrência da planta pendurados numa viga dela; a viga recebe a força deles."""
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    saida = []
    for pilar in sorted(edificio.pilares, key=ordem_estavel):
        if pilar.trabalho == TRABALHO_PILAR[3] and pav is not None and pendurado_na_viga(edificio, pav, pilar):
            topo = trechos_do_pilar(edificio, pilar)[-1].topo
            if (topo.pavimento_id, topo.indice) == (pavimento_id, ocorrencia):
                saida.append(pilar)
    return saida


def sobre_outro_pilar(edificio, pilar) -> bool:
    """D-1420: se o pilar nasce em cima de outro; a base dele não tem vínculo próprio no pórtico."""
    if pilar.nasce_em != APOIOS_PILAR[3] or (base := _secao_da_base(edificio, pilar)) is None:
        return False
    return any(pg.area_comum(base, list(caixa_do_pilar(q, lance, topo=True))) > pg.TOL ** 2 for q in edificio.pilares
               if q.id != pilar.id and (lance := q.lance(pilar.nasce_pavimento_id)) is not None)


def ao_lado_do_de_baixo(edificio, pilar) -> bool:
    """D-3150 (OBRA-13, FOR0003M.GRE e FOR0004M.GRE do TQS V22): o pilar que nasce sobre outro pilar (seções com área comum, como na
    D-1420), com o centro fora da seção de todos os que chegam ali de baixo e em cima de uma viga de transição «Sempre» que o
    recebe: a que tem um vértice sob ele, como o «RP» do LDF cria (D-3130). O TQS põe a carga dele na viga, no centro da seção, e a
    viga a leva ao pilar de baixo: o P802 (4,619 tf) na V110, a 13 cm do nó do P801; o P801 na V5, a 13 cm do nó do P4."""
    if getattr(pilar, "nasce_em", "") != APOIOS_PILAR[3] or getattr(pilar, "trabalho", "") != TRABALHO_PILAR[0]:
        return False
    pav = next((p for p in edificio.pavimentos if p.id == pilar.nasce_pavimento_id), None)
    sempre = [v for v in (pav.vigas if pav is not None else ()) if v.transicao == TRANSICAO_VIGA[1]]
    base = _secao_da_base(edificio, pilar) if sempre else None
    if base is None:
        return False
    c = pg.centroide(base)
    if not any(math.dist(q[:2], c) <= float(v.b) / 2 + 1e-3 for v in sempre for q in v.pontos):
        return False
    chegam = [list(caixa_do_pilar(p, lance, topo=True)) for p in edificio.pilares if p.id != pilar.id
              for lance in (p.lance(pav.id),) if lance is not None]
    return any(pg.area_comum(base, q) > pg.TOL ** 2 for q in chegam) and all(pg.ponto_no_poligono(c, q) == pg.FORA for q in chegam)


def reacao_na_grelha(snap: ct.AnalysisSnapshot, resultados: dict, pilar_id: str) -> dict[str, float]:
    """{caso: força vertical (kN, para baixo positiva) que a grelha descarrega no pilar}: a soma, nos vínculos do pilar
    (apoio direto, molas G7 de cada viga e G11 das lajes), da reação vertical do apoio na estrutura (para cima)."""
    vinculos = [v for v in snap.vinculos if any(o.elemento_id == pilar_id for o in v.origem)]
    saida: dict[str, float] = {}
    for caso, r in resultados.items():
        saida[caso] = sum(float(r.reacoes.get(v.id, r.reacoes.get(v.no, (0.0,) * 6))[2]) for v in vinculos)
    return saida


def carga_de_cima(projeto, edificio, pilar, resolver) -> dict[str, float]:
    """{caso: kN para baixo} que o pilar leva à base: as reações das grelhas dos níveis que ele apoia mais o peso
    próprio dos lances. `resolver(pavimento_id, ocorrencia)` devolve (snapshot, resultados) da grelha carregada."""
    total: dict[str, float] = {}
    for t in trechos_do_pilar(edificio, pilar):
        snap, resultados = resolver(t.topo.pavimento_id, t.topo.indice)
        for caso, f in reacao_na_grelha(snap, resultados, pilar.id).items():
            total[caso] = total.get(caso, 0.0) + f
    gama = som.peso_especifico(projeto, edificio)
    pp = sum(math.prod(aco.peso_do_lance(p, gama)) for p in sol.solidos_do_pilar(edificio, pilar))
    total["PP"] = total.get("PP", 0.0) + pp
    return total


def centro_da_base(edificio, pilar) -> tuple[float, float] | None:
    """Centro da seção do primeiro lance, em planta (o ponto em que a grelha pôs o nó do pilar na viga)."""
    secao = _secao_da_base(edificio, pilar)
    return None if secao is None else pg.centroide(secao)


def _secao_da_base(edificio, pilar) -> list | None:
    """Contorno, em planta, da seção do primeiro lance."""
    trechos = trechos_do_pilar(edificio, pilar)
    if not trechos:
        return None
    t = trechos[0]
    p = pt.ler(pilar, t.topo.pavimento_id, t.topo.indice)
    lance = p.lance(t.topo.pavimento_id)
    if lance is None:
        return None
    return list(caixa_do_pilar(p, lance))


def chave_do_topo(pilar_id: str) -> str:
    """D-3853: a chave, em `normais_do_portico`, da normal no topo do último lance do tirante."""
    return f"{pilar_id}|topo"


def normais_do_portico(edificio, portico) -> dict[str, dict[str, float]]:
    """S.13c (D-1055): {pilar: {caso: kN, compressão positiva}} a normal na base do primeiro lance de cada pilar que
    nasce em viga, por caso de carga vertical (conjunto ELU_vertical), no pórtico com a viga de transição enrijecida
    (D-996) ou, sem ele (critério MULETR em 1 ou sem transição), no pórtico principal. É a «carga estimada nas vigas de
    transição» que o TQS leva à grelha: a do pórtico enrijecido (docs.tqs.com.br, «Pórtico Espacial», id 3150; rodada
    FRONTEIRA, 29/11/2026: a carga do P7 na V2 do Piso 1 da grelha do TQS é a N do pórtico, 7,97 tf). Cada caso entra
    com fator 1 (superposição, Soriano, *Análise de Estruturas*, cap. 1); a base do lance é a estação logo acima do nó
    da viga, com o peso do lance. `portico`: a saída de `pilares_do_modelo.portico_resolvido`; vazio sem pórtico. O tirante
    traz também a do topo do último lance, na chave `chave_do_topo(id)` (D-3853)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos.cargas import ELU
    if portico is None:
        return {}
    alvo = {p.id for p in edificio.pilares if getattr(p, "nasce_em", "") in NASCE_EM or ao_lado_do_de_baixo(edificio, p)}
    if not alvo:
        return {}
    enr = getattr(portico, "enrijecido", None)
    snap, resultados = enr if enr is not None else (portico[0], portico[1])
    casos = [c.id for c in snap.casos if c.conjunto_id == "ELU_vertical" and c.id in resultados]
    combs = [cm.CombinacaoAnalise(c, ELU, ((c, 1.0),), "S.13c: caso isolado") for c in casos]
    base: dict[str, dict[str, tuple[float, float]]] = {}
    topo: dict[str, dict[str, tuple[float, float]]] = {}
    tirantes = {p.id for p in edificio.pilares if p.id in alvo and pendura_a_viga(p) and p.trabalho == TRABALHO_PILAR[3]}
    for e in cm.esforcos_de_pilares(snap, resultados, combs):
        if e.pilar in tirantes and e.estacao == "topo":
            atual = topo.setdefault(chave_do_topo(e.pilar), {}).get(e.combinacao)
            if atual is None or e.cota > atual[0] + 1e-9:      # D-3853: o lance mais alto (o que a viga de cima segura)
                topo[chave_do_topo(e.pilar)][e.combinacao] = (e.cota, e.N)
        if e.pilar not in alvo or e.estacao != "base":
            continue
        atual = base.setdefault(e.pilar, {}).get(e.combinacao)
        if atual is None or e.cota < atual[0] - 1e-9:          # o lance mais baixo (o que nasce na viga)
            base[e.pilar][e.combinacao] = (e.cota, e.N)
    return {p: {c: n for c, (_cota, n) in d.items()} for p, d in (*base.items(), *topo.items())}


def pela_normal_do_portico(projeto, edificio) -> bool:
    """S.13c (D-1055): critério `grelha_transicao_normal_portico` (1 = normal do pórtico enrijecido, como o TQS)."""
    from estructo import criterios as cr
    return float(cr.valor_efetivo("grelha_transicao_normal_portico", projeto.criterios, edificio.norma,
                                  edificio=edificio.id).valor) >= 0.5


def carregar(projeto, edificio, snap: ct.AnalysisSnapshot, pavimento_id: str, ocorrencia: int,
             resolver, normais: dict | None = None, tipos=NASCE_EM, pela_descida: bool = False) -> ct.AnalysisSnapshot:
    """A grelha carregada (`cargas.carregar_grelha`) com a carga de cada pilar que nasce em viga nesta planta.
    S.13c (D-1055): com o critério `grelha_transicao_normal_portico` e `normais` (`normais_do_portico`) com o pilar, a
    carga é a normal do pórtico enrijecido; sem o pórtico resolvido (grelha avulsa), a descida (D-995), avisada."""
    if next((p.valor for p in snap.parametros if p.chave == "nivel_auxiliar"), 0):
        return snap                                   # K.9a2: o pilar nasce no nível da planta
    pilares = nascendo_na_planta(edificio, pavimento_id, ocorrencia, tipos)
    tirantes = tirantes_na_planta(edificio, pavimento_id, ocorrencia) if "Viga" in tipos else []            # D-3853
    if not pilares and not tirantes:
        return snap
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    lidas = {v.id: pt.ler(v, pavimento_id, ocorrencia) for v in pav.vigas}
    largura = {i: float(r.b) / 2 for i, r in lidas.items()}
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    barras_laje = [b for b in snap.barras if b.tipo == "grelha_laje"]
    geo = cg._Geometria(snap)
    casos = {c.id for c in snap.casos}
    novas, diag = [], []
    pelo_portico = pela_normal_do_portico(projeto, edificio) and not pela_descida
    com_tirante = any(p.trabalho == TRABALHO_PILAR[3] and pendura_a_viga(p) for p in edificio.pilares)
    for pilar in (*pilares, *tirantes):
        if pilar in tirantes and not (pelo_portico and normais and chave_do_topo(pilar.id) in normais):
            diag.append(ct.Diagnostico("aviso", "K4-TIRANTE-SEM-PORTICO", f"{pilar.nome}: sem o pórtico resolvido, a força do "
                                       "tirante não entra na viga que o segura; só o pórtico tem os esforços dela (D-3853)", pilar.id))
            continue
        c = centro_da_base(edificio, pilar)
        if c is None:
            continue
        perto = []
        em_laje = pilar.nasce_em == "Laje"
        no_lado = set() if em_laje or pilar in tirantes else \
            {i for i, r in lidas.items() if preso_no_lado(_secao_da_base(edificio, pilar), r, pilar.lances[0].perfil)}          # D-4165
        for b in (barras_laje if em_laje else vigas):
            t, p3, d = cg._projecao(geo, b.id, c)
            # IP.2 (D-1371): na laje, a barra mais perto do centro, a até meia malha da grelha (ALCANCE_LAJE)
            if d <= (ALCANCE_LAJE if em_laje else largura.get(b.origem[0].elemento_id, 0.0) + 1e-3) or b.origem[0].elemento_id in no_lado:
                perto.append((round(d, 9), b.id, t, p3))
        if not perto and em_laje:
            diag.append(ct.Diagnostico("aviso", "K4-NASCENDO-SEM-LAJE", f"{pilar.nome}: nasce em laje, mas nenhuma "
                                       "barra de laje da grelha passa perto do centro dele; a carga fica fora (D-1371)",
                                       pilar.id))
            continue
        if not perto:
            diag.append(ct.Diagnostico("aviso", "K4-NASCENDO-SEM-VIGA", f"{pilar.nome}: nasce em viga, mas nenhuma "
                                       "barra de viga da grelha passa sob o centro dele; a carga fica fora (D-995)",
                                       pilar.id))
            continue
        _d, bid, pos, p3 = min(perto)
        origem = (ct.OrigemAnalitica(pilar.id, pilar.revisao, "carga", None, ocorrencia, 1, MOTIVO),)
        partes = []
        if pilar in tirantes:                      # a tração no topo do último lance, com o que as plantas do meio penduram
            cargas = {caso: -n for caso, n in normais[chave_do_topo(pilar.id)].items()}
            regra = "tração do tirante no pórtico (D-3853)"
        elif pelo_portico and normais and pilar.id in normais:
            cargas, regra = normais[pilar.id], ("normal do pórtico (D-1371)" if em_laje else
                                                "normal do pórtico com a transição enrijecida (S.13c, D-1055)")
            for caso in sorted(casos - set(cargas)):
                diag.append(ct.Diagnostico("aviso", "K4-NASCENDO-CASO", f"{pilar.nome}: o caso «{caso}» da grelha não "
                                           "tem normal no pórtico; a parcela fica fora (D-1055)", pilar.id))
        else:
            cargas = carga_de_cima(projeto, edificio, pilar, resolver)
            regra = "descida das grelhas de cima (D-1371)" if em_laje else "descida com a viga indeformável (D-995)"
            if pelo_portico:
                diag.append(ct.Diagnostico("aviso", "K4-NASCENDO-DESCIDA", f"{pilar.nome}: sem a normal do pórtico "
                                           "resolvido, a carga na viga sai da descida das grelhas de cima, "
                                           + ("sem a força dos tirantes " if com_tirante else "a favor da segurança ") +
                                           "(o processamento global usa a normal do pórtico, D-1055)", pilar.id))
        for caso, f in sorted(cargas.items()):
            if abs(f) <= 1e-9:
                continue
            if caso not in casos:
                diag.append(ct.Diagnostico("aviso", "K4-NASCENDO-CASO", f"{pilar.nome}: o caso «{caso}» das plantas "
                                           "de cima não existe nesta grelha; a parcela fica fora (D-995)", pilar.id))
                continue
            forca = (0.0, 0.0, -f)
            m = cg._transporte((c[0] - p3[0], c[1] - p3[1], 0.0), forca)
            novas.append(ct.CargaConcentrada(ct.id_curto("PN", caso, bid, pilar.id, ocorrencia), caso, bid,
                                             ct.arred(pos), tuple(ct.arred(v) for v in forca),
                                             (ct.arred(m[0]), ct.arred(m[1]), 0.0), origem))
            partes.append(f"{caso} {f:.1f} kN")
        if partes:
            diag.append(ct.Diagnostico("aviso", "K4-NASCENDO", f"{pilar.nome}: carga dos pisos de cima na "
                                       f"{'laje' if em_laje else 'viga'}, pela "
                                       f"{regra} ({'; '.join(partes)})", pilar.id))
    if not novas and not diag:
        return snap
    diagnosticos = tuple(sorted(set(snap.diagnosticos) | set(diag),
                                key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    return ct.com_hash(replace(snap, cargas_concentradas=tuple(sorted((*snap.cargas_concentradas, *novas),
                                                                      key=ct.ordem_de_cargas(snap))),
                               diagnosticos=diagnosticos))


def com_pilares_nascendo(projeto, edificio, snap, pavimento_id: str, ocorrencia: int, carregar_e_resolver,
                         normais: dict | None = None):
    """Atalho de `resolver_grelha`: `carregar_e_resolver(pavimento_id, ocorrencia)` -> (snapshot, resultados) com um
    cache por chamada (cada grelha de cima resolve uma vez, mesmo com vários pilares nascendo)."""
    cache: dict = {}

    def resolver(pav_id, k):
        if (pav_id, k) not in cache:
            cache[(pav_id, k)] = carregar_e_resolver(pav_id, k)
        return cache[(pav_id, k)]
    return carregar(projeto, edificio, snap, pavimento_id, ocorrencia, resolver, normais)


__all__ = ["carregar", "carga_de_cima", "reacao_na_grelha", "nascendo_na_planta", "centro_da_base",
           "com_pilares_nascendo", "normais_do_portico", "pela_normal_do_portico"]


# --- pórtico: viga de transição enrijecida (D-996) -------------------------------------------------------------------
# docs.tqs.com.br, «Pórtico Espacial» (id 3150) e «Interação solo-estrutura e o processo construtivo» (id 3316): o TQS
# processa dois pórticos para as cargas verticais, um com a viga de transição com a inércia normal e outro com a
# inércia à flexão multiplicada (critério «Multiplicador da inércia das vigas de transição»), e dimensiona pela
# envoltória dos dois. Sem o enrijecimento, a viga de transição flete, o pilar que nasce nela encurta menos que os
# vizinhos e as vigas de cima «penduram» parte da carga dele nos outros pilares (no FRONTEIRA, só ~37 de ~110 kN do P7
# chegavam à V2 do Piso 1 no pórtico). A transição é achada pela geometria (pilar que nasce na viga, como o
# `grelha.nascimentos_nas_vigas`), com a opção «Sempre»/«Nunca» da viga (TRANSICAO_VIGA, como o «Considerar como viga
# de transição» do TQS).

# D-2994: opções do critério `portico_transicao_extensao` («(0) Toda a viga (1) Somente tramos» do CRITPOR do TQS V26)
SO_O_VAO, VIGA_INTEIRA = "Só o vão em que o pilar nasce", "Viga inteira"


# D-4088: quanto o centro do pilar pode passar da largura da viga que o recebe (os três casos lidos no TQS estão a 1 cm)
CENTRO_FORA_DA_VIGA = 0.01


def vigas_de_transicao(edificio) -> set[tuple[str, int | None]]:
    """{(id da viga, ocorrência ou None = todas)} das vigas de transição do edifício: as que recebem um pilar que nasce
    em viga (centro da seção a até meia largura do eixo, na planta e ocorrência da base, ou a 1 cm
    da largura dela, com a seção em parte sobre a viga, D-4088), mais as marcadas «Sempre», menos as «Nunca». D-2994: não recebem o pilar a viga que só apoia, no ponto dele,
    na viga em que ele nasce, nem a viga sob um pilar de compatibilização."""
    return set(trechos_de_transicao(edificio))


def trechos_de_transicao(edificio) -> dict[tuple[str, int | None], tuple[tuple[float, float], ...] | None]:
    """As vigas de `vigas_de_transicao` com os vãos em que os pilares nascem, [(s0, s1), ...] em m ao longo do eixo e entre
    os centros dos apoios (D-2994); None = a viga inteira («Sempre», a que segura um tirante, a viga sem apoio)."""
    achados: dict[tuple[str, int | None], tuple[tuple[float, float], ...] | None] = {}
    entradas: dict = {}
    nunca = set()
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if getattr(v, "transicao", "") == "Sempre":
                achados[(v.id, None)] = None
            elif getattr(v, "transicao", "") == "Nunca":
                nunca.add(v.id)
    for pilar in sorted(edificio.pilares, key=ordem_estavel):
        if getattr(pilar, "nasce_em", "") != "Viga":
            continue
        if getattr(pilar, "trabalho", "") in TRABALHO_PENDURA:
            continue                    # D-1624/D-1847: pendura a viga de baixo; a transição é a de cima (abaixo)
        if getattr(pilar, "trabalho", "") == TRABALHO_COMPATIBILIZA:
            continue                    # D-2994: não carrega a viga (OBRA-8, P706 «NAS COMPAT» na V711)
        trechos = trechos_do_pilar(edificio, pilar)
        c = centro_da_base(edificio, pilar)
        if not trechos or c is None:
            continue
        base, secao = trechos[0].base, _secao_da_base(edificio, pilar)
        pav = next((p for p in edificio.pavimentos if p.id == base.pavimento_id), None)
        sob_o_pilar = []                # [(chave, vão, a viga só apoia ali em outra?)]
        for v in (pav.vigas if pav is not None else ()):
            r = pt.ler(v, base.pavimento_id, base.indice)
            pontos = [tuple(map(float, q)) for q in r.pontos]
            fora = _distancia_ao_eixo(pontos, c) - float(r.b) / 2 if len(pontos) > 1 else math.inf
            if fora > 1e-3 and (fora > CENTRO_FORA_DA_VIGA + 1e-3 or not _em_parte_sobre(
                    pontos, float(r.b) / 2, caixa_do_pilar(pilar, pilar.lances[0]))) and not preso_no_lado(secao, r, pilar.lances[0].perfil):
                continue
            sob_o_pilar.append(((v.id, base.indice), *_vao_que_recebe(edificio, pav, v, pontos, pilar, c, entradas)))
        # a que só apoia ali sai quando outra recebe o pilar; sem outra (a viga de apoio não passa sob o centro do
        # pilar-parede, ou duas se apoiam entre si), ficam todas: o pilar nunca fica sem transição
        recebem = [q for q in sob_o_pilar if not q[2]] or sob_o_pilar
        for chave, vao, _so_apoia in recebem:
            antes = achados.get(chave, ())
            achados[chave] = None if vao is None or antes is None else tuple(sorted({*antes, vao}))
    achados.update({(v, None): None for v in vigas_dos_tirantes(edificio, "topo")})
    return {(v, k): t for (v, k), t in achados.items() if v not in nunca}


def _vao_que_recebe(edificio, pavimento, viga, pontos, pilar, c, entradas: dict):
    """O vão (s0, s1) da viga, entre os centros dos apoios (ou até a ponta, no balanço), em que o pilar de centro `c`
    nasce, None quando a viga não tem apoio, e se ele nasce sobre uma viga em que esta apoia. Os apoios são os do
    detalhamento (`entrada_da_viga`), trazidos à planta na viga inclinada, mais o que ele não vê: o pilar que nasce na fundação neste nível e o bloco, a sapata
    ou o tubulão sob a viga (como os P8xxx de fundação do LDF)."""
    from estructo.vigas import entrada as ve
    if pavimento.id not in entradas:
        figuras = ve.figuras_ativas(edificio, pavimento.id)
        bases = [caixa_do_pilar(p, p.lances[0]) for p in edificio.pilares
                 if p.lances and p.nasce_pavimento_id == pavimento.id and getattr(p, "nasce_em", "") not in NASCE_EM]
        fundacao = [f.contornos[0] for f in figuras if f.tipo == "Bloco" and f.contornos]      # sapata e tubulão também
        entradas[pavimento.id] = figuras, bases, fundacao
    figuras, bases, fundacao = entradas[pavimento.id]
    comprimento = pg.comprimento(pontos)
    vigas, centros = [], []
    try:
        ent = ve.entrada_da_viga(edificio, pavimento.id, viga.id, figuras)
        k = math.cos(ent.inclinacao)                   # a entrada vem em verdadeira grandeza (D-417)
        centros = [(a.s0 * k, a.s1 * k) for a in ent.apoios]
        vigas = [(a.s0 * k, a.s1 * k) for a in ent.apoios if a.tipo == ve.VIGA]
    except ve.ErroEntradaViga:
        pass                                           # sem apoio visto pelo detalhamento: só os da fundação
    pilares = [t for contorno in bases for t in ve.trechos_dentro(pontos, contorno)]
    # D-4283: na sapata excêntrica o vão vai até o pilar que está nela, e não ao meio do trecho sobre a sapata
    centros += pilares + [(s0, s1) for contorno in fundacao for s0, s1 in ve.trechos_dentro(pontos, contorno)
                          if s0 <= 1e-3 or s1 >= comprimento - 1e-3 or not any(s0 <= (a + z) / 2 <= s1 for a, z in pilares)]
    if not centros:
        return None, False
    # D-4283: o apoio que cobre a ponta da viga não divide a viga; a sapata vai longe, e o meio do trecho sobre ela deixava fora do vão as barras da ponta
    centros = [0.0 if s0 <= 1e-3 else comprimento if s1 >= comprimento - 1e-3 else (s0 + s1) / 2 for s0, s1 in centros]
    s = ve.posicao_no_eixo(pontos, c)[0]
    corpo = ve.trechos_dentro(pontos, caixa_do_pilar(pilar, pilar.lances[0]))
    so_apoia = any(a0 - 1e-3 <= s <= a1 + 1e-3 or any(s0 <= (a0 + a1) / 2 <= s1 for s0, s1 in corpo) for a0, a1 in vigas)
    limites = sorted({0.0, comprimento, *(min(max(x, 0.0), comprimento) for x in centros)})
    return next(((s0, s1) for s0, s1 in zip(limites, limites[1:]) if s <= s1 + 1e-9), (limites[-2], limites[-1])), so_apoia


def vigas_dos_tirantes(edificio, ponta: str) -> set[str]:
    """D-1624/D-1847: ids das vigas da planta em que um pilar que trabalha à tração (`TRABALHO_PENDURA`) morre
    («topo») ou nasce («base»), com o eixo a até meia largura do centro dele. A do topo «recebe» o pilar no TQS e é
    transição; a da base fica pendurada nele e não é:
    - OBRA-9 (D-1624, tirante): «3RP201» na V301 de cima; a obra de origem não enrijecia a de baixo (rodada EST-OBRA9-R3F);
    - OBRA-3 R02 (D-1847, «NAS TRACAO»): a V114 do Superior lista o P108 sem o «R» («40P108»), a V316 da Cobertura, onde
      ele morre, com («3RP108»); no FOR0001.RSX o caso 1 (transição × MULETR) dá na V114 os momentos do caso 7 (VTN:
      7,1 × 10,5 tf·m na ponta do P10) e na V316 três vezes os do VTN (12,6 × 4,1).
    Hipótese: o centro do topo é o da base (pilar vertical)."""
    saida: set[str] = set()
    for pilar in edificio.pilares:
        if getattr(pilar, "trabalho", "") not in TRABALHO_PENDURA:
            continue
        c = centro_da_base(edificio, pilar)
        alvo = pilar.morre_pavimento_id if ponta == "topo" else pilar.nasce_pavimento_id
        pav = next((p for p in edificio.pavimentos if p.id == alvo), None)
        if c is None or pav is None:
            continue
        for v in pav.vigas:
            pontos = [tuple(map(float, q)) for q in v.pontos]
            if len(pontos) >= 2 and _distancia_ao_eixo(pontos, c) <= float(v.b) / 2 + 1e-3:
                saida.add(v.id)
    return saida


def _em_parte_sobre(eixo, meia_largura: float, caixa) -> bool:
    """D-4088: a caixa do pilar entra mais de 1 mm num trecho da viga, na largura e no comprimento. A viga que só encosta a ponta na face
    do pilar, ou para antes dele, não o recebe."""
    folga = 1e-3
    for a, b in zip(eixo, eixo[1:]):
        comp = math.dist(a, b)
        if comp <= 2 * folga or meia_largura <= folga:
            continue
        ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
        t = meia_largura - folga
        trecho = [(a[0] + ux * s - uy * k * t, a[1] + uy * s + ux * k * t)
                  for s, k in ((folga, -1), (comp - folga, -1), (comp - folga, 1), (folga, 1))]
        if pg.se_sobrepoem(trecho, [tuple(q) for q in caixa]):
            return True
    return False


def _distancia_ao_eixo(pontos, c) -> float:
    melhor = math.inf
    for a, b in zip(pontos, pontos[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 <= 0 else min(max(((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / L2, 0.0), 1.0)
        melhor = min(melhor, math.dist(c, (a[0] + t * dx, a[1] + t * dy)))
    return melhor


def portico_enrijecido(snap: ct.AnalysisSnapshot, transicao, fator: float,
                       conjunto: str = "ELU_vertical", hash_: str | None = None) -> ct.AnalysisSnapshot | None:
    """O pórtico com a inércia à flexão (Iy e Iz) das barras das vigas de transição multiplicada por `fator` no
    conjunto das cargas verticais; None se não há viga de transição ou o fator é 1 (desligado). `transicao`: o conjunto de
    `vigas_de_transicao` (vigas inteiras) ou o dicionário de `trechos_de_transicao` (só as barras dos vãos, D-2994)."""
    if fator <= 1.0 + 1e-12 or not transicao:
        return None
    trechos = transicao if isinstance(transicao, dict) else dict.fromkeys(transicao)

    def enrijece(o) -> bool:
        for k in (None, o.ocorrencia):
            if (o.elemento_id, k) in trechos:
                vaos = trechos[(o.elemento_id, k)]
                if vaos is None or o.intervalo is None:
                    return True
                meio = (o.intervalo[0] + o.intervalo[1]) / 2
                return any(s0 <= meio <= s1 for s0, s1 in vaos)
        return False
    barras, mudou = [], False
    for b in snap.barras:
        o = b.origem[0] if b.origem else None
        if b.tipo == "portico" and o is not None and o.motivo == "trecho_viga" and enrijece(o):
            b = replace(b, modificadores=tuple((c, (m[0], m[1] * fator, m[2] * fator, m[3]) if c == conjunto else m)
                                               for c, m in b.modificadores))
            mudou = True
        barras.append(b)
    if not mudou:
        return None
    parametros = tuple(snap.parametros) + (ct.Parametro(
        "transicao_enrijecida", ct.arred(fator), "D-996: inércia à flexão das vigas de transição multiplicada (envoltória "
        "elástica × enrijecida, como o TQS)"),)
    return ct.com_hash(replace(snap, barras=tuple(barras), parametros=parametros), hash_)


# D-1848 (VI.10b4g, OBRA-3 R02): o caso «Hiperestático de protensão» não é resolvido de novo no pórtico enrijecido. No
# FOR0001.RSX do TQS há um só caso de hiperestático (caso 5), que as combinações do modelo com o MULETR (11/12) e as do
# VTN (16/17) usam igual; ele coincide com o pórtico SEM o enrijecimento (topo do lance 13,95 m do P3: TQS 2,67 tf·m,
# elástico 2,69, enrijecido 0,51). Os nomes são os de `estructo.lajes.hiperestatico.CASO` e `CASO_ATO` (o mesmo
# hiperestático com a força em t = 0), sem importar as lajes aqui.
CASOS_SEM_ENRIJECER = frozenset({"Hiperestático de protensão", "Hiperestático de protensão no ato"})


def casos_do_enrijecido(snap: ct.AnalysisSnapshot, conjunto: str = "ELU_vertical") -> list[str]:
    """Os casos que o pórtico enrijecido resolve de novo (D-996, D-1848)."""
    return [c.id for c in snap.casos if c.conjunto_id == conjunto and c.id not in CASOS_SEM_ENRIJECER]


def resolver_enrijecido(snap: ct.AnalysisSnapshot, resultados: dict, enrijecido: ct.AnalysisSnapshot,
                        resolver_caso, conjunto: str = "ELU_vertical") -> dict:
    """Os casos do pórtico enrijecido: os do `conjunto` resolvidos de novo; os outros (horizontais) e o hiperestático
    de protensão (D-1848, como o TQS) são os mesmos do pórtico normal, com o hash do enrijecido para a superposição."""
    saida = {}
    verticais = set(casos_do_enrijecido(snap, conjunto))
    for caso, r in resultados.items():
        saida[caso] = resolver_caso(enrijecido, caso) if caso in verticais else replace(r, hash_snapshot=enrijecido.hash)
    return saida
