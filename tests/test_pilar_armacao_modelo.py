"""U.13b: armação do pilar do modelo a partir do dimensionamento dos lances (`estructo/pilares/armacao_modelo.py`).

Oráculos à mão. Os resultados do dimensionamento são montados no teste (arranjo, seção com as barras e seções
verificadas), para isolar a passagem do dimensionamento para a armação; a armação em si é a do U.13a (oráculos em
test_pilar_armacao.py).

Seção 30 × 14 cm, c = 2,5 cm, estribo φ5, 4 φ10: barras a 2,5 + 0,5 + 0,5 = 3,5 cm das faces, em x = ±0,115 m e
y = ±0,035 m. Elástico, sem fissura: A = 0,042 m², Ix = 0,30·0,14³/12 = 6,86·10⁻⁵ m⁴.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.modelo import Pavimento
from estructo.pilares import armacao_modelo as am
from estructo.pilares.armacao import ArmacaoNaoCoberta
from estructo.pilares.arranjos import ArranjoRetangular
from estructo.pilares.contrato import EsforcoPilar
from tests.test_portico_espacial import _pilar, _projeto

ARR = ArranjoRetangular(2, 2, 10.0)


@dataclass(frozen=True)
class _Sec:
    n: float
    mx: float
    my: float


@dataclass(frozen=True)
class _Ver:
    secao: _Sec


@dataclass(frozen=True)
class _Res:
    verificadas: tuple


@dataclass(frozen=True)
class _Esc:
    arranjo: object
    secao: object
    resultado: object


@dataclass(frozen=True)
class _Tr:
    phi_t: float | None
    s: float | None


@dataclass(frozen=True)
class _Pil:
    escolha: object
    transversal: object = None
    torcao_no_arranjo: dict = field(default_factory=dict)
    faixas: tuple = ()


def _secao(fck=25.0, arr=ARR):
    return SecaoConcreto.retangular(Concreto(fck=fck), 0.30, 0.14,
                                    arr.barras(0.30, 0.14, cobrimento=0.025, estribo_mm=5.0))


def _resultado(solicitacoes, arr=ARR, phi_t=5.0, s=120.0):
    return _Pil(_Esc(arr, _secao(arr=arr), _Res(tuple(_Ver(_Sec(*x)) for x in solicitacoes))), _Tr(phi_t, s))


def test_barras_tracionadas_pelo_equilibrio():
    """Compressão centrada (N = 600 kN): deformação uniforme, nenhuma barra tracionada.
    N = 600, Mx = 3 kN·m: elástico, na barra de y = −0,035 σ = 600/0,042 − 3·0,035/6,86·10⁻⁵ = 14 286 − 1 531 kPa,
    ainda comprimida com folga de 9 vezes; o diagrama não linear não inverte isso.
    Flexão simples (N = 0, Mx = 10 kN·m): o concreto não resiste à tração (8.2.10.1), então a resultante de tração só
    pode estar nas barras: alguma barra tracionada. Basta uma seção verificada com tração para o lance contar."""
    assert not am.barras_tracionadas(_resultado([(600.0, 0.0, 0.0)]))
    assert not am.barras_tracionadas(_resultado([(600.0, 3.0, 0.0)]))
    assert am.barras_tracionadas(_resultado([(0.0, 10.0, 0.0)]))
    assert am.barras_tracionadas(_resultado([(600.0, 0.0, 0.0), (0.0, 10.0, 0.0)]))


def test_torcao_e_faixas_contam_como_tracao():
    """Compressão centrada (sem tração pelo equilíbrio), mas com torção descontada no arranjo (a Asl de torção é
    tração na treliça, 17.5.1.6) ou com as faixas do pilar-parede (15.9.3, momentos fora das seções verificadas):
    tracionadas, CONSERVADOR."""
    from dataclasses import replace
    base = _resultado([(600.0, 0.0, 0.0)])
    assert not am.barras_tracionadas(base)
    assert am.barras_tracionadas(replace(base, torcao_no_arranjo={"C1": (1e-4, (0.2, 0.1))}))
    assert am.barras_tracionadas(replace(base, faixas=("uma faixa",)))


def test_aco_do_estribo():
    """NBR 7480: φ5 só em CA-60; as outras bitolas de estribo, CA-50."""
    assert am.aco_do_estribo(5.0) == "CA-60" and am.aco_do_estribo(6.3) == "CA-50"


def _modelo(n=600.0):
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, ter, _cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.30, 0.14, fund, ter)
    p.cobrimento, p.fck = 0.025, 25.0
    es = [EsforcoPilar(p.id, pav.id, est, cota, "C1", "ELU", "Estructo", N=n)
          for pav, cotas in ((fund, (0.0, 3.0)), (ter, (3.0, 6.0))) for est, cota in zip(("base", "topo"), cotas)]
    return ed, p, fund, ter, es


def test_pilar_de_dois_lances_do_modelo_a_mao():
    """Dois lances de 300 cm (0–3 e 3–6 m), 4 φ10 comprimidas, estribo φ5 c/12, C25, 80 cm de prolongamento.
    Níveis pelo pavimento na cota do topo: "Térreo" (3 m) e "Cobertura" (6 m).
    Longitudinais: 300 + 40 = 340 (Térreo) e 300 + 80 = 380 (Cobertura).
    Estribos (U.13a): Térreo ⌈300/12⌉ = 25; Cobertura 8 na emenda + ⌈(380 − 40)/12 = 28,3⌉ = 29 → 37. Total 62."""
    ed, p, fund, ter, es = _modelo()
    res = {(p.id, fund.id): _resultado([(600.0, 0.0, 0.0)]), (p.id, ter.id): _resultado([(600.0, 0.0, 0.0)])}
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    est = arm.da_posicao(1)
    assert (est.tipo, est.quantidade, est.lances, est.medidas_cm) == ("estribo", 62, ["Térreo", "Cobertura"],
                                                                       (25.0, 9.0))
    longs = [(x.comprimento_cm, x.quantidade, x.lances) for x in arm.posicoes if x.tipo == "longitudinal"]
    assert longs == [(340, 4, ["Térreo"]), (380, 4, ["Cobertura"])]


def test_lance_com_tracao_usa_traspasse_de_tracao():
    """O lance de baixo com uma combinação de flexão simples (barras tracionadas): traspasse de tração, 80 cm (U.13a):
    Térreo = 300 + 80 = 380; Cobertura = 300 + 80 de prolongamento = 380: mesma posição (U.13a), 8 barras."""
    ed, p, fund, ter, es = _modelo()
    res = {(p.id, fund.id): _resultado([(600.0, 0.0, 0.0), (0.0, 10.0, 0.0)]),
           (p.id, ter.id): _resultado([(600.0, 0.0, 0.0)])}
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    longs = [(x.comprimento_cm, x.quantidade, x.lances) for x in arm.posicoes if x.tipo == "longitudinal"]
    assert longs == [(380, 8, ["Térreo", "Cobertura"])]
    assert arm.emendas[0].tracionadas


def test_lance_com_bitola_de_canto():
    """U.13e3d: o lance de baixo com o arranjo (3, 2) de 4 φ12,5 nos cantos e 2 φ10 (U.10b2b) e o de cima com 8 φ10:
    a armação recebe a bitola de canto e separa as posições do Térreo; a emenda usa a maior, φ12,5: 40φ = 50 cm
    (oráculo do traspasse em test_pilar_armacao), Térreo 300 + 50 = 350 nas duas posições."""
    ed, p, fund, ter, es = _modelo()
    mista = _resultado([(600.0, 0.0, 0.0)], arr=ArranjoRetangular(3, 2, 10.0, 12.5))
    ok = _resultado([(600.0, 0.0, 0.0)])
    arm = am.armar_pilar_do_modelo(ed, p, {(p.id, fund.id): mista, (p.id, ter.id): ok}, es, prolongamento_topo=0.80)
    longs = [(x.bitola_mm, x.comprimento_cm, x.quantidade, x.lances) for x in arm.posicoes if x.tipo == "longitudinal"]
    assert longs[:2] == [(12.5, 350, 4, ["Térreo"]), (10.0, 350, 2, ["Térreo"])]
    assert arm.emendas[0].bitola_mm == 12.5


def test_recusas():
    ed, p, fund, ter, es = _modelo()
    ok = _resultado([(600.0, 0.0, 0.0)])
    with pytest.raises(ArmacaoNaoCoberta, match="sem dimensionamento"):
        am.armar_pilar_do_modelo(ed, p, {(p.id, fund.id): ValueError("sem arranjo"), (p.id, ter.id): ok}, es,
                                 prolongamento_topo=0.80)
    # bitolas mistas nos cantos entram desde o U.13e3d (test_lance_com_bitola_de_canto)
    sem_estribo = _resultado([(600.0, 0.0, 0.0)], phi_t=None, s=None)
    with pytest.raises(ArmacaoNaoCoberta, match="sem estribo"):
        am.armar_pilar_do_modelo(ed, p, {(p.id, fund.id): sem_estribo, (p.id, ter.id): ok}, es,
                                 prolongamento_topo=0.80)
    p.forma = "Em L"                      # o circular entrou no U.13e3c1 (teste abaixo); L e U ainda não
    with pytest.raises(ArmacaoNaoCoberta, match="em l"):
        am.armar_pilar_do_modelo(ed, p, {(p.id, fund.id): ok, (p.id, ter.id): ok}, es, prolongamento_topo=0.80)


def test_pilar_circular_do_modelo():
    """U.13e3c1: pilar circular (D = b = 0,30 m, K.2e1) com 6 φ10 e estribo φ5 c/12 nos dois lances, comprimido
    (N = 600 kN centrado). Os lances saem com forma circular, b = h = 0,30 e sem arranjo por face; a armação usa o
    estribo circular de diâmetro externo 30 − 2 × 2,5 = 25 cm (comprimento conferido em test_pilar_armacao)."""
    from estructo.pilares.arranjo_poligonal import ArranjoCircular
    ed, p, fund, ter, es = _modelo()
    p.forma = "Circular"
    arr = ArranjoCircular(10.0, 6, 0.30)
    sec = SecaoConcreto.circular(Concreto(fck=25.0), 0.30, arr.barras(None, cobrimento=0.025, estribo_mm=5.0))
    r = _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 120.0))
    res = {(p.id, fund.id): r, (p.id, ter.id): r}
    lances, _cob = am.lances_de_armacao(ed, p, res, es)
    assert [(la.forma, la.b, la.h, la.arranjo, la.n_barras) for la in lances] == [("circular", 0.30, 0.30, None, 6)] * 2
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    assert {x.medidas_cm for x in arm.posicoes if x.tipo == "estribo"} == {(25.0,)}
    assert not any(x.tipo == "grampo" for x in arm.posicoes) and arm.pendencias == ()
    # o caminho da prancha (achado da revisão: o `ArranjoCircular` não tem nx/ny): arranjos (0, 0) e o desenho sai
    assert am.arranjos_do_modelo(ed, p, res, es) == [(0, 0), (0, 0)]
    from estructo.aplicacoes import pilar_desenho as pdz
    from estructo.aplicacoes import pilares_do_modelo as pm
    lances, arranjos, base, cob, arm = pm.armar_dimensionado(ed, p, res, es)
    doc = pdz.documento(p.nome, lances, arm, arranjos=arranjos, nivel_base=base, cobrimento=cob)
    assert sum(o.ferro is not None and o.ferro.tipo == "estribo" for o in doc.objetos) == 2


@pytest.mark.lento
def test_com_o_dimensionamento_do_modelo():
    """Os dois lances dimensionados de verdade (N = 200 kN centrado, com os momentos mínimos e a 2ª ordem do pilar
    esbelto, λ ≈ 74): a armação usa o arranjo e o estribo adotados em cada lance e os níveis do modelo (sem número
    à mão: só a coerência com o dimensionamento)."""
    from estructo.pilares import dimensionamento as dm
    ed, p, fund, _ter, es = _modelo(200.0)
    res = dm.dimensionar_pilares(ed, es)
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    r0 = res[(p.id, fund.id)]
    longs = [x for x in arm.posicoes if x.tipo == "longitudinal"]
    assert longs[0].bitola_mm == r0.escolha.arranjo.bitola_mm and longs[0].lances[0] == "Térreo"
    assert arm.da_posicao(1).tipo == "estribo" and arm.da_posicao(1).bitola_mm == r0.transversal.phi_t


def test_pavimento_tipo_le_a_ocorrencia():
    """Tipo com 2 repetições (3 e 6 m) entre a fundação e a cobertura (9 m). Níveis: "Tipo 1" (3 m), "Tipo 2" (6 m)
    e "Cobertura" (9 m), pelas ocorrências do edifício. Com a exceção b = 0,40 m na ocorrência 2, a seção muda entre
    os lances (aumenta na Cobertura): a exceção da ocorrência é lida, como no dimensionamento, e a emenda da seção que
    aumenta fica no pé da Cobertura (U.13e3a; antes recusada)."""
    from estructo.modelo import pavimento_tipo as pt
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo", 2),
                          Pavimento("Cobertura", 9.0, 3.0, "Cobertura")])
    fund, tipo, _cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.30, 0.14, fund, tipo)
    p.cobrimento, p.fck = 0.025, 25.0
    trechos = ((fund.id, 0.0, 3.0), (f"{tipo.id}#1", 3.0, 6.0), (f"{tipo.id}#2", 6.0, 9.0))
    es = [EsforcoPilar(p.id, lid, est, cota, "C1", "ELU", "Estructo", N=600.0)
          for lid, c0, c1 in trechos for est, cota in (("base", c0), ("topo", c1))]
    ok = _resultado([(600.0, 0.0, 0.0)])
    res = {(p.id, lid): ok for lid, _, _ in trechos}
    lances, cob = am.lances_de_armacao(ed, p, res, es)
    assert [la.nivel for la in lances] == ["Tipo 1", "Tipo 2", "Cobertura"] and cob == 0.025
    p.excecoes = {pt.chave(tipo.id, 2): {"b": 0.40}}                # exceção como o `definir_na_ocorrencia` grava
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    assert [(x.medidas_cm, x.lances) for x in arm.posicoes if x.tipo == "estribo"] == [
        ((25.0, 9.0), ["Tipo 1", "Tipo 2"]), ((35.0, 9.0), ["Cobertura"])]
    assert [(e.nivel, e.no_lance_de_baixo) for e in arm.emendas] == [("Tipo 2", False), ("Cobertura", False)]


def test_lance_do_meio_sem_esforcos_e_recusado():
    """Sem os esforços do lance de baixo no meio de três, os lances não se encadeiam: recusa clara."""
    ed, p, fund, ter, es = _modelo()
    ok = _resultado([(600.0, 0.0, 0.0)])
    es_ter = [e for e in es if e.lance == ter.id]
    es_cima = [EsforcoPilar(p.id, "X", est, cota, "C1", "ELU", "Estructo", N=600.0)
               for est, cota in (("base", 9.0), ("topo", 12.0))]
    with pytest.raises(ArmacaoNaoCoberta, match="não se encadeiam"):
        am.lances_de_armacao(ed, p, {(p.id, fund.id): ok, (p.id, ter.id): ok, (p.id, "X"): ok}, es_ter + es_cima)


def test_arranjos_do_modelo():
    """(nx, ny) do arranjo adotado em cada lance, de baixo para cima, para o `pilar_desenho.documento`: Térreo com
    3 × 2 (6 barras: 2·3 + 2·0) e Cobertura com 2 × 2."""
    ed, p, fund, ter, es = _modelo()
    seis = ArranjoRetangular(3, 2, 10.0)
    res = {(p.id, ter.id): _resultado([(600.0, 0.0, 0.0)]), (p.id, fund.id): _resultado([(600.0, 0.0, 0.0)], arr=seis)}
    assert am.arranjos_do_modelo(ed, p, res, es) == [(3, 2), (2, 2)]
    lances, _cob = am.lances_de_armacao(ed, p, res, es)
    assert [la.n_barras for la in lances] == [6, 4]
