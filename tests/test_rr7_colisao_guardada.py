"""RR.7 (15/12/2026): os avisos da colisão cabo × passiva da Central guardados pelo valor do que a conta lê.

Oráculo: a conta refeita do zero (`_GUARDADOS` vazio) dá os mesmos avisos que a guardada; com o modelo igual a
verificação não roda de novo; um cabo mudado pelos comandos ou um documento da passiva trocado (lista nova de
objetos, como os comandos gravam) refazem a conta, e o resultado é o da conta do zero."""
from __future__ import annotations

import pytest
from test_lajes_protendidas_colisao_passiva import com_passiva  # noqa: F401  (fixture)

from estructo.lajes import colisao_passiva as cp


@pytest.fixture
def contar(monkeypatch):
    chamadas = []
    original = cp.verificar_pavimento

    def conta(*a, **k):
        chamadas.append(1)
        return original(*a, **k)
    monkeypatch.setattr(cp, "verificar_pavimento", conta)
    cp._GUARDADOS.clear()
    yield chamadas
    cp._GUARDADOS.clear()


def _do_zero(proj, ed):
    cp._GUARDADOS.clear()
    return cp.avisos_de_colisao(proj, ed)


def test_modelo_igual_nao_refaz_e_da_o_mesmo(com_passiva, contar):  # noqa: F811
    proj, ed, _pav, _docs = com_passiva
    primeira = cp.avisos_de_colisao(proj, ed)
    assert primeira and len(contar) == 1
    assert cp.avisos_de_colisao(proj, ed) == primeira and len(contar) == 1
    assert _do_zero(proj, ed) == primeira and len(contar) == 2


def test_cabo_ou_documento_mudado_refaz(com_passiva, contar):  # noqa: F811
    from estructo.modelo import comandos as cm
    proj, ed, pav, docs = com_passiva
    antes = cp.avisos_de_colisao(proj, ed)
    dif = cm.alterar(ed, pav.cabos_laje[0].id, alturas=[(0.0, 4.0), (1.0, 4.0)])
    cm.aplicar(ed, dif)
    try:
        n = len(contar)
        depois = cp.avisos_de_colisao(proj, ed)
        assert len(contar) == n + 1 and depois != antes
        assert depois == _do_zero(proj, ed)
    finally:
        cm.aplicar(ed, dif.inversa())
    doc = docs[0]
    objetos = doc.objetos
    doc.objetos = list(objetos[: len(objetos) // 2])          # lista nova, como gravam os comandos
    try:
        n = len(contar)
        cortado = cp.avisos_de_colisao(proj, ed)
        assert len(contar) == n + 1 and cortado == _do_zero(proj, ed)
    finally:
        doc.objetos = objetos
