"""D-2982, D-2983 e D-2984 (VI.11f4c, 24/12/2026): treliçada junto ao pilar e às vigas, como o TQS da OBRA-10.

Oráculos à mão, com as medidas dos .GRE do TQS V25 da obra remontada limpa (só no material privado):
- D-2982 (FOR0007M.GRE, P34): a transversal y = 22,115 vai da face do pilar (18,085) à vigota x = 18,122. A faixa da viga a cortava em
  18,120, a 2 mm da vigota;
- D-2983 (FOR0007MSE.GRE, P34): a transversal que atravessa o pilar vai por RIGID ao nó da viga no centro dele;
- D-2984 (FOR0005M.GRE, L102): a faixa de borda do recorte, com 0,56 m entre as faces das vigas, não tem barra; com blocos de 1,00 m,
  as de 1,39 e 1,41 m de outras duas lajes têm.
"""
from types import SimpleNamespace

import pytest

from estructo.analitico import grelha, modelo_vi, portico
from estructo.modelo import Criterio
from tests import test_vigota_atravessa_pilar_d1976 as d1976

FAIXA = [(18.120, 21.0), (18.310, 21.0), (18.310, 23.0), (18.120, 23.0)]      # viga de 19 cm; a vigota está 2 mm para dentro


def _ate_a_vigota(trecho, faixa=FAIXA, criterio=1.0, trelicada=True):
    g = SimpleNamespace(p=lambda _k: criterio, _nerv={"trelicada": trelicada}, dmin=0.05, _nos_na_faixa={},
                        faixas=[(None, None, None, [faixa])])
    return grelha._Gerador.ate_a_vigota_na_faixa_da_viga(g, "x", 22.115, [trecho], [(18.085, 18.122)], [17.6, 18.122]), g


def test_transversal_chega_a_vigota_dentro_da_faixa_da_viga():
    trechos, g = _ate_a_vigota((18.085, 18.120))
    assert trechos == [(18.085, 18.122)]
    assert g._nos_na_faixa == {("y", 18.122): [22.115]}            # a vigota (direção y) ganha o nó da transversal


@pytest.mark.parametrize("muda", [dict(trecho=(18.0, 18.070)),                 # 5,2 cm antes: mais que os 5 cm
                                  dict(criterio=0.0), dict(trelicada=False),
                                  dict(faixa=[(x + 1.0, y) for x, y in FAIXA])])    # não é a faixa que corta
def test_transversal_fica_onde_estava(muda):
    trecho = muda.pop("trecho", (18.085, 18.120))
    trechos, g = _ate_a_vigota(trecho, **muda)
    assert trechos == [trecho] and g._nos_na_faixa == {}


@pytest.mark.parametrize("comprimento, bloco, criterio, sem_barra",
                         [(0.56, 1.0, 1.0, True), (1.39, 1.0, 1.0, False), (1.41, 1.0, 1.0, False), (1.0, 1.0, 1.0, False),
                          (0.56, 0.0, 1.0, False), (0.56, 1.0, 0.0, False)])
def test_faixa_de_borda_mais_curta_que_o_bloco(comprimento, bloco, criterio, sem_barra):
    g = SimpleNamespace(p=lambda _k: criterio, _laje_atual=SimpleNamespace(
        nervura=SimpleNamespace(forma=SimpleNamespace(comprimento=bloco))))
    contorno = [(0.0, 0.0), (comprimento, 0.0), (comprimento, 0.12), (0.0, 0.12)]
    assert grelha._Gerador._faixa_mais_curta_que_o_bloco(g, "x", 0.06, (contorno, [])) is sem_barra


def _face_no_vi(monkeypatch, criterio):
    """(ids dos nós ligados por elo rígido à face de saída da vigota no P5 da D-1976, Modelo VI)."""
    monkeypatch.setattr(d1976, "_gerar", lambda *a: a)
    proj, ed, cob = d1976._caso()
    ed.modelo_estrutural = "VI"
    proj.criterios.append(Criterio("portico_vi_atravessa_no_central", criterio, "edifício", ed.id))
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == cob.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[(pav, oc, nv, g)], mapas={})
    nos = {n.id: n for n in vi.nos}
    face = next(k for k, n in nos.items() if abs(n.x - 1.05) < 1e-6 and abs(n.y - 1.27) < 1e-6)
    outros = {b.no_j if b.no_i == face else b.no_i for b in vi.barras if b.tipo == "elo_rigido" and face in (b.no_i, b.no_j)}
    centrais = {b.no_j for b in vi.barras if any(o.motivo == "vi_viga_p1_central" for o in b.origem)}
    return outros, centrais, nos


def test_quem_atravessa_o_pilar_vai_ao_no_central_da_viga(monkeypatch):
    outros, centrais, nos = _face_no_vi(monkeypatch, 1.0)
    assert len(outros) == 1 and outros <= centrais
    c = nos[outros.pop()]
    assert (c.x, c.y) == (pytest.approx(1.02), pytest.approx(1.2))


def test_sem_o_criterio_vai_a_um_no_no_vao_da_viga(monkeypatch):
    outros, centrais, nos = _face_no_vi(monkeypatch, 0.0)
    assert len(outros) == 1 and not outros & centrais
    c = nos[outros.pop()]
    assert (c.x, c.y) != (pytest.approx(1.02), pytest.approx(1.2))
