"""BP.2d: a viga ligada na mesa de baixo do pilar de mesas diferentes. Oráculo: o pilar de mesas trocadas, ligado na mesa de cima, é a mesma peça."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as sc
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from test_i_mono_e_t_bp2c import MONO, biblioteca  # noqa: F401
from test_i_mono_e_t_saidas_bp2c import INVERTIDO, inverter
from test_ligacoes_do_projeto_met29 import dimensionada, do_projeto, galpao, importar, leitura

pytestmark = pytest.mark.usefixtures("biblioteca")
ACO = "ASTM A572 Gr. 50"
VIGA = "W 250 × 17,9"


def test_secao_virada_e_a_do_perfil_com_as_mesas_trocadas(biblioteca):  # noqa: F811
    inverter(biblioteca)
    a, b = sc.virada(sc.secao(MONO)), sc.secao(INVERTIDO)
    for campo in ("h", "b", "tw", "tf", "area", "ix", "iy", "wx", "wy", "zx", "zy", "j", "cw", "xg", "yg", "x0", "y0"):
        assert getattr(a, campo) == pytest.approx(getattr(b, campo)), campo
    assert a.mesas == b.mesas and a.nome == MONO


def _montadas(tipo):
    r = []
    for perfil, baixo in ((MONO, True), (INVERTIDO, False)):
        p = lt.sugerir(tipo, gd.barra("Viga", VIGA, ACO), gd.barra("Pilar", perfil, ACO), mesa_de_baixo=baixo)
        p.casos = {"A": (0.0, 0.0, -20.0, 0.0, 10.0, 0.0)}
        r.append(p)
    return r


@pytest.mark.parametrize("tipo", [lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.CANTONEIRAS])
def test_as_pecas_sao_as_do_pilar_virado(biblioteca, tipo):  # noqa: F811
    inverter(biblioteca)
    a, b = map(lt.montar, _montadas(tipo))
    assert [p.nome for p in a.pecas] == [p.nome for p in b.pecas]
    for p, q in zip(a.pecas, b.pecas, strict=True):
        assert p.t == q.t and all(np.allclose(x, y) for x, y in zip(p.poligonos, q.poligonos, strict=True))
    larguras = {p.nome: np.ptp(np.vstack(p.poligonos)[:, 1]) for p in a.pecas}
    assert larguras["Pilar mesa ligada"] == pytest.approx(0.150)


def test_o_calculo_e_o_mesmo(biblioteca):  # noqa: F811
    inverter(biblioteca)
    a, b = (lm.calcular(lt.montar(p)).casos[0] for p in _montadas(lt.TOPO))
    assert a.fator == b.fator and [x.tracao for x in a.parafusos.values()] == pytest.approx([x.tracao for x in b.parafusos.values()])


def test_vai_e_volta_do_arquivo_e_o_antigo_abre():
    p = _montadas_uma()
    d = gd.guardar(p)
    assert gd.ler(d).mesa_de_baixo
    d.pop("mesa_de_baixo")
    assert not gd.ler(d).mesa_de_baixo and "mesa_de_baixo" not in gd.guardar(gd.ler(d))     # a assinatura das antigas não muda


def _montadas_uma():
    p = lt.sugerir(lt.TOPO, gd.barra("Viga", VIGA, ACO), gd.barra("Pilar", MONO, ACO), mesa_de_baixo=True)
    p.casos = {"A": (0.0, 0.0, -20.0, 0.0, 10.0, 0.0)}
    return p


@pytest.fixture
def g():
    x = galpao()
    for p in x.e.pilares:
        for lance in p.lances:
            lance.perfil = MONO
    for pav in x.e.pavimentos:
        for v in pav.vigas:
            v.perfil = VIGA
    return x


def test_os_lugares_do_projeto_separam_as_duas_mesas(g):
    achados = [x for x in lp.lugares(g.e) if x.no == lgp.MESA]
    cima, baixo = ([x for x in achados if x.mesa_de_baixo is lado and not x.baixos] for lado in (False, True))
    assert cima and baixo and all(len(x.pontas) == (2 if x.baixos else 1) for x in achados)
    assert all(x.calculavel for x in lp.lugares(g.e))
    lido = leitura(g)
    with pytest.raises(lm.LigacaoInvalida, match="mesmo tipo"):
        lj.nova(lido, [cima[0], baixo[0]])
    novas, _ = lj.sugerir_grupos(lido)
    usadas = {x.entrada.get("mesa_de_baixo", False) for x in novas if x.no == lgp.MESA}
    assert usadas == {False, True}
    for x in novas:
        if x.no == lgp.MESA:
            assert {next(q for q in achados if q.pecas == tuple(y.pecas)).mesa_de_baixo for y in x.lugares} == {x.entrada.get("mesa_de_baixo", False)}


def test_vai_ao_3d_e_pilar_virado_desatualiza(g):
    baixo = next(x for x in lp.lugares(g.e) if x.mesa_de_baixo)
    x = dimensionada(g, _montadas_uma(), [baixo.pecas])
    assert il.mudou_no_lugar(x, baixo) == ""
    importar(g)
    assert do_projeto(g, x.id).lugares[0].macro
    pilar = next(p for p in g.e.pilares if p.id in baixo.pecas)
    pilar.angulo += np.pi
    agora = next(y for y in lp.lugares(g.e) if y.pecas == baixo.pecas)
    assert not agora.mesa_de_baixo and "outra mesa" in il.mudou_no_lugar(x, agora)


def test_calculadora_oferece_a_mesa_de_baixo(qapp, qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    j = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    assert j.mesa_de_baixo.isHidden()
    j.pilar.setCurrentText(MONO)
    assert not j.mesa_de_baixo.isHidden()
    j.mesa_de_baixo.setChecked(True)
    assert j.dados().mesa_de_baixo and j.dados().pilar.secao.nome == MONO
    j.pilar.setCurrentText("W 250 × 73,0")
    assert j.mesa_de_baixo.isHidden() and not j.dados().mesa_de_baixo


def test_a_cantoneira_soldada_cabe_na_mesa_ligada(biblioteca):  # noqa: F811
    """Abas de 80 mm, a alma de 4,8 e os cordões passam de 160 mm: cabem na mesa de 250 e não na de 150."""
    p = lt.sugerir(lt.CANTONEIRAS, gd.barra("Viga", VIGA, ACO), gd.barra("Pilar", MONO, ACO))
    p.casos, p.solda_no_apoio, p.largura_chapa = {"A": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)}, True, 80.0
    assert lt.montar(p).soldas
    p.mesa_de_baixo = True
    with pytest.raises(lt.LigacaoInvalida, match="não cabe na mesa do pilar, de 150 mm"):
        lt.montar(p)


def test_no_3d_os_furos_da_cantoneira_ficam_na_mesa_ligada(g):
    """Colunas a 60 mm do eixo do pilar: na mesa de 150 sobram 15 mm até a borda; na de 250, 65."""
    for x in (x for x in lp.lugares(g.e) if x.no == lgp.MESA and not x.baixos):
        [m] = gl.candidatas(g.e, lgm.CANTONEIRAS, list(x.pecas), {"entre_colunas": 120.0})
        if x.mesa_de_baixo:
            with pytest.raises(lgm.LigacaoInvalida, match="perto demais da borda"):
                gl.gerar(g.e, m)
        else:
            assert gl.gerar(g.e, m).parafusos
