"""MET.9n: a nervura do suporte da terça, no cálculo e na macro (D-3327). As contas da chapa com nervura têm os oráculos da MET.9j; aqui, a escolha e
as medidas no 3D, à mão, em mm: viga W 200 × 26,6 (d 207, bf 133) e chapa de 100, com as nervuras de 6,3 a 100/2 − 10 − 3,15 = 36,85 do meio."""
import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import suportes_do_edificio as sd
from estructo.aplicacoes import importar_suportes as sp
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_suporte_da_terca_met9m import _cumeeira, _de, _no_meio, _por, _resultado, _tercas, _viga
from tests.test_suporte_no_edificio_met9l import VAO, _nas_vigas
from tests.test_terca_continua_edificio_met9g import _criterio

COM = {"nervura": lgm.COM_NERVURA}


# --- a escolha --------------------------------------------------------------------------------------------------------
def test_ordem_em_que_se_tentam():
    """A chapa sozinha até 12,5 mm; depois com nervura até 12,5, da mais curta à mais comprida; só então as mais grossas."""
    lista = [t for _n, t in sd.CHAPAS_DO_SUPORTE]
    ops = sd._opcoes(lista, True)
    assert ops[:5] == [(t, 0.0) for t in lista[:5]]
    assert ops[5:11] == [*((t, 0.060) for t in lista[:5]), (0.00475, 0.080)] and ops[25:27] == [(0.016, 0.0), (0.019, 0.0)]
    assert len(ops) == 35 and sd._opcoes(lista, False) == [(t, 0.0) for t in lista]
    assert sd._opcoes([0.016], True) == [(0.016, c) for c in (0.0, 0.060, 0.080, 0.120, 0.150)]            # espessura do critério: a nervura só se faltar


def test_so_ganha_nervura_o_que_nao_passa_sozinho():
    p, e = _nas_vigas(3, continua=True)
    s, = _resultado(p, e).suportes
    assert s.ok and s.detalhe.chapa.nervura is None and s.perfil.endswith("12,5 mm")
    for b in _tercas(e):
        b.carga_variavel *= 1.8
    s, = _resultado(p, e).suportes
    n = s.detalhe.chapa.nervura
    assert s.ok and n is not None and s.detalhe.chapa.espessura <= 0.0125 and "com nervuras de" in s.perfil
    assert n.altura == s.detalhe.chapa.altura and n.x == pytest.approx(0.03685)
    _criterio(p, "metalicas_suporte_nervura", "Sem nervura")
    s, = _resultado(p, e).suportes
    assert s.detalhe.chapa.nervura is None and s.detalhe.chapa.espessura > 0.0125


def test_a_escolhida_e_a_primeira_que_passa():
    """Conferida contra todas as opções, uma a uma, em todos os suportes."""
    from tests.test_suporte_no_edificio_met9l import _nos
    for fator in (1.0, 1.8, 6.0):
        p, e = _nas_vigas(3, continua=True)
        for b in _tercas(e):
            b.carga_variavel *= fator
        _v, nos = _nos(p, e)
        contas = {}
        for op in sd._opcoes([t for _n, t in sd.CHAPAS_DO_SUPORTE], True):
            try:
                contas[op] = max(q.aproveitamento for n in nos for q in sd._verificar(n, op[0], 0.010, op[1]).values())
            except sd.NaoPrevisto:
                continue
        esperada = next((op for op, r in contas.items() if r <= 1.0), min(contas, key=contas.get))
        c = _resultado(p, e).suportes[0].detalhe.chapa
        assert (c.espessura, c.nervura.comprimento if c.nervura else 0.0) == esperada


def test_o_relatorio_diz_o_que_falta_conferir_e_por_que_nao_ha_nervura():
    """Numa viga de mesa de 50 mm não há lugar entre as nervuras: 50/2 − 10 − 6,3 = 8,7 mm, menos que a porca. O aviso diz de que terça é o suporte."""
    p, e = _nas_vigas(3, continua=True)
    for b in _tercas(e):
        b.carga_variavel *= 2.2
    s, = _resultado(p, e).suportes
    assert s.ok and s.detalhe.chapa.nervura is not None and sd.MESA_SEM_CONTA not in s.avisos and sd.st.FACE in {q.nome for q in s.verificacoes}
    assert not any("A nervura não coube" in a for a in s.avisos)
    _viga(e, 2).perfil = "U 200 × 50 × 4,75"
    suportes = _resultado(p, e).suportes
    assert suportes and not any(s.ok for s in suportes)
    assert all(any("A nervura não coube no suporte de T1" in a for a in s.avisos) for s in suportes)


# --- a macro ----------------------------------------------------------------------------------------------------------
def test_uma_de_cada_lado_na_terca_continua():
    p, e = _nas_vigas(continua=True)
    _h, macros = _por(p, e, **COM)
    x = _no_meio(e, macros)
    ch, a, b = _de(e, x, "CH"), _de(e, x, "NE"), _de(e, x, "NE-2")
    assert sorted(c.origem[1] - VAO for c in (a, b)) == pytest.approx([-0.03685, 0.03685], abs=1e-6)
    for n in (a, b):
        xs, ys = zip(*n.contorno)
        assert max(xs) - min(xs) == pytest.approx(0.060) and n.espessura == 6.3
        assert (min(ys), max(ys)) == pytest.approx((min(q[1] for q in ch.contorno), max(q[1] for q in ch.contorno)), abs=1e-4)
    todos = {q.id: q for q in pa.prismas(e)}
    viga = [q for q in pa.prismas(e) if q.id == x.pecas[0]]
    for n in (a, b):                                                                    # encosta na chapa e na viga, e fica longe da terça
        assert pa.folga([todos[n.id]], [todos[ch.id]]) < 1e-3 and pa.folga([todos[n.id]], viga) < 1e-3
        assert pa.folga([todos[n.id]], [q for q in pa.prismas(e) if q.id == x.pecas[1]]) > 0.006
    assert set(_de(e, x, "S").secundarias) == {ch.id, a.id, b.id}
    sn = _de(e, x, "SN")
    assert sn.principal == ch.id and set(sn.secundarias) == {a.id, b.id} and sn.perna == 5.0


def test_uma_no_meio_entre_as_duas_biapoiadas():
    p, e = _nas_vigas()
    _h, macros = _por(p, e, **COM)
    x = _no_meio(e, macros)
    assert {c for c in x.criadas if c.startswith("NE")} == {"NE"}
    assert _de(e, x, "NE").origem[1] == pytest.approx(VAO, abs=1e-6)
    assert all({"NE", "NE-2"} <= set(m.criadas) for m in macros if m is not x)          # na ponta da linha chega uma terça só


def test_na_cumeeira_o_pe_desce_com_a_agua():
    """Com a terça de pé na cumeeira de 20 %, a mesa desce 0,2 × 60 = 12 mm no comprimento da nervura."""
    p, e = _cumeeira(0.2)
    _h, (x, *_r) = _por(p, e, **COM)
    ys = [y for _x, y in _de(e, x, "NE").contorno]
    assert ys[0] - ys[1] == pytest.approx(0.012, abs=2e-4)


def test_sem_lugar_para_a_porca():
    p, e = _nas_vigas(1)
    with pytest.raises(cm.ComandoRecusado, match="lugar para a porca"):
        cm.Historico(p).executar(lgm.lancar(e, gl.candidatas(e, lgm.SUPORTE, [b.id for b in _tercas(e)], {**COM, "diametro": '1"', "largura": 80.0})))


def test_importar_leva_a_nervura_calculada():
    p, e = _nas_vigas(3, continua=True)
    for b in _tercas(e):
        b.carga_variavel *= 1.8
    r = _resultado(p, e)
    h = cm.Historico(p)
    feito = sp.importar(e, r)
    assert feito.lugares == 4 and not feito.fora
    h.executar(feito.diferenca)
    c = r.suportes[0].detalhe.chapa
    for x in e.ligacoes_metalicas:
        for chave in ("NE", "NE-2"):
            n = _de(e, x, chave)
            xs, ys = zip(*n.contorno)
            assert (max(xs), max(ys) - min(ys)) == pytest.approx((c.nervura.comprimento, c.nervura.altura), abs=1e-3)
        meio = np.array(_de(e, x, "CH").origem)
        assert abs((np.array(n.origem) - meio)[1]) == pytest.approx(c.nervura.x, abs=1e-6)
    assert sp.importar(e, r).diferenca is None
    _criterio(p, "metalicas_suporte_nervura", "Sem nervura")                            # ao refazer sem nervura, as chapas dela saem
    h.executar(sp.importar(e, _resultado(p, e)).diferenca)
    assert not any(k.startswith(("NE", "SN")) for x in e.ligacoes_metalicas for k in x.criadas) and len(e.chapas_metalicas) == 4


def test_fabricacao_com_as_nervuras():
    """Cada nervura de 60 × 180 × 6,3 pesa 0,534 kg: a viga do meio leva uma, no meio da chapa, e as das pontas, duas cada."""
    pesos, nervuras = [], []
    for v in ({}, COM):
        p, e = _nas_vigas()
        _por(p, e, **v)
        f = fb.fabricacao(e)
        por_id = {i: m.peca.peso for m in f.barras for i in m.elementos}
        pesos.append([por_id[_viga(e, k).id] for k in (1, 2, 3)])
        nervuras.append(sum(n for c, n in f.quantas.items() if sorted((c.largura, c.altura)) == pytest.approx([60.0, 180.0])))
    um = 0.060 * 0.180 * 0.0063 * 7850
    assert [b - a for a, b in zip(*pesos)] == pytest.approx([2 * um, um, 2 * um], rel=0.02)
    assert nervuras == [0, 5]
