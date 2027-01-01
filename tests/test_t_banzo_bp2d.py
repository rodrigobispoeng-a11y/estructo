"""BP.2d: o T como banzo de treliça: no lançamento pronto, na tesoura e no nó calculado. Oráculos: geometria à mão e equilíbrio."""
from __future__ import annotations

import itertools
import math

import numpy as np
import pytest
from shapely.geometry import Polygon

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.geometria import booleanas
from estructo.geometria import volumetria as gv
from estructo.modelo import parametricos as pm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import trelicas_cobertura as tc
from test_i_mono_e_t_bp2c import TS, WT, biblioteca  # noqa: F401
from test_perfis_metalicos_n8 import MODELOS, REAIS, _dentro

pytestmark = pytest.mark.usefixtures("biblioteca")
ACO = lm.Aco("ASTM A36", 250.0, 400.0)
L2, L25 = 'L 2" × 3/16"', 'L 2.1/2" × 1/4"'
COM_T = {**REAIS, "perfil_banzo": TS, "perfil_diagonal": L2, "perfil_montante": L2, "perfil_extremo": L2}


# --- a treliça pronta ----------------------------------------------------------------------------------------------------
def test_a_lista_dos_banzos_traz_os_t():
    assert {TS, WT} <= set(pf.opcoes("perfis dos banzos")) and not {TS, WT} & set(pf.opcoes("perfis da alma"))


def test_mesa_para_fora_e_as_cantoneiras_dos_dois_lados_da_alma():
    """T 200 × 150, alma 6,3 e mesa 9,5. O eixo passa a 100 mm da face da mesa; embaixo, a mesa vai de z = 0 a 9,5 mm. O par encosta na alma
    (y = ±3,15) e vai até 3,15 + 50,8 = 53,95 mm; o montante vai de mesa a mesa: 1000 + 2·(100 − 9,5) = 1181 mm."""
    objs = pm.instanciar(MODELOS["Treliça Pratt, banzos paralelos"], {**COM_T, "vao": 6, "altura": 1, "montantes": 3})
    inferior, superior = objs[:2]
    assert _dentro(inferior, 2, 0.07, 0.005) and not _dentro(inferior, 2, 0.07, 0.012) and _dentro(inferior, 2, 0, 0.199)
    assert _dentro(superior, 2, 0.07, 1.195) and not _dentro(superior, 2, 0.07, 1.188) and _dentro(superior, 2, 0, 1.001)
    p = pf.perfil(L2)
    area = 1e6 * Polygon(pf.contorno(p)).area                                  # com os raios da cantoneira
    for o in (o for o in objs if o.atributos["Peça"] == "Montante"):
        ys = np.array(gv.malha(o, 0.0, 12)[0])[:, 1]
        assert (min(ys), max(ys)) == pytest.approx((-0.05395, 0.05395)) and np.abs(ys).min() == pytest.approx(0.00315)
        assert gv.volume(o) * 1e9 == pytest.approx(2 * area * 1181, rel=1e-4)
    assert gv.volume(inferior) * 1e9 == pytest.approx((150 * 9.5 + 190.5 * 6.3) * (6000 + 50.8), rel=1e-6)


def test_as_pecas_nao_se_atravessam():
    for nome, d in MODELOS.items():
        try:
            objs = pm.instanciar(d, {**COM_T, **({"altura_inicial": 0.6} if "altura_inicial" in {p.nome for p in d.parametros} else {})})
        except ValueError as erro:
            assert "aumente a altura" in str(erro) or "diminua" in str(erro)
            continue
        solidos = [booleanas._solido(*gv.malha(o, 0.0, 12)) for o in objs]
        for (i, a), (j, b) in itertools.combinations(enumerate(solidos), 2):
            pecas = {objs[i].atributos["Peça"], objs[j].atributos["Peça"]}
            if pecas == {"Banzo inferior", "Banzo superior"} or (pecas == {"Diagonal"} and "em X" in nome):
                continue
            assert (a ^ b).volume() < 5e-7, (nome, objs[i].nome, objs[j].nome)


def test_cortes_da_janela():
    d = MODELOS["Treliça Pratt, banzos paralelos"]
    dims = {k: pm.medida(v, pm.valores_da_definicao(d, COM_T)) for k, v in d.partes[0].dimensoes.items()}
    banzo, diagonal, *_ = tc.secoes_do_no(dims)
    na_ponta = [x for x, y in banzo[1][0] if y == pytest.approx(0.1)]                   # a da alma, para dentro da treliça
    assert sorted(na_ponta) == pytest.approx([-0.00315, 0.00315])
    assert len(banzo[2]) == 2 and min(abs(x) for c in banzo[2] for x, _y in c) == pytest.approx(0.00315)
    assert len(diagonal[1]) == 1 and sorted({round(x, 5) for x, _y in diagonal[1][0]}) == [-0.00315, 0.00315]


def test_tesoura_vira_o_t_do_banzo_de_baixo():
    from estructo.modelo import conjuntos_metalicos as cm
    c = cm.ConjuntoMetalico(tipo=cm.TESOURA, pontos=[(0.0, 0.0, 6.0), (12.0, 0.0, 6.0)],
                            parametros={"banzo_superior": TS, "banzo_inferior": TS, "montante_do_apoio": "W 150 × 22,5"})
    barras = cm.gerar(c)
    angulos = {k[:2]: b.angulo for k, b in barras.items() if b.perfil == TS}
    assert angulos == {"BS": 0.0, "BI": pytest.approx(math.pi)}


# --- o nó calculado ------------------------------------------------------------------------------------------------------
def _no(forcas=(60.0, -60.0), angulos=(45, -45), banzo=WT):
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", se.secao(banzo), ACO),
                   diagonais=[lt.Diagonal(lt.Barra(f"D{k}", se.secao(L25), ACO), a) for k, a in enumerate(angulos, 1)])
    p.casos = {"A": tuple(forcas)}
    return p


def test_pecas_do_no_no_lugar():
    """A mesa fica para trás e a chapa continua a alma, no mesmo plano, a partir da ponta dela; os eixos cruzam-se no centroide do T."""
    p = _no()
    s, g = p.pilar.secao, lt.montar(p)
    chapa, alma = g.peca(lt.CHAPA_DE_NO), g.peca("Banzo alma")
    assert alma.poligonos[0][:, 0].max() == pytest.approx(s.h / 2) == pytest.approx(chapa.poligonos[0][:, 0].min())
    assert np.ptp(chapa.poligonos[0][:, 1]) == 0 == np.ptp(alma.poligonos[0][:, 1])
    mesa = next(q for q in g.pecas if q.barra == "Banzo" and abs(q.normal[0]) > 0.9)
    assert mesa.poligonos[0][0, 0] == pytest.approx(-(s.h - s.tf) / 2)
    assert p.no_x == pytest.approx(1000 * s.yg) and not g.soldas
    na_ponta = chapa.poligonos[0][np.isclose(chapa.poligonos[0][:, 0], s.h / 2)]
    assert np.ptp(na_ponta[:, 2]) == pytest.approx(p.altura_chapa / 1000)


def test_a_malha_continua_da_alma_para_a_chapa():
    """Penetração total: as duas peças têm os mesmos nós na linha da solda."""
    p = _no()
    g = lt.montar(p)
    x = p.pilar.secao.h / 2
    r = lm.calcular(g)
    de = lambda nome: {int(k) for q, i in zip(r.quads, r.peca_do_elemento) if g.pecas[i].nome == nome for k in q  # noqa: E731
                       if abs(r.nos[k][0] - x) < 1e-6 and abs(r.nos[k][2]) < p.altura_chapa / 2000 - 1e-6}
    assert de("Banzo alma") == de(lt.CHAPA_DE_NO) and len(de("Banzo alma")) >= 3


def test_equilibrio_e_banzo_sem_giro_com_os_eixos_no_centroide():
    """±45° com +60 e −60 kN: 60·√2 = 84,853 kN ao longo do banzo, sem nada na transversal; o par simétrico +60 e +60 só puxa a transversal."""
    r = lm.calcular(lt.montar(_no())).casos[0]
    assert r.fator == 1.0 and r.reacoes.reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx([0.0, 0.0, -84.853], abs=0.02)
    r = lm.calcular(lt.montar(_no((60.0, 60.0)))).casos[0]
    assert r.reacoes.reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx([-84.853, 0.0, 0.0], abs=0.02)


def test_t_so_como_banzo_e_i_segue_como_era():
    p = _no(banzo="W 250 × 73,0")
    assert lt.montar(p).soldas and p.no_x == pytest.approx(500 * p.pilar.secao.h)
    with pytest.raises(lm.LigacaoInvalida):
        lt.montar(lt.sugerir(lt.TOPO, lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao(WT), ACO)))


def test_calculadora(qapp, qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as tela
    j = tela.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    j.tipo.setCurrentIndex(j.tipo.findData(lt.TRELICA))
    j.banzo.setCurrentIndex(j.banzo.findData("T"))
    assert j.pilar.currentText() in (TS, WT) and j.apoio.isHidden()
    j.pilar.setCurrentText(WT)
    p = j.dados()
    assert (p.pilar.nome, p.pilar.secao.forma, p.apoio) == ("Banzo", "T", lt.MESA)
    assert lt.montar(p).peca(lt.CHAPA_DE_NO)


def test_perfil_apagado_da_biblioteca_com_a_calculadora_aberta(qapp, qtbot):
    """Vira aviso na tela, e não um erro solto."""
    from estructo.aco import biblioteca as bb
    from estructo_ui.janelas import calculadora_ligacao_metalica as tela
    j = tela.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    j.tipo.setCurrentIndex(j.tipo.findData(lt.TRELICA))
    j.banzo.setCurrentIndex(j.banzo.findData("T"))
    bb.usar(bb.Biblioteca())
    assert not j.atualizar_previa() and not j.calcular()
