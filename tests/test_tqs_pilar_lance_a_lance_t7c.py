"""T.7c: o pilar que o TQS desenha lance a lance («P1 Lance 1», «P1 Lance 2»...) entra inteiro.

Oráculo: os desenhos e as tabelas de ferros são sintéticos, montados aqui com a mesma forma dos do TQS, e os números
esperados saem deles à mão (soma das quantidades e o C escrito na tabela). O C do estribo de 44 × 14 cm, ø6,3: contorno
116 cm mais as pontas (16); vale o da tabela.
"""
from __future__ import annotations

import pytest
from test_tqs_armadura_pilares import _f, _poligonal
from test_tqs_dwg_ferros import _dwg, _ferro, _texto

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.desenho import relacao_ferros as rf
from estructo.pilares import armacao as ap
from estructo.tqs import armadura_pilares as tp
from estructo.tqs import conferencia as cf
from estructo.tqs import so_tqs
from estructo.tqs import tabela_ferros as tf

EST = [(0, 0), (0, 14), (44, 14), (44, 0)]


def _reto(n, qtd, phi, reto, y):
    return _ferro(n, 0, qtd, 1, phi, reto=reto, linhas=((16.2, y), (16.2, y + 1)))


def _desenho(titulo, lance, ferros, altura=150.0, s=15.0):
    """Um lance: as marcas de nível em 0 e `altura` (unidades do desenho) e a faixa dos estribos no lance inteiro."""
    textos = b"".join(_texto(x, y, 2.0, t) for x, y, t in (
        (224.9, 0.0, str(lance - 1)), (224.9, altura, str(lance)), (7.6, altura + 20, titulo), (5.0, -20.0, "1:25"),
        (200.0, -20.0, "1:50")))
    faixa = _ferro(0, 5, 0, 1, 0.0, faixas=((178.8, 178.8, 0.0, s),), linhas=())
    return _dwg([*ferros, faixa], extras=textos)


@pytest.fixture
def pasta(tmp_path):
    """P1 em três desenhos: lances 1, 2 e 4 (o TQS não desenhou o 3). A escala da elevação: 300 cm em 150 unidades."""
    (tmp_path / "NUMPIL.DAT").write_bytes(b"1\r\nP1\r\n120\r\nP912\r\n")
    est = lambda q: _poligonal(2, q, 6.3, EST, 60.0)                                              # noqa: E731
    (tmp_path / "00010101.DWG").write_bytes(_desenho("P1 Lance 1", 1, [_reto(1, 6, 12.5, 360.0, 0.0), est(20)]))
    (tmp_path / "00010201.DWG").write_bytes(_desenho("P1 Lance 2", 2, [_reto(1, 4, 10.0, 350.0, 0.0), est(20)]))
    (tmp_path / "00010401.DWG").write_bytes(_desenho("P1 Lance 4", 4, [_reto(1, 6, 12.5, 360.0, 0.0), est(21)]))
    (tmp_path / "000103AU.DWG").write_bytes(_desenho("P912 Lance 3", 3, [_reto(1, 4, 10.0, 90.0, 0.0),
                                                                         _poligonal(2, 4, 6.3, EST, 10.0)], altura=30.0))
    return tmp_path


# --- a leitura ------------------------------------------------------------------------------------------------------
def test_todos_os_lances_entram_e_o_centesimo_pilar_tem_letra_no_nome(pasta):
    mapa, _lidos, alturas = tp.desenhos_dos_pilares(pasta)
    assert [a.stem for a in mapa["P1"]] == ["00010101", "00010201", "00010401"]
    assert [a.stem for a in mapa["P912"]] == ["000103AU"]
    assert alturas == {1: 300.0, 2: 300.0, 3: 60.0, 4: 300.0}
    assert tp.mapa_de_pilares(pasta)["P1"].stem == "00010101"


def test_junta_os_lances_com_a_numeracao_corrida(pasta):
    """N1 do lance 1 = N1 do lance 4 (6 ø12,5 C=360): um número só. O N1 do lance 2 é outra barra. O lance 3, de 60 cm
    (altura achada no desenho do P912), fica vazio."""
    dados, avisos = tp.ler_pilares(pasta)
    d = dados["P1"]
    assert avisos == []
    assert d["lances_tqs"] == [1, 4]
    assert d["niveis"] == [[0, 0.0], [1, 300.0], [2, 600.0], [3, 660.0], [4, 960.0]]
    assert [(f["n"], f["qtd"], f["phi"], f["reto"]) for f in d["ferros"] if f["codigo"] == 0] == [
        (1, 6, 12.5, 360.0), (3, 4, 10.0, 350.0), (1, 6, 12.5, 360.0)]
    assert [(f["n"], f["qtd"]) for f in d["ferros"] if f["codigo"] == 4] == [(2, 20), (2, 20), (2, 21)]
    assert [p["n"] for p in d["partes"]] == [[[1, 1], [2, 2]], [[1, 3], [2, 2]], [[1, 1], [2, 2]]]
    assert any("lance 3: sem desenho no TQS" in a for a in d["avisos"])


def test_duas_posicoes_iguais_no_mesmo_desenho_continuam_duas():
    a = {"arquivo": "a.DWG", "avisos": [], "cobrimento": 2.5, "escala": 1.0, "niveis": [[0, 0.0], [1, 300.0]], "faixas": [],
         "ferros": [_f(1, 0, 4, 10.0, 0.0, 340.0), _f(2, 0, 2, 10.0, 0.0, 340.0)], "lances_tqs": [1, 1]}
    b = {**a, "arquivo": "b.DWG", "niveis": [[1, 0.0], [2, 300.0]], "lances_tqs": [2, 2],
         "ferros": [_f(1, 0, 4, 10.0, 0.0, 340.0)]}
    d = tp.juntar_lances([a, b], {1: 300.0, 2: 300.0})
    assert [f["n"] for f in d["ferros"]] == [1, 2, 1]


def test_a_escala_da_elevacao_e_a_que_fecha_com_os_estribos():
    """20 estribos c/15 em 150 unidades: 300 cm, 2 cm por unidade (1:50 na elevação e 1:25 na seção, ou o contrário)."""
    d = {"escalas": [25, 50], "escala": 0.5, "faixas": [[0.0, 150.0, 15.0]],
         "ferros": [_f(2, 4, 20, 6.3, 60.0, poligono=EST)]}
    assert tp._cm_por_unidade(d) == 2.0
    assert tp._cm_por_unidade({**d, "faixas": []}) == 0.5                      # sem estribo, a razão das escalas escritas


# --- a tabela -------------------------------------------------------------------------------------------------------
def _t(aco, pos, phi, q, c):
    return tf.PosicaoTQS(aco, pos, phi, q, c, q * c)


TABELAS = {"P1 Lance 1": [_t("50A", 1, 12.5, 6, 360), _t("50A", 2, 6.3, 20, 132)],
           "P1 Lance 2": [_t("50A", 1, 10.0, 4, 350), _t("50A", 2, 6.3, 20, 132)],
           "P1 Lance 4": [_t("50A", 1, 12.5, 6, 360), _t("50A", 2, 6.3, 21, 132)]}


def test_tabela_dos_lances_soma_a_posicao_repetida(pasta):
    partes = tp.ler_pilares(pasta)[0]["P1"]["partes"]
    t = tf.tabela_dos_lances(["P1"], partes, TABELAS)
    assert [(p.pos, p.bitola, p.quantidade, p.unitario, p.total) for p in t] == [
        (1, 12.5, 12, 360, 4320), (2, 6.3, 61, 132, 8052), (3, 10.0, 4, 350, 1400)]
    # falta a tabela de um lance, ou ela traz posição que o desenho não tem: não se confere pela metade
    assert tf.tabela_dos_lances(["P1"], partes, {k: v for k, v in TABELAS.items() if k != "P1 Lance 2"}) is None
    a_mais = {**TABELAS, "P1 Lance 2": [*TABELAS["P1 Lance 2"], _t("50A", 9, 10.0, 1, 100)]}
    assert tf.tabela_dos_lances(["P1"], partes, a_mais) is None


# --- o detalhe ------------------------------------------------------------------------------------------------------
PISOS = ["Fundacao", "L1", "L2", "L3", "L4"]
COTAS = [0.0, 3.0, 6.0, 6.6, 9.6]


def _lances(b=0.50, h=0.20, k=4):
    return [ap.LanceArmacao(PISOS[i + 1], COTAS[i], COTAS[i + 1], b, h, 4, 12.5, 6.3, 0.15, arranjo=(2, 2)) for i in range(k)]


def _so_tqs(dados, lances=None):
    with so_tqs.coletando():
        la, arm, avisos = tp.armacao_importada(lances or _lances(), ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), dados, PISOS)
        docs = pdt.documentos("P1", la, arm, nivel_base="Fundacao", cobrimento=0.025, altura_max_cm=1000.0)
    return docs, la, arm, avisos


def _relacao(docs):
    q = {}
    for d in docs:
        for p in rf.posicoes(d):
            a = q.setdefault(p.marca, [p.bitola_mm, 0, p.comprimento_cm])
            a[1] += p.quantidade * p.grupos
    return {n: tuple(v) for n, v in sorted(q.items())}


def _tabela(t):
    return [[x.aco, x.pos, x.bitola, x.quantidade, x.unitario, x.total] for x in t]


def test_detalhe_do_pilar_inteiro_igual_as_tabelas(pasta):
    """O detalhe parte no lance que o TQS não desenhou («Lances 1 - 2» e «Lance 4») e a soma dos trechos é a tabela."""
    dados = tp.ler_pilares(pasta)[0]["P1"]
    dados["tabela"] = _tabela(tf.tabela_dos_lances(["P1"], dados["partes"], TABELAS))
    docs, la, _arm, _a = _so_tqs(dados)
    assert [x.nivel for x in la] == ["L1", "L2", "L4"]
    assert len(docs) == 2
    assert [[n["nivel"] for n in d.aplicacao["lances"]] for d in docs] == [["L1", "L2"], ["L4"]]
    assert _relacao(docs) == {1: (12.5, 12, 360), 2: (6.3, 61, 132), 3: (10.0, 4, 350)}
    assert cf.conferir_tabela("P1", docs, dados["tabela"]) == []
    errada = [[a, n, phi, q + (n == 2), c, t] for a, n, phi, q, c, t in dados["tabela"]]
    assert ["N2" in x.mensagem for x in cf.conferir_tabela("P1", docs, errada)] == [True]


def _junto(ferros, tabela=(), niveis=((0, 0.0), (1, 300.0)), **k):
    return {"arquivo": "a.DWG", "avisos": [], "cobrimento": 2.5, "escala": 1.0, "niveis": [list(n) for n in niveis],
            "faixas": [[0.0, niveis[-1][1], 15.0]], "ferros": ferros, "lances_tqs": [1, niveis[-1][0]],
            "tabela": [list(t) for t in tabela], "partes": [{"lances": [1, 1], "arquivo": "a.DWG", "n": []}], **k}


LARGO = [(0, 0), (0, 14), (160, 14), (160, 0)]


def _pilar_comprido(tabela=(), **k):
    d = _junto([_f(1, 0, 20, 12.5, 0.0, 340.0), _f(2, 4, 20, 6.3, 60.0, poligono=LARGO, mult=2, **k),
                _f(3, 4, 20, 6.3, 90.0, poligono=[(0, 14), (0, 0)], mult=8)], tabela)
    return _so_tqs(d, _lances(b=1.65, h=0.19, k=1))


@pytest.mark.parametrize("opostos, c, aberto", [(None, 205, True), (None, 365, False), (True, 205, True), (False, 365, False)])
def test_dois_estribos_em_u_num_contorno_so(opostos, c, aberto):
    """Contorno de 160 × 14 com «2 ×»: se o C da tabela é o de um U (160 + 2 · 14 = 188 + as pontas), são dois por camada, um
    virado para o outro; se é o do contorno fechado (2 · 174 = 348 + pontas), são dois estribos inteiros. As pontas do ø6,3 na
    tabela do TQS somam 17 cm (o U de 154 × 13,7 tem C=199: 181,4 + 17,6). O desenho diz o mesmo: a peça posta a 0° e a 180°."""
    giro = {} if opostos is None else {"opostos": opostos}
    docs, _la, arm, _a = _pilar_comprido([("50A", 2, 6.3, 40, c, 40 * c)], **giro)
    n2 = next(p for p in arm.posicoes if p.numero == 2)
    assert (n2.aberto, n2.medidas_cm, n2.quantidade, n2.comprimento_cm) == (aberto, (160.0, 14.0), 40, c)
    if aberto:
        assert _relacao(docs)[2] == (6.3, 40, c)


@pytest.mark.parametrize("giros, mult, opostos", [((0, 180, 0, 180), 2, True), ((90.0, 270.0), 2, True), ((0, 0, 0), 2, False),
                                                  ((0,), 1, False)])
def test_a_mesma_peca_posta_a_180_graus(giros, mult, opostos):
    from types import SimpleNamespace as N
    assert tp._opostos(N(multiplicador=mult, linhas=[N(angulo=g) for g in giros])) is opostos


def test_os_dois_u_tem_o_comprimento_da_secao_no_detalhe_no_arquivo_e_no_3d():
    """Eng. Rodrigo, 30/12/2026: «os estribos de pilares não estão com o mesmo comprimento da seção». Seção de 165 × 19,
    cobrimento 2,5: costas de 160 e pernas de 14. 20 camadas: 40 estribos e 160 grampos, com «2XN2 8XN3» na faixa."""
    docs, _la, arm, _a = _pilar_comprido([("50A", 2, 6.3, 40, 205, 8200)], opostos=True)
    assert _relacao(docs)[2] == (6.3, 40, 205)
    assert _relacao(docs)[3][1] == 160
    textos = [o.anotacao.texto for o in docs[0].objetos if getattr(o, "anotacao", None) is not None and o.anotacao.texto]
    assert "2XN2" in textos and "8XN3" in textos and "160" in textos and "2x20" in textos
    fe = next(o.ferro for o in docs[0].objetos if o.ferro is not None and o.ferro.marca == 2)
    xs = [p[0] for p in fe.pontos]
    assert max(xs) - min(xs) == pytest.approx(1.60 * fe.ampliacao, abs=1e-6)      # a costa inteira, na escala da seção
    dados = pdz.de_dados(docs[0].aplicacao["dados"])
    assert next(p for p in dados["armacao"].posicoes if p.numero == 2).aberto
    barras, _h, contatos = co.barras_pilar(dados)
    est = [b for b in barras if b.papel == "estribo" and b.marca == 2]
    assert len(est) == 40
    for baixo, cima in zip(est[::2], est[1::2]):
        # eixo a eixo: 165 − 2 · (2,5 + 0,315) = 159,37 e 19 − 5,63 = 13,37; as costas em faces opostas, um ø e 1 mm de folga entre os planos
        for b in (baixo, cima):
            assert abs(b.pontos[2][0] - b.pontos[3][0]) == pytest.approx(1.5937, abs=1e-6) and not b.fechada
        assert abs(baixo.pontos[2][1] - cima.pontos[2][1]) == pytest.approx(0.1337, abs=1e-6)
        assert cima.pontos[2][2] - baixo.pontos[2][2] == pytest.approx(0.0073, abs=1e-6)
        assert frozenset((baixo.id, cima.id)) in contatos
    assert oc.interpenetracoes(barras, contatos) == []


def test_barra_que_nasce_no_alto_do_lance_e_a_espera_do_de_cima():
    """5 ø12,5 C=100 com o pé a 250 de 300: 50 cm abaixo do nível e 50 acima. Não conta na seção do lance (6 barras)."""
    d = _junto([_f(1, 0, 6, 12.5, 0.0, 290.0), _f(2, 4, 20, 6.3, 60.0, poligono=EST), _f(3, 0, 4, 12.5, 250.0, 100.0),
                _f(4, 0, 4, 12.5, 300.0, 290.0), _f(2, 4, 20, 6.3, 360.0, poligono=EST)], niveis=((0, 0.0), (1, 300.0), (2, 600.0)))
    docs, la, arm, _a = _so_tqs(d, _lances(k=2))
    n3 = next(p for p in arm.posicoes if p.numero == 3)
    assert (n3.tipo, n3.medidas_cm, n3.lances) == ("chumbador", (50, 50), ["L1"])
    assert [x.n_barras for x in la] == [6, 4]
    assert _relacao(docs)[3] == (12.5, 4, 100)


def test_barra_com_desvio_sai_com_o_c_da_tabela():
    """Código 1 do TQS (a barra desviada na emenda) não traz a medida no desenho: vale o C=341 da tabela, com aviso."""
    fs = [_f(1, 0, 2, 12.5, 0.0, 340.0), _f(5, 1, 2, 12.5, 0.0), _f(2, 4, 20, 6.3, 60.0, poligono=EST)]
    docs, la, _arm, avisos = _so_tqs(_junto(fs, [("50A", 5, 12.5, 2, 341, 682)]), _lances(k=1))
    assert _relacao(docs)[5] == (12.5, 2, 341) and la[0].n_barras == 4
    assert any(a.startswith("N5: barra com desvio") for a in avisos)
    _d, la, _arm, avisos = _so_tqs(_junto(fs + [_f(6, 0, 2, 12.5, 0.0, 340.0)]), _lances(k=1))
    assert la[0].n_barras == 4 and any("N5" in a for a in avisos)                # sem a tabela não entra, e avisa


def test_barra_da_fundacao_que_passa_do_topo_conta_na_secao():
    """N1 2 ø12,5 C=380 com o pé 60 abaixo do nível e N2 2 ø12,5 a partir dele, no lance de 300: 4 barras na seção."""
    fs = [_f(1, 0, 2, 12.5, -60.0, 380.0), _f(3, 0, 2, 12.5, 0.0, 340.0), _f(2, 4, 20, 6.3, 60.0, poligono=EST)]
    docs, la, _arm, _a = _so_tqs(_junto(fs), _lances(k=1))
    assert la[0].n_barras == 4
    assert {n: v[1] for n, v in _relacao(docs).items()} == {1: 2, 2: 20, 3: 2}


def test_secao_que_diminui_nao_volta_ao_desenho_antigo():
    """Com a armadura do TQS a emenda na seção que diminui é a dele: o detalhe sai no modelo do escritório."""
    fs = [_f(1, 0, 4, 12.5, 0.0, 340.0), _f(2, 4, 20, 6.3, 60.0, poligono=EST), _f(1, 0, 4, 12.5, 300.0, 340.0),
          _f(3, 4, 20, 6.3, 360.0, poligono=[(0, 0), (0, 14), (34, 14), (34, 0)])]
    d = _junto(fs, niveis=((0, 0.0), (1, 300.0), (2, 600.0)))
    la = _lances(k=2)
    la[1] = ap.LanceArmacao("L2", 3.0, 6.0, 0.40, 0.20, 4, 12.5, 6.3, 0.15, arranjo=(2, 2))
    with so_tqs.coletando():
        la, arm, _a = tp.armacao_importada(la, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}, engarrafamentos=(
            ap.Engarrafamento("L2", 5.0, 30, 0, 2),)), d, PISOS)
        docs = pdt.documentos("P1", la, arm, nivel_base="Fundacao", cobrimento=0.025)
    assert [x.aplicacao["formato"] for x in docs] == [pdt.FORMATO_TQS]
    assert {n: v[1] for n, v in _relacao(docs).items()} == {1: 8, 2: 20, 3: 20}


def test_u_com_o_estribo_das_abas_numerado_antes_do_da_alma():
    """U 80 × 50 com pernas de 20: por camada, 1 estribo na alma (75 × 15) e 2 nas abas (15 × 45). O TQS numera antes o das
    abas; as 20 camadas continuam 20, com «2 ×» no das abas."""
    d_, e_, f_, g_ = 0.03625, 0.16375, 0.46375, 0.63625
    la = ap.LanceArmacao("TER", 0.0, 3.0, 0.80, 0.50, 9, 12.5, 5.0, 0.15, forma="U",
                         caixas=((0.0, 0.0, 0.80, 0.20), (0.0, 0.0, 0.20, 0.50), (0.60, 0.0, 0.80, 0.50)),
                         barras_xy=((d_, d_), (0.76375, d_), (0.76375, f_), (g_, f_), (g_, e_), (e_, e_), (e_, f_), (d_, f_),
                                    (0.40, d_)))
    p = ap.PosicaoPilar
    arm = ap.ArmacaoPilar(posicoes=(p(1, "longitudinal", 12.5, 340, 9, ["TER"], (), None, [9]),
                                    p(2, "estribo", 5.0, 130, 40, ["TER"], (15.0, 45.0), 15.0, [40]),
                                    p(3, "estribo", 5.0, 190, 20, ["TER"], (75.0, 15.0), 15.0, [20])), traspasses_cm={})
    docs = pdt.documentos("P13", [la], arm, nivel_base="FUN", cobrimento=0.025)
    assert {n: v[1] for n, v in _relacao(docs).items()} == {1: 9, 2: 40, 3: 20}
    est = next(o.ferro for o in docs[0].objetos if getattr(o, "ferro", None) is not None and o.ferro.marca == 3)
    assert est.faixa[-1] == 20


# --- casos da 1ª revisão independente -------------------------------------------------------------------------------
def _parte(j, ferros, h=300.0):
    return {"arquivo": f"{j}.DWG", "avisos": [], "cobrimento": 2.5, "escala": 1.0, "niveis": [[j - 1, 0.0], [j, h]],
            "faixas": [[0.0, h, 15.0]], "ferros": ferros, "lances_tqs": [j, j]}


def _numeros(d):
    return [(f["n"], f["qtd"]) for f in d["ferros"]]


def test_barra_com_desvio_de_cada_desenho_tem_o_seu_numero_e_o_seu_c():
    """O desenho não traz a medida da barra com desvio: 2 ø12,5 C=341 no lance 1 e 2 ø12,5 C=280 no lance 2 não são a mesma."""
    fs = [_f(1, 0, 2, 12.5, 0.0, 340.0), _f(5, 1, 2, 12.5, 0.0), _f(2, 4, 20, 6.3, 60.0, poligono=EST)]
    d = tp.juntar_lances([_parte(1, fs), _parte(2, fs)], {1: 300.0, 2: 300.0})
    assert _numeros(d) == [(1, 2), (2, 2), (3, 20), (1, 2), (4, 2), (3, 20)]
    tab = {f"P1 Lance {j}": [_t("50A", 1, 12.5, 2, 340), _t("50A", 5, 12.5, 2, c), _t("50A", 2, 6.3, 20, 132)]
           for j, c in ((1, 341), (2, 280))}
    d["tabela"] = _tabela(tf.tabela_dos_lances(["P1"], d["partes"], tab))
    docs, *_r = _so_tqs(d, _lances(k=2))
    assert _relacao(docs) == {1: (12.5, 4, 340), 2: (12.5, 2, 341), 3: (6.3, 40, 132), 4: (12.5, 2, 280)}
    assert cf.conferir_tabela("P1", docs, d["tabela"]) == []


def test_o_mesmo_contorno_com_dois_e_com_um_estribo_sao_duas_posicoes():
    """160 × 14 com «2 ×» no lance 1 (dois em U, C=205) e «1 ×» no lance 2 (um fechado, C=365)."""
    longas = _f(1, 0, 4, 12.5, 0.0, 340.0)
    d = tp.juntar_lances([_parte(1, [longas, _f(2, 4, 20, 6.3, 60.0, poligono=LARGO, mult=2)]),
                          _parte(2, [longas, _f(2, 4, 20, 6.3, 60.0, poligono=LARGO)])], {1: 300.0, 2: 300.0})
    tab = {"P1 Lance 1": [_t("50A", 1, 12.5, 4, 340), _t("50A", 2, 6.3, 40, 205)],
           "P1 Lance 2": [_t("50A", 1, 12.5, 4, 340), _t("50A", 2, 6.3, 20, 365)]}
    d["tabela"] = _tabela(tf.tabela_dos_lances(["P1"], d["partes"], tab))
    docs, *_r = _so_tqs(d, _lances(b=1.65, h=0.19, k=2))
    assert _relacao(docs) == {1: (12.5, 8, 340), 2: (6.3, 40, 205), 3: (6.3, 20, 365)}


def test_lance_do_tqs_sobre_dois_do_estructo_nao_perde_barra_nem_estribo():
    """Desenhos de 300 e de 405 cm; no Estructo o segundo são dois lances (230 e 175). 4 ø12,5 em cada desenho = 8 barras;
    estribos 2 × 20 e 2 × 27 = 94; 3 grampos por camada = 3 · 47 = 141."""
    def fs(q):
        return [_f(1, 0, 10, 12.5, 0.0, 440.0), _f(2, 4, q, 6.3, 60.0, poligono=LARGO, mult=2, opostos=True),
                _f(3, 4, q, 6.3, 90.0, poligono=[(0, 14), (0, 0)], mult=3)]
    d = tp.juntar_lances([_parte(1, fs(20)), _parte(2, fs(27), 405.0) | {"lances_tqs": [2, 3], "niveis": [[1, 0.0], [3, 405.0]]}])
    la = [ap.LanceArmacao(nv, a, b, 1.65, 0.19, 10, 12.5, 6.3, 0.15, arranjo=(5, 2))
          for nv, a, b in (("L1", 0.0, 3.0), ("L2", 3.0, 5.3), ("L3", 5.3, 7.05))]
    docs, _la, arm, _a = _so_tqs(d, la)
    assert {n: v[1] for n, v in _relacao(docs).items()} == {1: 20, 2: 94, 3: 141}
    n1 = next(p for p in arm.posicoes if p.numero == 1)
    assert (n1.quantidade, n1.passa) == (20, ("L3",))
    volta = pdz.de_dados(docs[0].aplicacao["dados"])["armacao"]
    assert next(p for p in volta.posicoes if p.numero == 1).passa == ("L3",)


def test_3d_sem_o_grampo_de_uma_direcao_recusa_com_o_motivo():
    """Seção 150 × 35 com arranjo (7, 3): 5 barras no meio das faces compridas e 1 no das curtas; a armadura só tem o grampo
    de 30 cm: recusa com o motivo, e não `KeyError`."""
    la = ap.LanceArmacao("L1", 0.0, 3.0, 1.50, 0.35, 16, 12.5, 6.3, 0.15, arranjo=(7, 3))
    p = ap.PosicaoPilar
    arm = ap.ArmacaoPilar(posicoes=(p(1, "longitudinal", 12.5, 340, 16, ["L1"], (), None, [16]),
                                    p(2, "estribo", 6.3, 367, 20, ["L1"], (145.0, 30.0), 15.0, [20]),
                                    p(3, "grampo", 6.3, 47, 100, ["L1"], (30.0,), 15.0, [100])), traspasses_cm={})
    dados = {"nome": "P1", "lances": [la], "armacao": arm, "arranjos": [(7, 3)], "cobrimento": 0.025, "aco": "CA-50",
             "aco_estribo": "CA-50", "embutimento_arranque": 0.0}
    with pytest.raises(ValueError, match="145.0 cm"):
        co.barras_pilar(dados)


def test_conferencia_com_o_trecho_repetido_em_outra_folha(pasta):
    dados = tp.ler_pilares(pasta)[0]["P1"]
    dados["tabela"] = _tabela(tf.tabela_dos_lances(["P1"], dados["partes"], TABELAS))
    (a, b), *_r = _so_tqs(dados)
    assert cf.conferir_tabela("P1", [a, b, a], dados["tabela"]) == []


def test_desenhos_que_se_sobrepoem_avisam(pasta):
    (pasta / "00010101.DWG").write_bytes(_desenho("P1 Lances 1 - 2", 2, [_reto(1, 4, 10.0, 350.0, 0.0)]))
    (pasta / "00010201.DWG").write_bytes(_desenho("P1 Lances 2 - 3", 3, [_reto(1, 4, 10.0, 350.0, 0.0)]))
    avisos = tp.ler_pilares(pasta)[0]["P1"]["avisos"]
    assert any("00010201.DWG (lances 2 a 3)" in a and "não importado" in a for a in avisos)


@pytest.mark.parametrize("n_u, n_i", [(2, 4), (4, 2)])
def test_estribo_interno_fechado_com_os_dois_u(n_u, n_i):
    """20 camadas com os 2 U de 160 e um fechado de 40 × 14 dentro: 40 e 20 peças na relação, em qualquer ordem de numeração."""
    fs = [_f(1, 0, 20, 12.5, 0.0, 340.0), _f(3, 4, 20, 6.3, 90.0, poligono=[(0, 14), (0, 0)], mult=8),
          _f(n_u, 4, 20, 6.3, 60.0, poligono=LARGO, mult=2, opostos=True),
          _f(n_i, 4, 20, 6.3, 70.0, poligono=[(0, 0), (0, 14), (40, 14), (40, 0)])]
    docs, *_r = _so_tqs(_junto(fs), _lances(b=1.65, h=0.19, k=1))
    assert {n: v[1] for n, v in _relacao(docs).items()} == {1: 20, n_u: 40, 3: 160, n_i: 20}
    barras, *_r = co.barras_pilar(pdz.de_dados(docs[0].aplicacao["dados"]))
    assert sum(b.marca == n_u for b in barras) == 40


def test_sem_a_tabela_vale_o_giro_do_desenho():
    """OBRA-4 P705, sem tabela: a peça a 180° basta; sem o giro nem a tabela, o contorno é um estribo fechado."""
    for giro, aberto in (({"opostos": True}, True), ({}, False)):
        _d, _la, arm, _a = _pilar_comprido(**giro)
        assert next(p for p in arm.posicoes if p.numero == 2).aberto is aberto


def test_pilar_ficticio_aparece_na_lista_com_o_motivo():
    """T.7h: o apoio fictício, marcado no TQS para não detalhar, não é armadura que faltou ler."""
    from test_origem_armaduras_t7e import _obra

    from estructo.aplicacoes import origem_armaduras as oa
    _p, e = _obra()
    p = e.pilares[0]
    p.armadura_tqs, p.detalhar, p.ficticio = None, False, True
    faltas = [f for f in oa._sem_detalhe(e, [], [], []) if f.nome == p.nome]
    assert [f.motivo for f in faltas] == ["pilar fictício, marcado para não detalhar no TQS"]


# --- textos afastados das linhas (Eng. Rodrigo, 22/11/2026) ----------------------------------------------------------
def _choques(docs):
    from estructo.desenho import colisao_textos as ct
    from estructo.desenho.fonte_romans import largura_do_texto
    return [c for d in docs for c in ct.colisoes(d, 0.2, largura_do_texto)]


def test_chamadas_longe_dos_niveis_das_barras_e_das_cotas():
    """O caso apertado das obras altas: no lance 2 duas posições nascem 48 cm acima do nível e uma espera de 100 cm nasce no alto
    dele; o lance 3 tem 100 cm. Oráculo: `colisao_textos`, que não conhece o gerador."""
    e2 = _f(2, 4, 20, 6.3, 60.0, poligono=LARGO, mult=2)
    g = _f(3, 4, 20, 6.3, 90.0, poligono=[(0, 14), (0, 0)], mult=8)

    def em(f, y, q=None):
        return {**f, "y": f["y"] + y, **({"qtd": q} if q else {})}
    fs = [_f(1, 0, 20, 12.5, 0.0, 395.0), e2, g,
          _f(4, 0, 10, 12.5, 348.0, 345.0), _f(5, 0, 10, 12.5, 348.0, 290.0), _f(6, 0, 10, 12.5, 590.0, 100.0), em(e2, 300), em(g, 300),
          _f(7, 0, 20, 12.5, 640.0, 330.0), em(e2, 585, 7), em(g, 560, 7),
          _f(8, 0, 20, 12.5, 740.0, 290.0), em(e2, 740), em(g, 740)]
    cotas = [0.0, 3.0, 6.4, 7.4, 10.4]
    d = _junto(fs, [("50A", 2, 6.3, 134, 205, 134 * 205)], niveis=tuple((k, 100.0 * z) for k, z in enumerate(cotas)))
    la = [ap.LanceArmacao(PISOS[i + 1], cotas[i], cotas[i + 1], 1.65, 0.19, 20, 12.5, 6.3, 0.15, arranjo=(10, 2)) for i in range(4)]
    with so_tqs.coletando():
        la, arm, _a = tp.armacao_importada(la, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), d, PISOS)
        docs = pdt.documentos("P1", la, arm, nivel_base="Fundacao", cobrimento=0.025, escala_elevacao=50)
    assert {p.numero: p.tipo for p in arm.posicoes}[6] == "chumbador"
    assert _choques(docs) == []


def test_secao_grande_em_lance_baixo_nao_cai_sobre_a_do_vizinho():
    """OBRA-4 P11 (55 × 50 em lances de 3,06 m), com medidas sintéticas: seção, grampo e estribo empilhados em 1:25 somam mais que
    os 6 cm de papel do lance em 1:50, e uma seção caía sobre a outra. Oráculo: `colisao_textos` e a forma do estribo à direita da
    seção (x > 55 cm em 1:25, 2,2 cm de papel)."""
    fs, y = [], 0.0
    for k in range(4):
        fs += [_f(1 + 3 * k, 0, 14, 16.0, y, 365.0), _f(2, 4, 20, 6.3, y + 60, poligono=[(0, 0), (50, 0), (50, 45), (0, 45)]),
               _f(3, 4, 20, 6.3, y + 90, poligono=[(0, 0), (50, 0)], mult=2)]
        y += 300.0
    d = _junto(fs, niveis=tuple((k, 300.0 * k) for k in range(5)))
    la = [ap.LanceArmacao(PISOS[i + 1], 3.0 * i, 3.0 * (i + 1), 0.55, 0.50, 14, 16.0, 6.3, 0.15, arranjo=(5, 4)) for i in range(4)]
    with so_tqs.coletando():
        la, arm, _a = tp.armacao_importada(la, ap.ArmacaoPilar(posicoes=(), traspasses_cm={}), d, PISOS)
        docs = pdt.documentos("P1", la, arm, nivel_base="Fundacao", cobrimento=0.025, escala_elevacao=50)
    assert _choques(docs) == []
    estribos = [f for x in docs for o in x.objetos if (f := getattr(o, "ferro", None)) and f.tipo == "estribo"]
    m = 50 / 100.0                                # m do documento por cm de papel (1:50)
    assert len(estribos) == 4 and all(max(p[0] for p in o.pontos) > (2.2 + 2.0) * m for o in estribos)


def test_arranque_da_fundacao_no_primeiro_desenho_fica_abaixo_do_nivel():
    """OBRA-7 PE9: no desenho do lance 1, N1 parte do nível e N2 (C=130, o arranque) tem o pé 64 abaixo dele. O corte leva só as N1,
    e o embutimento é 0,64 m; antes o N2 subia para o nível e o corte saía com 8 barras."""
    est = _f(3, 4, 20, 6.3, 60.0, poligono=EST)
    d = tp.juntar_lances([_parte(1, [_f(1, 0, 4, 16.0, 0.0, 440.0), _f(2, 0, 4, 16.0, -64.0, 130.0), est]),
                          _parte(2, [_f(1, 0, 4, 16.0, 0.0, 440.0), _f(2, 0, 4, 16.0, -64.0, 130.0), est])])
    assert [f["y"] for f in d["ferros"] if f["codigo"] == 0] == [0.0, -64.0, 300.0, 300.0]
    _docs, la, arm, _a = _so_tqs(d, _lances(k=2))
    assert la[0].n_barras == 4 and arm.embutimento_arranque == 0.64
    assert {p.numero: p.tipo for p in arm.posicoes}[2] == "arranque"


def test_arranque_mais_comprido_que_o_lance_mas_que_nao_passa_do_topo_fica_fora_do_corte():
    """Lance de 100, N2 C=160 com o pé 64 abaixo do nível: a ponta para em 96, abaixo do topo. O lance do Estructo tem 300 cm em vez
    de 100: o embutimento continua o do desenho."""
    est = _f(3, 4, 7, 6.3, 60.0, poligono=EST)
    d = tp.juntar_lances([_parte(1, [_f(1, 0, 4, 16.0, 0.0, 165.0), _f(2, 0, 4, 16.0, -64.0, 160.0), est], h=100.0),
                          _parte(2, [_f(1, 0, 4, 16.0, 0.0, 295.0), {**est, "qtd": 20}])])
    _docs, la, arm, _a = _so_tqs(d, _lances(k=2))
    assert la[0].n_barras == 4 and arm.embutimento_arranque == 0.64
