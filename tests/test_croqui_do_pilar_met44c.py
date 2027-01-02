"""MET.44c: o pilar treliçado desenhado no croqui (D-4623). Oráculos: a macro do pilar, que já tem testes próprios, e contas à mão.

O pilar de teste tem 8 m, banzos a 60 cm e a linha marcada no centro. No croqui ele vem deitado: (subida, largura).
"""
import math
from dataclasses import replace

import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import croqui_trelica as cq
from tests.test_pilar_trelicado_met20f import E, _mastro, _resultado


def _macro(**valores):
    return cj.ConjuntoMetalico("PT1", cj.PILAR, [(0.0, 0.0, 0.0), (0.0, 0.0, 8.0)], parametros={**cj.padroes(cj.PILAR), "painel": 1.0, **valores})


def _gerar(macro, c):
    return cj.gerar(replace(macro, croqui=cq.para_dados(c)))


def _pontas(barra):
    return pytest.approx(barra.inicio, abs=2e-6), pytest.approx(barra.fim, abs=2e-6)


@pytest.mark.parametrize("trelicado", [cj.ZIGUE, cj.MONTANTES, cj.TRAVESSAS])
@pytest.mark.parametrize("banzos", ["2", "4"])
def test_o_croqui_sem_mudanca_da_as_barras_da_macro(trelicado, banzos):
    for valores in ({}, {"linha": cj.BANZO_1, "pe": "Articulada", "quantidade": 2}, {"linha": cj.BANZO_2, "alma": "No plano do treliçado"}):
        m = _macro(trelicado=trelicado, banzos=banzos, **valores)
        m.pontos = [(2.0, 3.0, 6.9), (2.0, 3.0, 0.0)]                            # marcado de cima para baixo
        antes, depois = cj.gerar(m), _gerar(m, cq.da_macro(m))
        assert set(antes) == set(depois)
        for k, b in antes.items():
            d = depois[k]
            assert (d.inicio, d.fim) == _pontas(b), k
            assert (d.perfil, d.funcao, d.articulada_inicio, d.articulada_fim) == (b.perfil, b.funcao, b.articulada_inicio, b.articulada_fim)
            assert d.angulo == pytest.approx(b.angulo, abs=1e-6)


def test_guarda_e_le_de_volta():
    c = cq.da_macro(_macro())
    assert c.pilar and c.vao == pytest.approx(8.0) and cq.de_dados(cq.para_dados(c)) == c
    assert "pilar" not in cq.para_dados(replace(c, pilar=False))
    assert c.apoios == ((0.0, -0.3), (0.0, 0.3))


def test_travessa_arrastada_leva_as_quatro_faces():
    """A travessa a 4 m sobe para 4,30 m: os banzos ficam, e as duas diagonais do nó dela vão junto, em cada face."""
    m = _macro(trelicado=cj.MONTANTES, banzos="4")
    c = cq.mover_montante(cq.da_macro(m), "M4", 0.30)
    b = _gerar(m, c)
    for face in "ABCD":
        assert b[f"T{face}4"].inicio[2] == b[f"T{face}4"].fim[2] == pytest.approx(4.30)
        assert b[f"D{face}4"].fim[2] == b[f"D{face}5"].inicio[2] == pytest.approx(4.30)
        assert b[f"D{face}4"].inicio[2] == pytest.approx(3.0) and b[f"D{face}5"].fim[2] == pytest.approx(5.0)
    assert b["BZ1"].inicio == pytest.approx(cj.gerar(m)["BZ1"].inicio)


def test_larguras_e_faces_do_pilar_que_afina():
    """60 cm na base e 40 cm no topo, com 4 banzos a 40 cm de profundidade. A meia altura a largura é 50 cm: a travessa da frente vai de −25 a +25 cm, e a do lado
    liga o banzo 2 ao 3, a 25 cm da linha, de uma face à outra."""
    m = _macro(trelicado=cj.MONTANTES, banzos="4", profundidade=0.40)
    c = cq.mudar_largura_no_topo(cq.da_macro(m), 0.40)
    assert cq.altura_no_apoio(c) == pytest.approx(0.60) and cq.largura_no_topo(c) == pytest.approx(0.40)
    b = _gerar(m, c)
    assert [abs(b[f"BZ{k}"].inicio[0]) for k in (1, 2, 3, 4)] == [pytest.approx(0.30)] * 4 and [abs(b[f"BZ{k}"].fim[0]) for k in (1, 2, 3, 4)] == [pytest.approx(0.20)] * 4
    assert b["TA4"].comprimento == b["TC4"].comprimento == pytest.approx(0.50)
    assert b["TB4"].comprimento == b["TD4"].comprimento == pytest.approx(0.40)
    assert [abs(p[0]) for k in ("TB4", "TD4") for p in (b[k].inicio, b[k].fim)] == [pytest.approx(0.25)] * 4
    # cada barra da alma acaba em cima de um banzo
    for k, x in b.items():
        if k[0] in "TD":
            for p in (x.inicio, x.fim):
                assert abs(p[0]) == pytest.approx(0.30 - 0.10 * p[2] / 8.0, abs=1e-5) and abs(p[1]) == pytest.approx(0.20, abs=1e-5), k


@pytest.mark.parametrize("linha, um, dois", [(cj.CENTRO, -0.40, 0.40), (cj.BANZO_1, 0.0, 0.80), (cj.BANZO_2, -0.80, 0.0)])
def test_a_linha_marcada_fica_quando_a_largura_muda(linha, um, dois):
    c = cq.mudar_largura_na_base(cq.da_macro(_macro(linha=linha)), 0.80)
    assert [p[1] for p in c.barras["BI1"].pontas] == pytest.approx([um, um]) and [p[1] for p in c.barras["BS1"].pontas] == pytest.approx([dois, dois])
    with pytest.raises(cq.CroquiInvalido, match="5 cm"):
        cq.mudar_largura_na_base(c, 0.02)


def test_inclinar_e_dividir():
    c = cq.da_macro(_macro())
    torto = cq.inclinar(c, "BS1", -0.025)                                       # 2,5 cm por metro: 20 cm em 8 m, com o pé no lugar
    assert torto.barras["BS1"].a == pytest.approx((0.0, 0.30)) and torto.barras["BS1"].b == pytest.approx((8.0, 0.10))
    novo = cq.dividir(c, 4, cq.A_DIREITA, montantes=True)
    assert sorted(b.a[0] for k, b in novo.barras.items() if k[0] == "M") == pytest.approx([2.0, 4.0, 6.0, 8.0])          # sem travessa na base
    assert all(b.a[1] < b.b[1] for k, b in novo.barras.items() if k[0] == "D") and sum(k[0] == "D" for k in novo.barras) == 4
    so_diagonais = cq.dividir(c, 4, cq.ALTERNADAS, montantes=False)
    assert [b.a[0] for k, b in so_diagonais.barras.items() if k[0] == "M"] == pytest.approx([8.0])          # a do topo fica


def test_composicao_diz_por_que_nao_ha_conta():
    c = cq.da_macro(_macro())
    niveis, levam, motivo = cq.composicao(c)
    assert niveis == pytest.approx(range(9)) and not levam and not motivo
    assert cq.composicao(cq.dividir(c, 4, cq.A_DIREITA))[1:] == (True, "")
    assert cq.composicao(cq.dividir(c, 4, cq.EM_X))[1:] == (False, "")
    inclinados = cq.inclinar(cq.inclinar(c, "BS1", 0.10), "BI1", 0.10)           # paralelos entre si: o afastamento de través e o comprimento já não são os da linha
    for errado, texto in ((inclinados, "inclinados em relação"), (cq.mudar_largura_no_topo(c, 0.40), "paralelos"), (cq.criar_ponto(c, (4.0, 0.30)), "peça reta só"), (cq.apagar(c, ["D3"]), "trecho sem diagonal"),
                          (cq.dividir(c, 4, cq.A_DIREITA, montantes=False), "falta travessa entre"), (cq.desenhar(c, cq.MONTANTE, (2.5, -0.3), (2.5, 0.3))[0], "outra barra"),
                          (cq.desenhar(c, cq.DIAGONAL, (2.0, -0.3), (2.5, 0.0))[0], "banzo ao outro")):
        assert texto in cq.composicao(errado)[2]
        assert any("flambagem do pilar inteiro" in a.texto for a in cq.atencoes(errado))
    assert not cq.atencoes(c) and not cq.atencoes(cq.da_macro(_macro(trelicado=cj.TRAVESSAS)))


def test_textos_com_os_nomes_do_pilar():
    c = cq.da_macro(_macro(trelicado=cj.MONTANTES))
    with pytest.raises(cq.CroquiInvalido) as erro:
        cq.mover_montante(c, "M4", 2.0)
    assert cq.dito(c, str(erro.value)) == "a travessa não passa da vizinha, T5"
    assert [cq.no_pilar(k) for k in ("BI1", "BS1", "BS2", "M3", "D12")] == ["BZ1", "BZ2", "BZ2.2", "T3", "D12"]


# --- o pilar inteiro na verificação -----------------------------------------------------------------------------------
def _mastro_do_croqui(mudar, **valores):
    p, e = _mastro(painel=1.0, **valores)
    m = e.conjuntos_metalicos[0]
    cm.aplicar(e, cj.lancar(e, replace(m, croqui=cq.para_dados(mudar(cq.da_macro(m)))) if mudar else m))
    return p, e


def test_sem_mudanca_a_verificacao_e_a_da_macro():
    um, outro = (_resultado(*_mastro_do_croqui(x))[1] for x in (None, lambda c: c))          # os dois relançados com a viga já no lugar
    a, b = (next(x for x in r.perfis if x.tipo == ve.PILAR_TRELICADO) for r in (um, outro))
    assert a.verificacoes and [(v.nome, v.solicitante, v.resistente) for v in b.verificacoes] == [(v.nome, pytest.approx(v.solicitante, rel=1e-6), pytest.approx(v.resistente, rel=1e-6))
                                                                                                 for v in a.verificacoes]


def test_paineis_desiguais_usam_a_diagonal_menos_rigida():
    """Travessa de 4 m levada a 4,30 m: painéis de 1,30 e 0,70 m entre os de 1,00 m. Sv = E·Ad·a·h²/d³ de cada um, e vale o menor."""
    p, e = _mastro_do_croqui(lambda c: cq.mover_montante(c, "M4", 0.30), trelicado=cj.MONTANTES)
    v, r = _resultado(p, e)
    c, q, motivo, *_ = v.conjuntos[0]
    ad = secao('L 2" × 3/16"').area
    assert not motivo and not q.travessas_levam
    assert c.trechos[0].sv == pytest.approx(min(E * ad * a * 0.36 / math.hypot(a, 0.6) ** 3 for a in (0.7, 1.0, 1.3)))
    assert [q.painel_em(s) for s in (0.5, 3.9, 4.2, 4.4, 7.9)] == [0, 3, 3, 4, 7]
    assert next(x for x in r.perfis if x.tipo == ve.PILAR_TRELICADO).verificacoes


def test_diagonais_para_o_mesmo_lado_passam_o_cortante_pelas_travessas():
    """EN 1993-1-1, Tabela 6.8, com o montante: Sv = E·Ad·a·h²/(d³·(1 + Ad·h³/(Av·d³))). A travessa leva o cortante inteiro do acréscimo."""
    p, e = _mastro_do_croqui(lambda c: cq.dividir(c, 8, cq.A_DIREITA))
    v, _r = _resultado(p, e)
    c, q, motivo, ks, achados = v.conjuntos[0]
    ad = secao('L 2" × 3/16"').area
    d3 = math.hypot(1.0, 0.6) ** 3
    assert not motivo and q.travessas_levam
    assert c.trechos[0].sv == pytest.approx(E * ad * 0.36 / d3 / (1 + 0.6 ** 3 / d3))
    t, _n, _m1, curva, mais, _fora = achados[0]
    travessa = next(b for b, _e, papel in q.alma if papel == "Montante" and b.inicio[2] == pytest.approx(4.0))
    [(_d, posicao, valor)] = v._do_acrescimo(c, q, ks, achados)[next(k for k, x in enumerate(v.pecas) if x.elemento.id == travessa.id)]
    assert posicao == 0 and valor == pytest.approx(math.pi * (curva + mais) / t.kl)


@pytest.mark.parametrize("mudar, motivo", [(lambda c: cq.mudar_largura_no_topo(c, 0.40), "paralelos"), (lambda c: cq.criar_ponto(c, (4.0, 0.30)), "peça reta só")])
def test_sem_conta_do_conjunto_o_pilar_continua_na_fundacao_e_no_vento(mudar, motivo):
    p, e = _mastro_do_croqui(mudar)
    [q], desfeitos = cj.pilares_trelicados(e)
    assert not desfeitos and motivo in q.motivo and q.ids == set(e.conjuntos_metalicos[0].barras.values())
    assert [x.nome for x in cj.pilares_da_fundacao(e)] == ["PT1"] and cj.banzos_de_pilar(e) == {b.id for b in (*q.banzos, *q.acima)}
    _v, r = _resultado(p, e)
    do_conjunto = next(x for x in r.perfis if x.tipo == ve.PILAR_TRELICADO)
    assert motivo in do_conjunto.motivo and not do_conjunto.verificacoes
    assert all(x.verificacoes for x in r.perfis if x.nome.startswith("PT1-"))          # as barras, uma a uma, sim


def test_banzo_do_croqui_mudado_a_mao_vira_aviso():
    p, e = _mastro_do_croqui(lambda c: c)
    next(b for b in e.barras_metalicas if b.nome == "PT1-BZ2").inicio = (0.9, 0.0, 0.0)
    v, r = _resultado(p, e)
    assert not v.conjuntos and any("PT1" in a and "à mão" in a for a in r.avisos)


def test_topo_sem_travessa_ganha_o_aviso():
    """Com diagonais a conta do pilar inteiro segue, mas a janela lembra a travessa do topo."""
    c = cq.da_macro(_macro())
    topo = next(k for k, b in c.barras.items() if k[0] == "M" and b.a[0] == pytest.approx(8.0))
    assert not any("travessa do topo" in a.texto for a in cq.atencoes(c))
    assert sum("travessa do topo" in a.texto for a in cq.atencoes(cq.apagar(c, [topo]))) == 1
