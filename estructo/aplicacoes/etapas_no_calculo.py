"""As etapas de montagem do pré-moldado no cálculo (PRE.10, ADR-0022, 4; D-3615). Sem Qt.

Cada etapa é o edifício parcial de `modelo.etapas_montagem.do_edificio`, com o pórtico, as grelhas, as combinações e a 2ª ordem dele. As
vigas, os pilares, as sapatas e os blocos do modelo são dimensionados pela envoltória da estrutura acabada com as etapas; o esforço de uma
etapa não se soma ao de outra. O nome da combinação leva o da etapa, e é por ele que a memória mostra qual governou.

O pórtico da etapa não fica na memória: dele só saem os esforços, já com os ids e as repetições do modelo.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import etapas_montagem as em

CRITERIO_GAMA = "pre_moldados_etapas_gama_f"
SEM_A_ETAPA = "sem a etapa de montagem"         # o começo do aviso de etapa que não fecha (`relatorio_global`)
FINALIDADES = (cb.ELU, cb.CARACTERISTICA, cb.FREQUENTE)
LISTAS_DE_CARGA = ("cargas", "cargas_concentradas", "cargas_nodais", "cargas_de_superficie", "engastamentos", "deformacoes_impostas")
VALORES_DA_CARGA = ("q", "forca", "momento", "momento_j", "pressao", "eps", "curvatura")


@dataclass
class CalculoDaEtapa:
    nome: str
    vigas: dict                       # (pavimento, viga) → diagramas de ELU, com o nome da etapa
    pilares: list                     # `EsforcoPilar` de ELU, com os lances do modelo
    combinacoes: list                 # as das fundações
    acoes: dict                       # {combinação: {pilar: Esforcos}} na base
    gama_z: tuple = ()                # ((combinação, γz ou None), ...) das que têm horizontal
    avisos: tuple = ()


def marcada(nome: str, etapa: str) -> str:
    return f"{nome} ({etapa})"


# --- cargas -------------------------------------------------------------------------------------------------------------------------
def fracao_do_caso(caso: str, tipo: str, etapa) -> float:
    """O que do caso age na etapa: o peso próprio inteiro e a fração informada das outras. A ação excepcional não entra."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.temperatura import TIPO_RETRACAO, TIPO_TEMPERATURA
    if caso == "PP" or tipo == cm.PROTENSAO:
        return 1.0
    return {cb.PERMANENTE: etapa.permanente, cb.VARIAVEL: etapa.variavel, TIPO_TEMPERATURA: etapa.temperatura,
            TIPO_RETRACAO: etapa.temperatura}.get(tipo, 0.0)


def com_as_fracoes(snap, etapa):
    """O pórtico com as cargas verticais e as indiretas na fração da etapa, antes do vento e do desaprumo, que é calculado com elas."""
    from estructo.analitico import combinacoes as cm
    fracao = {c.id: fracao_do_caso(c.id, c.tipo or cm.TIPO_DO_CASO.get(c.id, ""), etapa) for c in snap.casos}

    def escala(v, f):
        return v if v is None else v * f if isinstance(v, (int, float)) else tuple(x * f for x in v)

    def da_etapa(carga):
        f = fracao[carga.caso]
        return carga if f == 1.0 else replace(carga, **{c: escala(getattr(carga, c), f) for c in VALORES_DA_CARGA if hasattr(carga, c)})
    listas = {n: tuple(da_etapa(c) for c in getattr(snap, n) if fracao[c.caso] > 0.0) for n in LISTAS_DE_CARGA}
    return replace(snap, casos=tuple(c for c in snap.casos if fracao[c.id] > 0.0), hash="", **listas)


def projeto_da_etapa(projeto, edificio, etapa) -> em.EdificioDaEtapa:
    """`do_edificio` com o γf das etapas e as ações horizontais dela: o vento entra na fração informada, pela velocidade (a pressão vai com
    o quadrado dela), e o desaprumo, só quando marcado."""
    from estructo.criterios import valor_efetivo
    from estructo.modelo import Criterio
    x = em.do_edificio(projeto, edificio, etapa)
    gama = float(valor_efetivo(CRITERIO_GAMA, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    proprios = {"gama_f": gama, "analise_acoes_horizontais": 1.0 if etapa.vento > 0.0 or etapa.desaprumo else 0.0,
                "desaprumo_no_portico": 1.0 if etapa.desaprumo else 0.0}
    x.projeto.criterios = [c for c in x.projeto.criterios if not (c.chave in proprios and c.escopo == "edifício" and c.alvo == x.edificio.id)] \
        + [Criterio(k, v, "edifício", x.edificio.id) for k, v in proprios.items()]
    x.edificio.vento = copy.copy(edificio.vento)
    x.edificio.vento.v0 = edificio.vento.v0 * max(etapa.vento, 0.0) ** 0.5
    return x


# --- da etapa ao modelo ---------------------------------------------------------------------------------------------------------------
def _ocorrencias_dos_lances(snap) -> dict:
    """{(pilar, planta, repetição): lance} e a inversa, pelo pórtico."""
    from estructo.analitico import combinacoes as cm
    return {(p, snap.no(bs[0].no_j).planta_id, bs[0].origem[0].ocorrencia): lance for (p, lance), bs in cm._barras_de_pilar(snap).items()}


def _pilares(x, projeto_modelo, snap_modelo, portico, avisos: list) -> list:
    """Os esforços dos lances da etapa nos lances do modelo. O lance contínuo na etapa e dividido no modelo (o nível ainda sem viga) vale
    para todos os lances do trecho, com o comprimento inteiro."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import travamento_pilar as tp
    esforcos, av, _p_delta = pm.esforcos_do_dimensionamento(x.projeto, x.edificio, portico)
    avisos += [a for a in av if a not in avisos]
    do_modelo = _ocorrencias_dos_lances(snap_modelo)
    alvo = {}
    for (p, planta, k), lance in _ocorrencias_dos_lances(portico[0]).items():
        pav, k = x.ocorrencia(planta, k)
        alvo[(p, lance)] = do_modelo.get((x.no_modelo(p), pav, k))
    juntos: dict = {}                                                      # (pilar, lance contínuo) → os lances do trecho, na etapa
    for p in x.edificio.pilares:
        for de, para in tp.mapa_de_lances(x.edificio, p, tp.unir_ligado(x.projeto, x.edificio, p)).items():
            juntos.setdefault((p.id, para), [para]).append(de)
    saida = []
    for e in esforcos:
        nome = marcada(e.combinacao, x.etapa.nome)
        for lance in juntos.get((e.pilar, e.lance), (e.lance,)):
            if (no_modelo := alvo.get((e.pilar, lance))) is not None:
                saida.append(replace(e, pilar=x.no_modelo(e.pilar), lance=no_modelo, combinacao=nome))
    return saida


def _vigas(x, edificio, portico, avisos: list) -> dict:
    from estructo.modelo.elementos import SOLTA
    from estructo.vigas import entrada as en
    from estructo.vigas import leitura as lt
    from estructo.vigas import processamento as pv
    from estructo.vigas import segunda_ordem as so
    if not pv.esforcos_do_portico(x.projeto, x.edificio):
        avisos.append("os esforços das vigas saem da grelha, e as etapas de montagem não entram neles")
        return {}
    segunda = so.do_projeto(x.projeto, x.edificio, portico)
    auxiliares = so.dos_auxiliares(x.projeto, x.edificio, portico)
    elastico = pv._elastico_com_transicao(x.projeto, x.edificio)
    saida: dict = {}
    for pav in x.edificio.pavimentos:
        origem, primeira = x.pavimentos[pav.id]
        figuras = en.figuras_ativas(edificio, origem) if pav.vigas else None
        for v in pav.vigas:
            ident = x.no_modelo(v.id)
            if v.perfil:
                continue
            try:
                eixo = en.entrada_da_viga(edificio, origem, ident, figuras).eixo
                esforco = pv.esforco_do_portico(x.edificio, pav.id, v.id, portico, eixo=eixo, segunda_ordem=segunda, elastico=elastico,
                                                auxiliares=auxiliares)
            except (en.ErroEntradaViga, lt.ErroLeitura) as erro:
                avisos.append(f"{v.nome} fora da etapa ({erro})")
                continue
            # em cada planta em que o pavimento-tipo se divide, a repetição recomeça de 1: o nome leva a primeira do modelo
            solta = v.capa_ligacao == SOLTA
            onde = x.etapa.nome if primeira == 1 else f"{x.etapa.nome}, da {primeira}ª repetição"
            saida.setdefault((origem, ident), []).extend(replace(d, nome=marcada(d.nome, onde), etapa=x.etapa.nome,
                                                                        sem_a_capa=solta) for d in esforco.diagramas)
    return saida


def _na_base(x, edificio, portico, avisos: list) -> tuple[list, dict]:
    """As ações na base dos pilares, com os ids do modelo. O pilar que ainda não está de pé entra com zero quando divide a fundação com um
    que já está; a fundação ainda sem pilar fica sem a combinação."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos.contrato import Esforcos
    lidas = pm.acoes_nas_fundacoes(x.projeto, x.edificio, portico, (FINALIDADES,))
    avisos += [a for a in lidas.avisos if a not in avisos]
    juntos = []
    for pav in edificio.pavimentos:
        de = {f.id: set(f.pilares) for f in (*pav.blocos, *pav.sapatas)}
        for va in pav.vigas_alavanca:
            par = de.get(va.sapata_divisa, set()) | de.get(va.equilibrio, {va.equilibrio})
            de[va.sapata_divisa] = de[va.equilibrio] = par
        juntos += list(de.values())
    combinacoes, acoes = [], {}
    for c in lidas.combinacoes:
        nome = marcada(c.nome, x.etapa.nome)
        combinacoes.append(replace(c, nome=nome))
        por = {x.no_modelo(p): e for p, e in lidas.acoes[c.nome].items()}
        for pilares in juntos:
            if pilares & set(por):
                por.update({p: Esforcos() for p in pilares - set(por)})
        acoes[nome] = por
    return combinacoes, acoes


def _gama_z(x, portico) -> tuple:
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import estabilidade as es
    snap, resultados, combs, _av = portico
    favt = es.favt_do_projeto(x.projeto, x.edificio, snap, resultados, cache=es.cache_do_portico(portico))
    gamas, _mapa = dp.segunda_ordem_global(snap, resultados, combs, dp.limite_do_projeto(x.projeto, x.edificio), favt=favt)
    return tuple((g.combinacao, None if g.valor is None else float(g.valor)) for g in gamas)


# --- cálculo ---------------------------------------------------------------------------------------------------------------------------
def tem_etapas(edificio) -> bool:
    from estructo.modelo.pre_moldado import e_pre_moldado
    return e_pre_moldado(edificio) and bool(edificio.pre_moldado.etapas)


def calcular(projeto, edificio, etapa, snap_modelo) -> CalculoDaEtapa:
    """Uma etapa: o pórtico dela resolvido e os esforços levados ao modelo (`snap_modelo`: o pórtico da estrutura acabada)."""
    from estructo.analitico import grelha
    from estructo.aplicacoes import pilares_do_modelo as pm
    x = projeto_da_etapa(projeto, edificio, etapa)
    with grelha.mesas_da_etapa():                                          # as grelhas dela, soltas no fim; as do modelo ficam
        portico = pm.portico_resolvido(x.projeto, x.edificio, etapa.nome, etapa=etapa)
    avisos: list[str] = list(portico[3])
    gama_z = _gama_z(x, portico) if etapa.vento > 0.0 or etapa.desaprumo else ()
    vigas = _vigas(x, edificio, portico, avisos)
    pilares = _pilares(x, projeto, snap_modelo, portico, avisos)
    combinacoes, acoes = _na_base(x, edificio, portico, avisos)
    return CalculoDaEtapa(etapa.nome, vigas, pilares, combinacoes, acoes, gama_z, tuple(avisos))


def com_etapas(projeto, edificio, portico):
    """O pórtico da estrutura acabada com o cálculo de cada etapa em `portico.etapas`. A etapa que não fecha fica fora da envoltória, com
    aviso de gravidade nas ocorrências do processamento."""
    if not tem_etapas(edificio) or getattr(portico, "etapas", ()):
        return portico
    etapas, avisos, da_acabada = [], portico[3], set(portico[3])
    for e in edificio.pre_moldado.etapas:
        try:
            r = calcular(projeto, edificio, e, portico[0])
        except Exception as erro:                                          # noqa: BLE001 (uma etapa que não monta não para as outras)
            avisos.append(f"pilares, vigas e fundações {SEM_A_ETAPA} «{e.nome}»: {str(erro)[:160]}")
            continue
        etapas.append(r)
        avisos += [f"{e.nome}: {a}" for a in r.avisos if a not in da_acabada and not a.startswith("DESAPRUMO")
                   and not (e.vento <= 0.0 and a.startswith("VENTO"))]
        avisos += avisos_da_estabilidade(r)
    portico.etapas = tuple(etapas)
    return portico


def avisos_da_estabilidade(r: CalculoDaEtapa) -> list[str]:
    if not r.gama_z:
        return []
    instaveis = [n for n, g in r.gama_z if g is None]
    if instaveis:
        return [f"{r.nome}: instável ou sem γz aplicável em {len(instaveis)} combinação(ões), a primeira {instaveis[0]}"]
    nome, g = max(r.gama_z, key=lambda t: t[1])
    return [f"{r.nome}: γz até {g:.3f} ({nome})".replace(".", ",")]


# --- o que o dimensionamento lê ----------------------------------------------------------------------------------------------------------
def diagramas_da_viga(portico, pavimento_id: str, viga_id: str) -> tuple:
    return tuple(d for r in getattr(portico, "etapas", ()) for d in r.vigas.get((pavimento_id, viga_id), ()))


def esforcos_dos_pilares(portico) -> list:
    return [e for r in getattr(portico, "etapas", ()) for e in r.pilares]


def nas_fundacoes(portico, finalidades) -> tuple[list, dict]:
    """(combinações das `finalidades`, ações) das etapas."""
    combinacoes, acoes = [], {}
    for r in getattr(portico, "etapas", ()):
        combinacoes += [c for grupo in finalidades for c in r.combinacoes if c.finalidade in grupo]
        acoes.update(r.acoes)
    return combinacoes, acoes
