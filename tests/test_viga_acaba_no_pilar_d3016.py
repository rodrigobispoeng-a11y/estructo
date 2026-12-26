"""D-3016 e D-3017 (VI.11b2c11, 25/12/2026): a linha da laje cruza com nó a viga que acaba dentro do pilar, e a nervura larga se divide nas bordas
dos furos.

Leituras do TQS V26 (OBRA-7, pavimento-tipo, FOR0014M.GRE, só na pasta privada): a V601 acaba no P1 (0,20 × 1,60, centro em 25,835; 23,002), com o apoio
em (25,835; 23,702). As linhas y = 22,822 a 23,732 atravessam o pilar, com só 9 mm de laje do outro lado na primeira; as faces até y = 23,302 vão por RIGID
ao centro e as de 23,452 em diante ao apoio da V601. A faixa maciça x = 25,885 atravessa o pilar e tem nó na V601, a 5 cm do apoio.

Caso montado (o da D-1931): P5 0,50 × 0,50 com centro em (2,05; 1,20), faces x = 1,80 e 2,30 e y = 0,95 e 1,45; V5 10 × 50 em x = 2,22, de (2,22; 0)
a (2,22; 1,20), acabando no pilar e toda dentro da largura dele (2,17 a 2,27). Conta à mão: o trecho rígido vai até 0,3·h = 0,15 da face, e o apoio da
V5 fica em (2,22; 1,10). As linhas x = 2,10, y = 1,05 e y = 1,40 atravessam. A y = 1,05 cruza a V5 em (2,22; 1,05), a 5 cm do apoio (nó), e as faces dela
vão ao apoio da V5 (5 cm da linha, contra 15 do centro); as da y = 1,40 (30 contra 20) e as da x = 2,10 (12 contra 5) vão ao centro."""
import pytest

from estructo.analitico import grelha as g
from estructo.modelo import elementos as el
from tests.test_grelha_linha_atravessa_pilar_d1931 import CENTRO, _apoios_da_laje, _montar, _unico
from tests.test_grelha_pavimento import _gerar

NO_CENTRO = ((2.10, 0.95), (2.10, 1.45), (1.80, 1.40), (2.30, 1.40))
NO_APOIO_DA_VIGA = ((1.80, 1.05), (2.30, 1.05))


def test_viga_que_acaba_no_pilar_nao_corta_a_linha_e_ganha_no():
    proj, ed, cob, _laje, p5 = _montar()
    ed.modelo_estrutural = "VI"                   # na maciça, só no Modelo VI (TELHADO da OBRA-7)
    cob.vigas[-1] = el.Viga("V5", b=0.10, h=0.50, pontos=[(2.22, 0.0), (2.22, 1.20)])
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    centro, apoio = _unico(s, *CENTRO), _unico(s, 2.22, 1.10)
    assert [v.no for v in _apoios_da_laje(s, p5)] == [centro.id]              # nenhuma mola G11 na face
    assert apoio.id in {v.no for v in s.vinculos}
    elos = {frozenset((b.no_i, b.no_j)) for b in s.barras if b.tipo == "elo_rigido"}
    assert all(frozenset((_unico(s, *f).id, centro.id)) in elos for f in NO_CENTRO)
    assert all(frozenset((_unico(s, *f).id, apoio.id)) in elos for f in NO_APOIO_DA_VIGA)
    no = _unico(s, 2.22, 1.05)
    tipos = [b.tipo for b in s.barras if no.id in (b.no_i, b.no_j)]
    assert tipos.count("grelha_viga") == 2 and tipos.count("grelha_laje") == 2


def test_com_outra_viga_passando_a_linha_para_nas_faces():
    """TRANS-5, FOR0005M.GRE: no P13 a V7 acaba em cima da V2, que passa, e a linha que cruza a V7 dentro do pilar tem G11 nas duas faces. Aqui a V6
    passa em y = 1,20 e a V5 acaba nela: as linhas y = 1,05 e y = 1,40, ao longo da V6, batem ou na V5 ou na faixa da V6."""
    proj, ed, cob, _laje, p5 = _montar()
    cob.vigas[-1] = el.Viga("V5", b=0.10, h=0.50, pontos=[(2.22, 0.0), (2.22, 1.20)])
    cob.vigas.append(el.Viga("V6", b=0.10, h=0.50, pontos=[(0.0, 1.20), (4.0, 1.20)]))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    com_g11 = {v.no for v in _apoios_da_laje(s, p5)}
    assert _unico(s, 1.80, 1.05).id in com_g11 and _unico(s, 2.30, 1.05).id in com_g11
    assert not [n for n in s.nos if abs(n.x - 2.22) < 1e-6 and abs(n.y - 1.05) < 1e-6]


def test_no_modelo_iv_a_linha_da_macica_para_nas_faces():
    """FOR0011M.GRE da OBRA-8 (Modelo IV, TQS V26): a V904 acaba dentro do P705, só com laje maciça em volta; as linhas y = 49,35 a 50,75 que a cruzam
    dentro do pilar param nas faces e a viga não tem nó nelas."""
    proj, ed, cob, _laje, _p5 = _montar()
    ed.modelo_estrutural = "IV"
    cob.vigas[-1] = el.Viga("V5", b=0.10, h=0.50, pontos=[(2.22, 0.0), (2.22, 1.20)])
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert not [n for n in s.nos if abs(n.x - 2.22) < 1e-6 and abs(n.y - 1.05) < 1e-6]


def test_nervura_larga_dividida_nas_bordas_dos_furos():
    """Bordas de furos em y = 23,202, 23,402, 23,502 e 23,602 dentro da faixa de 22,892 a 23,662: cinco tiras em toda a extensão."""
    self = g._Gerador.__new__(g._Gerador)
    self._nerv = {"largas": {"x": {23.277: 0.77}, "y": {}}}
    linhas = {"x": [22.822, 23.277], "y": []}
    furo = lambda y0, y1: [(30.0, y0), (30.1, y0), (30.1, y1), (30.0, y1)]    # noqa: E731
    self._largas_nas_bordas_dos_furos(linhas, [furo(23.202, 23.602), furo(23.402, 23.502), furo(23.802, 24.652)])
    esperado = {23.047: 0.310, 23.302: 0.200, 23.452: 0.100, 23.552: 0.100, 23.632: 0.060}
    assert linhas["x"] == pytest.approx([22.822, *esperado])
    assert list(self._nerv["largas"]["x"].values()) == pytest.approx(list(esperado.values()))
    assert self.larga("x", 23.452) == pytest.approx(0.100)


def test_nervura_larga_com_capitel_ou_sem_furo_dentro_segue_inteira():
    for extra, furos in (({"capiteis": [1]}, [[(30.0, 23.1), (30.1, 23.1), (30.1, 23.4)]]), ({}, [[(30.0, 24.0), (30.1, 24.0), (30.1, 24.4)]])):
        self = g._Gerador.__new__(g._Gerador)
        self._nerv = {"largas": {"x": {23.277: 0.77}, "y": {}}, **extra}
        linhas = {"x": [23.277], "y": []}
        self._largas_nas_bordas_dos_furos(linhas, furos)
        assert linhas["x"] == [23.277] and self._nerv["largas"]["x"] == {23.277: 0.77}
