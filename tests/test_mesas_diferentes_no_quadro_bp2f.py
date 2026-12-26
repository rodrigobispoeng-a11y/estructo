"""BP.2f: I de mesas diferentes no joelho e na cumeeira (D-3930). Oráculos à mão com o MONO (250 × 16 em cima, 150 × 12,5 embaixo, alma de 471,5 × 8,
h = 500; o centroide a 302,3 mm da face de baixo) e o pilar de mesas trocadas, que ligado na mesa de cima é a mesma peça."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as sc
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from test_i_mono_e_t_bp2c import MONO, biblioteca  # noqa: F401
from test_i_mono_e_t_saidas_bp2c import INVERTIDO, inverter
from test_joelho_e_cumeeira_as4h import cantos, chapa, fazer, portico

pytestmark = pytest.mark.usefixtures("biblioteca")
ACO = "ASTM A572 Gr. 50"
VIGA, PILAR = "W 360 × 44,6", "W 360 × 64,0"
Q = (4000 * 492 + 1875 * 6.25 + 3772 * 248.25) / 9647 / 1000 - 0.250          # m, do meio da altura ao centroide, para a mesa larga
CASO = (-40.0, 0.0, -20.0, 0.0, 30.0, 0.0)


def quadro(tipo=lt.JOELHO, viga=VIGA, pilar=PILAR, baixo=False, casos=CASO, **k) -> lt.Parametros:
    q = po.Portico(**{"angulo": 5.71, "misula": po.NENHUMA, **k}) if tipo == lt.JOELHO else po.Portico(**{"angulo": -5.71, "chapa": po.DIAGONAL, "misula": po.NENHUMA, **k})
    p = po.sugerir(tipo, gd.barra("Viga", viga, ACO), gd.barra("Pilar", pilar, ACO) if tipo == lt.JOELHO else None, q, mesa_de_baixo=baixo)
    p.casos = {"A": casos}
    return p


def largura(g, nome: str) -> float:
    return float(np.ptp(np.vstack(g.peca(nome).poligonos)[:, 1]))


def lugar(g, nome: str) -> np.ndarray:
    return np.vstack(g.peca(nome).poligonos).mean(0)


# --- que mesa fica de cada lado -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("chapa_", [po.VERTICAL, po.HORIZONTAL, po.DIAGONAL])
@pytest.mark.parametrize("baixo", [False, True])
def test_a_mesa_ligada_do_pilar_e_a_de_dentro(chapa_, baixo):
    """A viga sai para +X: a mesa de dentro do pilar é a de x maior. A de cima do cadastro, de 250, liga-se, ou a de baixo, de 150, quando se pede."""
    g = lt.montar(quadro(pilar=MONO, baixo=baixo, chapa=chapa_))
    mesas = sorted((x.nome for x in g.pecas if x.barra == "Pilar" and "mesa" in x.nome), key=lambda n: lugar(g, n)[0])
    assert [largura(g, n) for n in mesas] == pytest.approx([0.250, 0.150] if baixo else [0.150, 0.250])
    assert [g.peca(n).t for n in mesas] == pytest.approx([0.016, 0.0125] if baixo else [0.0125, 0.016])
    lm.malhar(g)


@pytest.mark.parametrize("tipo, chapa_", [(lt.JOELHO, po.VERTICAL), (lt.JOELHO, po.HORIZONTAL), (lt.JOELHO, po.DIAGONAL), (lt.CUMEEIRA, po.DIAGONAL), (lt.CUMEEIRA, po.VERTICAL)])
def test_a_mesa_de_cima_da_viga_fica_em_cima(tipo, chapa_):
    g = lt.montar(quadro(tipo, viga=MONO, pilar="W 530 × 82,0", chapa=chapa_))
    for barra in {x.barra for x in g.pecas if x.barra.startswith("Viga")}:
        mesas = sorted((x.nome for x in g.pecas if x.barra == barra and "mesa" in x.nome), key=lambda n: lugar(g, n)[2])
        assert [largura(g, n) for n in mesas] == pytest.approx([0.150, 0.250]) and [g.peca(n).t for n in mesas] == pytest.approx([0.0125, 0.016])
    lm.malhar(g)


@pytest.mark.parametrize("chapa_", [po.VERTICAL, po.HORIZONTAL, po.DIAGONAL])
def test_pilar_ligado_na_mesa_de_baixo_e_o_de_mesas_trocadas(biblioteca, chapa_):  # noqa: F811
    inverter(biblioteca)
    p, q = quadro(pilar=MONO, baixo=True, chapa=chapa_), quadro(pilar=INVERTIDO, chapa=chapa_)
    assert p.mesa_de_baixo and p.furos == q.furos and (p.solda_mesa, p.enrijecedores, p.portico) == (q.solda_mesa, q.enrijecedores, q.portico)
    a, b = lt.montar(p), lt.montar(q)
    for x, y in zip(a.pecas, b.pecas, strict=True):
        assert (x.nome, x.t) == (y.nome, y.t) and all(np.allclose(u, v) for u, v in zip(x.poligonos, y.poligonos, strict=True))
    for x, y in zip(a.extremos, b.extremos, strict=True):
        assert x.origem == pytest.approx(y.origem) and x.eixos == pytest.approx(y.eixos)


def test_a_misula_leva_a_mesa_do_lado_dela():
    """Embaixo da viga, a mísula cortada do próprio perfil sai com a mesa de baixo dele, de 150 × 12,5; em cima, com a de cima. A de chapas parte dessas medidas."""
    for lado, b, t in ((po.EMBAIXO, 0.150, 0.0125), (po.EM_CIMA, 0.250, 0.016)):
        p = quadro(viga=MONO, pilar="W 530 × 82,0", misula=po.CORTADA, misula_lado=lado)
        assert (p.portico.misula_b, p.portico.misula_tf) == pytest.approx((1000 * b, 1000 * t))
        g = lt.montar(p)
        assert largura(g, "Mísula, mesa") == pytest.approx(b) and g.peca("Mísula, mesa").t == pytest.approx(t)
        lm.malhar(g)


# --- a força axial no centroide (D-3574) ---------------------------------------------------------------------------------
@pytest.mark.parametrize("chapa_", [po.VERTICAL, po.DIAGONAL])
def test_a_forca_da_viga_entra_no_centroide(chapa_):
    """O ponto de aplicação sobe `Q` do meio da altura, na perpendicular ao eixo da viga: para cima é para o lado da mesa larga."""
    a = math.radians(5.71)
    g = lt.montar(quadro(viga=MONO, pilar="W 530 × 82,0", chapa=chapa_))
    x = next(x for x in g.extremos if x.barra == "Viga")
    n = np.array([-math.sin(a), 0.0, math.cos(a)])
    faces = [float(lugar(g, f"Viga mesa {m}") @ n) + k * g.peca(f"Viga mesa {m}").t / 2 for m, k in (("superior", 1), ("inferior", -1))]
    meio = sum(faces) / 2
    assert Q == pytest.approx(0.0523, abs=1e-4)
    assert (float(x.aplicacao @ n) - meio, float(x.origem @ n) - meio) == pytest.approx((Q, Q), abs=1e-6)


@pytest.mark.parametrize("baixo, sinal", [(False, 1), (True, -1)])
def test_o_apoio_do_pilar_fica_no_centroide(baixo, sinal):
    g = lt.montar(quadro(pilar=MONO, baixo=baixo))
    x = next(x for x in g.extremos if x.barra == "Pilar")
    assert x.origem[0] == pytest.approx(sinal * Q, abs=1e-6)


def test_viga_por_cima_do_pilar_recebe_a_forca_no_centroide():
    """Com a chapa deitada, os esforços são da viga e entram no eixo dela: `Q` acima do meio, do lado da mesa larga, que está em cima."""
    a = math.radians(5.71)
    n = np.array([-math.sin(a), 0.0, math.cos(a)])
    g = lt.montar(quadro(viga=MONO, chapa=po.HORIZONTAL))
    x = next(x for x in g.extremos if x.barra == "Viga")
    faces = [float(lugar(g, q.nome) @ n) + k * q.t / 2 for q, k in zip(sorted((q for q in g.pecas if q.barra == "Viga" and "mesa" in q.nome), key=lambda q: -lugar(g, q.nome)[2]), (1, -1))]
    assert (float(x.aplicacao @ n) - sum(faces) / 2, float(x.origem @ n) - sum(faces) / 2) == pytest.approx((Q, Q), abs=1e-6)


def test_tracao_no_centroide_nao_flete():
    """Duas vigas em linha, soldadas na mesma chapa, só com N = 965 kN: σ = N/A = 965/0,009647 = 100 MPa nas duas mesas e na alma, longe da chapa."""
    p = quadro(lt.CUMEEIRA, viga=MONO, casos=(964.7, 0.0, 0.0, 0.0, 0.0, 0.0), angulo=0.0, angulo_outro=0.0, parafusada=False)
    g = lt.montar(p)
    r = lm.calcular(g, rigidez=False)
    x = r.nos[r.quads].mean(axis=1)
    longe = np.abs(x[:, 0] - 0.30) < 0.06
    nomes = np.array([q.nome for q in g.pecas])[r.peca_do_elemento]
    for m in ("Viga mesa superior", "Viga mesa inferior", "Viga alma"):
        assert float(np.mean(r.casos[0].von_mises[longe & (nomes == m)])) == pytest.approx(100.0, rel=0.03), m


# --- arquivo ----------------------------------------------------------------------------------------------------------------
def test_vai_e_volta_do_arquivo():
    p = quadro(viga=MONO, pilar=MONO, baixo=True)
    d = gd.guardar(p)
    q = gd.ler(d)
    assert q.mesa_de_baixo and gd.guardar(q) == d
    a, b = lt.montar(p), lt.montar(q)
    assert all(np.allclose(u, v) for x, y in zip(a.pecas, b.pecas, strict=True) for u, v in zip(x.poligonos, y.poligonos, strict=True))


# --- viga dos dois lados do pilar -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("baixo", [False, True])
def test_joelho_dos_dois_lados_no_pilar_de_mesas_diferentes(baixo):
    """A viga desta liga-se na mesa pedida e a outra na que sobra; a chapa de cada uma encosta na face dela, a 250 mm do meio do pilar. Os enrijecedores
    cabem na mesa estreita: (150 − 8)/2 = 71 mm."""
    p = quadro(pilar=MONO, baixo=baixo)
    p = po.sugerir_outra(p)
    p.outra.casos = {"A": CASO}
    g = lt.montar(p)
    ligada, tras = ("Pilar mesa ligada", "Pilar mesa de trás")
    assert (largura(g, ligada), largura(g, tras)) == pytest.approx((0.150, 0.250) if baixo else (0.250, 0.150))
    for nome, sinal in (("Chapa de topo", 1), ("Chapa de topo" + lt.OUTRO, -1)):
        c = g.peca(nome)
        assert sinal * c.poligonos[0][0, 0] - c.t / 2 == pytest.approx(0.250, abs=1e-6)
        ys = {round(abs(float(x.centro[1])), 4) for x in g.parafusos if nome in x.pecas}
        assert max(ys) + 0.022 < (largura(g, ligada) if sinal > 0 else largura(g, tras)) / 2          # os furos cabem na mesa de cada lado
    assert all(np.ptp(q.poligonos[0][:, 1]) == pytest.approx(0.071, abs=1e-6) for q in g.pecas if q.nome.startswith("Enrijecedor"))
    lm.malhar(g)
    # vista do outro lado, sozinha, a ligação da outra é a do pilar ligado na outra mesa, e assim vai para o arquivo
    la = po.do_outro_lado(p).p
    assert la.mesa_de_baixo is not baixo and gd.ler(gd.guardar(la)).mesa_de_baixo is not baixo


# --- no 3D ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("vira", [False, True])
def test_joelho_no_3d_na_mesa_a_que_a_viga_chega(vira):
    g = portico(coluna=MONO, viga=MONO)
    if vira:
        g.C1.angulo += math.pi
    x, = fazer(g, lgm.JOELHO, g.C1, g.V1, misula=lgm.MISULA_EMBAIXO)
    assert not x.problema
    lido, = (y for y in lp.lugares(g.e) if set(y.pecas) == {g.C1.id, g.V1.id})
    assert lido.no == lgp.JOELHO and lido.quadro.medidas().mesa_de_baixo is lido.mesa_de_baixo
    c = cantos(chapa(g, x, "CH"))
    assert (c[:, 0].min(), np.ptp(c[:, 1])) == pytest.approx((0.250, 0.270), abs=1e-6)
    en = cantos(chapa(g, x, "EN1"))
    assert np.ptp(en[:, 0]) == pytest.approx(0.500 - 0.0285, abs=2e-4) and np.ptp(en[:, 1]) == pytest.approx(0.071, abs=2e-4)


def test_as_duas_posicoes_do_pilar_sao_grupos_diferentes():
    """Os dois pilares nascem com a mesa de cima para +X: a viga do primeiro chega a ela, e a do segundo, à de baixo. Virado o primeiro, são o mesmo detalhe."""
    g = portico(coluna=MONO, viga=VIGA)
    joelhos = lambda: [next(y for y in lp.lugares(g.e) if set(y.pecas) == {c.id, v.id}) for c, v in ((g.C1, g.V1), (g.C2, g.V2))]  # noqa: E731
    a, b = joelhos()
    assert a.mesa_de_baixo is not b.mesa_de_baixo and a.forma != b.forma
    assert a.quadro.partida().mesa_de_baixo is a.mesa_de_baixo
    assert "outra mesa" in a.quadro.medidas().difere(b.quadro.medidas())
    g.C1.angulo += math.pi
    a, b = joelhos()
    assert a.mesa_de_baixo and b.mesa_de_baixo and a.forma == b.forma


def test_cumeeira_no_3d():
    g = portico(viga=MONO)
    x, = fazer(g, lgm.CUMEEIRA, g.V1, g.V2, misula=lgm.SEM_MISULA)
    assert not x.problema
    lido, = (y for y in lp.lugares(g.e) if set(y.pecas) == {g.V1.id, g.V2.id})
    assert lido.no == lgp.CUMEEIRA


def test_viga_de_cabeca_para_baixo_diz_o_motivo():
    g = portico(viga=MONO)
    g.V1.angulo += math.pi
    lido, = (y for y in lp.lugares(g.e) if set(y.pecas) == {g.C1.id, g.V1.id})
    assert not lido.calculavel and "virada" in lido.motivo
    with pytest.raises(cm.ComandoRecusado, match="virada"):
        g.h.executar(lgm.lancar(g.e, lgm.LigacaoMetalica("JO1", lgm.JOELHO, [g.V1.id, g.C1.id])))


def test_a_calculadora_oferece_a_mesa_de_baixo_no_joelho(qapp, qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    j = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    j.tipo.setCurrentIndex(j.tipo.findData(lt.JOELHO))
    j.pilar.setCurrentText(MONO)
    assert not j.mesa_de_baixo.isHidden()
    j.mesa_de_baixo.setChecked(True)
    p = j.dados()
    assert p.mesa_de_baixo and max(y for y, _z in p.furos.posicoes) < 75.0 - 20.0
    lm.malhar(lt.montar(p))
    j.posicao_chapa.setCurrentIndex(j.posicao_chapa.findData(po.DIAGONAL))
    assert j.dados().mesa_de_baixo
