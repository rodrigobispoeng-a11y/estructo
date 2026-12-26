"""D-2421 (21/12/2026, FOR0003M.GRE do TQS V26 do modelo de geometria VI.11c, Piso 1, nervurada Atex 610 h = 0,30
com capitéis de 1,80 m do P6 e do P7; dados só no material privado).

No .GRE o resto das cargas da nervurada (o que não vai às nervuras, D-2355/D-2358, nem ao capitel, D-2417) não é
uniforme: vai às faixas e células sem fôrma proporcional à largura de carga de cada barra. Valores do .GRE em tf/m
(3 casas), PP / permanente / variável:
- faixa de borda b = 0,215 (seção 4): 0,106 / 0,015 / 0,022; b = 0,1675 (seção 11): 0,083 / 0,012 / 0,017
  (razão 1,277, a das larguras 0,215/0,1675 = 1,284);
- célula sem fôrma (seção 6, b = 0,449 = intereixo 0,6095 − bw médio 0,1605) cortada por UMA barra de célula (a outra
  direção é barra do capitel): 0,225 / 0,031 / 0,047;
- célula cortada pelas DUAS barras de célula: cada uma tira a metade do quadrado b × b do cruzamento,
  largura = b − b²/(2·L), com L o comprimento dela na célula. Conta à mão, relativa à célula de uma barra (o fator c de
  cada caso cancela):
    L = 0,6095 (de nervura a nervura): (0,449 − 0,449²/1,219)/0,449 = 1 − 0,449/1,219 = 0,6317 → 0,6317 · 0,225 = 0,142
    L = 0,529 (da nervura à face do capitel): 1 − 0,449/1,058 = 0,5756 → 0,5756 · 0,225 = 0,130
  como o .GRE (0,142 e 0,130 de PP; 0,030 e 0,027 de variável).
D-2498 (24/12/2026) fecha o que ficou aberto: o mesmo desconto vale em todo cruzamento de barras maciças, a = b·(1 − Σb_cruz/(2L)).
Contas à mão (eixos das vigas: 18,00 × 12,00 m; c = 0,502 tf/m² de PP, da célula de uma barra 0,225/0,449 = 0,501):
- faixa b = 0,215, L = 18: cruzam 2 faixas de 0,1675 e a célula de 0,449 junto do pilar girado:
  a = 0,215·(1 − 0,784/36) = 0,2103 → 0,1056 (0,106);
- faixa b = 0,1675, L = 12: cruzam 2 faixas de 0,215: a = 0,1675·(1 − 0,43/24) = 0,1645 → 0,0826 (0,083);
- célula junto do P2 e do P11, L = 0,819 até o eixo da viga: cruzam a faixa de 0,215 e a célula de 0,449:
  a = 0,449·(1 − 0,664/1,638) = 0,2670 → 0,1340 (0,134).

Caso: o Piso 1 do modelo de geometria montado pelo Estructo (`tools/obra_padrao_geo_tqs.py`), sem o TQS.
"""
import math
from collections import defaultdict

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tools.obra_padrao_geo_tqs import projeto_geometria

TF = 9.80665            # kN por tf (o .GRE grava tf/m com 3 casas)


def _cargas(valor):
    from estructo.vigas import processamento as vp
    proj = projeto_geometria()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    # o TQS da geometria usa γ = 2,5 tf/m³ (o critério que a importação da pasta lê, `criterios_do_tqs`)
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 2.5 * TF, "edifício", ed.id))
    if valor is not None:
        proj.criterios.append(Criterio("grelha_resto_nervurada_pela_largura_tqs", valor, "edifício", ed.id))
    snap = vp.grelha_carregada(proj, ed, pav.id)
    nos = {n.id: n for n in snap.nos}
    barras = {b.id: b for b in snap.barras}
    soma = defaultdict(float)
    for c in snap.cargas:
        soma[(c.caso, c.barra_id)] += -c.q[2] / TF
    saida = defaultdict(dict)
    total = defaultdict(float)
    for (caso, bid), q in soma.items():
        b = barras[bid]
        if b.tipo != "grelha_laje":
            continue
        a, d = nos[b.no_i], nos[b.no_j]
        saida[caso][((round(a.x, 3), round(a.y, 3)), (round(d.x, 3), round(d.y, 3)))] = q
        total[caso] += q * math.dist((a.x, a.y), (d.x, d.y))
    return saida, total


@pytest.fixture(scope="module")
def cargas():
    # critério sim/não no teste com False/True (0.0 é ignorado sem aviso)
    return {v: _cargas(v) for v in (False, None)}


def _na_barra(tabela, pa, pb):
    """A carga da barra de pontas pa e pb (em qualquer ordem), em tf/m."""
    for (a, b), q in tabela.items():
        if {a, b} == {pa, pb}:
            return q
    raise KeyError((pa, pb))


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_resto_nervurada_pela_largura_tqs"]
    assert d.padrao is True


UMA = ((5.038, 6.0), (5.343, 6.0))          # barra 390 do .GRE: célula de uma barra à esquerda do capitel do P6

# (barra do .GRE, pontas, PP, permanente, variável) em tf/m
BARRAS = [
    ("390 célula de uma barra, P6", (5.038, 6.0), (5.343, 6.0), 0.225, 0.031, 0.047),
    ("1004 célula de uma barra, abaixo do P6", (5.952, 5.086), (5.952, 5.391), 0.225, 0.031, 0.047),
    ("1249 célula de uma barra, abaixo do P7", (11.438, 5.086), (11.438, 5.391), 0.225, 0.031, 0.047),
    ("1081 célula de duas barras, L = 0,6095", (7.171, 5.695), (7.171, 6.0), 0.142, 0.020, 0.030),
    ("1217 célula de duas barras, L = 0,6095, P7", (10.829, 5.086), (10.829, 5.391), 0.142, 0.020, 0.030),
    ("402 célula de duas barras, L = 0,529", (6.947, 6.0), (7.171, 6.0), 0.130, 0.018, 0.027),
    ("323 célula de duas barras no canto, L = 0,529", (5.038, 5.391), (5.343, 5.391), 0.130, 0.018, 0.027),
]
FAIXA = ((7.476, 0.182), (8.086, 0.182))            # barra 40 do .GRE, b = 0,215: 0,106 / 0,015 / 0,022
FAIXA_ESTREITA = ((17.841, 2.648), (17.841, 3.257))  # barra 1510, b = 0,1675: 0,083 / 0,012 / 0,017


@pytest.mark.parametrize("nome, pa, pb, pp, perm, var", BARRAS, ids=[c[0] for c in BARRAS])
def test_razao_da_celula_de_uma_barra_como_o_gre(cargas, nome, pa, pb, pp, perm, var):
    """A razão para a célula de uma barra no mesmo caso (o fator do caso cancela): tolerância de 1,5 %, o
    arredondamento das 3 casas do .GRE (0,0005 em 0,13 a 0,225)."""
    tabela, _t = cargas[None]
    razao_pp = _na_barra(tabela["PP"], pa, pb) / _na_barra(tabela["PP"], *UMA)
    assert razao_pp == pytest.approx(pp / 0.225, rel=0.015), nome


@pytest.mark.parametrize("nome, pa, pb, pp, perm, var", BARRAS, ids=[c[0] for c in BARRAS])
def test_carga_da_barra_como_o_gre(cargas, nome, pa, pb, pp, perm, var):
    """D-2498: o valor de cada caso é o do .GRE nas 3 casas dele."""
    tabela, _t = cargas[None]
    for caso, tqs in (("PP", pp), ("Permanente", perm), ("Variável", var)):
        assert _na_barra(tabela[caso], pa, pb) == pytest.approx(tqs, abs=0.00051), (nome, caso)


def test_faixas_proporcionais_ao_b(cargas):
    """0,106/0,083 = 1,277 no .GRE (1,264 a 1,290 com o arredondamento); as larguras dão 0,215/0,1675 = 1,284."""
    tabela, _t = cargas[None]
    razao = _na_barra(tabela["PP"], *FAIXA) / _na_barra(tabela["PP"], *FAIXA_ESTREITA)
    assert 1.264 <= razao <= 1.290


CRUZAMENTOS = [
    ("40 faixa b = 0,215", *FAIXA, 0.106, 0.015, 0.022),
    ("1510 faixa b = 0,1675", *FAIXA_ESTREITA, 0.083, 0.012, 0.017),
    ("1003 célula junto do P2", (5.952, 0.514), (5.952, 0.819), 0.134, 0.019, 0.028),
    ("1300 célula junto do P11", (12.047, 11.181), (12.047, 11.486), 0.134, 0.019, 0.028),
]


@pytest.mark.parametrize("nome, pa, pb, pp, perm, var", CRUZAMENTOS, ids=[c[0] for c in CRUZAMENTOS])
def test_faixa_e_celula_do_pilar_com_o_cruzamento_como_o_gre(cargas, nome, pa, pb, pp, perm, var):
    tabela, _t = cargas[None]
    for caso, tqs in (("PP", pp), ("Permanente", perm), ("Variável", var)):
        assert _na_barra(tabela[caso], pa, pb) == pytest.approx(tqs, abs=0.00051), (nome, caso)


def test_sem_o_criterio_o_resto_e_uniforme(cargas):
    tabela, _t = cargas[False]
    uma = _na_barra(tabela["PP"], *UMA)
    for _n, pa, pb, *_q in BARRAS + [("faixa", *FAIXA), ("faixa estreita", *FAIXA_ESTREITA)]:
        assert _na_barra(tabela["PP"], pa, pb) == pytest.approx(uma, rel=1e-9)


def test_o_total_de_cada_caso_nao_muda(cargas):
    """O critério só reparte o resto: o total das barras de laje de cada caso fica igual."""
    _t0, total0 = cargas[False]
    _t1, total1 = cargas[None]
    for caso in ("PP", "Permanente", "Variável"):
        assert total1[caso] == pytest.approx(total0[caso], rel=1e-9), caso


def test_linhas_a_meio_milimetro_sao_a_mesma():
    """O ruído da conta não separa a linha (0,2145 e 0,2145 + 1e-12 arredondam para lados diferentes)."""
    from estructo.analitico.cargas import _linhas_comuns
    r = _linhas_comuns([0.2145, 0.2145 + 1e-12, 0.2145 - 1e-12, 0.216])
    assert len(set(r.values())) == 2 and r[0.2145] == r[0.2145 + 1e-12] == r[0.2145 - 1e-12] != r[0.216]
