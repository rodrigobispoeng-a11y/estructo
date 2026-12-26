"""PRE.23b e PRE.23c (D-3880 e D-3881): alça de içamento e junta entre painéis π. Oráculos: contas à mão do painel de 2,50 × 0,40 m com 8,10 m, a
grelha de painéis articulados nas juntas, resolvida aqui, e o conector A ensaiado por Cao e Naito (PCI Journal, primavera de 2009, tabela 3)."""
import itertools
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.concreto import alca_icamento as ai
from estructo.lajes import junta_pi as jp
from estructo.lajes import painel_pi as pp
from estructo.lajes import paineis_pi as lpi
from estructo.modelo import pecas_alveolares as pal
from tests.test_laje_pi_edificio_pre23 import _desenhos, _textos, com_paineis, secao
from tests.test_painel_pi_pre23 import DADOS

VIZINHO = replace(DADOS, vizinho=True)


@pytest.fixture(scope="module")
def armado():
    return pp.dimensionar(VIZINHO)


def conferencia(a, nome):
    return next((c for c in a.conferencias if c.nome.startswith(nome)), None)


# --- alça -------------------------------------------------------------------------------------------
def test_alca_do_painel(armado):
    """Painel de 2 × 2,7875 × 8,10 = 45,16 kN; metade em cada alça = 22,58; 1,3 × 3,0 × 22,58 / sen 60° = 101,7 kN. Duas pernas ø16: 2 × 2,011 ×
    21,74 = 87,4, não basta; ø20: 2 × 3,142 × 21,74 = 136,6. Aderência da barra lisa no C20: fctd = 0,7 × 0,3 × 20^(2/3) / 1,4 = 1,105 MPa;
    20/4 × 217,4/1,105 = 983 mm; × 101,7/136,6 = 732 mm. As barras de baixo, ø20 a 3,5 cm do fundo, acabam em 4,5: a perna desce até 40 −
    4,5 − 3 − 1,25 = 31,25 cm e anda os 41,9 que faltam, em passos de 5: 45 cm."""
    a = armado.alca
    assert (a.phi, a.angulo) == (20.0, 60.0) and a.carga == pytest.approx(22.58, abs=0.01)
    assert a.fd == pytest.approx(101.7, abs=0.1) and a.frd == pytest.approx(136.6, abs=0.1)
    assert a.ancoragem == pytest.approx(0.732, abs=0.001) and a.desce == pytest.approx(0.3125) and a.perna == pytest.approx(0.45)
    assert armado.sem_alca == "" and a.alcance == pytest.approx(0.45 + 0.10 + 0.03)


def test_comprimento_da_alca(armado):
    """Pino de 5 × 20 = 10 cm. Gancho: meia volta no eixo, π × 6 = 18,85, e 2 × 2 = 4 cm retos. 2 × (31,25 + 10 + 45 + 22,85) + 12 = 230,2 cm."""
    assert armado.alca.comprimento == pytest.approx(2.302, abs=0.001)


@pytest.mark.parametrize("angulo, fd", [(45.0, 124.53), (90.0, 88.06)])
def test_o_cabo_mais_deitado_puxa_mais(angulo, fd):
    assert pp.dimensionar(replace(DADOS, angulo_do_cabo=angulo)).alca.fd == pytest.approx(fd, abs=0.02)


def test_sem_barra_que_sirva():
    """ø25: 2 × 4,909 × 21,74 = 213,4 kN; / (3,9 / sen 60°) = 47,4 kN de carga. Com 48 não há barra; com 47, a perna precisa caber."""
    with pytest.raises(ai.SemAlca, match="dispositivo de içamento do fabricante"):
        ai.dimensionar(48.0, 20.0, 60.0, 0.33, 2.0)
    assert ai.dimensionar(47.0, 20.0, 60.0, 0.33, 2.0).phi == 25.0
    with pytest.raises(ai.SemAlca, match="não cabe"):
        ai.dimensionar(47.0, 20.0, 60.0, 0.33, 0.50)
    with pytest.raises(ai.SemAlca, match="45°"):
        ai.dimensionar(10.0, 20.0, 40.0, 0.33, 2.0)


def test_a_barra_mais_grossa_que_sobra_encurta_a_perna():
    """A ancoragem necessária cai com a folga da barra, mas não abaixo de 0,3·lb, 10·φ e 10 cm."""
    a = ai.dimensionar(1.0, 40.0, 60.0, 0.33, 2.0)
    assert a.phi == 10.0 and a.ancoragem == pytest.approx(max(0.3 * 10 / 4 * 217.39 / (0.21 * 40 ** (2 / 3) / 1.4), 100.0) / 1000, rel=1e-3)
    assert a.perna == 0.10


@pytest.mark.parametrize("comprimento, h, mesa, angulo", [(5.0, 0.30, 0.10, 45.0), (4.8, 0.40, 0.10, 45.0), (8.1, 0.40, 0.05, 60.0)])
def test_o_gancho_fica_dentro_do_painel(comprimento, h, mesa, angulo):
    """Do eixo do laço à face do gancho: meia abertura (raio + φ/2), a perna, e o raio mais φ da saliência. Ela para a 5 cm da ponta ou não há alça."""
    d = replace(DADOS, secao=replace(DADOS.secao, altura=h, mesa=mesa), comprimento=comprimento, vao=comprimento - 0.1, fck_saque=12.0, g=0.5, q=1.0,
                angulo_do_cabo=angulo)
    r = pp.dimensionar(d)
    if r.alca is None:
        assert "não cabe" in r.sem_alca
    else:
        a = r.alca
        assert a.raio + a.phi / 2000 + a.perna + a.raio + a.phi / 1000 <= d.distancia_da_alca - 0.05 + 1e-9


# --- junta ------------------------------------------------------------------------------------------
def test_a_capa_leva_o_que_passa_de_um_painel_ao_outro(armado):
    """1,4 × 4,5 × 2,50/2 = 7,875 kN/m. A capa de 5 cm C30: fctd = 1,448 MPa; 0,15 × 1448 × 0,05 = 10,9 kN/m já dispensa a verificação. Com a tela
    Q159 a 5 − 2 − 0,9 = 2,1 cm: 0,25 × 1448 × 1,579 × (1,2 + 40 × 0,00757) × 0,021 = 18,0 kN/m."""
    c = conferencia(armado, "Junta entre painéis")
    assert c.solicitante == pytest.approx(7.875) and c.ok
    assert c.resistente == pytest.approx(18.04, abs=0.02) and c.obs == "com a tela da capa"
    assert conferencia(pp.dimensionar(DADOS), "Junta entre painéis") is None
    assert jp.resistencia_da_capa(0.05, 0.005, 0.5, 30.0) == (pytest.approx(10.86, abs=0.01), True)


def test_as_concentradas_passam_pela_metade(armado):
    """4 kN no painel de 8,0 m de vão: 1,4 × 4/8 = 0,7 kN/m a mais."""
    c = conferencia(pp.dimensionar(replace(VIZINHO, forcas=(pp.Forca(4.0, 1.25, 4.0, 0.0),))), "Junta entre painéis")
    assert c.solicitante == pytest.approx(7.875 + 0.7)


def forca_nas_juntas(q, momento, r):
    """A primeira harmônica de painéis de largura 1 e rigidez 1 à flexão, articulados nas juntas; r = 4·kt/(kw·b²)."""
    n = len(q)
    a, b = np.zeros((3 * n - 1, 3 * n - 1)), np.zeros(3 * n - 1)
    for i in range(n):
        a[i, i], b[i] = 1.0, q[i]
        a[n + i, n + i], b[n + i] = r / 4, momento[i]
        if i < n - 1:
            a[i, 2 * n + i], a[n + i, 2 * n + i] = 1.0, 0.5
        if i > 0:
            a[i, 2 * n + i - 1], a[n + i, 2 * n + i - 1] = -1.0, 0.5
    for j in range(n - 1):
        a[2 * n + j, [j, n + j, j + 1, n + j + 1]] = 1.0, 0.5, -1.0, 0.5
    return abs(np.linalg.solve(a, b)[2 * n:]).max()


def test_metade_da_carga_cobre_a_grelha_de_paineis_articulados():
    """Seção de 2,50 e cortada em 1,51 m, com a capa: r = (0,4·J·(π/L)² + I·(0,625)²·(π/L)⁴)/(I·(π/L)⁴·b²/4), de 0,8 a 1,9. Nessa faixa, nenhum
    arranjo de painéis carregados e descarregados passa por uma junta mais que q·b/2, e a carga na borda de um painel só, mais que 52 % de P. No
    extremo da D-3881 (r = 5,72), 20 % a mais."""
    for largura, r in ((2.50, 0.76), (1.51, 1.94)):
        t, bw, h = 0.10, 0.14, 0.35
        area = largura * t + 2 * bw * h
        y = (largura * t * t / 2 + 2 * bw * h * (t + h / 2)) / area
        inercia = largura * t ** 3 / 12 + largura * t * (y - t / 2) ** 2 + 2 * (bw * h ** 3 / 12 + bw * h * (t + h / 2 - y) ** 2)
        torcao, k = largura * t ** 3 / 3 + 2 * h * bw ** 3 / 3, math.pi / 8.0
        assert (0.4 * torcao * k ** 2 + inercia * 0.625 ** 2 * k ** 4) / (inercia * k ** 4 * largura ** 2 / 4) == pytest.approx(r, abs=0.01)
    for r in (0.5, 0.76, 1.0, 1.94, 3.0):
        for n in (2, 4, 8):
            assert max(forca_nas_juntas(q, [0.0] * n, r) for q in itertools.product((0.0, 1.0), repeat=n)) <= 0.5
            assert max(forca_nas_juntas(np.eye(n)[k], np.eye(n)[k] / 2 * s, min(r, 2.0)) for k in range(n) for s in (-1, 1)) <= 0.52
    assert 0.59 < max(forca_nas_juntas(q, [0.0] * 8, 5.72) for q in itertools.product((0.0, 1.0), repeat=8)) <= 0.60


# --- conector ---------------------------------------------------------------------------------------
def test_conector_na_montagem(armado):
    """Capa fresca e construção num painel só: 1,2 × (1,25 + 2,0) × 1,25 = 4,875 kN/m. Na borda da mesa de 5 cm, d = 2,5: contorno de 15 + π × 5 =
    30,7 cm; ρ = 1,96/2,5 % = 0,784 %; 0,13 × 2 × (0,784 × 28)^(1/3) = 0,728 MPa; × 30,7 × 2,5 = 5,59 kN. A aba de 15 × 0,5 cm leva 0,9375 cm³ × 22,73 =
    21,3 kN·cm; com o braço de 3 + 1 cm, 5,33 kN, o menor. 5,33/4,875 = 1,09 → a cada 1,05 m."""
    c = armado.conector
    assert c.v == pytest.approx(4.875) and c.rd_vertical == pytest.approx(5.33, abs=0.01) and c.espacamento == pytest.approx(1.05)
    assert jp.conector(4.875, 0.04, 1.96, 28.0, 1.5).rd_vertical < 4.9                      # na mesa de 4 cm manda a punção
    assert c.vd == pytest.approx(4.875 * 1.05) and c.vd <= c.rd_vertical < c.v * (c.espacamento + 0.05)
    # ø10 CA-50 no C40: 10/4 × 434,8/(2,25 × 0,21 × 40^(2/3)/1,4) = 275 mm no C40; o concreto da montagem é o C28: 349 mm
    assert c.ancoragem == pytest.approx(2.5 * 434.78 / (2.25 * 0.21 * 28 ** (2 / 3) / 1.4) / 1000, rel=1e-3)


def test_conector_ao_longo_da_junta_como_no_ensaio(armado):
    """O conector A do ensaio: perna de 0,20 pol², fy de 65,8 ksi, a 45°: 9,3 kip calculados e 8,7 medidos. A perna ø10, na mesma conta com o fyd,
    dá 0,785 × 43,48 × cos 45° = 24,1 kN, abaixo do que o ensaio mediu para essa área e esse aço."""
    calculado = 0.20 * 65.8 * math.cos(math.pi / 4)
    assert calculado == pytest.approx(9.3, abs=0.05)
    nosso = armado.conector.rd_horizontal
    assert nosso == pytest.approx(24.1, abs=0.1) == pytest.approx(calculado / (0.20 * 65.8) * 0.7854 * 43.478, abs=0.1)
    assert nosso < 8.7 / calculado * 0.7854 * 50 * math.cos(math.pi / 4)


def test_a_chapinha_e_soldada_sobre_as_cantoneiras():
    """Com a junta de 0, 1 ou 2 cm, a borda comprida da chapinha de 6 cm e o filete de 5 mm caem sobre a aba de 4 cm."""
    for junta in (0.0, jp.JUNTA, 0.02):
        borda = jp.CHAPINHA[1] / 2
        assert junta / 2 < borda and borda + jp.SOLDA <= junta / 2 + jp.CANTONEIRA[1]
    assert jp.SOLDA <= jp.CANTONEIRA[2]


def test_o_filete_leva_a_forca_e_o_momento(armado):
    """F·6/2 em cada filete de 10 cm: tração na ponta de 6 × 3F/10² = 0,18F por cm, com 0,1F ao longo: 2,06 vezes a média. 0,6 × 485/1,35 × 0,707 × 5 × 100
    = 76,2 kN; / 2,06 = 37,0, mais que os 24,1 da perna."""
    assert 0.6 * 485 / 1.35 * 0.707 * 5 * 100 / 1000 / math.hypot(1, 1.8) == pytest.approx(37.0, abs=0.1)
    assert armado.conector.rd_horizontal < 37.0


@pytest.mark.parametrize("v, mesa", [(4.875, 0.05), (8.0, 0.05), (10.0, 0.06), (6.98, 0.05)])
def test_o_conector_da_ponta_cabe_na_resistencia(v, mesa):
    """O da ponta leva 0,40 m mais meio espaçamento."""
    c = jp.conector(v, mesa, 1.96, 28.0, 1.5)
    if c.espacamento:
        assert max(v * c.espacamento, v * (0.40 + c.espacamento / 2)) <= c.rd_vertical + 1e-9
        assert c.vd == pytest.approx(v * max(c.espacamento, 0.40 + c.espacamento / 2))
    else:
        assert v * (0.40 + 0.15) > c.rd_vertical


def test_posicoes_dos_conectores(armado):
    """8,10 − 2 × 0,40 = 7,30 m em 7 partes de 1,043."""
    s = armado.conector.posicoes(8.10)
    assert len(s) == 8 and (s[0], s[-1]) == pytest.approx((0.40, 7.70)) and s[1] - s[0] == pytest.approx(7.3 / 7)
    assert [8.10 - x for x in reversed(s)] == pytest.approx(s) and armado.conector.posicoes(0.7) == []
    # as pernas cabem: a primeira acaba a 40 − 4,5 − 34,9 × cos 45° = 10,8 cm da ponta
    assert s[0] - (jp.CANTONEIRA[0] / 2 - 0.03) - armado.conector.ancoragem * math.sqrt(0.5) > 0.10


def test_sem_capa_o_conector_leva_o_uso_final():
    """Sem capa: 1,4 × 1,5 × 1,25 = 2,625 kN/m no uso, menos que os 1,2 × 2,0 × 1,25 = 3,0 da construção; com q = 3, 1,4 × 3,5 × 1,25 = 6,125."""
    base = replace(VIZINHO, capa=0.0, vao=5.0, comprimento=5.1, g=0.5, q=1.0)
    assert pp.dimensionar(base).conector.v == pytest.approx(3.0) and conferencia(pp.dimensionar(base), "Junta entre painéis") is None
    assert pp.dimensionar(replace(base, q=3.0)).conector.v == pytest.approx(6.125)


def test_conector_que_nao_serve_e_criterio_desligado():
    assert jp.conector(30.0, 0.05, 1.96, 28.0, 1.5).espacamento == 0.0
    assert pp.dimensionar(replace(VIZINHO, passo_do_conector=0.0)).conector is None and pp.dimensionar(DADOS).conector is None
    assert pp.dimensionar(replace(VIZINHO, passo_do_conector=0.8)).conector.espacamento == pytest.approx(0.8)
    assert pp.dimensionar(replace(VIZINHO, passo_do_conector=0.2)).conector.espacamento == pytest.approx(0.2)


# --- no edifício ------------------------------------------------------------------------------------
def test_vizinhos_conectores_de_frente_e_criterios():
    projeto, e, pav = com_paineis()
    assert all(x.vizinho for x in lpi.solicitacoes(e, pav.id, pav.lajes[0]))
    pecas = lpi.pecas(e)
    assert len({p.armado.conector.espacamento for p in pecas}) == 1                         # larguras de 2,50 e 2,10, mesmo comprimento
    assert min(p.armado.conector.rd_vertical / p.armado.conector.v for p in pecas) >= pecas[0].armado.conector.espacamento
    dos = {c.chave: c for c in projeto.criterios}
    dos["pre_moldados_pi_conector"].valor, dos["pre_moldados_pi_angulo_do_cabo"].valor = 0.0, 45.0
    assert all(p.armado.conector is None and p.armado.alca.angulo == 45.0 for p in lpi.pecas(e, projeto.criterios))
    _p, e, pav = com_paineis(largura=3.10)                                                  # um painel só, com faixa no local
    assert not any(x.vizinho for x in lpi.solicitacoes(e, pav.id, pav.lajes[0])) and lpi.pecas(e)[0].armado.conector is None


def test_avisos_e_memoria(monkeypatch):
    projeto, e, _pav = com_paineis()
    linhas = " | ".join(lpi.linhas_da_memoria(lpi.pecas(e)[0]))
    assert "alça: ø" in linhas and "conector entre as mesas:" in linhas and "antes da capa" in linhas
    assert not {"PRE-43", "PRE-44"} & set(dict(pal.avisos(e, projeto.criterios)))
    conector = jp.conector
    monkeypatch.setattr(ai, "BITOLAS", (10.0,))
    monkeypatch.setattr(jp, "conector", lambda v, *resto: conector(10 * v, *resto))
    lpi._armar.cache_clear()
    try:
        avisos = dict(pal.avisos(e, projeto.criterios))
        assert "usar dispositivo de içamento do fabricante" in avisos["PRE-43"] and "LP1" in avisos["PRE-44"]
        assert all(p.ok for p in lpi.pecas(e))                                              # o painel em si atende
        docs = _desenhos(projeto, e)
        assert "ALÇA NÃO DIMENSIONADA" in _textos(docs["LP2"]) and "CONECTOR DAS MESAS NÃO DIMENSIONADO" in _textos(docs["LP2"])
        assert "ALÇA 4X" not in _textos(docs["LP2"]) and "LIGAÇÃO DAS MESAS" not in _textos(docs["LP2"])
    finally:
        lpi._armar.cache_clear()


def test_alca_e_conector_na_prancha():
    from estructo.aplicacoes import painel_pi_desenho as pid
    projeto, e, _pav = com_paineis()
    peca = {p.nome: p for p in lpi.pecas(e)}["LP2"]
    a, n = peca.armado, len(peca.armado.conector.posicoes(8.0))
    doc = _desenhos(projeto, e)["LP2"]
    textos = _textos(doc)
    assert "ALÇA 4X" in textos and f"A36 C={math.ceil(a.alca.comprimento * 100 - 1e-6)}" in textos and "LIGAÇÃO DAS MESAS (PLANTA, 1:10)" in textos
    assert f"{n} em cada borda" in textos and "Não usar CA-25, CA-50 ou CA-60" in textos and "Içar com os quatro cabos a 60°" in textos
    chapas = [o for o in doc.objetos if o.nivel == pid.N_CONECTOR and o.primitiva is not None and o.primitiva.tipo == "Polilinha"]
    assert len(chapas) == 2 * n + 3 + 5                       # nas duas bordas; duas e a chapinha no detalhe; no corte, mais os dois filetes
    # a cota da perna sai arredondada para cima, em centímetro inteiro
    assert str(math.ceil(a.conector.ancoragem * 100)) in textos.split(" | ")
    assert "CORTE DA LIGAÇÃO (1:5)" in textos and "cantoneira A36 L40 × 5" in textos


def _peca_com(planta, **conector):
    from shapely.geometry import Polygon
    _projeto, e, _pav = com_paineis()
    peca = {p.nome: p for p in lpi.pecas(e)}["LP2"]
    armado = replace(peca.armado, conector=replace(peca.armado.conector, **conector))
    return replace(peca, armado=armado, posicao=replace(peca.posicao, planta=Polygon(*planta) if planta else peca.posicao.planta))


RET = [(0, 0), (8, 0), (8, 2.5), (0, 2.5)]


def _de(peca, y):
    return [x for x, borda, _d in peca.conectores.lugares if borda == y]


def test_conector_da_ponta_foge_do_recorte_do_pilar():
    """LP2 com um canto de 30 × 40 cm tirado: cantoneira e perna ocupam 4,5 + 34,9 × cos 45° = 29,2 cm para cada lado do meio dela, então ele cabe a
    partir de 59,2 cm da ponta: 60, em passos de 5. Fica a 30 cm do começo da junta, menos que os 40 contados."""
    from estructo.aplicacoes import painel_pi_desenho as pid
    inteira = _peca_com(None)
    n = len(inteira.armado.conector.posicoes(8.0))
    assert len(inteira.conectores.lugares) == 2 * n and not inteira.conectores.mudou and "recorte" not in " ".join(pid._notas_do_conector(inteira))
    assert inteira.conectores.leva == pytest.approx(inteira.armado.conector.vd)
    cortada = _peca_com([[(0.3, 0.0), (8.0, 0.0), (8.0, 2.5), (0.0, 2.5), (0.0, 0.4), (0.3, 0.4)]])
    xs = _de(cortada, 0.0)
    assert len(xs) == n and (xs[0], xs[-1]) == pytest.approx((0.60, 7.60)) and _de(cortada, 2.5)[0] == pytest.approx(0.40) and cortada.conectores.ok
    notas = " ".join(pid._notas_do_conector(cortada))
    assert f"{2 * n} conectores no painel" in notas and "ficam a 60 cm da ponta" in notas and "NÃO ATENDE" not in notas
    assert any("fora do recorte" in x for x in lpi.linhas_da_memoria(cortada)) and not any("fora do recorte" in x for x in lpi.linhas_da_memoria(inteira))
    f = pid._forma(cortada, 25, 10, {})
    chapas = [o for o in f.objetos if o.nivel == pid.N_CONECTOR and o.primitiva is not None and o.primitiva.tipo == "Polilinha"]
    assert len(chapas) == 2 * n + 3 + 5


def test_furo_junto_da_ponta_sobrecarrega_e_avisa():
    """Furo de 0,45 a 0,80 m da ponta, a 5 cm da borda: o primeiro só cabe a 80 + 29,2 → 110 cm, ou antes do furo a menos de 45 − 29,2 = 15,8, que não
    cabe na ponta. Com v = 4,875 kN/m e o seguinte a 1,43, levaria 4,875 × (1,10 + 0,16) = 6,16 kN, mais que os 5,33: como a borda não dá outro
    lugar antes, o programa diz que não atende. Conferência pela junta: 8 m repartidos pelo conector mais perto."""
    peca = _peca_com([RET, [[(0.45, 0.05), (0.80, 0.05), (0.80, 0.30), (0.45, 0.30)]]], v=4.875, rd_vertical=5.33)
    xs, p = _de(peca, 0.0), peca.conectores
    assert min(xs) >= 0.80 + 0.292
    meios = [0.0, *((a + b) / 2 for a, b in zip(xs, xs[1:])), 8.0]
    assert p.leva == pytest.approx(4.875 * max(b - a for a, b in zip(meios, meios[1:])))
    assert p.leva > 5.33 and not p.ok and "> 5,33 kN NÃO ATENDE" in " ".join(lpi.linhas_da_memoria(peca))


def test_recorte_grande_a_carga_do_que_some_e_conferida():
    """Canto de 60 cm: o da ponta vai para 60 + 29,2 → 90 cm. O seguinte, a 1,43, ficaria a 53 cm, com as pernas cruzadas (58,4 cm + a barra); ele não
    cabe ali e a junta de 0,60 a 8 m é repartida pelos outros. O primeiro levaria 6,75 × (1,43 − 0,60 + 0,51) = 9,1 > 5,33, e entra mais um."""
    peca = _peca_com([[(0.6, 0.0), (8.0, 0.0), (8.0, 2.5), (0.0, 2.5), (0.0, 0.3), (0.6, 0.3)]], v=4.0, rd_vertical=5.33)
    xs, p = _de(peca, 0.0), peca.conectores
    assert p.ok and xs[0] >= 0.60 + 0.292
    meios = [0.60, *((a + b) / 2 for a, b in zip(xs, xs[1:])), 8.0]
    assert max(4.0 * (b - a) for a, b in zip(meios, meios[1:])) <= 5.33 + 1e-9


def test_painel_curto_nao_poe_dois_no_mesmo_lugar():
    """1,80 m com cantos de 60 cm nas duas pontas: só sobra o meio, 0,90 m."""
    planta = [(0.6, 0.0), (1.2, 0.0), (1.2, 0.3), (1.8, 0.3), (1.8, 2.5), (0.0, 2.5), (0.0, 0.3), (0.6, 0.3)]
    assert _de(_peca_com([planta], espacamento=1.5), 0.0) == pytest.approx([0.90])


def test_montagem_com_o_canto_no_pilar():
    """Canto de 40 × 30 cm tirado do primeiro painel, do lado da junta, 30 ao longo dele: a chapa dele sai de 40 para 60 cm da ponta."""
    from estructo.aplicacoes import painel_pi_montagem_desenho as pm
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    from estructo.aplicacoes import sapata_desenho as sd
    _projeto, e, pav = com_paineis()
    laje = pav.lajes[0]
    q = laje.nervura.paineis[0]                                                              # x de 7,30 a 9,80
    peca = next(p for p in lpi.pecas(e) if p.nome == "LP1")

    def lugares():
        f = sd._Folha(50)
        pm._painel(f, laje, q, peca)
        return sorted(round((o.primitiva.pontos[0][1] + o.primitiva.pontos[1][1]) / 2, 3) for o in f.objetos if o.nivel == pd.N_PINO)
    antes = lugares()
    assert antes[0] == pytest.approx(0.40)
    q.contorno = [(7.7, 0.0), (9.8, 0.0), (9.8, 8.0), (7.3, 8.0), (7.3, 0.3), (7.7, 0.3)]
    assert lugares()[0] == pytest.approx(0.60) and lugares()[1:] == antes[1:]


def test_conectores_so_onde_ha_vizinho_na_montagem():
    """Quatro painéis em linha: três juntas, cada conector com uma chapa de cada lado."""
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    projeto, e, _pav = com_paineis()
    doc = next(d for n, d in _desenhos(projeto, e).items() if "Montagem" in n)
    n = len(lpi.pecas(e)[0].armado.conector.posicoes(8.0))
    chapas = [o.primitiva.pontos for o in doc.objetos if o.nivel == pd.N_PINO and o.primitiva is not None]
    assert len(chapas) == 3 * 2 * n
    bordas = [(round(x[0][0] + x[1][0], 3), round((x[0][1] + x[1][1]) / 2, 3)) for x in chapas]
    assert len({b[1] for b in bordas}) == n                                                 # um em frente ao outro
    textos = _textos(doc)
    assert "soldar os conectores das mesas" in textos and "Cabos a 60° ou mais" in textos


@pytest.mark.parametrize("h, largura", [(0.30, 10.0), (0.60, 7.5), (0.80, 10.0)])
def test_pranchas_sem_textos_sobrepostos(h, largura):
    from shapely.geometry import box

    from estructo.aplicacoes import trelicada_desenho as td
    projeto, e, _pav = com_paineis(secao(h), largura)
    for nome, doc in _desenhos(projeto, e).items():
        if not (nome.startswith("LP") or "Montagem" in nome):
            continue
        textos = [(o.anotacao.texto, box(*td._caixa(o.anotacao, doc.escala / 1000.0))) for o in doc.objetos
                  if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        area = (doc.escala / 1000.0) ** 2
        assert not [(a, b) for i, (a, x) in enumerate(textos) for b, y in textos[i + 1:] if x.intersection(y).area > area], nome
