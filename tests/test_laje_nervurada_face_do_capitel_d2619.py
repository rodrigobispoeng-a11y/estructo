"""VI.11e3q (D-2619): a barra da grelha entre a face do capitel e a primeira cubeta conta no VSd dos estribos da nervura, como nas faixas
de cisalhamento do TQS (FOR0003.FAT do modelo-padrão de geometria especial, capitel de 11,10 a 12,90 m)."""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tests.test_laje_nervurada_estribo_regiao_macica_d2613 import lisa  # noqa: F401  (a laje, processada uma vez)
from tools.obra_padrao_geo_tqs import projeto_geometria


@pytest.mark.parametrize("linha,vsd", [(6.305, 56.55), (5.695, 30.60)])
def test_vsd_da_barra_que_sai_do_capitel(lisa, linha, vsd):  # noqa: F811
    """O .FAT vai de 12,882 a 13,571 m nas duas. A cubeta começa em 13,024, e o cortante muda no nó de 12,962: na y = 6,305, de 57 para
    26 kN. Os estribos seguem da face da cubeta para fora (D-2613), com o VSd da barra que sai do capitel."""
    n = next(n for n in lisa[0].nervuras["x"] if abs(n.coord - linha) < 0.01)
    (e,) = [e for e in n.estribos if 12.8 < min(e.inicio, e.fim) < 13.5]
    assert e.vsd == pytest.approx(vsd, rel=0.015) and n.v >= e.vsd - 1e-9 and e.ok
    assert (e.inicio, e.fim) == (pytest.approx(13.024, abs=2e-3), pytest.approx(13.571, abs=0.02))


def test_barras_do_capitel_nao_contam():
    """Capitel de 1 a 3, região até as cubetas em 0,9 e 3,1. A barra de 0,4 a 1,02 sai do capitel e vale até 0,95: V na parte entre 0,9 e
    1,02. A de 1,02 a 2,98 (V = 90) é do capitel. À direita, a de 2,98 a 3,05 vale 40 e a seguinte, já na cubeta, 12 em 3,1."""
    barras = [[(0.4, 10.0), (0.95, 21.0), (1.02, 22.4)], [(1.02, 90.0), (2.98, 90.0)], [(2.98, 40.0), (3.05, 39.0)],
              [(3.05, 13.0), (3.1, 12.0), (3.6, 2.0)]]
    assert nv.cortantes_na_face(barras, (1.0, 3.0), (0.9, 3.1)) == (pytest.approx(22.4), pytest.approx(40.0))
    # a região que não passou da face do capitel não muda: o perfil já tem as estações da barra
    assert nv.cortantes_na_face(barras, (1.0, 3.0), (1.0, 3.0)) == (0.0, 0.0)
    assert nv.cortantes_na_face([], (1.0, 3.0), (0.9, 3.1)) == (0.0, 0.0)


def test_nervura_com_dois_estribos_na_face(lisa):  # noqa: F811
    """Na x = 6,257 o V só passa do VRd1 (25,3 kN) junto do nó de 5,086 (25,17 kN no .FAT, de 4,476 a 5,086): dois estribos, o mínimo."""
    n = next(n for n in lisa[0].nervuras["y"] if abs(n.coord - 6.257) < 0.01)
    (e,) = [e for e in n.estribos if 4.4 < min(e.inicio, e.fim) < 5.1]
    assert e.vsd == pytest.approx(25.17, rel=0.015) and e.quantidade == 2 and e.inicio == pytest.approx(5.023, abs=2e-3)


def test_parcela_da_vizinha_continua_somada():
    """A nervura tem 20 kN na face em 3,0 (entre 22 e 18) e a vizinha soma 5: perfil 25. A barra que sai do capitel tem 50: 50 + 5 = 55. A
    face em 1,0, com menos que os 30 dela, não muda. Fora das faces, nada muda."""
    proprio = [(0.0, 30.0), (1.0, 30.0), (2.5, 22.0), (3.5, 18.0)]
    perfil = [(1.0, 30.0), (3.0, 25.0), (3.5, 23.0)]
    assert nv.elevar_nas_faces(perfil, proprio, [(1.0, 28.0), (3.0, 50.0), (3.0, 40.0)]) == [(1.0, 30.0), (3.0, pytest.approx(55.0)),
                                                                                              (3.5, 23.0)]
    assert nv.elevar_nas_faces(perfil, [], [(3.0, 50.0)]) == perfil and nv.elevar_nas_faces(perfil, proprio, []) == perfil


def test_furo_na_linha_do_capitel(monkeypatch):
    """Furo de 14,5 a 15,4 m na y = 6,305: o trecho de lá do furo não recebe o V da face do capitel, em 13,024. O V dele é o dos
    próprios estribos, e fica abaixo do V da face, do outro lado do furo."""
    negativo = nv.tl.negativo
    monkeypatch.setattr(nv.tl, "negativo", lambda p, l, d, m, *a, **k: negativo(p, l, d, min(m, 1.0), *a, **k))
    ed = (proj := projeto_geometria()).edificios[0]
    laje, meia = ed.pavimentos[1].lajes[0], 0.27
    laje.furos.append([(14.5, 5.9), (15.4, 5.9), (15.4, 6.8), (14.5, 6.8)])
    laje.nervura.vazios = [v for v in laje.nervura.vazios if not (14.5 - meia < v.centro[0] < 15.4 + meia and
                                                                5.9 - meia < v.centro[1] < 6.8 + meia)]
    (lp,) = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    ns = [n for n in lp.nervurada.nervuras["x"] if abs(n.coord - 6.305) < 0.01 and not n.faixa]
    depois = [n for n in ns if n.pontas[0] is not None and n.pontas[0] > 15.0]
    antes = [e for n in ns for e in n.estribos if abs(e.inicio - 13.024) < 2e-3]
    assert len(depois) == 1 and len(antes) == 1
    assert depois[0].v == pytest.approx(max(e.vsd for e in depois[0].estribos)) and depois[0].v < antes[0].vsd - 0.5
