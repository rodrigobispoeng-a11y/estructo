"""MET.9s: a macro que passa de uma repetição para várias, ou volta, guarda as barras da primeira, e com elas as ligações."""
import copy

import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_macros_metalicas_met20d import _galpao, _por
from tests.test_macros_metalicas_met20e import LATERAL, _com_tercas
from tests.test_suporte_da_longarina_met9q import _lancar, _longarinas


def _mudar(p, e, ident, **valores):
    c = copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.id == ident))
    c.parametros.update(valores)
    h = cm.Historico(p)
    h.executar(lgm.ajustar_ligacoes(e, cj.lancar(e, c)))
    return h, next(x for x in e.conjuntos_metalicos if x.id == ident)


def _soltas(e):
    """As ligações que apontam para peça que não existe, e as peças de ligação sem dona."""
    ids = {x.id for x in (*e.barras_metalicas, *e.pilares, *e.chapas_metalicas, *e.parafusos_metalicos, *e.soldas_metalicas)}
    criadas = {i for x in e.ligacoes_metalicas for i in x.criadas.values()}
    return [x.nome for x in e.ligacoes_metalicas if not ids.issuperset((*x.pecas, *x.criadas.values()))] + [c.nome for c in e.chapas_metalicas if c.id not in criadas]


def _eixo(e, c, chave):
    return round(bm.eixo_montado(next(b for b in e.barras_metalicas if b.id == c.barras[chave]))[0][0], 6)


def test_de_uma_parede_para_duas_e_de_volta():
    """Com folga de 20 mm a longarina fica em −(128 + 20 + 100) = −248 mm; a parede nova, sem suporte, em 12.000 + 228."""
    p, e = _galpao()
    c = _por(e, cj.FECHAMENTO, **LATERAL)
    _lancar(p, e, folga=20.0)
    antes, quantas, pecas = dict(c.barras), len(e.ligacoes_metalicas), [x.id for x in e.chapas_metalicas]
    h, c = _mudar(p, e, c.id, quantidade=2, afastamento=12.0)
    assert {k[2:]: i for k, i in c.barras.items() if k.startswith("1|")} == antes and len(c.barras) == 2 * len(antes)
    assert (_eixo(e, c, "1|L2.1"), _eixo(e, c, "2|L2.1")) == pytest.approx((-0.248, 12.228))
    assert not _soltas(e) and [x.id for x in e.chapas_metalicas] == pecas and all(not x.problema for x in e.ligacoes_metalicas)
    _h, c = _mudar(p, e, c.id, quantidade=1)
    assert c.barras == antes and len(e.ligacoes_metalicas) == quantas and not _soltas(e) and _eixo(e, c, "L2.1") == pytest.approx(-0.248)


def test_a_parede_que_sai_leva_os_suportes_dela():
    p, e = _galpao()
    c = _por(e, cj.FECHAMENTO, **LATERAL, quantidade=2, afastamento=12.0)
    _lancar(p, e, _longarinas(e))
    todas, chapas = {x.id for x in e.ligacoes_metalicas}, [x.id for x in e.chapas_metalicas]
    da_primeira = {x.id for x in e.ligacoes_metalicas if x.pecas[1] in {i for k, i in c.barras.items() if k.startswith("1|")}}
    h, _c = _mudar(p, e, c.id, quantidade=1)
    assert {x.id for x in e.ligacoes_metalicas} == da_primeira and len(todas) == 2 * len(da_primeira) and not _soltas(e)
    h.desfazer()
    assert {x.id for x in e.ligacoes_metalicas} == todas and [x.id for x in e.chapas_metalicas] == chapas and not _soltas(e)


def test_tesoura_que_passa_a_se_repetir_guarda_as_barras():
    p, e = _galpao()
    t = _por(e, cj.TESOURA, [(0.0, 0.0, 6.0), (12.0, 0.0, 6.0)])
    antes = dict(t.barras)
    _h, t = _mudar(p, e, t.id, quantidade=3, afastamento=5.0)
    assert {k[2:]: i for k, i in t.barras.items() if k.startswith("1|")} == antes
    _h, t = _mudar(p, e, t.id, quantidade=1)
    assert t.barras == antes


def test_a_macro_sem_repeticao_nao_muda_as_chaves():
    """Na mão-francesa, o número antes da barra é o pórtico."""
    _p, e, t, _tr = _com_tercas()
    m = _por(e, cj.MAOS, base=[t.barras[next(k for k in t.barras if k.endswith("BS1"))]])
    assert any("|" in k for k in m.barras) and cj._na_repeticao(m, m.barras) is m.barras
