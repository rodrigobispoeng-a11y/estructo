"""VI.11e3j (D-2611): estribos da nervura só no trecho em que V > VRd1, como as faixas de cisalhamento do TQS (FOR####.FAT)."""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tools.obra_padrao_lajes_tqs import projeto_lajes

# faces em 0,1 e 4,9 (meio 2,5), VRd1 = 15 kN; furo no meio do vão, o cortante sobe só junto dele
PERFIL = [(0.1, 12.0), (0.7, 10.0), (1.3, 9.0), (1.9, 12.0), (2.2, 30.0), (2.5, 6.0), (3.7, 5.0), (4.9, 14.0)]


def test_trecho_afastado_do_apoio():
    """À mão: sobe por 15 em 1,9 + 0,3·3/18 = 1,95 e desce em 2,2 + 0,3·15/24 = 2,3875. A regra antiga começava na face, 0,1."""
    ((lado, ini, fim, v),) = nv.trechos_com_estribo(PERFIL, 15.0, 0.1, 4.9, 0.27)
    assert (lado, v) == ("a", 30.0) and ini == pytest.approx(1.95) and fim == pytest.approx(2.3875)
    assert nv.regioes_com_estribo(PERFIL, 15.0, 0.1, 4.9)[0][1] == 0.1


def test_lado_b_e_o_espelho():
    espelho = [(5.0 - u, v) for u, v in PERFIL]
    ((lado, ini, fim, _v),) = nv.trechos_com_estribo(espelho, 15.0, 0.1, 4.9, 0.27)
    assert lado == "b" and ini == pytest.approx(3.05) and fim == pytest.approx(2.6125)


def test_apoio_e_furo_dao_dois_trechos_e_os_vizinhos_viram_um():
    """V = 21 na face, desce a 15 em 0,1 + 0,6·6/11 = 0,42727: longe do trecho do furo. Com junta de 1,6 m (> 1,95 − 0,427) um só."""
    p = [(0.1, 21.0)] + PERFIL[1:]
    r = nv.trechos_com_estribo(p, 15.0, 0.1, 4.9, 0.27)
    assert [(q[1], q[2], q[3]) for q in r] == [(0.1, pytest.approx(0.1 + 0.6 * 6 / 11), 21.0),
                                               (pytest.approx(1.95), pytest.approx(2.3875), 30.0)]
    ((_l, ini, fim, v),) = nv.trechos_com_estribo(p, 15.0, 0.1, 4.9, 1.6)
    assert (ini, v) == (0.1, 30.0) and fim == pytest.approx(2.3875)


def test_trecho_que_passa_do_meio_vai_ate_ele_nos_dois_lados():
    p = [(0.1, 5.0), (2.0, 25.0), (3.0, 25.0), (4.9, 5.0)]
    a, b = nv.trechos_com_estribo(p, 15.0, 0.1, 4.9, 0.27)
    assert a == ("a", pytest.approx(1.05), 2.5, 25.0) and b == ("b", pytest.approx(3.95), 2.5, 25.0)


def test_v_cruza_vrd1_entre_a_ultima_estacao_e_o_meio():
    """V(2,5) = 8 + 32·0,3/0,4 = 32 > 15: o lado a vai de 2,2 + 0,4·7/32 = 2,2875 ao meio."""
    p = [(0.1, 5.0), (2.2, 8.0), (2.6, 40.0), (3.0, 5.0), (4.9, 5.0)]
    a, b = nv.trechos_com_estribo(p, 15.0, 0.1, 4.9, 0.27)
    assert a == ("a", pytest.approx(2.2875), 2.5, pytest.approx(32.0))
    assert (b[0], b[2], b[3]) == ("b", 2.5, 40.0) and b[1] == pytest.approx(2.6 + 0.4 * 25 / 35)


@pytest.mark.parametrize("carga", [5.0, 6.0])
def test_nervura_com_capitel_nao_fica_em_duas_faixas_sobrepostas(carga):
    """Região maciça: nervuras vizinhas com um e com dois trechos no mesmo lado. Na mesma nervura as faixas não se sobrepõem, cada
    estribo está coberto por uma delas, e o trecho junto da região começa na face dela (2,0 e 4,0 m em x; 1,5 e 3,5 m em y)."""
    from tests.test_laje_nervurada_macico import _com_capitel
    nd = _com_capitel(carga, (2, 1.5, 4, 3.5)).nervurada
    faces = {"x": (2.0, 4.0), "y": (1.5, 3.5)}
    vistos = 0
    for d in ("x", "y"):
        for n in nd.nervuras[d]:
            fs = sorted(sorted((f.estribo.inicio, f.estribo.fim)) for f in nd.faixas_estribos if f.direcao == d and n.coord in f.coords)
            assert all(p[1] <= q[0] + 1e-9 for p, q in zip(fs, fs[1:])), (d, n.coord, fs)
            for e in n.estribos:
                u0, u1 = sorted((e.inicio, e.fim))
                if (faces["y" if d == "x" else "x"][0] < n.coord < faces["y" if d == "x" else "x"][1]):
                    assert not any(1e-6 < (e.inicio - f if e.lado == "a" else f - e.inicio) < 0.2 for f in faces[d])
                assert any(a <= u0 + 1e-9 and u1 <= b + 1e-9 for a, b in fs)
                vistos += 1
    assert vistos


def test_perto_da_face_comeca_nela():
    """Sobe por 15 em 0,2: a 0,10 m da face, menos que d = 0,27 m."""
    p = [(0.1, 14.0), (0.3, 16.0), (0.7, 10.0), (2.5, 0.0), (4.9, 0.0)]
    ((_l, ini, _f, _v),) = nv.trechos_com_estribo(p, 15.0, 0.1, 4.9, 0.27)
    assert ini == 0.1


@pytest.fixture(scope="module")
def l5():
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    lajes = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    return next(lp for lp in lajes if lp.nome == "L5")


# FOR0003.FAT do TQS V26.8: (linha y, de, até) das nervuras junto do furo da L5, m
FAT = [(6.265, 6.80, 7.10), (6.265, 7.90, 8.20), (6.865, 6.80, 7.10), (6.865, 7.90, 8.20),
       (8.065, 6.80, 7.10), (8.065, 7.90, 8.20), (8.665, 6.80, 7.10), (8.665, 7.90, 8.20)]


@pytest.mark.parametrize("y,de,ate", FAT)
def test_trechos_da_l5_como_o_tqs(l5, y, de, ate):
    """O TQS vai de nó a nó da malha; o Estructo interpola: até 6 cm de diferença, sempre para mais (cobre o trecho todo do TQS,
    a menos de 1 mm)."""
    n = next(n for n in l5.nervurada.nervuras["x"] if abs(n.coord - y) < 0.01)
    e = next(e for e in n.estribos if min(e.inicio, e.fim) < ate and max(e.inicio, e.fim) > de)
    u0, u1 = sorted((e.inicio, e.fim))
    assert de - 0.06 <= u0 <= de + 0.001 and ate - 0.001 <= u1 <= ate + 0.06
    assert e.ok


def test_faixa_do_grupo_cobre_cada_nervura(l5):
    nd = l5.nervurada
    for n in (n for ns in nd.nervuras.values() for n in ns):
        for e in n.estribos:
            f = next(f.estribo for f in nd.faixas_estribos if f.lado == e.lado and n.coord in f.coords
                     and min(f.estribo.inicio, f.estribo.fim) <= min(e.inicio, e.fim) + 1e-9
                     and max(f.estribo.inicio, f.estribo.fim) >= max(e.inicio, e.fim) - 1e-9)
            assert f.asw_adotada >= max(e.asw_calc, e.asw_min) - 1e-9


def test_criterio_volta_a_regra_do_apoio():
    from estructo import criterios as cr
    c = cr.POR_CHAVE["lajes_nervurada_estribo_trecho"]
    assert c.padrao == nv.TRECHO_V and tuple(c.opcoes) == (nv.TRECHO_V, nv.TRECHO_APOIO)
