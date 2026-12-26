"""IP.2c (D-1372): rigidez que a laje dá a um ponto dela, tirada da grelha da planta, para o pórtico do Modelo IV. Sem Qt.

Obra OBRA-10 (TQS V22, Modelo VI, 07/12/2026): a base dos P302–P307, que nascem na laje da cobertura, só tem a barra do
pilar no .POR, mas no RSX a ponta de baixo tem N 0,88 tf, V 0,88 tf e M 1,33 tf·m com o nó deslocado (uz −3,0 cm): a
laje do Modelo VI apoia e engasta parcialmente a base, com rigidez aparente de 30 a 120 tf/m na vertical. No Modelo IV
do Estructo a laje não está no pórtico; a base apoiada só na vertical e articulada (D-1371) levava todo o momento ao
topo e armava mais que o TQS (P302 4 φ12,5 × 4 φ10). E o apoio elástico da IP.1 (fundação fictícia, mola de 0,01 tf/m)
descia ~200 m no pórtico, onde a laje que o segura no Modelo VI não existe.

Regra: a flexibilidade da grelha da planta no nó de laje mais perto do ponto (o próprio nó do apoio, quando há), com os
apoios dela (pilares, molas G7/G11, os CML da IP.1), por três casos unitários: FZ = 1 kN, MX = 1 kN·m e MY = 1 kN·m.
As molas do pórtico são as inversas dos termos da diagonal: kz = 1/δz, krx = 1/θx, kry = 1/θy (coeficiente de
influência, Soriano, *Análise de Estruturas*, cap. 5: a matriz de flexibilidade do ponto). Hipóteses (D-1372):
- só a diagonal (o acoplamento entre FZ e os giros fica fora; o .POR não tem mola acoplada);
- no apoio elástico da IP.1 as vigas que chegam ao nó também estão na grelha, então a rigidez delas entra duas vezes
  (na mola e na barra do pórtico): mola um pouco mais rígida que a real; a do pilar que nasce em laje não tem isso (no
  pórtico nenhuma viga chega à base dele);
- a grelha é a da geometria (sem cargas), linear, com a rigidez da análise global (15.7.3: lajes 0,3·Ic e vigas
  0,4·Ic, IP.2g, D-1375), como a laje do Modelo VI no pórtico do TQS.
"""
from __future__ import annotations

import logging
import math
import threading
from dataclasses import replace

from estructo.analitico import contrato as ct
from estructo.fundacoes import radier_estacas

_LOG = logging.getLogger(__name__)

_ESTADO = threading.local()
CASOS = (("IP2C-FZ", (0.0, 0.0, -1.0), (0.0, 0.0, 0.0)), ("IP2C-MX", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
         ("IP2C-MY", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0)))


def reducoes(projeto, edificio) -> tuple[float, float]:
    """IP.2g (D-1375): (laje, viga) da não linearidade física da análise global (15.7.3, critérios `inercia_lajes` e
    `inercia_vigas`), as do pórtico. O Modelo VI do TQS põe a laje no pórtico com elas (OBRA-10: nervura da cobertura
    com 0,30·Ic e vigas com 0,40·Ic no FOR0007M.GRE)."""
    from estructo.criterios import valor_efetivo
    def v(chave):
        return float(valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    return v("inercia_lajes"), v("inercia_vigas")


def redutores_proprios(projeto, edificio, pavimento_id: str, ocorrencia: int) -> dict[str, float]:
    """{id da laje ou da viga: redutor} das que não levam o `inercia_lajes` ou o `inercia_vigas`: as pré-moldadas (PRE.7) e o radier
    com estacas pela sondagem (D-2851)."""
    from estructo.analitico.estabilidade_pre_moldada import redutores_das_lajes, redutores_das_vigas
    return {**redutores_das_vigas(edificio, pavimento_id, projeto.criterios),
            **redutores_das_lajes(edificio, pavimento_id, projeto.criterios),
            **radier_estacas.inercias(projeto, edificio, pavimento_id, ocorrencia)}


def reduzida(snap: ct.AnalysisSnapshot, f_laje: float, f_viga: float, proprios: dict[str, float] | None = None) -> ct.AnalysisSnapshot:
    """A grelha com a inércia à flexão das barras multiplicada por `f_laje` (barras de laje) e `f_viga` (vigas), em todos
    os conjuntos; área, torção e elos rígidos ficam (IP.2g, D-1375). `proprios`: {id: fator} no lugar deles
    (`redutores_proprios`)."""
    if f_laje == 1.0 and f_viga == 1.0 and not proprios:
        return snap
    barras = []
    for b in snap.barras:
        f = f_viga if b.tipo == "grelha_viga" else f_laje if b.tipo.startswith("grelha_") else 1.0
        if proprios and b.tipo in ("grelha_laje", "grelha_viga") and b.origem:
            f = proprios.get(b.origem[0].elemento_id, f)
        if f != 1.0:
            b = replace(b, modificadores=tuple((c, (m[0], m[1] * f, m[2] * f, m[3])) for c, m in b.modificadores))
        barras.append(b)
    return ct.com_hash(replace(snap, barras=tuple(barras)))


def calculando() -> bool:
    """True dentro do cálculo das molas: o pórtico das mesas da grelha não pede molas de novo (sem recursão)."""
    return bool(getattr(_ESTADO, "ativo", False))


def _no_mais_perto(snap: ct.AnalysisSnapshot, ponto, tipos=("grelha_laje",)) -> str | None:
    nos = {n for b in snap.barras if b.tipo in tipos for n in (b.no_i, b.no_j)}
    if not nos:
        return None
    return min(nos, key=lambda n: (round(math.hypot(snap.no(n).x - ponto[0], snap.no(n).y - ponto[1]), 9), n))


def raio_do_pilar(pilar) -> float:
    """IP.2h (D-1376): metade da maior dimensão da seção do primeiro lance (m), o alcance da mesa rígida na laje."""
    lances = getattr(pilar, "lances", None) or []
    if not lances:
        return 0.0
    return max(float(getattr(lances[0], "b", 0.0) or 0.0), float(getattr(lances[0], "h", 0.0) or 0.0)) / 2.0


def com_mestre(snap: ct.AnalysisSnapshot, ponto, raio: float):
    """IP.2h (D-1376): como o TQS liga o nó do pilar que nasce em laje aos nós da laje nos cantos da seção por barras
    rígidas (FOR0007M.GRE da OBRA-10: material RIGID), um nó mestre no centro do pilar com elos rígidos a cada nó de laje
    a até `raio` + 0,05 m. Sem nó nesse alcance (ou `raio` = 0), o nó de laje mais perto. Devolve (snapshot, nó)."""
    from estructo.analitico import grelha
    nos = sorted({n for b in snap.barras if b.tipo.startswith("grelha_") and b.tipo != "grelha_viga"
                  for n in (b.no_i, b.no_j)})
    perto = [n for n in nos if raio > 0.0
             and math.hypot(snap.no(n).x - ponto[0], snap.no(n).y - ponto[1]) <= raio + 0.05 + 1e-9]
    if len(perto) < 2:
        return snap, _no_mais_perto(snap, ponto)
    base = snap.no(perto[0])
    origem = (ct.OrigemAnalitica("", 0, "no", None, base.ocorrencia, 1, "mestre_pilar_na_laje"),)
    mestre = replace(base, id=ct.id_curto("N", "mestre_laje", round(ponto[0], 4), round(ponto[1], 4)), x=float(ponto[0]),
                     y=float(ponto[1]), origem=origem)
    elos = tuple(ct.BarraAnalitica(ct.id_curto("B", "elo_rigido", mestre.id, n), "elo_rigido", mestre.id, n,
                                   (0.0, 0.0, 1.0), "", "", snap.barras[0].formulacao, grelha.LIVRE, grelha.LIVRE,
                                   None, None, None, None, (), "",
                                   (ct.OrigemAnalitica("", 0, "trecho_rigido", None, base.ocorrencia, 1,
                                                       "mestre_pilar_na_laje"),))
                 for n in perto)
    # SE.4a2 (D-2817): as molas do solo dos nós ligados passam ao mestre (um elo rígido só aceita um nó apoiado)
    solo = [v for v in snap.vinculos if v.no in perto and any(o.motivo == grelha.MOTIVO_BASE_ELASTICA for o in v.origem)]
    vinculos = snap.vinculos
    if solo:
        molas, acopladas = grelha.solo_no_mestre([(snap.no(v.no).x, snap.no(v.no).y, grelha.matriz_das_molas(v.molas, v.acopladas)) for v in solo], ponto)
        vinculos = (*(v for v in vinculos if v not in solo), replace(solo[0], id=ct.id_curto("V", mestre.id), no=mestre.id, molas=molas,
                                                                     acopladas=acopladas, unidade_molas="kN/m e kN·m/rad"))
    return ct.com_hash(replace(snap, nos=(*snap.nos, mestre), barras=(*snap.barras, *elos), vinculos=vinculos)), mestre.id


def _guardados(cache: dict | None) -> dict | None:
    from estructo.analitico import grelha
    g = getattr(grelha._MESAS, "guardados", None)       # PG.7/PG.16: o processamento global guarda por bloco
    return g if g is not None else cache


def molas_no_ponto(projeto, edificio, pavimento_id: str, ocorrencia: int, ponto, *, alcance: float = 0.50,
                   no_do_apoio: str | None = None, cache: dict | None = None, raio: float = 0.0,
                   completo: bool = False) -> tuple[float, float, float, str] | None:
    """(kz kN/m, krx kN·m/rad, kry kN·m/rad, nó da grelha) no ponto (x, y) da planta; None sem grelha que resolva ou sem
    nó de laje a até `alcance` m. `no_do_apoio`: o id do elemento do vínculo da grelha no ponto (o apoio elástico da
    IP.1), cujo nó recebe os casos unitários. `cache`: dicionário da chamada (o pórtico passa o dele); dentro de
    `grelha.mesas_guardadas()` vale o do bloco."""
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    guardados = _guardados(cache)
    base = ("mola_laje_15.7.3", id(edificio), grelha._chave_criterios(projeto), pavimento_id, ocorrencia)
    chave = base + (round(ponto[0], 4), round(ponto[1], 4), no_do_apoio, round(raio, 4))
    if guardados is not None and chave in guardados and guardados[chave][0] is edificio:
        return _quatro(guardados[chave][1]) if not completo else guardados[chave][1]
    snap = None
    if guardados is not None and base in guardados and guardados[base][0] is edificio:
        snap = guardados[base][1]
    if snap is None:
        _ESTADO.ativo = True
        try:
            snap = reduzida(grelha.gerar(projeto, edificio, pavimento_id, ocorrencia), *reducoes(projeto, edificio),
                            redutores_proprios(projeto, edificio, pavimento_id, ocorrencia))
        finally:
            _ESTADO.ativo = False
        if guardados is not None:
            guardados[base] = (edificio, snap)
    saida = _calcular(snap, pavimento_id, ocorrencia, ponto, alcance, no_do_apoio, ss, raio)
    if guardados is not None:
        guardados[chave] = (edificio, saida)
    return saida if completo else _quatro(saida)


def _quatro(saida):
    return None if saida is None else saida[:4]


def rigidez_no_ponto(projeto, edificio, pavimento_id: str, ocorrencia: int, ponto, **kw):
    """IP.2i (D-1377): (K 3 × 3 em UZ, RX, RY, kN/m e kN·m/rad, nó) no ponto, ou None. Mesmos argumentos de
    `molas_no_ponto`."""
    r = molas_no_ponto(projeto, edificio, pavimento_id, ocorrencia, ponto, completo=True, **kw)
    if r is None or r[4] is None:
        return None
    return r[4], r[3]


def _calcular(snap, pavimento_id, ocorrencia, ponto, alcance, no_do_apoio, ss, raio=0.0):
    if snap.erros:
        return None
    no = None
    if no_do_apoio is not None:
        no = next((v.no for v in snap.vinculos if any(o.elemento_id == no_do_apoio for o in v.origem)), None)
        if no is None:
            return None
    else:
        snap, no = com_mestre(snap, ponto, raio)
        if no is None or math.hypot(snap.no(no).x - ponto[0], snap.no(no).y - ponto[1]) > alcance + 1e-9:
            return None
    conjunto = snap.casos[0].conjunto_id if snap.casos else "grelha"
    origem = (ct.OrigemAnalitica(pavimento_id, 0, "carga", None, ocorrencia, 1, "mola_da_laje"),)
    casos = tuple(ct.CasoAnalise(c, conjunto, "IP.2c: caso unitário") for c, _f, _m in CASOS)
    nodais = tuple(ct.CargaNodal(ct.id_curto("U", c, no), c, no, f, m, origem) for c, f, m in CASOS)
    s = ct.com_hash(replace(snap, casos=casos, cargas=(), cargas_concentradas=(), cargas_nodais=nodais))
    try:
        # RR.15: os três casos unitários com a rigidez montada uma vez (os mesmos números do resolver_snapshot)
        d = [r[no] for r in ss.deslocamentos_varios(s, [c for c, _f, _m in CASOS], (no,))]
    except Exception as erro:                              # noqa: BLE001 (grelha sem apoio: sem mola)
        # A3 (revisão de 10/12/2026): grelha sem apoio (mecanismo, bloqueio) é o esperado e o pórtico avisa
        # «K2-MOLA-LAJE»; outro erro (de programação) vai também ao registro com o rastro
        from estructo import falhas_esperadas as fe
        from estructo.analitico.solver.nucleo import Mecanismo
        fe.registrar(_LOG, f"mola da laje em {pavimento_id}/{ocorrencia}", erro,
                     (Mecanismo, ss.Bloqueado, *fe.GEOMETRIA))
        return None
    dz, rx, ry = abs(float(d[0][2])), abs(float(d[1][3])), abs(float(d[2][4]))
    if min(dz, rx, ry) <= 0.0:
        return None
    # IP.2i (D-1377): a matriz de flexibilidade inteira (UZ, RX, RY) no nó, com a carga vertical para cima (o caso FZ é
    # para baixo), e a rigidez acoplada K = F⁻¹ (Soriano, cap. 5); simétrica pelo teorema de Maxwell-Betti
    import numpy as np
    f = np.array([[-float(d[0][i]) for i in (2, 3, 4)], [float(d[1][i]) for i in (2, 3, 4)],
                  [float(d[2][i]) for i in (2, 3, 4)]])
    f = (f + f.T) / 2.0
    try:
        k = np.linalg.inv(f)
    except np.linalg.LinAlgError:
        k = None
    if k is None or np.any(np.linalg.eigvalsh((k + k.T) / 2.0) <= 0.0):
        k = None
    return (1.0 / dz, 1.0 / rx, 1.0 / ry, no, None if k is None else tuple(tuple(float(x) for x in row) for row in k))
