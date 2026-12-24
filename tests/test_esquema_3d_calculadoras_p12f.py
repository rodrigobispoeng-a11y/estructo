"""P.12f (pedido do Eng. Rodrigo, 23/12/2026): esquema em 3D cotado nas calculadoras, no padrão do quadro do bloco de
enchimento (CT.2). Oráculo: as medidas digitadas. Cada cota da cena mede, em 3D, o que o texto dela diz (salvo a do
pilar interrompido, que diz o comprimento real), e o observador em (1, 1, 1) só vê faces voltadas para ele."""
import math

import pytest

from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas import esquema_3d as e3
from estructo_ui.janelas.esquema_3d import Esquema3D, QuadroEsquema


def _digitar(campo, valor: float) -> None:
    if hasattr(campo, "editor"):
        campo.editor.setText(f"{valor:g}".replace(".", ","))
        campo.editor.textEdited.emit(campo.editor.text())
    else:
        campo.setValue(valor)


def _cotas(cena) -> dict[str, float]:
    return {c.texto: math.dist(c.a, c.b) for c in cena.cotas}


def _numero(texto: str) -> float:
    return float(texto.replace(" m", "").replace(" cm", "").split()[-1].replace(",", "."))


def _cena(j):
    q = j.findChild(Esquema3D)
    assert q is not None
    q.resize(420, 320)
    assert not q.grab().isNull()                         # pinta sem erro
    return q.montar()


# --- o desenho -------------------------------------------------------------------------------------------------------
def test_prisma_so_tem_as_faces_a_vista():
    """Caixa 2 × 3 × 4: das seis faces o observador vê três; em cima clara, de ponta escura."""
    faces = e3.prisma([(0, 0), (2, 0), (2, 3), (0, 3)], 0, 4)
    assert len(faces) == 3
    normais = []
    for f in faces:
        (a, b, c, *_), = f.contornos
        u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        normais.append(tuple(abs(u[(i + 1) % 3] * v[(i + 2) % 3] - u[(i + 2) % 3] * v[(i + 1) % 3]) > 0 for i in range(3)))
        fixo = normais[-1].index(True)
        assert a[fixo] == (2, 3, 4)[fixo]                # a face do lado positivo do eixo
    assert sorted(normais) == [(False, False, True), (False, True, False), (True, False, False)]
    assert faces[-1].claro == max(f.claro for f in faces)


@pytest.mark.parametrize("sentido", (1, -1))
def test_prisma_em_u_desenha_o_fundo_antes_da_frente(sentido):
    """U aberto para +y (boca à vista): a face do fundo da boca sai antes da aba que a esconde, nos dois sentidos de
    percurso do contorno."""
    c = [(0, 0), (9, 0), (9, 7), (7, 7), (7, 2), (2, 2), (2, 7), (0, 7)][::sentido]
    ordem = [f.contornos[0] for f in e3.prisma(c, 0, 5)]
    fundo = next(k for k, f in enumerate(ordem[:-1]) if all(v[1] == 2 for v in f))
    aba = next(k for k, f in enumerate(ordem[:-1]) if all(v[1] == 7 and v[0] >= 7 for v in f))
    assert fundo < aba
    assert all(v[2] == 5 for v in ordem[-1])             # o topo por último


def test_circulo_tem_uma_face_lateral_e_perfil_de_muitos_lados_nao():
    assert len(e3.prisma(e3.circulo(3, 4, 2), 0, 5)) == 2
    degraus = [(0, 0)] + [p for i in range(12) for p in ((-i, i + 1), (-i - 1, i + 1))] + [(-12, 0)]
    assert not e3.redondo(degraus) and len(e3.prisma(degraus, 0, 5, "x")) > 12


# --- as calculadoras: as medidas digitadas, na hora e sem calcular ------------------------------------------------------
def test_viga_retangular_e_t(qtbot):
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    antes = j.resultado
    _digitar(j.bw, 25)
    _digitar(j.h, 70)
    assert j.resultado is antes
    assert _cotas(_cena(j)) == pytest.approx({"bw 25": 25, "h 70": 70})
    j.secao_t.setChecked(True)
    _digitar(j.bf, 90)
    _digitar(j.hf, 12)
    assert _cotas(_cena(j)) == pytest.approx({"bw 25": 25, "h 70": 70, "bf 90": 90, "hf 12": 12})


@pytest.mark.parametrize("dados, esperado", (
    (dict(b=0.3, h=0.8, comprimento=1.5), {"b 30": 30, "h 80": 80, "150": 150}),
    (dict(forma="L", b=0.6, h=0.8, esp_x=0.2, esp_y=0.25, comprimento=2.0),
     {"b 60": 60, "h 80": 80, "20": 20, "25": 25, "200": 200}),
    (dict(forma="vazada", b=0.9, h=0.7, esp_x=0.15, esp_y=0.2, comprimento=2.5),
     {"b 90": 90, "h 70": 70, "15": 15, "20": 20, "250": 250})))
def test_pilar(dados, esperado):
    from estructo.pilares import calculadora as cp
    d = cp.DadosPilar(**dados)
    assert _cotas(cenas.pilar(cp.lance_e_esforcos(d)[0].secao, d.comprimento)) == pytest.approx(esperado)


def test_pilar_circular_e_esbelto_interrompido():
    from estructo.pilares import calculadora as cp
    d = cp.DadosPilar(forma="circular", b=0.5, h=0.5, comprimento=1.4)
    assert _cotas(cenas.pilar(cp.lance_e_esforcos(d)[0].secao, 1.4)) == pytest.approx({"Ø 50": 50, "140": 140}, rel=1e-3)
    d = cp.DadosPilar(b=0.2, h=0.4, comprimento=6.0)
    cena = cenas.pilar(cp.lance_e_esforcos(d)[0].secao, 6.0)
    assert "600" in _cotas(cena) and _cotas(cena)["600"] < 600        # cota real num desenho interrompido
    assert len(cena.pecas) == 6                                       # dois trechos


def test_pilar_na_janela_acompanha_o_comprimento(qtbot):
    from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
    j = JanelaCalculadoraPilar(perfil="TQS")
    qtbot.addWidget(j)
    antes = j.resultado
    _digitar(j.b, 40)
    _digitar(j.comprimento, 1.2)
    assert j.resultado is antes and {"b 40", "120"} <= set(_cotas(_cena(j)))


def test_laje_com_vizinha(qtbot):
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    j = CalculadoraLaje(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    for campo, v in ((j.vao_x, 4.5), (j.vao_y, 6.0), (j.h, 0.12), (j.b_viga, 0.15), (j.h_viga, 0.55)):
        _digitar(campo, v)
    cena = _cena(j)
    assert _cotas(cena) == pytest.approx({"lx 4,50 m": 450, "ly 6,00 m": 600, "15": 15, "55": 55})
    assert [t.texto for t in cena.textos] == ["h 12"]
    n = len(cena.pecas)
    j.lados["x1"].setCurrentIndex(j.lados["x1"].findData("vizinha"))
    assert len(_cena(j).pecas) == n + 3


@pytest.mark.parametrize("lado", ("topo", "pé"))
def test_escada_com_patamar(qtbot, lado):
    from estructo.aplicacoes.escada_lisa_calculo import DadosEscadaLisa
    from estructo_ui.janelas.croqui_calculadora import CroquiEscada
    f = CroquiEscada()
    qtbot.addWidget(f)
    f.definir(DadosEscadaLisa(vao=2.8, piso=0.28, espelho=0.18, largura=1.1, patamar=1.2, lado_patamar=lado))
    assert _cotas(cenas.escada(f)) == pytest.approx({"largura 110": 110, "ℓ 2,80 m": 280, "1,80 m": 180, "1,20 m": 120,
                                                     "h 12": 12})


def test_sapata_chanfrada_e_plana(qtbot):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    j = CalculadoraSapata()
    qtbot.addWidget(j)
    cena = _cena(j)
    d = j.dados()
    esperado = {f"B {d.B * 100:g}": d.B * 100, f"L {d.L * 100:g}": d.L * 100, f"h1 {d.h1 * 100:g}": d.h1 * 100,
                f"h0 {d.h0 * 100:g}": d.h0 * 100, f"bx {d.bx * 100:g}": d.bx * 100, f"by {d.by * 100:g}": d.by * 100}
    assert _cotas(cena) == pytest.approx(esperado)
    _digitar(j.h0, j.h1.value())
    assert f"h {d.h1 * 100:g}" in _cotas(_cena(j)) and not any(t.startswith("h0") for t in _cotas(_cena(j)))


def test_bloco_de_todos_os_arranjos(qtbot):
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    j = CalculadoraBloco()
    qtbot.addWidget(j)
    for i in range(j.n.count()):
        j.n.setCurrentIndex(i)
        b = j.croqui.bloco
        cena = _cena(j)
        for texto, medida in _cotas(cena).items():
            assert _numero(texto) == pytest.approx(medida, abs=0.051), texto
        assert f"h {b.altura * 100:g}" in _cotas(cena) and "Ø 40" in _cotas(cena)
        assert sum(isinstance(p, e3.Face) and p.cor == "bloco_estaca" for p in cena.pecas) == 2 * len(b.estacas)


def test_estaca(qtbot):
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    j = CalculadoraEstaca(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    cena = _cena(j)
    d = j.dados()
    alturas = [math.dist(c.a, c.b) for c in cena.cotas if c.texto.endswith(" m")]
    assert alturas == pytest.approx([d.ponta - d.topo])
    assert {c.solo for c in d.camadas} <= {t.texto for t in cena.textos}


def test_puncao_de_canto_com_abertura(qtbot):
    from estructo.puncao.calcpunc import parametros as pm
    from estructo_ui.janelas.calculadora_puncao import CroquiSecao
    f = CroquiSecao()
    qtbot.addWidget(f)
    f.definir([(-.2, -.3), (.2, -.3), (.2, .3), (-.2, .3)], pm.POSICOES["canto_inf_dir"], furos=[(-.8, .5, .4, .3)])
    cena = cenas.puncao(f, 0.18)
    assert _cotas(cena) == pytest.approx({"b 40": 40, "h 60": 60, "h 18": 18})
    topo = next(p for p in cena.pecas if len(p.contornos) == 2)       # a laje com a abertura
    xs, ys = [v[0] for v in topo.contornos[0]], [v[1] for v in topo.contornos[0]]
    assert max(xs) == pytest.approx(20) and max(ys) == pytest.approx(30)       # bordas livres na face do pilar
    assert min(v[0] for v in topo.contornos[1]) == pytest.approx(-100)


def test_chumbamento(qtbot):
    from estructo_ui.janelas.calculadora_chumbamento import CalculadoraChumbamento
    j = CalculadoraChumbamento()
    qtbot.addWidget(j)
    cena = _cena(j)
    d, r = j.croqui.dados, j.croqui.resultado
    assert _cotas(cena) == pytest.approx({f"bw {d.bw * 100:g}": d.bw * 100, f"h {d.h * 100:g}": d.h * 100,
                                          f"hef {d.hef * 100:g}": d.hef * 100})
    assert sum(isinstance(p, e3.Ponto3D) for p in cena.pecas) == len(r.posicoes)


@pytest.mark.parametrize("com_estacas", (False, True))
def test_muro(com_estacas):
    from estructo.fundacoes.muros.calculadora import DadosMuroIsolado, EstacasIsoladas
    from estructo.fundacoes.muros.esquema import esquema
    d = DadosMuroIsolado(altura=3.4, espessura_topo=0.2, espessura_base=0.3, altura_base=0.35, largura_base=2.2,
                         ponta=0.4, estacas=EstacasIsoladas() if com_estacas else None)
    cena = cenas.muro(esquema(d))
    assert _cotas(cena) == pytest.approx({"B 2,20": 2.2, "H 3,40": 3.4, "t 0,20": 0.2, "h 0,35": 0.35, "0,40": 0.4,
                                          "1,50": 1.5})
    assert sum(p.cor == "bloco_estaca" for p in cena.pecas) == (8 if com_estacas else 0)


# --- o quadro --------------------------------------------------------------------------------------------------------
def test_botoes_trocam_e_o_3d_se_redesenha_com_a_figura_plana(qtbot):
    from estructo_ui.janelas.croqui_calculadora import CroquiSapata
    plana, chamadas = CroquiSapata(), []
    q = QuadroEsquema(plana, lambda: chamadas.append(1), "Planta e corte")
    qtbot.addWidget(q)
    assert q.pilha.currentWidget() is q.esquema
    q.show()
    qtbot.waitUntil(lambda: bool(chamadas))
    n = len(chamadas)
    plana.update()
    qtbot.waitUntil(lambda: len(chamadas) > n)
    q.botoes[1].click()
    assert q.pilha.currentWidget() is plana


def test_sem_dados_nao_tem_cena(qtbot):
    from estructo_ui.janelas import croqui_calculadora as cc
    for classe, funcao in ((cc.CroquiSecaoViga, cenas.viga), (cc.CroquiLaje, cenas.laje), (cc.CroquiEscada, cenas.escada),
                           (cc.CroquiEstaca, cenas.estaca), (cc.CroquiSapata, cenas.sapata), (cc.CroquiBloco, cenas.bloco),
                           (cc.CroquiChumbamento, cenas.chumbamento)):
        f = classe()
        qtbot.addWidget(f)
        assert funcao(f) is None, classe.__name__
    assert cenas.pilar(None, 3.0) is None and cenas.muro(None) is None
