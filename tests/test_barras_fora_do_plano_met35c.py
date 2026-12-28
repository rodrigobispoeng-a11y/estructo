"""MET.35c: escolher quais peças não recebem a carga em plano. Oráculos de estática à mão, nos comentários."""
from __future__ import annotations

import pytest

from estructo.analitico import cargas_em_planos as cp
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import nos_metalicos as nm
from tests.test_cargas_3d_met35 import RETANGULO, _grade, _plano
from tests.test_nos_e_barras_met20g import _b, _vazio


def _kn(c, e):
    """kN por peça, na direção da carga."""
    return {i: sum((w0 + w1) / 2 * (s1 - s0) for s0, w0, s1, w1 in t) for (i, _o), t in cp.repartir(c, c3.caminhos(e))[0].items()}


def _tres():
    """Barras de 6 m em y = 0, 2 e 4 m, com 3 kN/m² em 6 × 4 m: 72 kN."""
    _p, e = _vazio()
    barras = _grade(e, (0.0, 6.0), (0.0, 2.0, 4.0))
    return e, barras, _plano(e, RETANGULO, valor=3.0)


def test_a_barra_tirada_passa_a_carga_as_vizinhas():
    """Com as três, 18, 36 e 18 kN. Sem a do meio, o vão passa a 4 m e cada borda leva 3 × 4 / 2 × 6 = 36 kN; a soma continua 72."""
    e, (a, meio, b), c = _tres()
    assert _kn(c, e) == pytest.approx({a.id: 18.0, meio.id: 36.0, b.id: 18.0})
    dif = c3.trocar_quem_recebe(e, c.id, [meio.id])
    cm.aplicar(e, dif)
    c, = e.cargas_de_plano
    assert c.nao_recebem == [meio.id] and _kn(c, e) == pytest.approx({a.id: 36.0, b.id: 36.0})
    assert cp.no_painel(c, c3.caminhos(e)) == ({a.id, b.id}, {meio.id})
    cm.reverter(e, dif)
    assert _kn(e.cargas_de_plano[0], e) == pytest.approx({a.id: 18.0, meio.id: 36.0, b.id: 18.0})


def test_tirar_a_da_borda_deixa_o_balanco_na_seguinte():
    """Sem a de y = 0: na faixa, 3 × 4 = 12 kN/m; a de y = 4 leva só metade do vão de 2 m, 3 kN/m, e a do meio 9: 54 e 18 kN em 6 m."""
    e, (a, meio, b), c = _tres()
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [a.id]))
    assert _kn(e.cargas_de_plano[0], e) == pytest.approx({meio.id: 54.0, b.id: 18.0})


def test_contraventamento_fica_de_fora_e_volta_quando_escolhido():
    """O lugar do contraventamento no meio do painel: fora pela função; escolhido, leva os 36 kN da barra do meio."""
    _p, e = _vazio()
    a, b = _grade(e, (0.0, 6.0), (0.0, 4.0))
    x = _b(e, (0.0, 2.0, 5.0), (6.0, 2.0, 5.0), funcao="Contraventamento")
    c = _plano(e, RETANGULO, valor=3.0)
    assert cp.no_painel(c, c3.caminhos(e)) == ({a.id, b.id}, {x.id})
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [x.id]))
    c, = e.cargas_de_plano
    assert (c.nao_recebem, c.recebem_tambem) == ([], [x.id]) and _kn(c, e) == pytest.approx({a.id: 18.0, x.id: 36.0, b.id: 18.0})
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [x.id]))                     # de volta à regra da função, sem marca guardada
    c, = e.cargas_de_plano
    assert (c.nao_recebem, c.recebem_tambem) == ([], []) and x.id not in _kn(c, e)


def test_varias_de_uma_vez():
    """Se alguma recebe, saem todas; se nenhuma recebe, entram todas. As de fora do painel não contam."""
    e, (a, meio, b), c = _tres()
    longe = _b(e, (0.0, 0.0, 9.0), (6.0, 0.0, 9.0))
    ao_lado = _b(e, (0.0, 7.0, 5.0), (6.0, 7.0, 5.0))
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [a.id]))
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [a.id, meio.id, longe.id, ao_lado.id]))
    assert set(e.cargas_de_plano[0].nao_recebem) == {a.id, meio.id}
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [a.id, meio.id]))
    assert e.cargas_de_plano[0].nao_recebem == []
    with pytest.raises(cm.ComandoRecusado, match="não está no plano"):
        c3.trocar_quem_recebe(e, c.id, [longe.id, ao_lado.id])


def test_a_copia_leva_as_marcas_para_as_barras_dela():
    e, barras, c = _tres()
    cm.aplicar(e, c3.trocar_quem_recebe(e, c.id, [barras[1].id]))
    cm.aplicar(e, nm.copiar(e, [b.id for b in barras], (0.0, 0.0, 3.0)))
    nova = next(x for x in e.cargas_de_plano if x.id != c.id)
    copia = next(b for b in e.barras_metalicas if b.inicio == (0.0, 2.0, 8.0))
    assert nova.nao_recebem == [copia.id]
    assert sorted(_kn(nova, e).values()) == pytest.approx([36.0, 36.0])


def test_viga_dividida_continua_de_fora():
    from tests.test_vistas_de_trabalho_met20c import _galpao
    _p, e = _galpao()
    viga = next(v for q in e.pavimentos for v in q.vigas)
    c = _plano(e, RETANGULO, valor=3.0, nao_recebem=[viga.id])
    cm.aplicar(e, cm.dividir_viga(e, viga.id, 1.0, "V99"))
    nova = next(v for p in e.pavimentos for v in p.vigas if v.nome == "V99")
    assert next(x for x in e.cargas_de_plano if x.id == c.id).nao_recebem == [viga.id, nova.id]


def test_arquivo_e_validacao(tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    p, e = _vazio()
    barras = _grade(e, (0.0, 6.0), (0.0, 2.0, 4.0))
    c = _plano(e, RETANGULO, valor=3.0, nao_recebem=[barras[1].id])
    p.edificios[0] = e
    ap.salvar(p, tmp_path / "x.json")
    assert ap.abrir(tmp_path / "x.json").edificios[0].cargas_de_plano == [c]
    c.nao_recebem = [3]
    assert "inválida" in c3.defeito_do_plano(c)
