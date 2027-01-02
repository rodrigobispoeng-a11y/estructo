"""MET.44b: a treliça por croqui. Os valores esperados são contas à mão numa treliça de duas águas de 12 m, com 0,60 m no apoio, 10 % de inclinação (1,20 m na
cumeeira) e montantes a cada 2 m: no banzo superior, z(x) = 0,60 + 0,10·x até o meio."""
import copy
import json
import math
from dataclasses import replace

import pytest
from test_macros_metalicas_met20d import H, VAO, _galpao

from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import croqui_trelica as cq
from estructo.modelo.arquivo_provisorio import _json, de_dicionario, para_dicionario


def _macro(**outros):
    v = {**cj.padroes(cj.TESOURA), "altura": 0.60, "painel": 2.0, **outros}
    return cj.ConjuntoMetalico("TS1", cj.TESOURA, [(0.0, 0.0, H), (VAO, 0.0, H)], (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [], v)


@pytest.fixture
def c():
    return cq.da_macro(_macro())


def _montantes(c):
    return sorted(round(b.a[0], 6) for k, b in c.barras.items() if k[0] == "M")


def _no_x(c, x):
    return next(k for k, b in c.barras.items() if k[0] == "M" and abs(b.a[0] - x) < 1e-6 and abs(b.b[0] - x) < 1e-6)


def _tudo_em_no(c):
    return [a.texto for a in cq.atencoes(c)]


# --- da macro para o croqui e de volta --------------------------------------------------------------------------------
@pytest.mark.parametrize("contorno", cj.CONTORNOS)
def test_o_croqui_sem_mudanca_da_as_mesmas_barras(contorno):
    """Todos os treliçados do telhado, com e sem altura no apoio, beiral, repetição e desnível: as barras do croqui são as da macro, uma a uma."""
    def ler(barras):
        return [(k, b.perfil, b.funcao, round(b.angulo, 6), b.articulada_inicio, b.articulada_fim, b.flecha, tuple(round(x, 5) for x in (*b.inicio, *b.fim)))
                for k, b in barras.items()]
    feitos = 0
    base = {**cj.padroes(cj.TESOURA), "contorno": contorno}
    for alma in cj.opcoes(cj.TESOURA, "trelicado", base):
        for extra in ({}, {"altura": 0.0}, {"beiral": 0.8, "quantidade": 3, "afastamento": -5.0}, {"montante_apoio": cj.SEM_MONTANTE, "apoio": "Banzo superior"}):
            for dz in (0.0, 1.5) if contorno in (cj.UMA_AGUA, cj.PARALELOS) else (0.0,):
                m = cj.ConjuntoMetalico("TS1", cj.TESOURA, [(1.0, 2.0, 6.0), (10.6, 9.2, 6.0 + dz)], (0.8, 0.6, 0.0), (0.6, -0.8, 0.0), [],
                                        {**base, "trelicado": alma, **extra})
                try:
                    dos_valores = cj.gerar(m)
                except cj.ConjuntoInvalido:                          # a própria macro não aceita
                    continue
                assert ler(cj.gerar(replace(m, croqui=cq.para_dados(cq.da_macro(m))))) == ler(dos_valores), (alma, extra, dz)
                feitos += 1
    assert feitos >= 8


def test_a_trelica_do_exemplo(c):
    assert _montantes(c) == [0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0] and sum(k[0] == "D" for k in c.barras) == 6
    assert cq.cumeeira(c) == pytest.approx((6.0, 1.20)) and cq.altura_no_apoio(c) == pytest.approx(0.60)
    assert [k for k, b in c.barras.items() if b.travada] == [_no_x(c, 0.0), _no_x(c, 12.0)]          # os montantes dos apoios nascem travados
    assert _tudo_em_no(c) == []


def test_vai_ao_arquivo_e_volta(c):
    p, e = _galpao()
    c = cq.desenhar(c, cq.DIAGONAL, (0.0, 0.0), (2.0, 0.8))[0]
    c.cotas.append(cq.Cota(cq.LINEAR, ((0.0, 0.0), (2.0, 0.0)), (1.0, -0.5)))
    cm.aplicar(e, cj.lancar(e, replace(_macro(), croqui=cq.para_dados(c))))
    lido = de_dicionario(json.loads(_json(para_dicionario(p))))
    [de_volta] = lido.edificios[0].conjuntos_metalicos
    assert cq.de_dados(de_volta.croqui) == c and de_volta.croqui == e.conjuntos_metalicos[0].croqui


def test_as_barras_que_ficam_sao_as_mesmas_no_edificio(c):
    _p, e = _galpao()
    cm.aplicar(e, cj.lancar(e, _macro()))
    antes = dict(e.conjuntos_metalicos[0].barras)
    meio = _no_x(c, 4.0)
    novo, d = cq.desenhar(cq.mover_montante(c, meio, 0.5), cq.DIAGONAL, (0.0, 0.0), (2.0, 0.8))
    cm.aplicar(e, cj.lancar(e, replace(e.conjuntos_metalicos[0], croqui=cq.para_dados(novo))))
    agora = e.conjuntos_metalicos[0].barras
    assert {k: agora[k] for k in antes} == antes and set(agora) - set(antes) == {d}
    b = next(b for b in e.barras_metalicas if b.id == agora[meio])
    assert (b.inicio, b.fim) == (pytest.approx((4.5, 0.0, H)), pytest.approx((4.5, 0.0, H + 1.05)))


def test_os_apoios_que_mudam_de_lugar_esticam_o_croqui(c):
    m = replace(_macro(), croqui=cq.para_dados(c), pontos=[(0.0, 0.0, 6.0), (18.0, 0.0, 6.9)])          # 1,5 vez o vão, 0,90 m de desnível
    novo = cq.da_macro(m)
    assert novo.barras[_no_x(novo, 6.0)].pontas[1] == pytest.approx((6.0, 1.00 + 0.30))                   # o que estava em x = 4, com 1,00 m
    assert cj.gerar(m)["BI1"].fim == pytest.approx((18.0, 0.0, 6.9))


# --- forma: pontos de controle, alturas e inclinações ------------------------------------------------------------------
def test_subir_a_cumeeira_leva_montantes_e_diagonais(c):
    n = cq.mover(c, (6.0, 1.20), (6.0, 1.80))                         # a inclinação passa a 20 %
    assert _montantes(n) == _montantes(c) and _tudo_em_no(n) == []
    assert n.barras[_no_x(n, 2.0)].pontas[1] == pytest.approx((2.0, 1.00)) and n.barras[_no_x(n, 10.0)].pontas[1] == pytest.approx((10.0, 1.00))


def test_cumeeira_para_o_lado_mantem_os_montantes_no_prumo_e_os_travados_no_lugar(c):
    n = cq.mover(c, (6.0, 1.20), (7.5, 1.20))
    # à esquerda, 7,5/6 = 1,25; à direita, 4,5/6 = 0,75
    assert _montantes(n) == pytest.approx([0.0, 2.5, 5.0, 7.5, 9.0, 10.5, 12.0])
    assert all(abs(b.a[0] - b.b[0]) < 1e-9 for k, b in n.barras.items() if k[0] == "M") and _tudo_em_no(n) == []
    preso = cq.travar(c, [_no_x(c, 4.0)], True)
    n = cq.mover(preso, (6.0, 1.20), (7.5, 1.20))                     # de 4 a 7,5: o nó de x = 6 anda, e o de 2 fica entre dois travados
    assert _montantes(n) == pytest.approx([0.0, 2.0, 4.0, 7.5, 9.0, 10.5, 12.0])
    assert n.barras[_no_x(n, 4.0)].pontas[1] == pytest.approx((4.0, 0.60 + 0.60 * 4.0 / 7.5))              # só a ponta se ajusta
    with pytest.raises(cq.CroquiInvalido, match="barra travada"):
        cq.mover(preso, (6.0, 1.20), (3.0, 1.20))


def test_ponta_do_banzo_arrastada_vira_beiral_com_o_montante_do_apoio_travado(c):
    n = cq.mover(c, (0.0, 0.60), (-1.5, 0.45))                        # na mesma reta: 10 %
    assert _montantes(n) == _montantes(c) and n.barras[_no_x(n, 0.0)].pontas == (pytest.approx((0.0, 0.0)), pytest.approx((0.0, 0.60)))
    assert _tudo_em_no(n) == []
    barras = cj.gerar(replace(_macro(), croqui=cq.para_dados(n)))
    assert barras["BS1"].inicio == pytest.approx((-1.5, 0.0, H + 0.45)) and not barras["BS1"].articulada_inicio
    solta = cq.mover(cq.travar(c, [_no_x(c, 0.0)], False), (0.0, 0.60), (0.0, 0.90))
    assert solta.barras[_no_x(solta, 0.0)].pontas[1] == pytest.approx((0.0, 0.90))


def test_mudar_as_alturas(c):
    n = cq.mudar_altura_no_apoio(c, 1.0)                              # 0,40 m a mais em toda a treliça, com a mesma inclinação
    assert cq.cumeeira(n) == pytest.approx((6.0, 1.60)) and n.barras[_no_x(n, 4.0)].comprimento == pytest.approx(1.40)
    n = cq.mudar_altura_na_cumeeira(c, 1.80)
    assert cq.altura_no_apoio(n) == pytest.approx(0.60) and n.barras[_no_x(n, 4.0)].comprimento == pytest.approx(1.40)
    with pytest.raises(cq.CroquiInvalido, match="cumeeira"):
        cq.mudar_altura_na_cumeeira(cq.da_macro(_macro(contorno=cj.PARALELOS)), 2.0)
    junta = cq.da_macro(_macro(altura=0.0))                           # banzos juntos no apoio: só o superior sobe
    n = cq.mudar_altura_no_apoio(junta, 0.5)
    assert n.barras["BI1"] == junta.barras["BI1"] and n.barras["BS1"].a == pytest.approx((0.0, 0.5))


def test_inclinacao_em_porcentagem_e_em_graus(c):
    assert cq.inclinacao(c.barras["BS1"]) == pytest.approx(0.10) and cq.inclinacao(c.barras["BS2"]) == pytest.approx(-0.10)
    assert cq.graus(c.barras["BS1"]) == pytest.approx(5.710593, abs=1e-5)          # arctg 0,10
    n = cq.inclinar(c, "BS1", 0.25)                                   # gira no apoio: a cumeeira vai a 0,60 + 1,50
    assert cq.cumeeira(n) == pytest.approx((6.0, 2.10)) and cq.inclinacao(n.barras["BS2"]) == pytest.approx(-0.25)
    assert _tudo_em_no(n) == []
    n = cq.inclinar(c, "BS2", -math.tan(math.radians(15.0)))
    assert cq.cumeeira(n)[1] == pytest.approx(0.60 + 6.0 * 0.267949, abs=1e-5)


def test_ponto_de_controle_criado_e_tirado(c):
    n = cq.criar_ponto(c, (4.0, 1.0))
    assert len(cq.pontos_de_controle(n)) == len(cq.pontos_de_controle(c)) + 1
    n = cq.mover(n, (4.0, 1.0), (4.0, 1.5))                           # agora o banzo quebra ali
    assert n.barras[_no_x(n, 2.0)].pontas[1] == pytest.approx((2.0, 1.05)) and _tudo_em_no(n) == []
    n.cotas.append(cq.Cota(cq.LINEAR, ((4.0, 0.0), (4.0, 1.5)), (4.3, 0.7)))
    de_volta = cq.tirar_ponto(n, (4.0, 1.5))
    assert de_volta.cotas[0].pontos[1] == pytest.approx((4.0, 1.0))
    assert de_volta.barras[_no_x(c, 2.0)].pontas[1] == pytest.approx((2.0, 0.80)) and sum(k[:2] == "BS" for k in de_volta.barras) == 2
    with pytest.raises(cq.CroquiInvalido):
        cq.criar_ponto(c, (4.0, 0.5))


# --- montantes e nós ---------------------------------------------------------------------------------------------------
def test_montante_arrastado_leva_as_diagonais_com_os_banzos_fixos(c):
    k = _no_x(c, 4.0)
    ligadas = {j: [i for i, p in enumerate(b.pontas) if abs(p[0] - 4.0) < 1e-6] for j, b in c.barras.items() if j[0] == "D"}
    n = cq.mover_montante(c, k, -0.75)
    assert n.barras[k].pontas == (pytest.approx((3.25, 0.0)), pytest.approx((3.25, 0.925)))
    assert all(n.barras[j] == c.barras[j] for j in c.barras if j[0] == "B")
    assert sum(len(x) for x in ligadas.values()) == 2
    for j, pontas in ligadas.items():
        for i in (0, 1):
            x = c.barras[j].pontas[i][0]
            assert n.barras[j].pontas[i][0] == pytest.approx(3.25 if i in pontas else x)
    assert _tudo_em_no(n) == []
    with pytest.raises(cq.CroquiInvalido, match="travada"):
        cq.mover_montante(c, _no_x(c, 0.0), 0.5)
    with pytest.raises(cq.CroquiInvalido, match="não sai dos banzos"):
        cq.mover_montante(cq.apagar(c, [j for j in c.barras if j[0] == "M" and j != k]), k, -5.0)


def test_na_trelica_em_k_o_no_do_meio_do_montante_acompanha():
    c = cq.da_macro(_macro(contorno=cj.PARALELOS, trelicado="K", altura=2.0))
    k = _no_x(c, 2.0)
    n = cq.mover_montante(c, k, 0.5)
    no_meio = [p for j, b in n.barras.items() if j[0] == "D" for p in b.pontas if abs(p[1] - 1.0) < 1e-6]
    assert any(p[0] == pytest.approx(2.5) for p in no_meio) and not any(abs(p[0] - 2.0) < 1e-6 for p in no_meio) and _tudo_em_no(n) == []


def test_mover_no_ao_longo_do_banzo(c):
    n = cq.mover_no(c, (2.0, 0.0), (2.6, 0.9))                        # larga fora do banzo: corre nele
    assert cq.mesmo(n.barras[_no_x(c, 2.0)].pontas[0], (2.6, 0.0))
    with pytest.raises(cq.CroquiInvalido, match="travada"):
        cq.mover_no(cq.travar(c, [_no_x(c, 2.0)], True), (2.0, 0.0), (2.6, 0.0))


def test_as_cotas_seguem_os_pontos_medidos(c):
    c.cotas.append(cq.Cota(cq.LINEAR, ((6.0, 0.0), (6.0, 1.20)), (6.3, 0.6)))
    assert cq.mover(c, (6.0, 1.20), (6.0, 1.50)).cotas[0].pontos == ((6.0, 0.0), pytest.approx((6.0, 1.50)))


# --- espaços iguais ------------------------------------------------------------------------------------------------------
def test_dividir_em_espacos_iguais(c):
    n = cq.dividir(c, 8)
    assert _montantes(n) == pytest.approx([1.5 * i for i in range(9)]) and sum(k[0] == "D" for k in n.barras) == 8
    assert all(b.pontas[0][1] > b.pontas[1][1] for k, b in n.barras.items() if k[0] == "D" and b.b[0] <= 6.0)          # à esquerda, descem para o meio
    assert _tudo_em_no(n) == []
    assert sum(k[0] == "D" for k in cq.dividir(c, 8, cq.EM_X).barras) == 16
    warren = cq.dividir(c, 8, cq.ALTERNADAS, montantes=False)
    assert _montantes(warren) == [0.0, 12.0] and sum(k[0] == "D" for k in warren.barras) == 8          # ficam os dos apoios, travados


def test_dividir_reparte_entre_os_montantes_travados(c):
    n = cq.dividir(cq.travar(c, [_no_x(c, 4.0)], True), 6)
    # trechos de 4 e de 8 m: 2 e 4 espaços de 2 m
    assert _montantes(n) == pytest.approx([0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0])
    n = cq.dividir(c, 4, cq.NENHUMA, entre=(_no_x(c, 2.0), _no_x(c, 4.0)))
    assert _montantes(n) == pytest.approx([0.0, 2.0, 2.5, 3.0, 3.5, 4.0, 6.0, 8.0, 10.0, 12.0])
    assert sum(k[0] == "D" for k in n.barras) == 5                    # sai só a do espaço dividido


# --- o que foge do usual, recusas, medidas -----------------------------------------------------------------------------
def test_barra_fora_do_no_e_aceita_com_aviso(c):
    n, k = cq.desenhar(c, cq.DIAGONAL, (0.0, 0.0), (3.0, 0.90))
    [a] = cq.atencoes(n)
    assert (a.chave, a.ponto) == (k, (3.0, 0.90)) and "fora de um nó" in a.texto
    assert cj.gerar(replace(_macro(), croqui=cq.para_dados(n)))[k].fim == pytest.approx((3.0, 0.0, H + 0.90))
    n, k = cq.desenhar(c, cq.MONTANTE, (3.0, 0.0), (3.0, 0.90))
    assert [a.chave for a in cq.atencoes(n)] == [k, k]                # entre nós nas duas pontas
    n, k = cq.desenhar(c, cq.DIAGONAL, (6.0, 1.2), (6.5, 2.0))
    assert "não chega a nenhuma barra" in cq.atencoes(n)[0].texto
    sem = cq.apagar(c, [j for j, b in c.barras.items() if j[0] != "B" and any(cq.mesmo(p, (6.0, 1.20)) for p in b.pontas)])
    assert any("quebra num ponto sem" in a.texto for a in cq.atencoes(sem))


def test_recusa_barra_repetida_e_curta(c):
    with pytest.raises(cq.CroquiInvalido, match="em cima"):
        cq.desenhar(c, cq.DIAGONAL, (2.0, 0.0), (2.0, 0.80))
    with pytest.raises(cq.CroquiInvalido, match="5 cm"):
        cq.desenhar(c, cq.DIAGONAL, (2.0, 0.0), (2.0, 0.01))
    with pytest.raises(cj.ConjuntoInvalido):
        cj.gerar(replace(_macro(), croqui={"vao": 12.0}))


def test_trocar_a_funcao_troca_o_layer(c):
    from estructo.modelo import layers_modelo as lm
    k = next(j for j in c.barras if j[0] == "D")
    n, [nova] = cq.trocar_funcao(c, [k], cq.MONTANTE)
    barras = cj.gerar(replace(_macro(), croqui=cq.para_dados(n)))
    assert k not in n.barras and lm.DA_FUNCAO[barras[nova].funcao] == "montantes"
    assert {lm.DA_FUNCAO[b.funcao] for b in barras.values()} == {"banzos", "banzos_inferiores", "montantes", "diagonais"}


def test_medidas(c):
    assert cq.angulo((1.0, 0.0), (0.0, 0.0), (0.0, 3.0)) == pytest.approx(90.0) and cq.angulo((1.0, 0.0), (0.0, 0.0), (-1.0, 1.0)) == pytest.approx(135.0)


def test_modelos_da_lista():
    m = _macro()
    nomes = dict(cq.modelos(m))
    assert len(nomes) >= 15 and "Banzos paralelos: Warren" in nomes
    for _nome, valores in cq.modelos(m):
        assert cq.do_modelo(m, valores).barras
    inclinada = replace(m, pontos=[(0.0, 0.0, 6.0), (12.0, 0.0, 7.0)])
    assert {v["contorno"] for _n, v in cq.modelos(inclinada)} == {cj.UMA_AGUA, cj.PARALELOS}


def test_banzo_curvo_guarda_a_curva():
    m = _macro(contorno=cj.ARCO_CURVO, flecha=1.5)
    c = cq.da_macro(m)
    assert c.barras["BS1"].flecha == pytest.approx(1.5) and _tudo_em_no(c) == []
    n = cq.mover_montante(c, _no_x(c, 4.0), 0.5)
    raio = (36.0 + 1.5 ** 2) / 3.0                                    # R = (6² + f²)/(2f)
    assert n.barras[_no_x(c, 4.0)].pontas[1] == pytest.approx((4.5, 0.60 + 1.5 - raio + math.sqrt(raio ** 2 - 1.5 ** 2)), abs=1e-5)
    assert cj.gerar(replace(m, croqui=cq.para_dados(n)))["BS1"].flecha == pytest.approx(1.5)


def test_as_funcoes_nao_mudam_o_croqui_recebido(c):
    antes = copy.deepcopy(c)
    cq.mover(c, (6.0, 1.20), (7.0, 2.0)), cq.dividir(c, 5), cq.inclinar(c, "BS1", 0.3), cq.apagar(c, ["M1"]), cq.travar(c, ["BS1"], True)
    assert c == antes


def test_encaixe_em_nos_e_barras(c):
    def em(p, **k):
        x = cq.capturar(c, p, 0.15, **k)
        return (x.tipo, tuple(round(v, 4) for v in x.ponto)) if x else None
    assert em((2.05, 0.75)) == (cq.NO, (2.0, 0.8)) and em((0.05, -0.05)) == (cq.APOIO, (0.0, 0.0))
    assert em((5.0, 1.15)) == (cq.SOBRE, (5.005, 1.1005))          # pé da perpendicular em z = 0,6 + 0,1·x: x = (5 + 0,1·0,55)/1,01
    assert em((3.55, 1.0), origem=(3.5, 0.0)) == (cq.PRUMO, (3.5, 0.95))
    assert em((3.0, 3.0)) is None
    # no X de 2 m por 0,60 a 0,80 as diagonais se cruzam em 0,6·2/1,4 = 0,8571 m
    x = cq.dividir(c, 6, cq.EM_X)
    assert cq.capturar(x, (0.86, 0.36), 0.05).ponto == pytest.approx((0.857143, 0.342857), abs=1e-5)


def test_preferencia_pela_horizontal_e_pela_vertical():
    assert cq.no_eixo((6.0, 1.2), (6.03, 1.8), 0.05) == ((6.0, 1.8), "z") and cq.no_eixo((6.0, 1.2), (7.0, 1.22), 0.05) == ((7.0, 1.2), "x")
    assert cq.no_eixo((6.0, 1.2), (7.0, 1.8), 0.05) == ((7.0, 1.8), "") and cq.no_eixo((6.0, 1.2), (7.0, 1.8), 0.05, sempre=True) == ((7.0, 1.2), "x")


def test_cota_na_horizontal_na_vertical_e_alinhada():
    def medir(lugar):
        return cq.linha_da_cota(cq.Cota(cq.LINEAR, ((0.0, 0.0), (4.0, 3.0)), lugar))
    assert medir((2.0, -1.0)) == ((0.0, -1.0), (4.0, -1.0), 4.0) and medir((5.0, 1.0)) == ((5.0, 0.0), (5.0, 3.0), 3.0)
    a, b, valor = medir((1.0, 2.0))
    assert valor == 5.0 and math.dist(a, b) == pytest.approx(5.0) and a == pytest.approx((-0.6, 0.8))          # a 1 m: (1·(−3) + 2·4)/5


def test_montantes_das_pontas_e_o_central_sempre_cotados(c):
    assert [round(c.barras[k].comprimento, 6) for k in cq.montantes_cotados(c)] == [0.60, 1.20, 0.60]
    n = cq.mover(c, (6.0, 1.20), (7.5, 1.50))                         # o central é o da cumeeira
    assert [(round(n.barras[k].a[0], 6), round(n.barras[k].comprimento, 6)) for k in cq.montantes_cotados(n)] == [(0.0, 0.60), (7.5, 1.50), (12.0, 0.60)]
    assert cq.montantes_cotados(cq.apagar(c, [k for k in c.barras if k[0] == "M"])) == []


def _no_arco(c):
    """A maior distância dos topos dos montantes ao círculo do banzo, pela definição: |p − centro| − R, com R = (corda² / 4 + f²) / (2f)."""
    (xa, za), (xb, zb) = c.barras["BS1"].pontas
    f, corda = c.barras["BS1"].flecha, math.dist((xa, za), (xb, zb))
    raio = (corda ** 2 / 4 + f ** 2) / (2 * f)
    n = (-(zb - za) / corda, (xb - xa) / corda)
    centro = ((xa + xb) / 2 - (raio - f) * n[0], (za + zb) / 2 - (raio - f) * n[1])
    return max(abs(math.dist(max(b.pontas, key=lambda p: p[1]), centro) - raio) for k, b in c.barras.items() if k[0] == "M")


def test_banzo_curvo_inclinado_e_com_apoios_que_mudam():
    m = _macro(contorno=cj.ARCO_CURVO, flecha=1.5)
    c = cq.da_macro(m)
    n = cq.mover(cq.mover(c, (0.0, 0.60), (0.0, 0.90)), (0.0, 0.90), (0.0, 1.50))
    assert _no_arco(n) < 1e-6 and _tudo_em_no(n) == [] and _montantes(n) == _montantes(c)
    de_volta = cq.mover(n, (0.0, 1.50), (0.0, 0.60))
    assert all(p == pytest.approx(q, abs=1e-5) for k in c.barras for p, q in zip(c.barras[k].pontas, de_volta.barras[k].pontas))
    assert _no_arco(cq.mover_montante(n, _no_x(n, 4.0), 0.5)) < 1e-6 and _no_arco(cq.mudar_altura_no_apoio(n, 2.0)) < 1e-6
    for dz in (0.0, 1.5):
        outro = cq.da_macro(replace(m, croqui=cq.para_dados(c), pontos=[(0.0, 0.0, 6.0), (18.0, 0.0, 6.0 + dz)]))
        assert _no_arco(outro) < 1e-6 and _tudo_em_no(outro) == []


def test_trelica_apoiada_pelo_banzo_superior():
    c = cq.da_macro(_macro(apoio="Banzo superior", montante_apoio=cj.SEM_MONTANTE))
    n = cq.mudar_altura_no_apoio(c, 0.90)                             # o superior fica nos apoios, e o inferior desce a −0,90
    assert n.barras["BS1"] == c.barras["BS1"] and n.barras["BI1"].a == pytest.approx((0.0, -0.90)) and _tudo_em_no(n) == []
    n = cq.mover(c, (0.0, -0.60), (0.5, -0.60))                       # encurtar o inferior não tira a diagonal do apoio
    assert any(cq.mesmo(p, (0.0, 0.0)) for k, b in n.barras.items() if k[0] == "D" for p in b.pontas)


def test_as_duas_cumeeiras_andam_juntas_no_banzo_inferior_paralelo():
    c = cq.da_macro(_macro(inferior=cj.PARALELO))
    n = cq.mover(c, (6.0, 1.20), (7.0, 1.20))
    assert n.barras["BI1"].b == pytest.approx((7.0, 0.60)) and _tudo_em_no(n) == []
    assert all(abs(b.a[0] - b.b[0]) < 1e-9 for k, b in n.barras.items() if k[0] == "M")


def test_no_do_meio_da_k_corre_no_montante_e_o_montante_nao_passa_do_vizinho(c):
    k = cq.da_macro(_macro(contorno=cj.PARALELOS, trelicado="K", altura=2.0))
    n = cq.mover_no(k, (2.0, 1.0), (2.5, 1.3))
    assert sum(cq.mesmo(p, (2.0, 1.3)) for j, b in n.barras.items() if j[0] == "D" for p in b.pontas) == 2 and _tudo_em_no(n) == []
    with pytest.raises(cq.CroquiInvalido, match="vizinho"):
        cq.mover_montante(c, _no_x(c, 4.0), -3.0)
    sobre, novo = cq.desenhar(c, cq.MONTANTE, (4.0, 1.0), (4.0, 2.0))          # um montante em cima do outro não segura nenhum dos dois
    assert cq.mover_montante(sobre, _no_x(c, 4.0), 0.3).barras[novo].a == pytest.approx((4.3, 1.03))
    so_duas = cq.desenhar(cq.desenhar(c, cq.DIAGONAL, (6.0, 1.20), (7.0, 2.0))[0], cq.DIAGONAL, (8.0, 1.0), (7.0, 2.0))[0]
    assert any("encontra só a" in t for t in _tudo_em_no(so_duas))


def test_montante_do_beiral_nao_leva_o_perfil_do_apoio(c):
    n = cq.mover(c, (0.0, 0.60), (-1.5, 0.45))
    n, k = cq.desenhar(n, cq.MONTANTE, (-1.0, 0.0), (-1.0, 0.50))
    barras = cj.gerar(replace(_macro(), croqui=cq.para_dados(n)))
    assert barras[k].perfil == barras[_no_x(n, 2.0)].perfil != barras[_no_x(n, 0.0)].perfil and barras[k].articulada_inicio


def test_sem_os_dois_banzos_nao_ha_montante_nem_diagonal():
    c = cq.Croqui(12.0)
    for f in (cq.MONTANTE, cq.DIAGONAL):
        with pytest.raises(cq.CroquiInvalido, match="dois banzos"):
            cq.desenhar(c, f, (0.0, 0.0), (1.0, 1.0))
    with pytest.raises(cq.CroquiInvalido, match="dois banzos"):
        cq.criar_montante(c, (3.0, 0.0))
    assert cq.qual_banzo(c, (0.0, 0.0), (12.0, 0.0)) == cq.INFERIOR and cq.qual_banzo(c, (0.0, 1.0), (12.0, 1.0)) == cq.SUPERIOR
    c, _k = cq.desenhar(c, cq.SUPERIOR, (0.0, 0.0), (6.0, 1.2))
    assert cq.qual_banzo(c, (6.0, 1.2), (12.0, 0.0)) == cq.SUPERIOR                # continua a água
    assert cq.qual_banzo(c, (0.5, -0.5), (11.0, -0.5)) == cq.INFERIOR
    c, _k = cq.desenhar(c, cq.INFERIOR, (0.0, -0.6), (12.0, -0.6))
    assert cq.criar_montante(c, (3.0, 0.6))[0].barras["M1"].pontas == ((3.0, -0.6), pytest.approx((3.0, 0.6)))
    with pytest.raises(cq.CroquiInvalido, match="clique num ponto do banzo"):      # a 9 m ainda não há banzo superior
        cq.criar_montante(c, (9.0, -0.6))


def test_dividir_entre_dois_pontos_do_banzo():
    """Banzos paralelos de 12 m com 1 m: 4 espaços entre 3 m e 9 m dão montantes a 3; 4,5; 6; 7,5 e 9 m."""
    c = cq.Croqui(12.0)
    for f, z in ((cq.INFERIOR, 0.0), (cq.SUPERIOR, 1.0)):
        c, _k = cq.desenhar(c, f, (0.0, z), (12.0, z))
    d = cq.dividir_entre(c, (9.0, 1.0), (3.0, 1.0), 4)
    assert sorted(b.a[0] for k, b in d.barras.items() if k[0] == "M") == pytest.approx([3.0, 4.5, 6.0, 7.5, 9.0]) and sum(k[0] == "D" for k in d.barras) == 4
    for p, q, texto in (((4.0, 0.0), (5.0, 0.0), "já há divisão"), ((1.0, 0.0), (4.0, 0.0), "já há divisão"), ((1.0, 0.0), (2.0, 1.0), "mesmo banzo"),
                        ((1.0, 0.0), (1.05, 0.0), "mais afastados")):
        with pytest.raises(cq.CroquiInvalido, match=texto):
            cq.dividir_entre(d, p, q, 2)
    e = cq.dividir_entre(d, (0.0, 0.0), (3.0, 0.0), 2)                              # encostado no montante que já existe, que fica um só
    assert sorted(b.a[0] for k, b in e.barras.items() if k[0] == "M") == pytest.approx([0.0, 1.5, 3.0, 4.5, 6.0, 7.5, 9.0])


def test_apagar_no():
    c = cq.Croqui(12.0)
    for f, z in ((cq.INFERIOR, 0.0), (cq.SUPERIOR, 1.0)):
        c, _k = cq.desenhar(c, f, (0.0, z), (12.0, z))
    c = cq.criar_ponto(cq.dividir_entre(c, (0.0, 0.0), (12.0, 0.0), 4), (4.0, 1.0))
    sem = cq.apagar_no(c, (6.0, 0.0))                                              # as diagonais descem para o meio: duas chegam nele, com o montante
    assert len(c.barras) - len(sem.barras) == 3 and {k for k in c.barras if k[0] == "B"} <= set(sem.barras)
    inteiro = cq.apagar_no(c, (4.0, 1.0))                                          # o ponto de controle junta os dois trechos
    assert sorted(k for k in inteiro.barras if k[0] == "B") == ["BI1", "BS1"] and inteiro.barras["BS1"].comprimento == pytest.approx(12.0)
    cume = cq.apagar_no(cq.criar_ponto(c, (6.0, 1.0)), (6.0, 1.0))                  # o montante do meio chega na cumeeira e sai com ela
    assert not any(k[0] in "MD" and cq.na_ponta(b, (6.0, 1.0)) for k, b in cume.barras.items()) and len([k for k in cume.barras if k[0] == "M"]) == 4
    with pytest.raises(cq.CroquiInvalido, match="ponta do banzo"):
        cq.apagar_no(cq.apagar(c, [k for k in c.barras if k[0] != "B"]), (12.0, 1.0))


def test_inverter_diagonais():
    """Banzos paralelos de 12 m com 1 m e 4 painéis de 3 m: a do primeiro painel desce de (0; 1) a (3; 0), e invertida sobe de (0; 0) a (3; 1)."""
    c = cq.Croqui(12.0)
    for f, z in ((cq.INFERIOR, 0.0), (cq.SUPERIOR, 1.0)):
        c, _k = cq.desenhar(c, f, (0.0, z), (12.0, z))
    c = cq.dividir_entre(c, (0.0, 0.0), (12.0, 0.0), 4)
    d = cq.inverter(c, ["D1", "D2"])
    assert d.barras["D1"].pontas == (pytest.approx((0.0, 0.0)), pytest.approx((3.0, 1.0))) and d.barras["D2"].pontas == (pytest.approx((3.0, 0.0)), pytest.approx((6.0, 1.0)))
    assert d.barras["D3"] == c.barras["D3"] and cq.inverter(d, ["D1", "D2"]) == c
    sem = cq.inverter(cq.apagar(c, [k for k in c.barras if k[0] == "M"]), ["D1"])      # sem montante, no mesmo prumo
    assert sem.barras["D1"].pontas == d.barras["D1"].pontas
    x = cq.dividir(c, 4, cq.EM_X)
    with pytest.raises(cq.CroquiInvalido, match="em cima da"):
        cq.inverter(x, ["D1"])
    for feito, chaves, texto in ((c, ["M1"], "ao menos uma diagonal"), (cq.travar(c, ["D1"], True), ["D1"], "travada")):
        with pytest.raises(cq.CroquiInvalido, match=texto):
            cq.inverter(feito, chaves)


def _metade(vao=12.0) -> cq.Croqui:
    """Só a metade esquerda do vão: banzo de baixo deitado, o de cima subindo de 1 m a 1,6 m, e a alma em 2 espaços de 3 m."""
    c = cq.Croqui(vao)
    c, _k = cq.desenhar(c, cq.INFERIOR, (0.0, 0.0), (6.0, 0.0))
    c, _k = cq.desenhar(c, cq.SUPERIOR, (0.0, 1.0), (6.0, 1.6))
    return cq.dividir_entre(c, (0.0, 0.0), (6.0, 0.0), 2)


def test_espelhar_a_metade_com_os_banzos():
    """O de baixo, deitado, segue inteiro; o de cima faz a segunda água; o montante do ponto do espelho não se repete."""
    c = _metade()
    d, novas = cq.espelhar(c, set(c.barras), (6.0, 0.0))
    assert sorted(k for k in d.barras if k[0] == "B") == ["BI1", "BS1", "BS2"] and cq.cumeeira(d) == pytest.approx((6.0, 1.6))
    assert d.barras["BI1"].pontas == (pytest.approx((0.0, 0.0)), pytest.approx((12.0, 0.0))) and d.barras["BS2"].pontas == (pytest.approx((6.0, 1.6)), pytest.approx((12.0, 1.0)))
    assert sorted(b.a[0] for k, b in d.barras.items() if k[0] == "M") == pytest.approx([0.0, 3.0, 6.0, 9.0, 12.0]) and sum(k[0] == "D" for k in d.barras) == 4
    assert set(novas) == set(d.barras) - set(c.barras) | {"BI1"} and all(d.barras[k] == b for k, b in c.barras.items() if k != "BI1")
    with pytest.raises(cq.CroquiInvalido, match="já há barras iguais"):
        cq.espelhar(d, set(c.barras), (6.0, 0.0))


def test_espelhar_a_alma_pede_o_banzo_espelhado():
    c = _metade()
    alma = [k for k in c.barras if k[0] in "MD"]
    with pytest.raises(cq.CroquiInvalido, match="selecione também a B"):
        cq.espelhar(c, alma, (6.0, 0.0))
    banzos, _n = cq.espelhar(c, ["BS1", "BI1"], (6.0, 0.0))                        # com os banzos do outro lado, só a alma já vai
    d, novas = cq.espelhar(banzos, alma, (6.0, 0.0))
    assert len(novas) == 4 and all(k[0] in "MD" for k in novas)
    inteiro = cq.Croqui(12.0)
    inteiro, _k = cq.desenhar(inteiro, cq.SUPERIOR, (0.0, 1.0), (12.0, 2.2))
    with pytest.raises(cq.CroquiInvalido, match="termine-a no ponto"):
        cq.espelhar(inteiro, ["BS1"], (6.0, 0.0))


def test_espelhar_com_desnivel_entre_os_apoios():
    """Apoio direito 0,6 m acima: as alturas se medem da linha dos apoios, e no apoio direito o banzo de cima fica a 0,6 + 1,0 m."""
    c = cq.no_vao(_metade(), 12.0, 0.6)
    d, _n = cq.espelhar(c, set(c.barras), (6.0, 0.3))
    assert d.barras["BS2"].b == pytest.approx((12.0, 1.6)) and d.barras["BI1"].b == pytest.approx((12.0, 0.6))


@pytest.mark.parametrize("desnivel", [0.0, 0.7, -0.7])
def test_banzos_que_se_encontram_no_apoio(desnivel):
    """Tesoura triangular, em qualquer ordem de desenho: a barra de apoio a apoio é o banzo inferior, e as duas águas o superior."""
    baixo, aguas = ((0.0, 0.0), (12.0, desnivel)), [((0.0, 0.0), (6.0, 1.5)), ((6.0, 1.5), (12.0, desnivel))]
    for ordem in ([baixo, *aguas], [*aguas, baixo], [aguas[0], baixo, aguas[1]]):
        c = cq.Croqui(12.0, desnivel)
        for p, q in ordem:
            c, k = cq.desenhar(c, cq.qual_banzo(c, p, q), p, q)
            assert k[:2] == ("BI" if (p, q) == baixo else "BS")


def test_montante_novo_parte_a_diagonal_do_painel():
    """Painel de 0 a 6 m, com 1 m: a diagonal de (0; 1) a (6; 0) termina em (2; 0), e outra vai de (2; 1) a (6; 0)."""
    c = cq.Croqui(6.0)
    for f, z in ((cq.INFERIOR, 0.0), (cq.SUPERIOR, 1.0)):
        c, _k = cq.desenhar(c, f, (0.0, z), (6.0, z))
    c, _k = cq.desenhar(c, cq.DIAGONAL, (6.0, 0.0), (0.0, 1.0))
    d, m = cq.criar_montante(c, (2.0, 1.0))
    assert m == "M1" and d.barras["D1"].pontas == (pytest.approx((0.0, 1.0)), pytest.approx((2.0, 0.0))) and d.barras["D2"].pontas == (pytest.approx((2.0, 1.0)), pytest.approx((6.0, 0.0)))
    x, _k = cq.desenhar(c, cq.DIAGONAL, (0.0, 0.0), (6.0, 1.0))                        # em X: as duas se partem
    assert sum(k[0] == "D" for k in cq.criar_montante(x, (3.0, 0.0))[0].barras) == 4
    presa = cq.travar(c, ["D1"], True)
    assert cq.criar_montante(presa, (2.0, 1.0))[0].barras["D1"] == presa.barras["D1"]
    canto = cq.Croqui(6.0)                                                             # banzos que se encontram no apoio: a parte do canto correria dentro do banzo
    for f, q in ((cq.INFERIOR, (6.0, 0.0)), (cq.SUPERIOR, (6.0, 1.2)), (cq.DIAGONAL, (6.0, 1.2))):
        canto = canto.com({**canto.barras, cq.chave_nova(canto.barras, f): cq.Barra((0.0, 0.0) if f != cq.DIAGONAL else (3.0, 0.0), q)})
    sem = cq.criar_montante(canto, (4.0, 0.0))[0]
    assert sem.barras["D1"].pontas == (pytest.approx((3.0, 0.0)), pytest.approx((4.0, 0.8))) and sem.barras["D2"].pontas == (pytest.approx((4.0, 0.0)), pytest.approx((6.0, 1.2)))
