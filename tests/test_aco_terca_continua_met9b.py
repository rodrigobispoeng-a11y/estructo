"""MET.9b: terça contínua com transpasse. Oráculos: equação dos três momentos, integração à mão da viga com o trecho dobrado e os dois
exemplos de quatro vãos do guia do AISI (D111-09, Design Guide for Cold-Formed Steel Purlin Roof Framing Systems, 3.2 e 3.3)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import dobrados as do
from estructo.aco import terca_continua as tc
from estructo.aco.materiais import aco
from estructo.modelo import perfis_metalicos as pf

CF30 = "NBR 6650 CF-30"
ZE = "Ze 200 × 65 × 20 × 2,00"
NADA = bc.Carga()
TERCA = bc.DadosBarra(perfil=ZE, aco=CF30, esquema=bc.CONTINUA, numero_vaos=3, vao=6.0, travamentos=1, mesa_contida=True, permanente=bc.Carga(q=0.2),
                      variavel=bc.Carga(q=0.5), vento=bc.Carga(q=-1.5), limite_flecha=180.0, transpasses=(0.6, 0.6, 0.6))
SO_Q = replace(TERCA, permanente=NADA, vento=NADA, peso_proprio=False, variavel=bc.Carga(q=1.0), alternar=False)


def _de(r, nome):
    return next(v for v in r.verificacoes if v.nome == nome)


def _unitaria(linha: tc.Linha, q: float = 1.0) -> bc.Diagrama:
    return tc.resolver_linha(linha, q)


def _em(d: bc.Diagrama, y, x: float) -> float:
    return float(np.interp(x, d.x, y))


# --- estática --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("n, apoio, vao, reacoes", [(2, 1 / 8, 9 / 128, (3 / 8, 10 / 8, 3 / 8)), (3, 1 / 10, 0.08, (0.4, 1.1, 1.1, 0.4)),
                                                    (4, 3 / 28, 0.0772, (11 / 28, 32 / 28, 26 / 28, 32 / 28, 11 / 28))])
def test_perfil_corrido_pela_equacao_dos_tres_momentos(n, apoio, vao, reacoes):
    d = _unitaria(tc.Linha((5.0,) * n, ((0.0, 0.0),) * (n - 1), (1.0,) * n))
    assert -d.m.min() == pytest.approx(apoio * 25) and d.m.max() == pytest.approx(vao * 25, rel=3e-3)
    assert tc.reacoes(d, tc.Linha((5.0,) * n, ((0.0, 0.0),) * (n - 1), (1.0,) * n)) == pytest.approx([r * 5 for r in reacoes])


def test_dois_vaos_com_transpasse_por_integracao():
    """Por simetria, engastada no meio e apoiada na ponta: R = (q/2)·∫(x³/I)dx / ∫(x²/I)dx, com I dobrado no último trecho `a`."""
    v, a = 6.0, 0.9
    s = v - a
    r = 0.5 * ((s ** 4 + (v ** 4 - s ** 4) / 2) / 4) / ((s ** 3 + (v ** 3 - s ** 3) / 2) / 3)
    d = _unitaria(tc.Linha((v, v), ((a, a),), (1.0, 1.0)))
    assert d.v[0] == pytest.approx(r) and d.m.min() == pytest.approx(r * v - v ** 2 / 2)
    assert -d.m.min() > v ** 2 / 8                                                     # o transpasse puxa momento para o apoio


# 25 ft em cada vão, perfil mais grosso nos extremos, I = Sf·h/2 com h = 8 pol (guia, 3.2). kip e ft
AISI = {"m_vao1": 5.21, "m_fim1": -5.26, "m_ap1": -8.58, "m_fim2": -3.77, "m_ap2": -5.03, "v_fim1": 1.55, "v_ap1": 1.78, "v_fim2": 1.18,
        "v_ap2": 1.30, "r0": 1.09, "r1": 3.36, "r2": 2.59}


def test_quatro_vaos_do_guia_do_aisi():
    """A carga sai das reações publicadas (11,49 kip em 100 ft). O exemplo 3.3 (Ue, LRFD) não serve de segundo oráculo: os esforços dele
    são os do 3.2 vezes 1,41."""
    linha = tc.Linha((25.0,) * 4, ((2.0, 3.5), (1.0, 1.0), (3.5, 2.0)), tuple(4 * sf for sf in (3.11, 2.17, 2.17, 3.11)))
    q = (2 * (1.09 + 3.36) + 2.59) / 100
    d = _unitaria(linha, q)
    r = tc.reacoes(d, linha)
    lido = {"m_vao1": d.m[d.x < 25].max(), "m_fim1": _em(d, d.m, 23.0), "m_ap1": _em(d, d.m, 25.0), "m_fim2": _em(d, d.m, 28.5),
            "m_ap2": _em(d, d.m, 50.0), "v_fim1": -_em(d, d.v, 23.0),
            "v_ap1": -d.v[np.flatnonzero(np.isclose(d.x, 25))[0]], "v_fim2": _em(d, d.v, 28.5),
            "v_ap2": -d.v[np.flatnonzero(np.isclose(d.x, 50))[0]], "r0": r[0], "r1": r[1], "r2": r[2]}
    assert lido == pytest.approx(AISI, rel=0.01)
    # o momento do vão interno é V²/2q − M do apoio, diferença de números grandes: meio centésimo em V, o arredondamento publicado, já
    # muda 0,07. Confere a 0,5 % do momento isostático
    assert d.m[(d.x > 25) & (d.x < 50)].max() == pytest.approx(2.28, abs=0.005 * q * 25 ** 2 / 8)
    zeros = tc.inflexoes(d)
    assert [25 - zeros[0], zeros[1] - 25, 50 - zeros[2]] == pytest.approx([5.96, 7.43, 4.98], rel=0.01)


def test_rigidez_do_transpasse_de_um_perfil_so_volta_a_viga_corrida():
    a, b = (_unitaria(tc.Linha((6.0,) * 3, ((0.6, 0.6),) * 2, (1.0,) * 3, rigidez=k)) for k in (0.5, 1.0))
    assert -a.m.min() == pytest.approx(3.6) and -b.m.min() > 3.6


# --- verificação -----------------------------------------------------------------------------------------------------
def test_no_transpasse_resistem_os_dois_perfis():
    r = bc.calcular(SO_Q)
    s, a = r.secao, aco(CF30)
    e = r.ultimas[-1][1]
    um = do.flexao_x(s, a, 0.0, sinal=-1).rd
    casos = tc.aproveitamentos(r, 0)
    i = int(np.flatnonzero(np.isclose(e.x, 6.0))[0])
    assert casos["mx"][i] == pytest.approx(-e.mx[i] / (2 * um))
    j = int(np.flatnonzero(np.isclose(e.x, 5.4))[0])                                   # fim do transpasse: um perfil só do lado do vão
    lb, cb = 5.4 - 3.0, tc.cb_do_trecho(e, 3.0, 5.4)
    assert casos["mx"][j] == pytest.approx(-e.mx[j] / do.flexao_x(s, a, lb, cb, -1).rd)


def test_momento_com_cortante_no_fim_do_transpasse():
    r = bc.calcular(replace(SO_Q, travamentos=5))
    s, a, e = r.secao, aco(CF30), r.ultimas[-1][1]
    m0 = dict(do.flexao_x(s, a, 0.0).modos)["Início de escoamento da seção efetiva"]
    v = _de(r, "Flexão com cortante")
    casos = tc.aproveitamentos(r, 0)
    soma = casos["m0"] ** 2 + casos["vy"] ** 2
    fim = int(np.flatnonzero(np.isclose(e.x, 5.4))[0])
    assert soma[fim] == pytest.approx((_em(e, e.mx, 5.4) / m0) ** 2 + (_em(e, e.vy, 5.4) / do.cortante_y(s, a).rd) ** 2)
    assert soma[fim] > 3.5 * soma[fim + 1]                                             # logo depois, já são dois perfis: um quarto
    assert v.solicitante == pytest.approx(soma.max()) and v.item == "9.8.4"


def test_inflexao_como_travamento_encurta_o_trecho():
    d = replace(SO_Q, travamentos=0)
    sem, com = bc.calcular(d), bc.calcular(replace(d, inflexao_trava=True))
    e = com.ultimas[-1][1]
    zero = tc.inflexoes(e)[0]
    s, a = com.secao, aco(CF30)
    j = int(np.flatnonzero(np.isclose(e.x, 5.4))[0])
    assert tc.aproveitamentos(com, 0)["mx"][j] == pytest.approx(
        -e.mx[j] / do.flexao_x(s, a, 5.4 - zero, tc.cb_do_trecho(e, zero, 5.4), -1).rd)
    assert _de(sem, bc.MX).aproveitamento > _de(com, bc.MX).aproveitamento


def test_succao_usa_o_r_das_continuas_so_entre_inflexoes():
    d = replace(TERCA, permanente=NADA, variavel=NADA, peso_proprio=False, travamentos=0, succao_na_telha=True)
    r = bc.calcular(d)
    s, a, e = r.secao, aco(CF30), r.ultimas[-1][1]
    wef = do.flexao_x(s, a, 0.0).passo("Wef")
    v = _de(r, bc.MX)
    assert "Anexo F" in v.modo and v.resistente == pytest.approx(0.70 * wef * 300 / 1.10 / 1000)
    assert v.solicitante == pytest.approx(-e.mx.min())
    # vãos com relação acima de 1,2: o R das biapoiadas (nota da Tabela F.1)
    desigual = bc.calcular(replace(d, vao=6.0, vao_extremo=4.5))
    assert _de(desigual, bc.MX).resistente == pytest.approx(0.65 * wef * 300 / 1.10 / 1000)
    # gravidade: a mesa comprimida junto do apoio não tem telha (F.4)
    assert "Anexo F" not in _de(bc.calcular(replace(SO_Q, travamentos=0, succao_na_telha=True)), bc.MX).modo


def test_telhado_inclinado_soma_os_dois_planos_e_carrega_a_corrente():
    """Corrente no meio de cada vão: no plano das mesas a linha tem seis vãos de 3 m sem transpasse (rigidez de um perfil)."""
    d = replace(SO_Q, inclinacao=10.0, rigidez_transpasse=0.5, corrente_tercas=8)
    r = bc.calcular(d)
    qx = 1.5 * math.sin(math.radians(10))
    # seis vãos iguais: reações 41/104, 118/104, 100/104, 106/104... a maior num travamento é a do 1º (118/104)
    assert _de(r, "Linha de corrente").solicitante == pytest.approx(8 * qx * 3 * 118 / 104, rel=2e-3)
    assert _de(r, "Flexão nos dois planos").aproveitamento > max(_de(r, bc.MX).aproveitamento, _de(r, bc.MY).aproveitamento)


def test_flecha_do_vao_extremo():
    """Três vãos iguais com EI constante: 0,00688·q·L⁴/EI no vão extremo."""
    r = bc.calcular(replace(SO_Q, variavel=bc.Carga(q=0.2), rigidez_transpasse=0.5))
    assert _de(r, "Flecha").solicitante == pytest.approx(0.00688 * 0.2 * 6 ** 4 / (2e8 * r.secao.ix) * 1e3, rel=5e-3)


def test_alma_no_apoio_interno_reparte_a_reacao():
    r = bc.calcular(replace(SO_Q, apoio=0.08))
    s, a = r.secao, aco(CF30)
    interno, extremo = _de(r, "Alma no apoio interno"), _de(r, "Alma no apoio")
    assert interno.solicitante == pytest.approx(1.5 * r.reacoes[0][1][1])
    # MET.9f (D-3068.7): com lados iguais, o perfil do vão extremo entrega o cortante do lado dele, um pouco mais que metade da reação
    e = r.ultimas[0][1]
    do_extremo = -e.vy[np.flatnonzero(np.isclose(e.x, 6.0))[0]]
    assert do_extremo > 0.5 * interno.solicitante
    assert interno.aproveitamento == pytest.approx(do_extremo / do.forca_concentrada(s, a, 0.08, interna=True).rd)
    assert extremo.resistente == pytest.approx(do.forca_concentrada(s, a, 0.08, interna=False).rd)


def test_perfil_mais_grosso_nos_vaos_extremos():
    grosso = "Ze 200 × 65 × 20 × 2,65"
    r = bc.calcular(replace(SO_Q, espessura_extremo=0.00265, travamentos=5))
    s, g, a = r.secao, do.pela_designacao(grosso), aco(CF30)
    e = r.ultimas[-1][1]
    casos = tc.aproveitamentos(r, 0)["mx"]
    i = int(np.flatnonzero(np.isclose(e.x, 6.0))[0])
    # no transpasse cada um leva o momento pela sua inércia: manda o mais fino
    parte = s.ix / (s.ix + g.ix)
    assert casos[i] == pytest.approx(-e.mx[i] * max(parte / do.flexao_x(s, a, 0.0, sinal=-1).rd, (1 - parte) / do.flexao_x(g, a, 0.0, sinal=-1).rd))
    assert _de(bc.calcular(SO_Q), "Flecha").solicitante > _de(r, "Flecha").solicitante
    assert r.peso == pytest.approx(bc.massa(g) * 2 * 6.6 + bc.massa(s) * 7.2)


def test_equilibrio_com_o_peso_dobrado_no_transpasse():
    r = bc.calcular(replace(TERCA, vento=NADA))
    pp, g = (dict(r.reacoes)[n] for n in ("Peso próprio", "Permanente"))
    assert sum(pp) == pytest.approx(bc.massa(r.secao) * bc.GRAVIDADE * (18 + 4 * 0.6)) and sum(g) == pytest.approx(0.2 * 18)
    assert r.peso == pytest.approx(bc.massa(r.secao) * 20.4)


@pytest.mark.parametrize("troca, trecho", [
    ({"transpasses": (0.2, 0.2, 0.2)}, "1,5"), ({"perfil": "W 200 × 26,6"}, "dobrado"), ({"numero_vaos": 1}, "dois vãos"),
    ({"variavel": bc.Carga(p=2.0)}, "concentrada"), ({"transpasses": (3.0, 3.2, 3.2)}, "vão"),
    ({"espessura_extremo": 0.00265, "transpasses": (0, 0, 0)}, "transpasse")])
def test_entrada_sem_sentido_diz_o_motivo(troca, trecho):
    with pytest.raises(ValueError, match=trecho):
        bc.calcular(replace(TERCA, **troca))


def test_mais_leve_da_continua_pesa_menos_que_o_da_biapoiada():
    d = replace(TERCA, perfil="Ue 200 × 75 × 25 × 2,00", travamentos=2)
    continua, simples = bc.mais_leve(d, [pf.UE_DOBRADO]), bc.mais_leve(replace(d, esquema=bc.BIAPOIADA), [pf.UE_DOBRADO])
    assert continua.ok and simples.ok and bc.massa(continua.secao) <= bc.massa(simples.secao)


def test_mais_leve_pula_o_perfil_alto_demais_para_o_transpasse():
    """Transpasse de 200 mm só serve até 133 mm de altura: os mais altos ficam fora em vez de interromper a busca."""
    d = replace(TERCA, vao=3.0, vento=NADA, transpasses=(0.2,) * 3)
    r = bc.mais_leve(d, [pf.UE_DOBRADO])
    assert r.ok and r.secao.h <= 0.2 / 1.5 + 1e-3
    assert bc.mais_leve(replace(d, vao=9.0), [pf.UE_DOBRADO]) is None


def test_dois_vaos_nao_tem_extremo_diferente():
    d = replace(SO_Q, numero_vaos=2, vao_extremo=4.0, espessura_extremo=0.003)
    igual = bc.calcular(replace(SO_Q, numero_vaos=2))
    r = bc.calcular(d)
    assert d.comprimento == 12 and r.reacoes == igual.reacoes and r.peso == igual.peso


def test_espessura_do_extremo_sem_sentido_num_perfil_nao_para_a_busca():
    r = bc.mais_leve(replace(TERCA, espessura_extremo=0.005), [pf.UE_DOBRADO])
    assert r is not None and r.ok


def test_fim_do_transpasse_nao_trava_o_momento_do_vao():
    """Sucção sem telha e sem corrente: com o transpasse longo, o vão continua a flambar entre apoios, e não entre pontas de perfil."""
    d = replace(SO_Q, variavel=NADA, vento=bc.Carga(q=-1.0), travamentos=0, transpasses=(2.0,) * 3)
    r = bc.calcular(d)
    e, s, a = r.ultimas[-1][1], r.secao, aco(CF30)
    i = int(np.argmin(np.where(e.x < 4.0, e.mx, 0.0)))
    assert tc.aproveitamentos(r, 0)["mx"][i] == pytest.approx(-e.mx[i] / do.flexao_x(s, a, 6.0, tc.cb_do_trecho(e, 0.0, 6.0), -1).rd)


def test_carga_variavel_alternada_pelos_coeficientes_de_tres_vaos():
    """Três vãos iguais, EI constante: 0,1013·qL² nos extremos com 1 e 3 carregados, 0,075 no meio com só o 2 e 0,1167 no apoio com 1 e 2."""
    d = replace(SO_Q, rigidez_transpasse=0.5, alternar=True)
    r = bc.calcular(d)
    x = r.ultimas[0][1].x
    maior, menor = (f([e.mx for _, e in r.ultimas], axis=0) / (1.5 * 36) for f in (np.max, np.min))
    assert maior[x < 6].max() == pytest.approx(0.1013, rel=5e-3) and maior[(x > 6) & (x < 12)].max() == pytest.approx(0.075, rel=5e-3)
    assert menor.min() == pytest.approx(-0.1167, rel=5e-3)
    assert "1,5·Q(ímpares)" in {c for c, _ in r.ultimas} and "1,5·Q" in {c for c, _ in r.ultimas}
    assert _de(r, "Flecha").solicitante > _de(bc.calcular(replace(d, alternar=False)), "Flecha").solicitante
