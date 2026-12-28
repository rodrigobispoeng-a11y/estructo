"""MET.21c1: diagonais em X que só trabalham à tração (D-3077).

Oráculos: o painel com uma diagonal só, a tracionada, resolvido pelo mesmo pórtico (é o que resta quando a comprimida afrouxa), e o equilíbrio do
painel à mão (a borda recebe a parcela da diagonal que some, pelos cossenos).
"""
import math

import numpy as np
import pytest

from estructo.aco import troca_perfis as tp
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_vistas_de_trabalho_met20c import _galpao

TUBO, L2 = "TC 88,90 × 3,00", 'L 2" × 3/16"'
D = math.hypot(6.0, 4.0)


def _x(e, y=0.0, perfil=TUBO, so_tracao=True, quais=(0, 1)):
    k = dict(perfil=perfil, funcao="Contraventamento", articulada_inicio=True, articulada_fim=True, so_tracao=so_tracao)
    pontas = (((0.0, y, 0.0), (6.0, y, 4.0)), ((6.0, y, 0.0), (0.0, y, 4.0)))
    return [_barra(e, *pontas[i], **k) for i in quais]


def _com_vento():
    p, e = _galpao()
    e.vento.v0 = 45.0
    return p, e


def _verificador(p, e):
    return ve.Verificador(p, e, portico_resolvido(p, e, "teste"))


def _normais(v, elemento):
    """Combinação → normal média da peça (kN, tração positiva)."""
    k = next(i for i, q in enumerate(v.pecas) if q.elemento is elemento)
    return dict(zip(v._nomes, v._esforcos(k)[..., 0].mean(axis=1)))                              # noqa: SLF001


def test_par_em_x():
    _p, e = _galpao()
    a, b = _x(e)
    assert bm.pares_em_x(e) == {a.id: b.id, b.id: a.id}
    b.perfil = L2
    assert not bm.pares_em_x(e)
    b.perfil, b.funcao = TUBO, "Diagonal"                        # esta se liga no cruzamento
    assert not bm.pares_em_x(e)
    b.funcao, b.so_tracao = "Contraventamento", False
    assert not bm.pares_em_x(e)
    b.so_tracao = True
    b.inicio, b.fim = (0.0, 0.04, 4.0), (6.0, 0.04, 0.0)         # costas com costas, 4 cm entre os eixos
    assert len(bm.pares_em_x(e)) == 2
    b.inicio, b.fim = (0.0, 0.5, 4.0), (6.0, 0.5, 0.0)
    assert not bm.pares_em_x(e)


def test_igual_ao_painel_so_com_a_diagonal_tracionada():
    p, e = _com_vento()
    xs = [_x(e, y) for y in (0.0, 5.0)]
    v = _verificador(p, e)
    assert not [a for a in v.avisos if "sem par" in a]
    p1, e1 = _com_vento()
    uma = [_x(e1, y, quais=(0,), so_tracao=False)[0] for y in (0.0, 5.0)]                        # tracionada com o vento de +X
    v1 = _verificador(p1, e1)
    sobe, desce = (_normais(v, b) for b in xs[0])
    so = _normais(v1, uma[0])
    maior = max(so, key=so.get)
    assert so[maior] > 15.0                                      # o vento manda, não o peso
    assert sobe[maior] == pytest.approx(so[maior], rel=0.05) and desce[maior] == 0.0
    assert min(sobe.values()) == min(desce.values()) == 0.0
    # o pilar comprimido e a travessa do painel, contra o mesmo modelo de uma diagonal
    for qual in (lambda ed: ed.pilares[1], lambda ed: ed.pavimentos[1].vigas[0]):
        peca, peca1 = (_normais(q, qual(ed)) for q, ed in ((v, e), (v1, e1)))
        assert peca[maior] == pytest.approx(peca1[maior], rel=0.05, abs=0.5) and peca[maior] < -1.0
    assert not [a for a in v.avisos if "toda a borda" in a] and [a for a in v.avisos if "reações horizontais" in a]
    q = next(x for x in v.peca(next(i for i, y in enumerate(v.pecas) if y.elemento is xs[0][0])).verificacoes if x.nome == "Esbeltez")
    assert q.resistente == 300.0


def test_a_parcela_da_comprimida_vai_a_outra_e_a_borda():
    """Com S de compressão na diagonal que afrouxa: +S na outra, −S·6/D na travessa de cima e −S·4/D nos dois pilares."""
    p, e = _com_vento()
    a, b = _x(e)
    v = _verificador(p, e)
    onde = {q.elemento.id: k for k, q in enumerate(v.pecas) if q.rotulo in (a.nome, b.nome)}
    na, nb = (v._lineares(onde[x.id])[..., 0].mean(axis=1) for x in (a, b))                      # noqa: SLF001
    s = np.maximum(-np.minimum(na, nb), 0.0)
    assert s.max() > 5.0
    assert np.allclose(np.array(list(_normais(v, a).values())), np.maximum(na + s, 0.0), atol=0.5)
    for elemento, razao, local in ((e.pavimentos[1].vigas[0], 6 / D, ""), (e.pilares[0], 4 / D, ""), (e.pilares[1], 4 / D, "")):
        k = next(i for i, q in enumerate(v.pecas) if q.elemento is elemento)
        dif = (v._esforcos(k) - v._lineares(k))[..., 0]                                          # noqa: SLF001
        assert np.allclose(dif.min(axis=1), -s * razao, atol=1e-6)
    longe = next(i for i, q in enumerate(v.pecas) if q.elemento is e.pilares[5])
    assert np.array_equal(v._esforcos(longe), v._lineares(longe))                                # noqa: SLF001


def test_sem_par_afrouxa_no_portico():
    """MET.39 (D-4300): sem o par, a diagonal é um tirante flexível; as contas estão em `test_tirantes_flexiveis_met39`."""
    p, e = _com_vento()
    a, = _x(e, quais=(0,))
    v = _verificador(p, e)
    assert not v._x and any(a.nome in t and "afrouxam" in t for t in v.avisos) and 0.0 <= min(_normais(v, a).values()) < 0.1  # noqa: SLF001


def test_cantoneira_longa_passa_so_a_tracao():
    p, e = _com_vento()
    xs = _x(e, perfil=L2) + _x(e, 5.0, perfil=L2)
    r = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    esb = [q for q in r.perfis if q.elemento_id in {x.id for x in xs}]
    assert len(esb) == 4 and all("Compressão" not in {x.nome for x in q.verificacoes} for q in esb)
    for x in xs:
        x.so_tracao = False
    r2 = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    assert all(not q.ok for q in r2.perfis if q.elemento_id in {x.id for x in xs})


def test_escolha_do_perfil_mantem_o_par():
    _p, e = _galpao()
    a, b = _x(e)
    grupo, = [g for g in tp.montar_grupos(e, tp.POR_PECA, {a.id})]
    assert set(grupo.alvos) == {a.id, b.id}


def test_painel_e_vista_de_trabalho(qtbot):
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas import elementos as je
    p, e = _galpao()
    a, _b = _x(e, so_tracao=False)
    o = je.AtributosBarraMetalica(a, e)
    assert any(q.chave == "so_tracao" for q in je.descricao_barra_metalica(e, [o]).propriedades)
    h = cm.Historico(p)
    h.executar(o.comando(e, [o], {"so_tracao": True}))
    assert e.barras_metalicas[0].so_tracao
    h.desfazer()
    assert not e.barras_metalicas[0].so_tracao


def test_peca_ligada_no_meio_do_x_desfaz_o_par():
    p, e = _com_vento()
    a, b = _x(e)
    _barra(e, (3.0, 0.0, 2.0), (3.0, 0.0, 4.0), perfil=TUBO, funcao="Montante")
    v = _verificador(p, e)
    aviso, = [t for t in v.avisos if "outra peça ligada entre as pontas" in t]
    assert a.nome in aviso and b.nome in aviso and not v._x                                    # noqa: SLF001


def test_borda_sem_perfil_de_aco_avisa():
    p, e = _com_vento()
    k = dict(perfil=TUBO, funcao="Contraventamento", articulada_inicio=True, articulada_fim=True, so_tracao=True)
    a = _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 3.4), **k)               # a viga passa 60 cm acima das pontas
    _barra(e, (6.0, 0.0, 0.0), (0.0, 0.0, 3.4), **k)
    assert any("toda a borda" in t and a.nome in t for t in _verificador(p, e).avisos)
    p, e = _com_vento()
    a, _b = _x(e)
    for lance in e.pilares[0].lances:                                  # pilar de concreto
        lance.perfil = ""
    assert any("toda a borda" in t and a.nome in t for t in _verificador(p, e).avisos)


def test_contraventamento_com_tirante_e_um_grupo_so():
    _p, e = _galpao()
    a, b = _x(e)
    b.funcao = "Tirante"
    grupo, = [g for g in tp.montar_grupos(e) if a.id in g.alvos]
    assert b.id in grupo.alvos
