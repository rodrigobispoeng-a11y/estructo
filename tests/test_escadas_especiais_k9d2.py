"""K.9d2 (D-2723, D-2724): a helicoidal contra a tabela de Reynolds e Steedman e o que a tela das escadas especiais mostra.

Oráculo da helicoidal: tabela 177 de Reynolds e Steedman, «Reinforced Concrete Designer's Handbook» (dos ábacos de
Santathadaporn e Cusens, 1966), pelos coeficientes lidos em dois exemplos publicados: structville.com, «Design of Helical
Staircase» (β = 180°, φ = 25°, b/h = 10) e structurescentre.com, «Structural Design of Helicoidal Staircases» (β = 360°,
φ = 20°, b/h = 6, R1/R2 = 1,05). No meio da escada, M0 = k1·n·R2² (vertical) e H = k2·n·R2 (radial), com n por metro da
linha da carga, de raio R1 = R2 + b²/(12·R2); a carga total é n·R1·β, e por isso n = w·b·R2/R1. A tabela usa G = 0,4·E e
metade da rigidez à torção de Saint-Venant. Os coeficientes são lidos com duas casas num ábaco: k1 vale ± 0,02.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import vista as vi


def _k1_k2(r1_r2, b_h, phi, beta, g_e=0.4, fracao_j=0.5, n=4000):
    """Método das forças com as duas incógnitas do meio (simetria), R2 = n = 1: anula os deslocamentos de M0 e H pela
    energia de torção e de flexão nos dois planos. Solução independente das cascas e da `_viga_helicoidal` do K.9d1."""
    p, meio = math.radians(phi), math.radians(beta) / 2
    j = b_h / 3 * (1 - 0.63 / b_h * (1 - 1 / b_h ** 4 / 12)) * fracao_j                # h = 1
    th = (np.arange(n) + 0.5) / n * meio
    s, c, sp, cp, tp = np.sin(th), np.cos(th), math.sin(p), math.cos(p), math.tan(p)
    zero = np.zeros(n)
    # colunas: M0, H e a carga
    plano = np.array([s * sp, -th * tp * c * sp - s * cp, sp * r1_r2 * (r1_r2 * s - th)])
    vertical = np.array([c, th * tp * s, zero - r1_r2 ** 2 * (1 - c)])
    torcao = np.array([s * cp, -th * c * tp * cp + s * sp, (r1_r2 ** 2 * s - r1_r2 * th) * cp])
    a = sum(f * (v @ v.T) for v, f in ((plano, 12 / b_h ** 3), (vertical, 12 / b_h), (torcao, 1 / (g_e * j))))
    return np.linalg.solve(a[:2, :2], -a[:2, 2])


@pytest.mark.parametrize("r1_r2, b_h, phi, beta, k1, k2", [
    (1.0, 10, 25, 180, -0.02, 1.21), (1.1, 10, 25, 180, -0.09, 1.45), (1.05, 6, 20, 360, -0.48, 2.45)])
def test_metodo_das_forcas_reproduz_a_tabela(r1_r2, b_h, phi, beta, k1, k2):
    a, b = _k1_k2(r1_r2, b_h, phi, beta)
    assert a == pytest.approx(k1, abs=0.02)
    assert b == pytest.approx(k2, rel=0.015)


def test_cascas_contra_a_tabela_no_exemplo_de_180_graus():
    """R2 = 1,75 m, b = 1,50 m, h = 15 cm: R1/R2 = 1,061, k1 = −0,062 e k2 = 1,354 pela interpolação do exemplo."""
    b, r2, w = 1.5, 1.75, 13.71
    piso = r2 * math.pi / 20
    e = an.EscadaEspecial("Helicoidal", b, 0.15, piso, piso * math.tan(math.radians(25)), 20, raio=r2, acidental=w)
    m, r = an.analisar(e)
    n = w * b / (1 + b * b / (12 * r2 * r2))
    lance = dict(vi.esforcos_dos_lances(m, r["Q"]))["Lance"]
    assert lance["v_lat"][1] == pytest.approx(1.354 * n * r2, rel=0.015)
    assert lance["m"][1] == pytest.approx(-0.062 * n * r2 ** 2, abs=0.02 * n * r2 ** 2)


@pytest.fixture(scope="module")
def helicoidal():
    return an.analisar(an.EscadaEspecial("Helicoidal", 1.2, 0.18, 0.28, 0.17, 18, raio=2.0))


@pytest.fixture(scope="module")
def em_l():
    return an.analisar(an.EscadaEspecial("Em L", 1.2, 0.15, 0.28, 0.17, 6, 6), tamanho=0.2)


def test_secao_do_topo_em_equilibrio_com_a_reacao(helicoidal):
    """A seção do fim do lance (i = número de filas) dá os mesmos módulos da reação do topo; as do pé e do topo são
    simétricas na helicoidal."""
    m, r = helicoidal
    f, mo = r["Q"].reacoes["topo"]
    s = an.esforcos_na_secao(m, r["Q"], "Lance", len(m.faixas[0]))
    assert math.hypot(s["n"], s["v"], s["v_lat"]) == pytest.approx(np.linalg.norm(f), rel=1e-9)
    assert math.hypot(s["m"], s["m_lat"], s["t"]) == pytest.approx(np.linalg.norm(mo), rel=1e-9)
    pe = an.esforcos_na_secao(m, r["Q"], "Lance", 0)
    assert [s["n"], s["v_lat"], s["m"], s["t"]] == pytest.approx([-pe["n"], pe["v_lat"], pe["m"], -pe["t"]], rel=1e-6)
    with pytest.raises(IndexError):
        an.esforcos_na_secao(m, r["Q"], "Lance", len(m.faixas[0]) + 1)


def test_esforcos_da_viga_biapoiada():
    """q·b·L²/8 > 0 no meio (traciona embaixo) e metade da carga vertical em cada ponta, com o sinal das seções da laje:
    no pé, a parte de cima empurra para baixo a de baixo (v < 0)."""
    e = an.EscadaEspecial("Viga central", 1.2, 0.12, 0.28, 0.17, 16, viga_b=0.3, viga_h=0.4, apoio_pe="Apoiado",
                          apoio_topo="Apoiado")
    m, r = an.analisar(e)
    v = vi.esforcos_da_viga(m, r["Q"])
    vao, cos = 16 * 0.28, 0.28 / math.hypot(0.28, 0.17)
    assert max(s["m"] for s in v) == pytest.approx(3 * 1.2 * vao ** 2 / 8, rel=5e-3)
    assert v[0]["v"] == pytest.approx(-3 * 1.2 * vao / 2 * cos, rel=1e-6) and v[-1]["v"] == pytest.approx(-v[0]["v"])
    assert v[0]["n"] < 0 < v[-1]["n"]


@pytest.mark.parametrize("tipo, vao", [("Balanço", 1.2), ("Viga central", 0.45)])
def test_momento_na_raiz_do_degrau_a_mao(tipo, vao):
    """Balanço l com g = 0,12·25 + 1 = 4 e q = 3 kN/m²: M = −p·l²/2 e Q = p·l na face da viga. Com 2,5 kN na ponta de um
    degrau de 28 cm: −(1,4·4·l²/2 + 1,4·2,5·l/0,28)."""
    e = an.EscadaEspecial(tipo, 1.2, 0.12, 0.28, 0.17, 6, viga_b=0.3, viga_h=0.4)
    m, casos = an.analisar(e)
    assert an.esforcos_na_raiz(m, an.combinar(casos, {"G": 1.4, "Q": 1.4})) == pytest.approx(
        (-1.4 * 7 * vao ** 2 / 2, 1.4 * 7 * vao), rel=1e-6)
    assert vi.raiz_com_carga_na_ponta(e, m, casos, 1.4, 1.4) == pytest.approx(
        (-1.4 * (4 * vao ** 2 / 2 + 2.5 * vao / 0.28), 1.4 * (4 * vao + 2.5 / 0.28)), rel=1e-6)


def test_acidental_de_um_lado_torce_a_viga():
    """Meia largura carregada: carga q·b/2·L e momento em torno do eixo da viga q·(b/2)²/2·L, em equilíbrio com os apoios."""
    e = an.EscadaEspecial("Viga central", 1.2, 0.12, 0.28, 0.17, 10, viga_b=0.3, viga_h=0.4)
    m, casos = an.analisar(e)
    r, vao = casos["Q1"], 10 * 0.28
    assert r.carga == pytest.approx(3 * 0.6 * vao)
    # em relação ao pé: os momentos dos apoios e as reações laterais, que têm braço na altura
    z = m.nos[m.topo[0]][2] - m.nos[m.pe[0]][2]
    mx = sum(r.reacoes[k][1][0] for k in ("pe", "topo")) - z * r.reacoes["topo"][0][1]
    assert mx == pytest.approx(3 * 0.6 ** 2 / 2 * vao, rel=1e-6)
    t = [s["t"] for s in vi.esforcos_da_viga(m, r)]
    assert t[0] * t[-1] < 0 and max(map(abs, t)) > 0.5
    assert max(abs(s["t"]) for s in vi.esforcos_da_viga(m, casos["Q"])) < 1e-6
    assert set(an.analisar(an.EscadaEspecial("Balanço", 1.2, 0.12, 0.28, 0.17, 4, viga_b=0.2, viga_h=0.4))[1]) == {"G", "Q"}


def test_esforcos_laterais_da_viga_a_mao():
    """Balanço apoiado, ELU: momento em torno de x no apoio R = 1,4·7·1,2·(1,2 + 0,2)/2·4,48/2 (o braço vai do eixo da viga ao
    meio do degrau). Na viga inclinada, T = R·cos α e M lateral = R·sen α; com os degraus à direita, T > 0 no pé e M lateral
    < 0. Sem carga lateral, os dois se anulam no meio."""
    e = an.EscadaEspecial("Balanço", 1.2, 0.12, 0.28, 0.17, 16, viga_b=0.2, viga_h=0.4, apoio_pe="Apoiado", apoio_topo="Apoiado")
    m, casos = an.analisar(e)
    v = vi.esforcos_da_viga(m, an.combinar(casos, {"G": 1.4, "Q": 1.4}))
    r, alfa = 1.4 * 7 * 1.2 * 0.7 * 4.48 / 2, math.atan2(0.17, 0.28)
    assert v[0]["t"] == pytest.approx(r * math.cos(alfa), rel=0.01) and v[-1]["t"] == pytest.approx(-v[0]["t"], rel=0.02)
    assert max(abs(s["m_lat"]) for s in v) == pytest.approx(r * math.sin(alfa), rel=0.01) and v[0]["m_lat"] < 0


def test_esforcos_laterais_da_viga_pela_reacao():
    """Viga engastada: o último esforço é a reação do topo e o primeiro, a do pé com o sinal trocado, nos eixos da viga (esquerda
    e normal). Sem carga lateral, V lateral é o mesmo nas duas pontas."""
    e = an.EscadaEspecial("Balanço", 1.2, 0.12, 0.28, 0.17, 16, viga_b=0.2, viga_h=0.4)
    m, casos = an.analisar(e)
    r = casos["G"]
    v, alfa = vi.esforcos_da_viga(m, r), math.atan2(0.17, 0.28)
    for s, apoio, lado in ((v[0], "pe", -1), (v[-1], "topo", 1)):
        forca, momento = r.reacoes[apoio]
        assert s["v_lat"] == pytest.approx(lado * forca[1], abs=1e-6)
        assert s["m_lat"] == pytest.approx(lado * (momento[2] * math.cos(alfa) - momento[0] * math.sin(alfa)), abs=1e-6)
    assert abs(v[0]["v_lat"]) > 1 and v[0]["v_lat"] == pytest.approx(v[-1]["v_lat"], abs=1e-6)


# reações no pé, ELU, nos eixos globais: (Fx, Fy, Fz, Mx, My, Mz) do SAP2000 24 com a mesma malha (tools/bench/sap2000_escadas.py)
# e com elementos sólidos, sem hipótese de casca (tools/bench/escadas_solidos.py)
SAP_E_SOLIDOS = {
    "Helicoidal": ((30.188, -9.697, 48.259, 35.823, -8.131, -60.376), (30.180, -9.694, 48.259, 35.883, -8.164, -60.361)),
    "Em L": ((39.575, -39.575, 52.316, 61.791, -21.141, -123.47), None),
    "Em U": ((62.713, 0.0, 61.430, 17.496, -12.932, -43.899), (62.721, 0.0, 61.430, 17.838, -12.922, -43.904)),
}


@pytest.mark.parametrize("tipo", list(SAP_E_SOLIDOS))
def test_reacoes_iguais_as_do_sap2000_e_dos_solidos(tipo):
    e = {"Helicoidal": an.EscadaEspecial(tipo, 1.2, 0.18, 0.28, 0.17, 18, raio=2.0),
         "Em L": an.EscadaEspecial(tipo, 1.2, 0.15, 0.28, 0.17, 9, degraus_2=9),
         "Em U": an.EscadaEspecial(tipo, 1.2, 0.15, 0.28, 0.17, 9, degraus_2=9, patamar=1.2, vao_central=0.2)}[tipo]
    _m, casos = an.analisar(e)
    f, mo = an.combinar(casos, {"G": 1.4, "Q": 1.4}).reacoes["pe"]
    for oraculo in filter(None, SAP_E_SOLIDOS[tipo]):
        for nosso, dele in zip((*f, *mo), oraculo):
            assert nosso == pytest.approx(dele, rel=0.02, abs=1e-3)


def test_escada_grande_engrossa_a_malha():
    assert an.tamanho_da_malha(an.EscadaEspecial("Helicoidal", 1.2, 0.18, 0.28, 0.17, 18, raio=2.0)) == 0.15
    e = an.EscadaEspecial("Helicoidal", 5.0, 0.3, 0.4, 0.17, 60, raio=6.0)
    assert len(an.gerar_malha(e, an.tamanho_da_malha(e)).cascas) <= an.ELEMENTOS_ALVO


def test_suavizar_nao_mistura_o_lance_com_o_patamar(em_l):
    m, r = em_l
    q, trecho = np.array(m.cascas), vi.trecho_do_elemento(m)
    v = vi.valores_elementos(m, r["G"], "m11")
    c = vi.valores_cantos(m, r["G"], "m11")
    for k, j in ((0, 0), (len(m.faixas[0]) * len(m.faixas[0][0]) - 1, 1), (len(q) - 1, 2)):
        vizinhos = (q == q[k, j]).any(axis=1) & (trecho == trecho[k])
        assert c[k, j] == pytest.approx(v[vizinhos].mean())
    assert (vi.valores_cantos(m, r["G"], "m11", suavizar=False) == v[:, None]).all()
    assert vi.limites(m, r["G"], "m11") == (v.min(), v.max())


def test_superficie_com_a_espessura_e_deformada(em_l):
    m, r = em_l
    s = vi.superficie(m, 0.15)
    p = s.pontos.reshape(-1, 8, 3)
    np.testing.assert_allclose(np.linalg.norm(p[:, :4] - p[:, 4:], axis=2), 0.15)
    np.testing.assert_allclose((p[:, :4] + p[:, 4:]) / 2, np.array(m.nos)[np.array(m.cascas)], atol=1e-12)
    assert (p[:, :4, 2] > p[:, 4:, 2]).all() and s.faces.max() < len(s.pontos) and len(s.elemento) == len(s.faces)
    # as faces laterais: só a borda de cada trecho (perímetro em elementos)
    perimetro = sum(2 * (len(f) + len(f[0])) for f in m.faixas)
    assert len(s.faces) == 2 * len(m.cascas) + perimetro and len(s.borda) == 2 * perimetro
    fator = vi.ampliacao_automatica(m, r["G"])
    u = r["G"].deslocamentos[:, :3]
    d = vi.superficie(m, 0.15, r["G"].deslocamentos, fator).pontos.reshape(-1, 8, 3)
    np.testing.assert_allclose((d[:, :4] + d[:, 4:]) / 2, (np.array(m.nos) + fator * u)[np.array(m.cascas)], atol=1e-12)
    assert 0.03 < fator * np.linalg.norm(u, axis=1).max() / vi.diagonal(m) < 0.12


def test_eixos_locais_na_subida(em_l):
    m, _r = em_l
    _c, eixos = vi.eixos_locais(m)
    t = vi.trecho_do_elemento(m)
    assert (eixos[t == 0][:, 0, 0] > 0.8).all() and (eixos[t == 2][:, 0, 1] > 0.8).all() and (eixos[:, 2, 2] > 0.8).all()
    np.testing.assert_allclose(eixos[t == 0][:, 1], np.tile([0.0, 1.0, 0.0], ((t == 0).sum(), 1)), atol=1e-12)


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    j.resize(1300, 850)
    j.show()
    yield j
    j.close()


def test_janela_calcula_os_cinco_tipos(janela):
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    j = janela
    for tipo in an.TIPOS:
        j.escolher_tipo(tipo)
        assert j.estado.estado == DESATUALIZADO and j.vista.resultado is None and j.tabelas["Reações"].rowCount() == 0
        assert j.calcular() and j.estado.estado == ATUALIZADO, j.erro.text()
        com_viga = tipo in an.COM_VIGA
        assert j.abas.isTabVisible(j.abas.indexOf(j.tabelas["Viga"])) == com_viga
        assert (j.tabelas["Viga"].rowCount() > 0) == com_viga and j.tabelas["Reações"].rowCount() == 2
        for g in vi.GRANDEZAS:
            j.grandeza.setCurrentIndex(j.grandeza.findData(g))
            assert vi.GRANDEZAS[g].nome in j.leitura.text() and "legenda" in j.vista._atores
    j.escolher_tipo("Viga central")
    j.combinacao.setCurrentIndex(j.combinacao.findData("elu1"))
    assert j.calcular() and j.tabelas["Extremos por metro"].rowCount() == 3
    j.combinacao.setCurrentIndex(j.combinacao.findData("g"))
    assert j.tabelas["Extremos por metro"].rowCount() == 2                 # sem acidental, sem a carga na ponta
    j.combinacao.setCurrentIndex(j.combinacao.findData("elu1"))
    j.escolher_tipo("Em L")
    assert j.combinacao.findData("elu1") < 0 and j.combinacao.currentData() == "elu"
    j.patamar_apoiado.setChecked(True)
    assert j.calcular() and j.tabelas["Reações"].rowCount() == 3


def test_unidades_da_tela_e_combinacao(janela):
    """A reação vertical da tabela, em tf, é a carga da combinação: 1,4·(G + Q)/9,80665."""
    j = janela
    assert j.calcular() and j.combinacao.currentData() == "elu" and j.u_forca == "tf"
    t = j.tabelas["Reações"]
    soma = sum(float(t.item(i, 3).text().replace(".", "").replace(",", ".")) for i in range(2))
    assert soma == pytest.approx(1.4 * (j.casos["G"].carga + j.casos["Q"].carga) / 9.80665, abs=0.011)
    j.grandeza.setCurrentIndex(j.grandeza.findData("uz"))
    assert "use a combinação ELS" in j.leitura.text() and "uz &lt; 0" in j.leitura.text()
    j.combinacao.setCurrentIndex(j.combinacao.findData("els"))
    v = vi.limites(j.malha, j.combinado, "uz")[0]
    assert j.vista.texto_do_valor(v) == f"{100 * v:.3f} cm".replace(".", ",") and "ELS." not in j.leitura.text()


def test_valor_no_cursor_marcas_e_opcoes(janela):
    j = janela
    j.escolher_tipo("Em L")
    assert j.calcular()
    j.vista.desenhar_agora()
    barra = j.vista._atores["legenda"][0]
    ren = j.vista.renderer.ren
    ren.GetRenderWindow().Render()              # VE.32: a legenda desta tela segue a altura da área gráfica
    assert barra.GetMaximumHeightInPixels() == ren.GetSize()[1] and barra.GetMaximumWidthInPixels() == round(0.24 * ren.GetSize()[1])
    k = len(j.malha.cascas) // 2
    x, y = (round(v) for v in j.vista.pixel_do_ponto(j.vista._centro(k)))
    assert j.vista.elemento_no_pixel(x, y) == k
    esperado = vi.valores_elementos(j.malha, j.combinado, "m11")[k]
    texto = j.vista.preselecionar_no_pixel(x, y)
    assert texto.startswith(f"M11 = {j.vista.texto_do_valor(esperado)}") and "Patamar" in texto
    assert j.vista.preselecionar_no_pixel(2, 2) == "" and j.vista._dica is None
    assert j.vista.clicar(x, y) == str(k) and j.vista.opcoes.marcados == [k]
    assert j.vista.clicar(x, y) == str(k) and j.vista.opcoes.marcados == []
    j.vista.clicar(x, y)
    j.limpar.click()
    assert j.vista.opcoes.marcados == []
    j.no_cursor.setChecked(False)
    assert j.vista.preselecionar_no_pixel(x, y) == ""
    assert "eixos" not in j.vista._atores and "indeformada" not in j.vista._atores and not j.ampliacao.isEnabled()
    j.eixos.setChecked(True)
    j.deformada.setChecked(True)
    assert len(j.vista._atores["eixos"]) == 3 and "indeformada" in j.vista._atores and j.fator.text().startswith("×")
    antes = j.vista.opcoes.ampliacao
    j.ampliacao.setValue(200)
    assert j.vista.opcoes.ampliacao == pytest.approx(2 * antes)
    # mudar um dado tira o resultado da tela; dado recusado não derruba a janela
    j.vista.clicar(x, y)
    j.largura.setValue(1.5)
    assert j.combinado is None and "legenda" not in j.vista._atores and j.vista.opcoes.marcados == []
    j.escolher_tipo("Helicoidal")
    j.raio.setValue(0.5)
    assert not j.calcular() and "raio" in j.erro.text() and j.vista.malha is None
    j.raio.setValue(2.0)
    assert j.erro.text() == "" and j.calcular()


def test_enquadrar_cabe_na_vista(janela):
    j = janela
    for tipo in an.TIPOS:
        j.escolher_tipo(tipo)
        largura, altura = j.vista.renderer.ren.GetSize()
        px = np.array([j.vista.pixel_do_ponto(p) for p in j.malha.nos])
        ocupa = np.ptp(px, axis=0) / (largura, altura)
        assert (px >= 0).all() and (px <= (largura, altura)).all() and ocupa.max() == pytest.approx(0.8, abs=0.03), tipo


def test_faixas_ou_cores_corridas():
    from estructo.analitico import visualizador_esforcos as ve
    from estructo_ui.vista3d.cascas import tabela_de_cores
    for escala in ve.ESCALAS:
        assert tabela_de_cores(escala, -1.0, 2.0, True).GetNumberOfTableValues() == ve.N_FAIXAS
        assert tabela_de_cores(escala, -1.0, 2.0, False).GetNumberOfTableValues() == 256
    t = tabela_de_cores("arco_iris", -1.0, 2.0, True)
    a, b = t.GetTableValue(0), t.GetTableValue(ve.N_FAIXAS - 1)
    assert a[2] > 0.9 > a[0] and b[0] > 0.9 > b[2]                       # azul no mínimo, vermelho no máximo
    assert tabela_de_cores("tqs", 0.0, 0.0, True).GetTableRange()[1] > 0


def test_botao_no_ribbon(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.escada_especial")
    j.registro.executar("calculadora.escada_especial")
    qtbot.waitUntil(lambda: j._escadas_especiais.casos is not None, timeout=60000)
    j._escadas_especiais.close()
