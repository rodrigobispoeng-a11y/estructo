"""VI.11h4 (D-3090 e D-3091): o γz com o M1 medido do pavimento mais baixo e o vento começando no Térreo, como o TQS.

Oráculos:
- Leitura do TQS V26 (PORALF.LST e FOR0001.POR de uma obra com Fundação 190,07, Subsolo 191,07 e Térreo 194,00, «Definir
  cota» desligado, apoios até 186,07): «Cota inicial» 190,07; forças por piso abaixo; M1 429,0 (90°) e 514,8 tf·m (0°).
  Σ F·(z − 190,07) dá os dois; do apoio mais fundo (186,07) daria 524,5 e 633,0. O Subsolo não tem força, o Térreo só a
  meia faixa de cima, e o expoente do S2 tirado das forças é 0,128 com z do Térreo (0,174 com z da Fundação).
- Leitura da OBRA-4 (V26, Fundação −0,60 e Térreo −0,10, blocos com DFS até −1,90): «Cota inicial» −0,60; γz 1,285 (90°) e
  1,355 (0°); CTot 12.260,8, M2 581,4 e 720,8, CHor 109,1 e 116,4, M1 3.332,7 e 3.505,1 tf·m; no Térreo 3,208 e 3,801 tf.
- Conta à mão num balanço com o pé abaixo do pavimento mais baixo.
"""
import math
from dataclasses import replace

import pytest
from test_estabilidade_favt import EI, G, L, _modelo as _balanco
from test_vento_portico import _modelo

from estructo import criterios as cr
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import estabilidade as es
from estructo.analitico import gama_z_em_vetores as gv
from estructo.analitico import portico
from estructo.analitico import vento as vt
from estructo.cargas import arrasto
from estructo.modelo import Criterio
from estructo.tqs import ida

# piso: (cota, vento a 0°, vento a 90°) em tf, do FOR0001.POR
FORCAS = ((194.0, 1.419, 1.25), (197.42, 2.936, 2.382), (200.48, 3.231, 2.409), (203.54, 3.574, 2.662),
          (206.6, 3.838, 2.855), (209.66, 4.054, 3.019), (212.72, 4.239, 3.158), (215.78, 3.988, 2.97),
          (218.28, 2.047, 2.269), (220.28, 0.222, 0.908))


@pytest.mark.parametrize("coluna, m1", [(1, 514.8), (2, 429.0)])
def test_leitura_do_tqs_o_m1_sai_do_pavimento_mais_baixo(coluna, m1):
    def tombamento(z0):
        return sum(p[coluna] * (p[0] - z0) for p in FORCAS)
    assert tombamento(190.07) == pytest.approx(m1, rel=5e-4)
    assert tombamento(186.07) > 1.2 * m1


@pytest.mark.parametrize("coluna", [1, 2])
def test_leitura_do_tqs_o_vento_comeca_no_terreo(coluna):
    # tipos iguais de 3,06 m: F ∝ S2², S2 ∝ z^p; categoria IV, classe B: p = 0,125 (NBR 6123, Tabela 1)
    f = {p[0]: p[coluna] for p in FORCAS}

    def expoente(base):
        return math.log(f[212.72] / f[200.48]) / math.log((212.72 - base) / (200.48 - base)) / 2
    assert expoente(194.0) == pytest.approx(0.125, abs=0.005)
    assert expoente(190.07) > 0.16


def _terreo_em_3(digitada=None, criterio=None):
    """`test_vento_portico`: pisos 0, 3 e 6 m; o pavimento de 3 e 6 m vira um Térreo em 3 e um Tipo em 6."""
    proj, ed = _modelo()
    ed.vento.casos[0].cota_inicial = digitada
    for p in ed.pavimentos:
        if p.cota == 3.0:
            p.tipo = "Térreo"
    if criterio is not None:
        proj.criterios.append(Criterio("vento_cota_inicial_no_terreo", criterio, "edifício", ed.id))
    return proj, ed


@pytest.mark.norma("NBR 6123", "5.3")
def test_terreo_so_leva_a_meia_faixa_de_cima_a_mao():
    proj, ed = _terreo_em_3()
    caso = vt.casos_do_edificio(proj, ed)[0][0]
    # uma faixa só, de 3 a 6 m, com S2 no meio dela a 1,5 m do Térreo (até 5 m vale o de 5 m)
    f = 0.613 * (40.0 * (5 / 10) ** 0.085) ** 2 / 1000 * 1.2 * 2.7 * 3.0
    assert caso.cota_inicial == 3.0
    assert {p.cota: p.forca for p in caso.forcas.pisos} == pytest.approx({3.0: f / 2, 6.0: f / 2})
    assert caso.forcas.na_base == 0.0


def test_cota_digitada_e_criterio_desligado_seguem_como_antes():
    for proj, ed in (_terreo_em_3(digitada=0.0), _terreo_em_3(criterio=False)):
        caso = vt.casos_do_edificio(proj, ed)[0][0]
        assert caso.forcas.na_base > 0.0                          # a faixa de 0 a 3 m conta
        assert len(caso.forcas.faixas) == 2


def test_sem_terreo_ou_com_ele_embaixo_o_vento_comeca_no_piso_mais_baixo():
    _proj, ed = _modelo()
    for p in ed.pavimentos:
        p.tipo = "Tipo"
    assert arrasto.cota_do_terreo(ed) is None
    min(ed.pavimentos, key=lambda p: p.cota).tipo = "Térreo"
    assert arrasto.cota_do_terreo(ed) is None


def test_edificio_que_termina_no_terreo_segue_com_vento():
    proj, ed = _modelo()
    for p in ed.pavimentos:
        p.tipo, p.repeticoes = ("Térreo", 1) if p.cota == 3.0 else (p.tipo, p.repeticoes)
    assert max(i.cota for i in ed.instancias()) == 3.0
    assert arrasto.cota_do_terreo(ed) is None
    assert vt.casos_do_edificio(proj, ed)[0][0].forcas.total > 0.0


def test_ida_ao_tqs_leva_a_cota_quando_o_vento_nao_comeca_no_terreo():
    """«Definir cota» desligado põe o TQS a começar no Térreo: a cota só vai escrita quando o Estructo começa na base."""
    proj, ed = _terreo_em_3()
    assert ida.analise(proj, ed)["vento"]["casos"][0]["cota_inicial"] is None
    proj, ed = _terreo_em_3(criterio=False)
    assert ida.analise(proj, ed)["vento"]["casos"][0]["cota_inicial"] == 0.0


@pytest.mark.norma("NBR 6118", "15.5.3")
@pytest.mark.parametrize("vetores", [False, True])
def test_gama_z_do_balanco_com_o_pe_abaixo_do_pavimento(monkeypatch, vetores):
    """Pé 1 m abaixo do pavimento mais baixo: M1 = F·(L − 1), M2 com o deslocamento do balanço inteiro."""
    if vetores:
        monkeypatch.setattr(gv, "MINIMO", 0)
    s, _r = _balanco()
    pe = min(n.z for n in s.nos)
    s = ct.com_hash(replace(s, parametros=tuple(x for x in s.parametros if x.chave not in (ct.COTA_DA_BASE,
                                                                                         "segunda_ordem_modulo_tf_tqs"))
                            + (ct.Parametro(ct.COTA_DA_BASE, pe + 1.0, "teste"),)))
    g, gz, _av = es.gama_z_do_caso(s, cm.resolver_casos(s), "Vento 0°", ["Permanente"])
    m2 = 400.0 * 10.0 * L ** 3 / (3 * EI)
    assert g.m1 == pytest.approx(10.0 * (L - 1.0), rel=1e-9)
    assert g.delta_m == pytest.approx(m2, rel=1e-9)
    assert gz == pytest.approx(1 / (1 - G * m2 / (10.0 * (L - 1.0))), rel=1e-9)


def test_o_portico_leva_a_cota_do_pavimento_mais_baixo():
    proj, ed = _modelo()
    snap = portico.gerar(proj, ed)
    assert dp.cota_da_base(snap) == 0.0
    # um apoio mais fundo não muda o z0; sem o parâmetro (critério desligado), vale o apoio
    fundo = replace(snap, nos=tuple(replace(n, z=n.z - 1.3) if n.z == 0.0 else n for n in snap.nos))
    assert dp.cota_da_base(fundo) == 0.0
    assert dp.cota_da_base(replace(fundo, parametros=())) == pytest.approx(-1.3)
    proj.criterios.append(Criterio("gama_z_cota_do_pavimento", 0.0, "edifício", ed.id))
    assert not [x for x in portico.gerar(proj, ed).parametros if x.chave == ct.COTA_DA_BASE]


@pytest.mark.parametrize("m2, m1, gz", [(581.4, 3332.7, 1.285), (720.8, 3505.1, 1.355)])
def test_leitura_da_obra_4(m2, m1, gz):
    assert 1 / (1 - G * m2 / m1) == pytest.approx(gz, abs=1.5e-3)


def test_padroes_como_o_tqs():
    assert cr.POR_CHAVE["gama_z_cota_do_pavimento"].padrao == 1.0
    assert cr.POR_CHAVE["vento_cota_inicial_no_terreo"].padrao is True
