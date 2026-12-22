"""U.13b: armação do pilar do modelo a partir do dimensionamento dos lances (`estructo/pilares/armacao_modelo.py`).

Oráculos à mão. Os resultados do dimensionamento são montados no teste (arranjo, seção com as barras e seções
verificadas), para isolar a passagem do dimensionamento para a armação; a armação em si é a do U.13a (oráculos em
test_pilar_armacao.py).

Seção 30 × 14 cm, c = 2,5 cm, estribo φ5, 4 φ10: barras a 2,5 + 0,5 + 0,5 = 3,5 cm das faces, em x = ±0,115 m e
y = ±0,035 m. Elástico, sem fissura: A = 0,042 m², Ix = 0,30·0,14³/12 = 6,86·10⁻⁵ m⁴.
"""
from __future__ import annotations

import math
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
    fund, ter = ter, _cob          # D-590: cada lance fica na planta a que chega (0–3 m no Térreo, 3–6 m na Cobertura)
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
    # o circular entrou no U.13e3c1 e L e U no U.13e3e2 (testes abaixo); o poligonal ainda não, nem a L sem abas
    p.forma = "Poligonal"
    with pytest.raises(ArmacaoNaoCoberta, match="poligonal"):
        am.armar_pilar_do_modelo(ed, p, {(p.id, fund.id): ok, (p.id, ter.id): ok}, es, prolongamento_topo=0.80)
    p.forma = "Em L"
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
    fund, tipo, cob_ = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.30, 0.14, fund, tipo)
    p.cobrimento, p.fck = 0.025, 25.0
    # D-590: cada lance fica na ocorrência a que chega
    trechos = ((f"{tipo.id}#1", 0.0, 3.0), (f"{tipo.id}#2", 3.0, 6.0), (cob_.id, 6.0, 9.0))
    es = [EsforcoPilar(p.id, lid, est, cota, "C1", "ELU", "Estructo", N=600.0)
          for lid, c0, c1 in trechos for est, cota in (("base", c0), ("topo", c1))]
    ok = _resultado([(600.0, 0.0, 0.0)])
    res = {(p.id, lid): ok for lid, _, _ in trechos}
    lances, cob = am.lances_de_armacao(ed, p, res, es)
    assert [la.nivel for la in lances] == ["Tipo 1", "Tipo 2", "Cobertura"] and cob == 0.025
    p.excecoes = {pt.chave(cob_.id, 1): {"b": 0.40}}                # exceção no lance 6–9 m (o da Cobertura)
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


def _plano(seq):
    return [v for t in seq for v in t]


def _modelo_em_l(canto="Canto 1"):
    from estructo.modelo import elementos as el
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em L", canto_abas=canto)
    fund = ed.pavimentos[1]                 # D-590: o lance fica na planta a que chega (Cobertura)
    for lc in p.lances:
        el.definir_abas(p, lc, [(0.6, 0.2), (0.6, 0.2)])
    p.cobrimento, p.fck = 0.025, 25.0
    es = [EsforcoPilar(p.id, fund.id, est, cota, "C1", "ELU", "Estructo", N=600.0)
          for est, cota in (("base", 0.0), ("topo", 3.0))]
    return ed, p, fund, es


def _resultado_em_l():
    """10 φ12,5 na L 60 × 60 de pernas de 20 cm: uma barra em cada vértice e uma intermediária nas arestas de baixo,
    de cima da perna de baixo, da direita da perna da esquerda e da esquerda (ArranjoPoligonal, anel do
    `contorno_poligonal`: (0,0)→(b,0)→(b,ty)→(tx,ty)→(tx,h)→(0,h))."""
    from estructo.pilares.arranjo_poligonal import ArranjoPoligonal
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    arr = ArranjoPoligonal(12.5, ((1, 0, 1, 1, 0, 1),))
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="L", b=0.6, h=0.6, esp_x=0.2, esp_y=0.2))
    sec = SecaoConcreto(Concreto(fck=25.0), cont, furos)
    sec = SecaoConcreto(Concreto(fck=25.0), cont, furos, arr.barras(sec, cobrimento=0.025, estribo_mm=5.0))
    return _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 150.0))


def test_pilar_em_l_do_modelo_a_mao():
    """U.13e3e2: o pilar em L do modelo (abas 0,60 × 0,20 e 0,60 × 0,20, Canto 1, c = 2,5 cm, estribo φ5 c/15) dá o
    mesmo lance do test_pilar_armacao.test_pilar_em_l_com_estribo_por_retangulo, conferido lá à mão: caixa 60 × 60,
    retângulos (0, 0, 60, 20) e (0, 0, 20, 60), barras a d = 3,625 cm das faces, (0, 0) no arranjo por face.
    Canto 3 (o encontro no canto oposto, giro de 180°): o mesmo L espelhado nas duas direções, x → 0,60 − x e
    y → 0,60 − y: retângulos (0, 40, 60, 60) e (40, 0, 60, 60), o reentrante em (43,625; 43,625)."""
    d, e = 0.03625, 0.16375
    esperadas = sorted([(d, d), (0.30, d), (0.56375, d), (0.56375, e), (0.36375, e), (e, e), (e, 0.36375),
                        (e, 0.56375), (d, 0.56375), (d, 0.30)])
    ed, p, fund, es = _modelo_em_l()
    res = {(p.id, fund.id): _resultado_em_l()}
    (la,), cob = am.lances_de_armacao(ed, p, res, es)
    assert cob == pytest.approx(0.025)
    assert (la.forma, la.b, la.h, la.n_barras, la.arranjo) == ("L", pytest.approx(0.6), pytest.approx(0.6), 10, None)
    assert _plano(la.caixas) == pytest.approx(_plano([(0.0, 0.0, 0.6, 0.2), (0.0, 0.0, 0.2, 0.6)]))
    assert _plano(sorted((round(x, 9), round(y, 9)) for x, y in la.barras_xy)) == pytest.approx(_plano(esperadas))
    assert am.arranjos_do_modelo(ed, p, res, es) == [(0, 0)]
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    assert [(x.tipo, x.quantidade, x.medidas_cm) for x in arm.posicoes] == [
        ("estribo", 26, (55.0, 15.0)), ("estribo", 26, (15.0, 55.0)), ("grampo", 104, (15.0,)),
        ("longitudinal", 10, ())]
    # Canto 2 (troca de b e h e giro de 90°): com as abas iguais, o L girado de 90° anti-horário, (x, y) → (0,6 − y, x):
    # a perna de baixo vai para a direita e a da esquerda para baixo, retângulos (40, 0, 60, 60) e (0, 0, 60, 20)
    ed, p, fund, es = _modelo_em_l("Canto 2")
    (la,), _ = am.lances_de_armacao(ed, p, {(p.id, fund.id): _resultado_em_l()}, es)
    assert _plano(sorted(la.caixas)) == pytest.approx(_plano([(0.0, 0.0, 0.6, 0.2), (0.4, 0.0, 0.6, 0.6)]))
    canto2 = sorted((round(0.6 - y, 9), round(x, 9)) for x, y in esperadas)
    assert _plano(sorted((round(x, 9), round(y, 9)) for x, y in la.barras_xy)) == pytest.approx(_plano(canto2))
    ed, p, fund, es = _modelo_em_l("Canto 3")
    (la,), _ = am.lances_de_armacao(ed, p, {(p.id, fund.id): _resultado_em_l()}, es)
    assert _plano(sorted(la.caixas)) == pytest.approx(_plano([(0.0, 0.4, 0.6, 0.6), (0.4, 0.0, 0.6, 0.6)]))
    canto3 = sorted((round(0.6 - x, 9), round(0.6 - y, 9)) for x, y in esperadas)
    assert _plano(sorted((round(x, 9), round(y, 9)) for x, y in la.barras_xy)) == pytest.approx(_plano(canto3))
    assert (round(0.6 - e, 9), round(0.6 - e, 9)) in canto3


def test_pilar_em_u_do_modelo_a_mao():
    """U.13e3e2, pilar em U do modelo: alma 0,80 × 0,20 e abas 0,50 × 0,20 dos dois lados (caixa 80 × 50, aberta para
    cima), c = 2,5 cm, estribo φ5 c/15, 9 φ12,5 (uma em cada um dos 8 vértices e uma intermediária no meio da face de
    baixo), um lance de 3,00 m com 80 cm de prolongamento.
    Retângulos: alma (0, 0, 80, 20), abas (0, 0, 20, 50) e (60, 0, 80, 50); estribos 75 × 15, 15 × 45 e 15 × 45.
    Barras a d = 3,625 cm das faces: (3,625; 3,625), (76,375; 3,625), (76,375; 46,375), (63,625; 46,375),
    (63,625; 16,375), (16,375; 16,375), (16,375; 46,375), (3,625; 46,375) e (40; 3,625).
    Grampos (20φt = 10 cm): na face de baixo da alma as travadas são os cantos do estribo dela (x = 3,625 e 76,375);
    a de x = 40 fica a 36,4 cm → um grampo em pé, medida 20 − 5 = 15; as outras barras são cantos de estribo ou
    cruzamentos de faces de retângulos diferentes. Camadas ⌈380/15⌉ = 26: 26 grampos e 26 de cada estribo."""
    from estructo.modelo import elementos as el
    from estructo.pilares.arranjo_poligonal import ArranjoPoligonal
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em U")
    fund = ed.pavimentos[1]                 # D-590: o lance fica na planta a que chega (Cobertura)
    for lc in p.lances:
        el.definir_abas(p, lc, [(0.8, 0.2), (0.5, 0.2), (0.5, 0.2)])
    p.cobrimento, p.fck = 0.025, 25.0
    es = [EsforcoPilar(p.id, fund.id, est, cota, "C1", "ELU", "Estructo", N=600.0)
          for est, cota in (("base", 0.0), ("topo", 3.0))]
    arr = ArranjoPoligonal(12.5, ((1, 0, 0, 0, 0, 0, 0, 0),))
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="U", b=0.8, h=0.5, esp_x=0.2, esp_y=0.2))
    sec = SecaoConcreto(Concreto(fck=25.0), cont, furos)
    sec = SecaoConcreto(Concreto(fck=25.0), cont, furos, arr.barras(sec, cobrimento=0.025, estribo_mm=5.0))
    res = {(p.id, fund.id): _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 150.0))}
    (la,), _ = am.lances_de_armacao(ed, p, res, es)
    assert (la.forma, la.b, la.h, la.n_barras) == ("U", pytest.approx(0.8), pytest.approx(0.5), 9)
    assert _plano(la.caixas) == pytest.approx(_plano([(0.0, 0.0, 0.8, 0.2), (0.0, 0.0, 0.2, 0.5),
                                                      (0.6, 0.0, 0.8, 0.5)]))
    d, e, f, g = 0.03625, 0.16375, 0.46375, 0.63625
    esperadas = sorted([(d, d), (0.76375, d), (0.76375, f), (g, f), (g, e), (e, e), (e, f), (d, f), (0.40, d)])
    assert _plano(sorted((round(x, 9), round(y, 9)) for x, y in la.barras_xy)) == pytest.approx(_plano(esperadas))
    arm = am.armar_pilar_do_modelo(ed, p, res, es, prolongamento_topo=0.80)
    assert [(x.tipo, x.quantidade, x.medidas_cm) for x in arm.posicoes] == [
        ("estribo", 26, (75.0, 15.0)), ("estribo", 52, (15.0, 45.0)), ("grampo", 26, (15.0,)),
        ("longitudinal", 9, ())]
    # as duas abas iguais são a mesma posição, contada uma vez por lance com as duas camadas somadas
    assert (arm.posicoes[1].lances, arm.posicoes[1].quantidades) == ([la.nivel], [52])
    # aba da direita mais alta (0,70 × 0,25; a da esquerda 0,50 × 0,20): a caixa envolvente é 80 × 70 (a aba maior,
    # como o `solidos.poligono_abas`) e o retângulo da direita (55, 0, 80, 70) fica dentro dela
    for lc in p.lances:
        el.definir_abas(p, lc, [(0.8, 0.2), (0.5, 0.2), (0.7, 0.25)])
    arr = ArranjoPoligonal(12.5, ((0,) * 8,))
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="U", b=0.8, h=0.5, esp_x=0.2, esp_y=0.2, esp_x2=0.25,
                                                      h2=0.7))
    sec = SecaoConcreto(Concreto(fck=25.0), cont, furos)
    sec = SecaoConcreto(Concreto(fck=25.0), cont, furos, arr.barras(sec, cobrimento=0.025, estribo_mm=5.0))
    res = {(p.id, fund.id): _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 150.0))}
    (la,), _ = am.lances_de_armacao(ed, p, res, es)
    assert (la.b, la.h) == (pytest.approx(0.8), pytest.approx(0.7))
    assert _plano(la.caixas) == pytest.approx(_plano([(0.0, 0.0, 0.8, 0.2), (0.0, 0.0, 0.2, 0.5),
                                                      (0.55, 0.0, 0.8, 0.7)]))
    assert max(y for _, y in la.barras_xy) == pytest.approx(0.7 - 0.03625)


def _circular_do_tqs():
    """O P23 da OBRA-9 (11/12/2026), em modelo sintético: pilar circular D = 30 cm de dois lances com a armadura
    importada do TQS (10 φ10 e estribo φ5 c/12 em cada lance)."""
    from estructo.pilares.arranjo_poligonal import ArranjoCircular
    ed, p, fund, ter, es = _modelo()
    p.forma = "Circular"
    arr = ArranjoCircular(10.0, 6, 0.30)
    sec = SecaoConcreto.circular(Concreto(fck=25.0), 0.30, arr.barras(None, cobrimento=0.025, estribo_mm=5.0))
    r = _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 120.0))
    circulo = [(15 + 12 * math.cos(math.radians(a)), 12 * math.sin(math.radians(a))) for a in range(0, 360, 36)]

    def f(n, codigo, qtd, phi, y, reto=0.0, poligono=()):
        return {"n": n, "tipo": "", "codigo": codigo, "qtd": qtd, "mult": 1, "phi": phi, "reto": reto,
                "dobra_ini": 0.0, "dobra_fim": 0.0, "y": y, "poligono": [list(q) for q in poligono]}
    p.armadura_tqs = {"arquivo": "sintetico.DWG", "avisos": [], "cobrimento": 2.5,
                      "niveis": [[0, 0.0], [1, 150.0], [2, 300.0]],
                      "faixas": [[0.0, 150.0, 12.0], [150.0, 300.0, 12.0]],
                      "ferros": [f(1, 0, 10, 10.0, 0.0, 340.0), f(2, 0, 10, 10.0, 150.0, 380.0),
                                 f(3, 4, 25, 5.0, 75.0, poligono=circulo), f(3, 4, 25, 5.0, 225.0, poligono=circulo)]}
    return ed, p, fund, ter, es, r


def test_circular_com_a_armadura_do_tqs_sai_desenhado():
    """OBRA-9 P23 (11/12/2026): o lance circular não tem arranjo por face (None); com a armadura do TQS a lista de
    arranjos ia com None ao detalhe e o desempacotamento derrubava o detalhe de TODOS os pilares da obra (o placar
    rodou sem aço). Agora o circular vai com (0, 0), como em `arranjos_do_modelo`, e o detalhe sai com as barras do TQS."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p, fund, ter, es, r = _circular_do_tqs()
    res = {(p.id, fund.id): r, (p.id, ter.id): r}
    feitos, _avisos = pm._armados(ed, res, es)
    (_p, lances, arranjos, *_r), = feitos
    assert arranjos == [(0, 0), (0, 0)] and [la.n_barras for la in lances] == [10, 10]
    docs, avisos = pm.documentos(ed, res, es)
    assert [d.nome for d in docs] == ["P1"] and not any("não se desenha" in a for a in avisos)
    assert any(o.ferro is not None for o in docs[0].objetos)
    # o decágono do estribo do TQS vira o estribo circular do lance: D − 2c = 30 − 2 × 2,5 = 25 cm (D-1986)
    est = [x for x in feitos[0][5].posicoes if x.tipo == "estribo"]
    assert est and {x.medidas_cm for x in est} == {(25.0,)} and sum(x.quantidade for x in est) == 50


def test_lance_sem_arranjo_vira_aviso_e_nao_excecao():
    """Um lance retangular sem arranjo (None) no detalhe: ValueError com o nível (vira o aviso «detalhe não desenhado»
    do pilar), nunca TypeError que para o detalhe do edifício."""
    from estructo.aplicacoes import pilar_detalhe as pdt
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p, fund, ter, es = _modelo()
    res = {(p.id, fund.id): _resultado([(600.0, 0.0, 0.0)]), (p.id, ter.id): _resultado([(600.0, 0.0, 0.0)])}
    lances, _arranjos, base, cob, arm = pm.armar_dimensionado(ed, p, res, es)
    with pytest.raises(ValueError, match="não tem o arranjo"):
        pdt.documentos(p.nome, lances, arm, nivel_base=base, cobrimento=cob, arranjos=[(2, 2), None])


def test_circular_do_tqs_sem_dimensionamento_sai_impossivel():
    """OBRA-9 P23 na main de 11/12: os lances de cima sem arranjo que passe (SemArranjo) e a partida não arma o
    circular. Antes o pilar sumia da prancha só com o aviso; agora sai «IMPOSSÍVEL DIMENSIONAR» (Central e tarja,
    D-1985), mesmo com a armadura do TQS."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.desenho import tarja_igualado as tj
    from estructo.pilares.arranjos import SemArranjo
    ed, p, fund, ter, es, r = _circular_do_tqs()
    res = {(p.id, fund.id): r, (p.id, ter.id): SemArranjo("nenhum dos 158 arranjos passa")}
    (doc,), avisos = pm.documentos(ed, res, es)
    assert doc.nome == "P1" and tj.impossivel(doc)
    assert any("P1: impossível dimensionar" in a for a in avisos)


def test_poligonal_reconhecido_sai_no_detalhe_como_o_poligono_d2283():
    """D-2283: o pilar «Poligonal» (importado) reconhecido como L (D-2061) sai no detalhe como o polígono dele, não nos
    eixos da forma. Polígono = a L do Canto 1 (60 × 60, pernas de 20) girada de 180° em torno do ponto do pilar:
    (x, y) → (−x, −y); reconhecida com ângulo 180°, o detalhe é o do Canto 3 conferido à mão acima: retângulos
    (0, 40, 60, 60) e (40, 0, 60, 60), as barras x → 0,60 − x e y → 0,60 − y."""
    from estructo.pilares.poligono_equivalente import reconhecer
    d, e = 0.03625, 0.16375
    esperadas = sorted([(d, d), (0.30, d), (0.56375, d), (0.56375, e), (0.36375, e), (e, e), (e, 0.36375),
                        (e, 0.56375), (d, 0.56375), (d, 0.30)])
    ed, p, fund, es = _modelo_em_l()
    l_canto1 = [(0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6)]
    poligono = [(-x, -y) for x, y in l_canto1]
    assert reconhecer(poligono).angulo == pytest.approx(180.0)
    p.forma = "Poligonal"
    for lc in p.lances:
        lc.poligono = poligono
    (la,), _ = am.lances_de_armacao(ed, p, {(p.id, fund.id): _resultado_em_l()}, es)
    assert _plano(sorted(la.caixas)) == pytest.approx(_plano([(0.0, 0.4, 0.6, 0.6), (0.4, 0.0, 0.6, 0.6)]))
    canto3 = sorted((round(0.6 - x, 9), round(0.6 - y, 9)) for x, y in esperadas)
    assert _plano(sorted((round(x, 9), round(y, 9)) for x, y in la.barras_xy)) == pytest.approx(_plano(canto3))
