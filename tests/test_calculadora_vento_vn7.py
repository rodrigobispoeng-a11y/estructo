"""VN.7: o que o Notus tem e a calculadora não tinha. Oráculos: conta manual com a NBR 6123:2023 e valores lidos na tela do Notus em 26/12/2026."""
from dataclasses import replace

import pytest

from estructo.cargas import calculadora_vento as cv
from estructo.normas import municipios as mu
from estructo.normas.isopletas import ler_mapa


def caso(d, nome):
    return next(i for i in cv.calcular(d).incidencias if i.nome == nome)


def forca(i, nome):
    return next(f.valor for f in i.forcas if f.nome == nome)


# --- comparação com o Notus --------------------------------------------------------------------------------------------
def test_duas_aguas_como_o_notus():
    # 40 × 20 × 6 m, 10°, V0 40, categoria II: S2 0,9787 e 0,9579; q 939,5 e 900,0 N/m²; pórtico interno 4,645 kN/m, a cada 5 m
    d = cv.DadosVento()
    frente, lado = caso(d, "Vento a 0°").velocidade, caso(d, "Vento a 90°").velocidade
    assert (frente.s2, lado.s2) == (pytest.approx(0.9787, abs=1e-4), pytest.approx(0.9579, abs=1e-4))
    assert (frente.q, lado.q) == (pytest.approx(0.9395, abs=2e-4), pytest.approx(0.9000, abs=2e-4))


def test_uma_agua_como_o_notus():
    # 40 × 20 × 6 m, 12°: S2 1,0021 e 0,9822; 90°: −0,96 e −0,5; 0°: −1,0, −0,5 e −0,2; 45° pelo lado alto: −1,0 e −0,76; bordas −2,0 e −1,92
    d = cv.DadosVento(tipo=cv.UMA_AGUA, inclinacao=12.0)
    r = cv.calcular(d)
    assert [z.ce for z in caso(d, "Vento a 90°").zonas if z.face == cv.TELHADO] == [pytest.approx(-0.96), pytest.approx(-0.5)]
    assert [z.ce for z in caso(d, "Vento a 0°").zonas if z.face == cv.TELHADO] == [pytest.approx(-1.0), pytest.approx(-0.5), pytest.approx(-0.2)]
    obliquo = caso(d, "Vento a 45°, pelo lado alto")
    assert [z.ce for z in obliquo.zonas] == [pytest.approx(-1.0), pytest.approx(-0.76)]
    assert (caso(d, "Vento a 0°").velocidade.s2, caso(d, "Vento a 90°").velocidade.s2) == (pytest.approx(1.0021, abs=1e-4), pytest.approx(0.9822, abs=1e-4))
    assert {l.cpe for l in r.locais if "oitões" in l.nome} == {-2.0} and pytest.approx(-1.92) in [l.cpe for l in r.locais]
    # 45°: o maior q das vizinhas (classe A) e os cpi das duas; arrancamento (1,0 + 0,76)·400 m²·q
    assert obliquo.velocidade.s2 == pytest.approx(1.0021, abs=1e-4) and obliquo.cpis == (0.0, -0.3)
    assert obliquo.forcas[0].valor == pytest.approx(1.76 * 400 * obliquo.velocidade.q)


def test_uma_agua_a_45_graus_e_simetrica():
    # espelhar o galpão (abertura da frente para os fundos) não muda o maior arrancamento: (1,0 + 0,8 + 0,76 + 0,8)·400·q
    d = cv.DadosVento(tipo=cv.UMA_AGUA, inclinacao=12.0, aberturas=cv.DOMINANTE, face_dominante=cv.FRENTE, posicao_abertura=10.0, proporcao=6.0)
    maior = [max(i.forcas[0].valor for i in cv.calcular(replace(d, face_dominante=f)).incidencias if i.angulo in (45, 135, 225, 315)) for f in (cv.FRENTE, cv.FUNDOS)]
    q = caso(d, "Vento a 45°, pelo lado alto").velocidade.q
    assert maior[0] == pytest.approx(maior[1]) == pytest.approx((1.8 + 1.56) * 400 * q)


def test_marquise_como_o_notus():
    # inclinação de 50 %: contra o edifício, −0,069 e −0,806 com cpi +0,8; por cima do edifício, −0,637 e −0,5 com cpi −0,3
    d = cv.DadosVento(tipo=cv.MARQUISE, comprimento=10.0, largura=2.0, altura=3.0, inclinacao=26.565, altura_edificio=9.0)
    contra, por_cima = caso(d, "Vento a 270°, edifício a sotavento"), caso(d, "Vento a 90°, edifício a barlavento")
    assert [z.ce for z in contra.zonas] == [pytest.approx(-0.069 - 0.8, abs=1e-3), pytest.approx(-0.806 - 0.8, abs=1e-3)]
    assert [z.ce for z in por_cima.zonas] == [pytest.approx(-0.637 + 0.3, abs=1e-3), pytest.approx(-0.5 + 0.3, abs=1e-3)]


# --- marquise e cobertura isolada --------------------------------------------------------------------------------------
def test_marquise_usa_a_velocidade_do_topo_do_edificio_e_tem_carga_para_baixo():
    d = cv.DadosVento(tipo=cv.MARQUISE, comprimento=10.0, largura=2.0, altura=3.0, inclinacao=5.0, altura_edificio=10.0)
    r = cv.calcular(d)
    # z = 10 m, categoria II, classe A: S2 = 1; q = 0,613·40² = 980,8 N/m²
    assert {round(i.velocidade.q, 4) for i in r.incidencias} == {0.9808}
    assert max(forca(i, "Resultante vertical") for i in r.incidencias if i.zonas) > 0
    assert not any(f"{a}°, edifício a {o}" in i.nome for i in r.incidencias for a, o in ((90, "sotavento"), (270, "barlavento")))
    # a água que cai para o edifício troca os lados
    invertida = cv.calcular(replace(d, queda_para_o_edificio=True)).incidencias
    assert any(i.nome == "Vento a 90°, edifício a sotavento" for i in invertida)
    with pytest.raises(ValueError, match="acima do topo"):
        cv.calcular(replace(d, altura_edificio=3.0))


def test_isolada_baixa_so_calcula_com_obstrucao():
    d = cv.DadosVento(tipo=cv.ISOLADA_DUAS, comprimento=40.0, largura=20.0, altura=6.0)
    with pytest.raises(cv.ForaDaTabela, match="obstrução"):
        cv.calcular(d)
    r = cv.calcular(replace(d, obstrucao=True))
    # mesmo telhado do galpão de duas águas de 10° (h/b = 0,3): −1,2 e −0,4; menos 0,8 e mais 0,3
    por_nome = {i.nome: [z.ce for z in i.zonas] for i in r.incidencias}
    assert por_nome["Vento a 90°, obstrução a sotavento"] == [pytest.approx(-2.0), pytest.approx(-1.2)]
    assert por_nome["Vento a 90°, obstrução a barlavento"] == [pytest.approx(-0.9), pytest.approx(-0.1)]
    assert not any("carregamento" in n for n in por_nome) and any("7.2.1" in a for a in r.avisos)
    # com altura livre, os dois grupos de casos
    alta = cv.calcular(replace(d, altura=10.0, obstrucao=True))
    assert {"carregamento" in i.nome for i in alta.incidencias} == {True, False}


def test_isolada_com_obstrucao_usa_a_classe_da_fachada():
    # 60 × 10 m: a 0° a fachada tem 10 m (classe A); a 90°, 60 m (classe C)
    d = cv.DadosVento(tipo=cv.ISOLADA_UMA, comprimento=60.0, largura=10.0, altura=6.0, obstrucao=True, aba=0.5)
    ao_longo = caso(d, "Vento a 0°, obstrução a sotavento")
    assert ao_longo.velocidade == caso(d, "Vento a 0°, atrito").velocidade and ao_longo.velocidade.classe == "A"
    assert caso(d, "Vento a 90°, obstrução a sotavento").velocidade.classe == "C"
    # faixas de 5 m (−1,0), 25 m (−0,5) e 30 m (−0,2 além de a/2), todas com mais 0,8, em 10 m de largura
    assert forca(ao_longo, "Resultante vertical") == pytest.approx(-10 * (5 * 1.8 + 25 * 1.3 + 30 * 1.0) * ao_longo.velocidade.q)


def test_abas_da_cobertura_isolada():
    d = cv.DadosVento(tipo=cv.ISOLADA_DUAS, comprimento=20.0, largura=10.0, altura=6.0, aba=0.5)
    i = caso(d, "Vento a 90°, carregamento 1")
    q = i.velocidade.q
    # 1,3·q·(20·0,5), 0,8·q·(20·0,5) e 0,05·q·(2·10·0,5)
    assert [f.valor / q for f in i.forcas[-3:]] == [pytest.approx(13.0), pytest.approx(8.0), pytest.approx(0.5)]
    ao_longo = caso(d, "Vento a 0°, atrito")
    assert [f.valor / ao_longo.velocidade.q for f in ao_longo.forcas[-3:]] == [pytest.approx(6.5), pytest.approx(4.0), pytest.approx(1.0)]
    assert q > caso(replace(d, aba=0.0), "Vento a 90°, carregamento 1").velocidade.q


# --- S3, arquivo e município -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("anos, pm, s3", [(2, 0.10, 0.86), (10, 0.50, 0.82), (25, 0.63, 0.90), (50, 0.63, 1.00), (50, 0.10, 1.42), (100, 0.90, 0.98), (200, 0.20, 1.57)])
def test_s3_pela_vida_util(anos, pm, s3):
    assert cv.s3_da_vida(anos, pm) == pytest.approx(s3, abs=0.012)          # Tabela B.1, impressa com duas casas


def test_s3_pela_vida_util_nao_fica_abaixo_do_grupo():
    d = cv.DadosVento(s3=1.0, s3_por_vida=True, vida_util=10.0, probabilidade=0.63)
    assert d.fator_s3 == 1.0
    assert replace(d, vida_util=100.0).fator_s3 == pytest.approx(1.11, abs=0.01)
    assert cv.velocidade(replace(d, vida_util=100.0), 20.0).s3 == replace(d, vida_util=100.0).fator_s3
    with pytest.raises(ValueError, match="probabilidade"):
        cv.calcular(replace(d, probabilidade=1.0))


def test_grava_e_le_o_calculo():
    d = cv.DadosVento(nome="Galpão São João", tipo=cv.MARQUISE, largura=2.5, obstrucao=True, areas={**cv.DadosVento().areas, cv.FRENTE: 3.5})
    assert cv.de_texto(cv.para_texto(d)) == d
    assert cv.de_texto('{"formato": "estructo-vento", "dados": {"v0": 45}}') == cv.DadosVento(v0=45.0)
    for ruim in ("", "[]", '{"formato": "outro", "dados": {}}', '{"formato": "estructo-vento", "dados": {"tipo": "torre"}}',
                 '{"formato": "estructo-vento", "dados": {"altura": "alta"}}', '{"formato": "estructo-vento", "dados": {"obstrucao": "false"}}',
                 *('{"formato": "estructo-vento", "dados": {%s}}' % x for x in ('"tramos": 1e999', '"altura": NaN', f'"altura": 1{"0" * 400}')),
                 "[" * 100000):
        with pytest.raises(ValueError, match="não é da calculadora"):
            cv.de_texto(ruim)


def test_municipio_no_mapa_de_isopletas():
    assert str(mu.procurar("cuiaba")[0]) == "Cuiabá, MT"
    assert str(mu.procurar("SAO JOSE DO RIO PRETO")[0]) == "São José do Rio Preto, SP" and mu.procurar("  ") == []
    mapa = ler_mapa()

    def v0(texto):
        return mu.sugerir(mapa, mu.procurar(texto)[0])[1]
    # pela figura da norma: Salvador na região de 30 m/s, São Paulo entre 35 e 40, Florianópolis e Porto Alegre entre 40 e 45, Foz entre 45 e 50
    assert [v0(n).v0 for n in ("Salvador, BA", "São Paulo, SP", "Florianópolis, SC", "Porto Alegre, RS", "Foz do Iguaçu, PR")] == [30.0, 40.0, 45.0, 45.0, 50.0]
    sem = [m for _n, m in mu.municipios() if mu.posicao(mapa, m) is None]
    assert len(mu.municipios()) == 5571 and len(sem) == 1 and sem[0].longitude > -33.0          # só a ilha oceânica


# --- platibanda no galpão ----------------------------------------------------------------------------------------------
def test_platibanda_no_galpao():
    # 40 × 20 × 6 m, 10°, platibanda de 1 m: h = 7 m; a cumeeira, 6 + 10·tg 10° = 7,763 m, passa 0,763 m dela
    sem = cv.DadosVento()
    d = replace(sem, platibanda=1.0)
    assert d.altura_h == 7.0 and d.altura_total == sem.altura_total == pytest.approx(7.763, abs=1e-3)
    # oitão: 20·7 + o triângulo de base 20·0,763/1,763 e altura 0,763
    assert cv.area_do_oitao(d) == pytest.approx(140 + 20 * 0.7633 / 1.7633 * 0.7633 / 2, abs=0.01)
    i = caso(d, "Vento a 90°")
    q = i.velocidade.q
    # barlavento: 0,7 da parede por fora e 1,2 do telhado por dentro; sotavento: 0,7 por dentro e 0,5 por fora
    assert forca(i, "Platibanda de barlavento") == pytest.approx(1.9 * q) and forca(i, "Platibanda de sotavento") == pytest.approx(1.2 * q)
    assert not any("Platibanda" in f.nome for f in caso(sem, "Vento a 90°").forcas)
    # nas fixações, a sucção local de −1,4 junto aos oitões: 0,7 + 1,4
    assert [l.cpe for l in cv.calcular(d).locais if l.nome.startswith("Platibanda")] == [pytest.approx(2.1)]


def test_platibanda_que_esconde_o_telhado_muda_h():
    # platibanda de 5 m: h = topo = 11 m, h/b = 0,55. Tabela 7, 10°, 0,5 < h/b ≤ 1,5: −1,1 na água de barlavento, no lugar de −1,2
    d = cv.DadosVento(platibanda=5.0)
    assert d.altura_total == 11.0 and cv.area_do_oitao(d) == pytest.approx(220.0)
    i = caso(d, "Vento a 90°")
    assert i.velocidade.z == 11.0
    assert [z.ce for z in i.zonas if z.face == cv.TELHADO] == [-1.1, -0.6]
    # a mesma pressão e os mesmos coeficientes de um galpão de 11 m de beiral
    assert [z.ce for z in i.zonas] == [z.ce for z in caso(cv.DadosVento(altura=11.0), "Vento a 90°").zonas]


def test_platibanda_na_uma_agua():
    d = cv.DadosVento(tipo=cv.UMA_AGUA, platibanda=1.0)
    assert d.altura_total == pytest.approx(6 + 20 * 0.17633, abs=1e-3)              # o lado alto passa da platibanda
    assert {f"Platibanda de {x}" for x in ("barlavento", "sotavento")} <= {f.nome for f in caso(d, "Vento a 0°").forcas}
    # lado alto a 9,527 m: a platibanda de 1 m não aparece nele; a de 4 m passa 0,473 m. 0,7 + 1,0 = 1,7
    assert not any(f.nome == "Platibanda de barlavento" for f in caso(d, "Vento a 90°").forcas)
    assert forca(caso(d, "Vento a 270°"), "Platibanda de barlavento") > 0 and not any("sotavento" in f.nome for f in caso(d, "Vento a 270°").forcas)
    alta = caso(replace(d, platibanda=4.0), "Vento a 90°")
    assert forca(alta, "Platibanda de barlavento") == pytest.approx(1.7 * 0.4735 * alta.velocidade.q, abs=1e-3)
    assert replace(d, platibanda=4.0).altura_total == 10.0
    with pytest.raises(ValueError, match="platibanda"):
        cv.calcular(replace(d, platibanda=-1.0))
