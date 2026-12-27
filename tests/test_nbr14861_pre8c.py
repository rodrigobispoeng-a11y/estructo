"""PRE.8c: repartição transversal e apoio mínimo da NBR 14861:2022. Os valores esperados são contas à mão com os percentuais lidos nas
Figuras 25 a 27. A laje é a de `test_tabela_alveolar_pre8b`: vão de 4,85 m, cinco painéis de 1,20 m e
um de 0,70 m, da direita para a esquerda."""
import pytest

from estructo.lajes import paineis_alveolares as lpa
from estructo.modelo.elementos import CargaLinearLaje, CargaPontual
from estructo.normas import alveolares_14861 as na
from tests.test_tabela_alveolar_pre8b import VAO, com_tabela, no_recorte, tabela, verificada


# --- as curvas -----------------------------------------------------------------------------------------------------------
def test_leituras_somam_a_carga():
    """O centro soma o carregado e duas vezes cada vizinho. A Figura 25 no centro soma só 95,5 % no próprio desenho, em 14 m, e na
    lateral 96,1 %; as outras fecham com 2 %. O programa divide pela soma, o que aumenta a parte de cada painel."""
    for i in range(6):
        for centro, erro in ((na.LINEAR_CENTRO, 5), (na.PONTUAL_CENTRO, 2)):
            assert centro[0][i] + 2 * (centro[1][i] + centro[2][i]) == pytest.approx(100, abs=erro)
        for lateral in (na.LINEAR_LATERAL, na.PONTUAL_LATERAL):
            assert sum(c[i] for c in lateral) == pytest.approx(100, abs=4)


def test_pontual_no_centro():
    """Vão de 8 m, no meio: 23,3; 21,1; 17,2 % (Figura 26), que somam 99,9."""
    p = na.repartir(8.0, 5.0, 4.0, [1] * 6, [1] * 6)
    assert p[0] == [pytest.approx(0.233 / 0.999)]
    assert p[1] == p[2][:2] == [pytest.approx(0.211 / 0.999), pytest.approx(0.172 / 0.999)] and p[2][2:] == [0, 0]


def test_interpola_vao_lateral_e_apoio():
    # vão de 7 m, linear na lateral: média das leituras de 6 e de 8 m; somam 98,35
    p = na.repartir(7.0, 0.0, None, [], [1] * 4)
    assert p[0][0] == pytest.approx((39.9 + 32.4) / 2 / 98.35) and p[2][3] == pytest.approx((8.3 + 11.6) / 2 / 98.35)
    # a 1,5 m da lateral, metade de cada figura: (33,3 + 23,3)/2 = 28,3 no carregado; o vizinho da borda fica com 21,1/2 = 10,55
    p = na.repartir(8.0, 1.5, 4.0, [1], [1] * 4)
    soma = 28.3 + 10.55 + (25.5 + 21.1) / 2 + (17.6 + 17.2) / 2 + 12.8 / 2 + 9.5 / 2
    assert (p[0][0], p[1][0]) == (pytest.approx(28.3 / soma), pytest.approx(10.55 / soma))
    # l/x = 8/0,8 = 10: (10 − 2)/18 do caminho até 100 %
    p = na.repartir(8.0, 5.0, 0.8, [1, 1], [1, 1])
    assert p[0][0] == pytest.approx(0.233 / 0.999 + (1 - 0.233 / 0.999) * 8 / 18)
    assert na.repartir(8.0, 5.0, 0.4, [1, 1], [1, 1])[0] == [pytest.approx(1.0)] and na.repartir(8.0, 5.0, 0.0, [1], [])[0] == [pytest.approx(1.0)]


def test_a_soma_e_sempre_a_carga():
    for vao in (0.0, 2.0, 4.0, 9.3, 20.0):
        for d in (0.0, 1.0, 4.0):
            for x in (None, 0.0, vao / 5, vao / 2):
                for borda, dentro in (([], []), ([1], []), ([0.5], [1, 0.4]), ([1] * 9, [1] * 9)):
                    p = na.repartir(vao, d, x, borda, dentro)
                    assert sum(map(sum, p)) == pytest.approx(1.0) and min(v for lado in p for v in lado) >= 0
    assert na.repartir(5.0, 0.0, None)[0] == [pytest.approx(1.0)]                  # sozinho leva tudo


def test_vao_curto_nao_reparte_mais_que_o_de_4_metros():
    assert na.repartir(2.0, 5.0, None, [1, 1], [1, 1])[0][0] > na.repartir(4.0, 5.0, None, [1, 1], [1, 1])[0][0]
    assert na.repartir(30.0, 5.0, None, [1, 1], [1, 1]) == na.repartir(14.0, 5.0, None, [1, 1], [1, 1])


# --- o apoio -------------------------------------------------------------------------------------------------------------
def test_apoio_minimo():
    """42 kN em 1,20 m, C30, cobrimento de 30 mm e vão livre de 5 m: a1 = 42000/(0,5·1200·0,6·30/1,4) = 5,44 mm;
    √(30² + 15² + 2²) = 33,60 mm. Com a viga moldada no local, t2 = 20: √(900 + 400 + 4) = 36,11 mm."""
    assert na.apoio_minimo(42.0, 1.2, 30.0, 0.030, 5.0) == pytest.approx(0.03904, abs=1e-5)
    assert na.apoio_minimo(42.0, 1.2, 30.0, 0.030, 5.0, pre_moldado=False) == pytest.approx(0.04155, abs=1e-5)


def test_apoio_da_laje():
    """Terceiro painel: (peso próprio + 4) × 1,20 × 4,85/2 × 1,4 na ponta. Sem o mínimo do fabricante vale a metade da altura."""
    from estructo.modelo import pre_moldado as pm
    from tests.test_laje_alveolar_pre8 import area_da_secao_na_mao
    _p, e, pav = com_tabela("pesada")
    v = verificada(e, pav).paineis[2]
    vd = 1.4 * (25 * (area_da_secao_na_mao() / 1.2 + 0.05) + 4) * 1.2 * VAO / 2
    c = pm.cobrimento_da_peca(e, "viga") / 1000
    assert v.apoio_norma == pytest.approx(vd / (0.5 * 1.2 * 0.6 * 40e3 / 1.4) + (c ** 2 + 0.015 ** 2 + (4.7 / 2500) ** 2) ** 0.5)
    assert (v.apoio_minimo, v.apoio_de) == (0.08, "fabricante") and not v.apoio_curto
    antes = v.apoio_norma
    for viga in pav.vigas:                                           # moldadas no local: t2 = 20 mm e o fck e o cobrimento do edifício
        viga.moldada_no_local = True
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    c = max(c, cobrimento_do_pilar(e, pav.vigas[0]))
    fck = min(40, e.fck_do_pavimento(pav))
    v = verificada(e, pav).paineis[2]
    assert v.apoio_norma == pytest.approx(vd / (0.5 * 1.2 * 0.6 * fck * 1000 / 1.4) + (c ** 2 + 0.02 ** 2 + (4.7 / 2500) ** 2) ** 0.5) and v.apoio_norma > antes
    _p, e, pav = com_tabela("pesada", tabela(apoio_minimo=0.0))
    v = verificada(e, pav).paineis[2]
    assert v.apoio_minimo == pytest.approx(0.10) and "nota" in v.apoio_de and not v.apoio_curto
    _p, e, pav = com_tabela("pesada", tabela(apoio_minimo=0.01))
    v = verificada(e, pav).paineis[2]
    assert v.apoio_minimo == v.apoio_norma and v.apoio_de.endswith("7.9.2")


# --- na laje -------------------------------------------------------------------------------------------------------------
def pontual(x, y, kn):
    return lambda pav: setattr(pav, "cargas_pontuais", [CargaPontual("C1", pontos=[(x, y)], permanente=[0.0, 0.0, kn, 0.0, 0.0])])


def limites(e, pav):
    return [(min(x for x, _ in q.contorno), max(x for x, _ in q.contorno)) for q in pav.lajes[0].nervura.paineis]


def test_carga_no_centro_da_laje():
    """20 kN no meio do vão e do terceiro painel, a 3,00 m da lateral: só a Figura 26, no vão de 4,85 m (0,425 entre 4 e 6 m)."""
    _p, e, pav = com_tabela("pesada")
    xs = limites(e, pav)
    x = sum(xs[2]) / 2
    _p, e, pav = com_tabela("pesada", antes=pontual(x, 2.5, 20.0))
    v = verificada(e, pav).paineis
    d = abs(x - xs[0][1])                                            # os painéis vão da direita para a esquerda
    w, t = d / 3, 0.425
    assert w == pytest.approx(1.0)                                   # 2,5 painéis de 1,20
    centro = [a + t * (b - a) for a, b in ((31.0, 26.1), (22.4, 21.7), (12.4, 15.1))]
    soma = centro[0] + 2 * (centro[1] + centro[2])
    esperado = [centro[2], centro[1], centro[0], centro[1], centro[2]]
    for k in range(1, 5):                                            # 2P/l por metro de largura
        assert v[k].sobrecarga == pytest.approx(4 + 2 * 20 * esperado[k] / soma / VAO / 1.2, rel=1e-3)
        assert v[k].concentradas == pytest.approx(v[k].sobrecarga - 4)
    assert v[5].sobrecarga == pytest.approx(no_recorte(4.0, 0.70, 0.64))
    assert v[0].sobrecarga == pytest.approx(no_recorte(4 + 2 * 20 * esperado[0] / soma / VAO / 1.2, 1.20, 1.14), rel=1e-3)


def test_a_reparticao_vai_do_carregado_para_fora():
    """Terceiro e quarto painéis carregados: a parte de cada um cai com a distância a ele, dos dois lados."""
    for k in (2, 3):
        _p, e, pav = com_tabela("pesada")
        x = sum(limites(e, pav)[k]) / 2
        _p, e, pav = com_tabela("pesada", antes=pontual(x, 2.5, 20.0))
        kn = [sum(f for _s, f in p.forcas) for p in _paineis(e, pav)]
        assert kn[:k + 1] == sorted(kn[:k + 1]) and kn[k:] == sorted(kn[k:], reverse=True)


def test_tres_paineis_ate_a_lateral_mais_proxima():
    """Painéis de 0,95 m, sete na laje: a carga no quarto tem três painéis de cada lado; os da ponta não recebem."""
    from estructo.modelo import alveolares as al
    from estructo.modelo import comandos as cm
    from tests.test_laje_alveolar_pre8 import FIXA, edificio_com_laje
    projeto, e, pav = edificio_com_laje()
    estreita = al.secao_por_medidas("Teste 20", 0.95, 0.20, 4, 0.15, 0.14)
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], estreita, 0.05, criterios=FIXA, tabela=tabela(), armacao="pesada"))
    x = sum(limites(e, pav)[3]) / 2
    pontual(x, 2.5, 20.0)(pav)
    kn = [sum(f for _s, f in p.forcas) for p in _paineis(e, pav)]
    assert len(kn) >= 7
    assert kn[0] == 0 and kn[1] == pytest.approx(kn[5]) and kn[2] == pytest.approx(kn[4]) and kn[3] > kn[2] > kn[1] > 0 and not any(kn[6:])


def test_carga_perto_do_apoio_fica_no_painel():
    """A 0,1 m da face: x = 0,175 m do apoio teórico, l/x = 27,7 > 20."""
    _p, e, pav = com_tabela("pesada")
    x = sum(limites(e, pav)[2]) / 2
    _p, e, pav = com_tabela("pesada", antes=pontual(x, 0.25, 20.0))
    v = verificada(e, pav).paineis
    assert v[2].concentradas == pytest.approx(2 * 20 * (1 - 0.175 / VAO) / VAO / 1.2, rel=1e-3)
    assert [p.concentradas for p in v[:2] + v[3:]] == [0.0] * 5


def test_mais_de_100_kn_nao_reparte():
    _p, e, pav = com_tabela("pesada")
    x = sum(limites(e, pav)[2]) / 2
    _p, e, pav = com_tabela("pesada", antes=pontual(x, 2.5, 101.0))
    v = verificada(e, pav).paineis
    assert v[2].concentradas == pytest.approx(2 * 101 / VAO / 1.2) and "101 kN" in v[2].sem_repartir and not v[3].concentradas


def test_a_carga_inteira_chega_aos_paineis():
    """Paredes em qualquer posição: a soma do que os painéis recebem é a carga que cai fora das vigas."""
    for pontos, kn in (([(1.0, 1.0), (6.0, 4.0)], None), ([(4.45, 0.15), (4.45, 4.85)], 9.4), ([(0.15, 2.5), (6.85, 2.5)], 13.4)):
        _p, e, pav = com_tabela("pesada", antes=lambda pav: pav.lajes[0].cargas_lineares.append(CargaLinearLaje(pontos, valor=2.0)))
        kn = kn or 2 * (5 ** 2 + 3 ** 2) ** 0.5
        recebido = sum(f for x in _paineis(e, pav) for _s, f in x.forcas)
        assert recebido == pytest.approx(kn, rel=2e-3) if pontos[0][1] != 2.5 else kn <= recebido <= 1.08 * kn


def paredes(*linhas):
    return lambda pav: pav.lajes[0].cargas_lineares.extend(CargaLinearLaje(list(p), valor=2.0) for p in linhas)


@pytest.mark.parametrize("x", [4.43, 4.44, 4.449, 4.45, 4.46, 4.461])
def test_parede_a_um_centimetro_da_junta(x):
    _p, e, pav = com_tabela("pesada", antes=paredes([(x, 0.15), (x, 4.85)]))
    assert sum(f for p in _paineis(e, pav) for _s, f in p.forcas) == pytest.approx(9.4, rel=2e-3)


def test_mais_de_100_kn_na_junta():
    """150 kN na junta: 75 para cada painel, sem repartir; duas paredes de 120 kN na junta também."""
    _p, e, pav = com_tabela("pesada", antes=pontual(4.45, 2.5, 150.0))
    v = verificada(e, pav).paineis
    assert [round(p.concentradas * 1.2 * VAO / 2, 3) for p in v[:5]] == [0, 75, 75, 0, 0] and "150 kN" in v[1].sem_repartir
    _p, e, pav = com_tabela("pesada", antes=lambda pav: pav.lajes[0].cargas_lineares.append(CargaLinearLaje([(4.45, 1.0), (4.45, 2.0)], valor=120.0)))
    assert "120 kN" in verificada(e, pav).paineis[2].sem_repartir


def test_parede_atravessada_em_trechos():
    _p, e, pav = com_tabela("pesada", antes=paredes([(0.15, 2.5), (2.0, 2.5)], [(2.0, 2.5), (5.0, 2.5)], [(5.0, 2.5), (6.85, 2.5)]))
    kn = [sum(f for _s, f in p.forcas) for p in _paineis(e, pav)]
    assert kn[0] >= 2.4 - 1e-3 and kn[5] >= 1.4 - 1e-3 and min(kn[1:5]) >= 2.38


def test_painel_com_momento_nao_ajuda():
    from estructo.modelo.elementos import CargaPontual as C

    def antes(pav):
        pav.cargas_pontuais = [C("C1", pontos=[(3.85, 2.5)], permanente=[0.0, 0.0, 20.0, 0.0, 0.0]),
                               C("C2", pontos=[(5.05, 2.5)], permanente=[0.0, 0.0, 1.0, 2.0, 0.0])]
    _p, e, pav = com_tabela("pesada", antes=antes)
    v = verificada(e, pav).paineis
    assert "momento" in v[1].motivo and not v[0].concentradas
    assert sum(p.concentradas * 1.2 for p in v[2:5]) + v[5].concentradas * 0.7 == pytest.approx(2 * 20 / VAO, rel=1e-3)


def _paineis(e, pav):
    guardados = []
    original = lpa._carregar

    def espia(paineis, *resto):
        original(paineis, *resto)
        guardados.extend(paineis)
    lpa._carregar = espia
    try:
        verificada(e, pav)
    finally:
        lpa._carregar = original
    return guardados


def test_abertura_corta_a_reparticao():
    """O terceiro painel partido pela abertura: a carga no primeiro não passa para o quarto."""
    from estructo.modelo.elementos import Abertura
    _p, e, pav = com_tabela("pesada")
    xs = limites(e, pav)

    def antes(pav):
        pav.aberturas = [Abertura("A1", laje_id=pav.lajes[0].id, contorno=[(xs[2][0], 2.0), (xs[2][1], 2.0), (xs[2][1], 3.0), (xs[2][0], 3.0)])]
        pontual(sum(xs[0]) / 2, 2.5, 20.0)(pav)
    _p, e, pav = com_tabela("pesada", antes=antes)
    com_carga = [x.concentradas > 0 for x in verificada(e, pav).paineis]
    assert com_carga[0] and sum(com_carga) == 1                      # o segundo está ao lado da ponta solta: não verificado, não ajuda


# --- resultados ----------------------------------------------------------------------------------------------------------
def test_memoria_prancha_e_aviso():
    from estructo import memoria as me
    from estructo.aplicacoes import painel_alveolar_desenho as pad
    from estructo.lajes import memoria, memoria_memorial
    from estructo.lajes import processamento as lpr
    from estructo.modelo import pecas_alveolares as pal
    projeto, e, pav = com_tabela("pesada", antes=pontual(3.8, 2.5, 10.0))
    res, = lpr.processar_pavimento(projeto, e, pav.id).lajes.values()
    linhas = " ".join(x for item in memoria.memoria_laje(res) for x in item.linhas)
    assert "8.5.2" in linhas and "7.9.2" in linhas and "punção" in linhas
    avisos = [b.texto for s in memoria_memorial.memoria_da_laje(res).secoes for b in s.blocos if isinstance(b, me.Aviso)]
    assert len(avisos) == 1 and "punção" in avisos[0]
    assert any("conferir com o fabricante a punção" in x for p in pal.posicoes(e) for x in pad._da_tabela(p))
    projeto, e, pav = com_tabela("pesada", tabela(apoio_minimo=0.0))
    laje = pav.lajes[0]
    v = verificada(e, pav).paineis[2]
    v.apoio = 0.06
    assert "recomendado de 10,0 cm (NBR 14861:2022, 7.9.2, nota)" in pal.texto_do_apoio(v) and laje.nervura
    projeto, e, pav = com_tabela("pesada")
    assert not any("punção" in x for p in pal.posicoes(e) for x in pad._da_tabela(p))
