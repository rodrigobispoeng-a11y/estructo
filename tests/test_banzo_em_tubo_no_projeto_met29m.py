"""MET.29m: o nó de treliça com banzo ou pilar em tubo na lista de ligações, no 3D, no detalhe em DXF, no ajuste e na calculadora (D-3522). O 3D se confere contra a
geometria da análise, que é outro código (`conferir_no_3d`)."""
from __future__ import annotations

import math
from collections import defaultdict
from types import SimpleNamespace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import importar, leitura
from test_no_de_trelica_no_3d_met29h import L2, NO_PLANO, PERPENDICULAR, aprovada, com_pilar, conferir_no_3d, nos, trocar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_projeto as lgp

TC, TQ, TR = "TC 114,30 × 6,30", "TQ 100 × 4,75", "TR 150 × 100 × 6,30"
D48, A36 = "TC 48,30 × 3,00", "ASTM A36"


def _meio(g):
    return [x for x in nos(g) if 0.1 < x.ponto[2] < 5.9]


# --- a lista e o 3D -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("banzo, alma, apoio", ((TC, PERPENDICULAR, lt.MESA), (TQ, NO_PLANO, lt.MESA), (TQ, PERPENDICULAR, lt.MESA), (TR, PERPENDICULAR, lt.ALMA), (TR, NO_PLANO, lt.MESA)))
def test_o_detalhe_calculado_e_o_do_3d(banzo, alma, apoio):
    """No tubo retangular, a chapa que chega à face da largura é a «alma»; no quadrado e no redondo só há um apoio."""
    g = com_pilar(alma, banzo=banzo, diagonal=D48)
    meio = _meio(g)
    assert len(meio) == 9 and all((x.apoio, x.perfis) == (apoio, (D48, banzo)) for x in meio)
    x = aprovada(g, lj.nova(leitura(g), meio))
    r = importar(g)
    assert not r.fora and r.lugares == 9
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    for k in (0, 4, 8):
        conferir_no_3d(g, x, k)
    assert il.situacao(g.e, x).nome == il.NO_3D


def test_detalhe_mudado_na_calculadora():
    g = com_pilar(NO_PLANO, banzo=TQ, diagonal=D48)
    x = aprovada(g, trocar(lj.nova(leitura(g), _meio(g)[:1]), t_chapa=9.5, altura_chapa=320.0, cobre=90.0))
    assert not importar(g).fora
    conferir_no_3d(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))


def test_a_diagonal_nao_vira_apoio_das_outras():
    """Todas as peças são tubos do mesmo nó: só o banzo recebe chapa."""
    for banzo in (TQ, D48):
        g = com_pilar(NO_PLANO, banzo=banzo, diagonal=D48, travessa=D48)
        nome = {b.id: b.nome for b in g.e.barras_metalicas}
        assert {nome[x.pecas[0]] for x in lp.lugares(g.e) if x.barras and 0.1 < x.ponto[2] < 5.9} == {"PT1-BZ1", "PT1-BZ2"}


def test_barra_de_uma_cantoneira_diz_o_motivo():
    fora = [x for x in nos(com_pilar(banzo=TQ), False) if 0.1 < x.ponto[2] < 5.9]
    assert len(fora) == 9 and all("use duas peças ou tubo" in x.motivo and x.perfis == (L2, TQ) for x in fora)


# --- a compressão que já corre no tubo -----------------------------------------------------------------------------------
def _esforcos(perfil: str, antes, depois):
    """O tubo de (0, 0, 0) a (0, 0, 2) em duas barras, com o nó na emenda, e os esforços constantes de cada uma: N, Vy, Vz, T, My, Mz."""
    e = lp.Esforcos.__new__(lp.Esforcos)
    e.xyz = {k: np.array([0.0, 0.0, float(k)]) for k in range(3)}
    e.da_peca, e._prontos = defaultdict(list, {"b": [0]}), {}
    barras = [SimpleNamespace(id="b1", no_i=0, no_j=1), SimpleNamespace(id="b2", no_i=1, no_j=2)]
    ests = [SimpleNamespace(barra=b, x=x) for b in ("b1", "b2") for x in (0.0, 1.0)]
    e.v = SimpleNamespace(pecas=[SimpleNamespace(barras=barras)], _estacoes=[(ests,)], _esforcos=lambda _k: np.array([[antes, antes, depois, depois]], float))
    x = lp.Lugar(("b", "d"), lgp.TRELICA, (0.0, 0.0, 1.0), ("", perfil), barras=(lp.BarraDoNo(D48, 0.0),))
    return e, x


@pytest.mark.parametrize("perfil, antes, depois, tensao", (
    ("TQ 100 × 4,75", (-100, 0, 0, 0, 1, 2), (-60, 0, 0, 0, 1, 2), lambda a, w: 100 / a + 3 / w),          # no retangular os dois momentos somam no canto
    ("TC 114,30 × 6,30", (50, 0, 0, 0, 3, 4), (-20, 0, 0, 0, 3, 4), lambda a, w: 20 / a + 5 / w),            # no redondo, a resultante deles
    ("TC 114,30 × 6,30", (50, 0, 0, 0, 0, 0), (90, 0, 0, 0, 0, 0), lambda a, w: 0.0)))                       # só tração
def test_compressao_no_tubo(perfil, antes, depois, tensao, monkeypatch):
    monkeypatch.setattr(lp, "aco_do_perfil", lambda *_: A36)
    e, x = _esforcos(perfil, antes, depois)
    e.projeto = e.edificio = None
    s = lp.secao(perfil)
    assert e.compressao(x) == pytest.approx(tensao(s.area, s.wx) / (250000 / 1.1))
    assert e.compressao(lp.replace(x, pecas=("outra", "d"))) is None


def test_a_compressao_entra_na_ligacao_do_projeto(monkeypatch):
    g = com_pilar(NO_PLANO, banzo=TQ, diagonal=D48)
    lida, meio = leitura(g), _meio(g)[:2]
    casos = {meio[0].pecas: (20.0, -20.0), meio[1].pecas: (15.0, -15.0)}
    monkeypatch.setattr(lida.esforcos, "no_lugar", lambda x: lp.Demanda(["ELU"], np.array([casos.get(x.pecas, (1.0, 1.0))])))
    usos = {meio[0].pecas: 0.204, meio[1].pecas: 0.357}
    monkeypatch.setattr(lida.esforcos, "compressao", lambda x: usos.get(x.pecas, 0.0))
    x = lj.nova(lida, meio)
    assert x.origem == lgp.DO_PORTICO and x.entrada["uso_do_apoio"] == 36.0
    usos[meio[1].pecas] = 0.5
    assert lj.reler(lida, x).entrada["uso_do_apoio"] == 50.0
    x.origem = lgp.DIGITADOS                                        # quem digitou os esforços manda também na compressão, até pedir os do pórtico
    assert lj.reler(lida, x).entrada["uso_do_apoio"] == 36.0 and lj.reler(lida, x, do_portico=True).entrada["uso_do_apoio"] == 50.0


# --- o ajuste -------------------------------------------------------------------------------------------------------------
def _no(pilar: str = TQ, forcas=(30.0, -30.0), **campos) -> lt.Parametros:
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", pilar, A36), diagonais=[lt.Diagonal(gd.barra(f"D{k + 1}", D48, A36), a, pecas=1) for k, a in enumerate((45.0, -45.0))])
    p.casos = {"ELU 1": tuple(forcas)}
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


def test_ajuste_alonga_a_chapa():
    """TQ 100 × 4,75 com 60 kN·cos 45° ao longo dele: M = 42,4 × 0,05 = 2,12 kN·m. Com 120 mm, 2·2120/120 = 35,4 kN contra 250·4,75²·(2,4 + 4·√0,92)/1,1/1000 = 32,0: falta chapa."""
    antes = _no(altura_chapa=120.0)
    r = aj.ajustar(antes, 5.0, 5.0)
    assert r.ok, r.motivo
    assert r.parametros.altura_chapa > 120 and "Comprimento soldado da chapa de nó" in [m.o_que for m in r.mudancas]


def test_ajuste_diz_quando_e_do_tubo():
    r = aj.ajustar(_no("TQ 100 × 2,00"), 5.0, 5.0)
    assert not r.ok and "Troque o tubo do banzo ou pilar" in r.motivo


# --- o detalhe em DXF e a calculadora ------------------------------------------------------------------------------------------
def test_o_tubo_redondo_e_um_corpo_so_no_desenho():
    """As arestas entre as faces planas são da malha: não vão ao desenho."""
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    g = lt.montar(_no(TC))
    assert g.redondos == {"Pilar", "D1", "D2"}
    assert [x.barra for x in de.solidos(g)].count("Pilar") == 1 and [x.barra for x in de.solidos(lt.montar(_no(TQ)))].count("Pilar") == 4


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TRELICA))
    return c


def test_escolher_tubo_na_calculadora(calc):
    for forma, perfil in (("TR", TQ), ("TC", TC), ("I", "W 250 × 73,0")):
        calc.banzo.setCurrentIndex(calc.banzo.findData(forma))
        p = calc.dados()
        assert (p.pilar.secao.nome, p.apoio, p.no_x) == (perfil, lt.MESA, pytest.approx(500 * p.pilar.secao.h, abs=0.06))
        assert calc.uso_do_apoio.isHidden() is (forma == "I") and calc.apoio.isHidden() is (forma != "I")
        assert (lt.montar(p).apoio is None) is (forma == "I")
    calc.banzo.setCurrentIndex(calc.banzo.findData("TR"))
    calc.pilar.setCurrentText(TR)
    assert not calc.apoio.isHidden() and [calc.apoio.itemText(i) for i in range(2)] == ["Face da largura do tubo", "Face da altura do tubo"]
    calc.apoio.setCurrentIndex(1)
    assert (calc.dados().apoio, calc.dados().no_x) == (lt.ALMA, 50.0)


def test_abrir_calcular_e_ver_a_parede(calc):
    p = _no(TR, apoio=lt.ALMA, no_x=50.0, uso_do_apoio=40.0)
    p.solda_mesa = p.solda_alma
    calc.abrir_dados(p, 5.0, 5.0)
    assert gd.guardar(calc.dados()) == gd.guardar(p)
    calc.calcular()
    linhas = {calc.resumo.item(i, 0).text(): (calc.resumo.item(i, 1).text(), calc.resumo.item(i, 3).text()) for i in range(calc.resumo.rowCount())}
    # face de 150: 2·30·sen 45° × 0,05 × 2/h1, com km = 1,3·0,6 = 0,78
    h = p.altura_chapa
    sd, rd = 2 * 60 * math.sin(math.pi / 4) * 50 / h * 1.0, 0.78 * p.pilar.aco.fy * 6.3 ** 2 / 1100 * (2 * h / 150 + 4 * math.sqrt(1 - p.t_chapa / 150))
    assert linhas["Parede do banzo ou pilar em tubo"] == (f"{100 * sd / rd:.1f} %".replace(".", ","), "✓")
    assert "40 % de compressão" in calc.nota.text()
