"""PRE.15b (01/01/2027, D-4540): pilares pré-moldados de mesma fôrma com uma armadura só.

Oráculo: o pórtico da PRE.16b (três pilares 40 × 40 iguais), com N = 300 kN e 185 kN·m num eixo só: o P2 no x e o P3 no y. O momento
resistente de cada eixo é refeito aqui, sem o motor: bloco retangular de 0,8·x com 0,85·fcd, aço elastoplástico e εcu = 3,5 ‰ (NBR 6118,
17.2.2, fck 40), com a linha neutra que equilibra N por bisseção. A armadura do P2 sozinho não resiste ao momento do P3. Os 40 cm da
18.4.2.2 entram como critério: com os 30 cm de fábrica (D-4539) os pilares ganham barras no meio das faces e o P2 já serviria ao P3.
"""
import copy

import pytest
from test_peca_armadura_pre16b import _edificio

from estructo.aplicacoes import igualar_pecas as ip
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo import Criterio
from estructo.pilares import peca_ligacoes as plg
from estructo.pilares import peca_unica as pu

M, N = 185.0, 300.0


def _mrd(armada, eixo, n=N, b=0.40, h=0.40):
    """kN·m, em torno do eixo x (`eixo` "y": as alturas das barras são as coordenadas y) ou do eixo y."""
    barras = [(h / 2 - getattr(x, eixo), x.area) for x in armada.arranjo.barras(b, h, cobrimento=armada.dados.cobrimento, estribo_mm=armada.estribo_mm)]
    fcd, fyd = armada.fck * 1000 / 1.4, 500e3 / 1.15

    def forcas(x):
        acos = [(d, a * max(-fyd, min(fyd, 210e6 * 0.0035 * (x - d) / x))) for d, a in barras]
        return 0.85 * fcd * b * 0.8 * x, acos
    x0, x1 = 1e-4, h / 0.8
    for _ in range(80):
        x = (x0 + x1) / 2
        conc, acos = forcas(x)
        x0, x1 = (x, x1) if conc + sum(f for _d, f in acos) < n else (x0, x)
    return conc * (h / 2 - 0.4 * x) + sum(f * (h / 2 - d) for d, f in acos)


@pytest.fixture(scope="module")
def cruzados():
    p, e = _edificio()
    _res, esf, _av = pm.dimensionar(p, e)
    _p1, p2, p3 = (q.id for q in e.pilares)
    pedem = {p2: {"Mx": M}, p3: {"My": M}}
    return p, e, [copy.replace(x, N=N, **pedem[x.pilar]) if x.pilar in pedem else x for x in esf]


def _pedir(e, a_mais):
    return [Criterio(pa.CRITERIO_IGUALAR, a_mais, "edifício", e.id), Criterio("pilares_espacamento_maximo", 0.40, "edifício", e.id)]


def _armados(e, esf, a_mais=0.0, **outros):
    return {p.nome: x for p, x in pa.armar_pilares(e, esf, _pedir(e, a_mais), **outros)}


def test_a_armadura_do_grupo_serve_aos_dois(cruzados):
    _p, e, esf = cruzados
    antes, depois = _armados(e, esf), _armados(e, esf, 10.0)
    assert _mrd(antes["P2"].armada, "y") >= M > _mrd(antes["P2"].armada, "x")
    assert _mrd(antes["P3"].armada, "x") >= M
    for nome in ("P1", "P2", "P3"):
        assert _mrd(depois[nome].armada, "y") >= M and _mrd(depois[nome].armada, "x") >= M
        assert depois[nome].peca.nome == nome
    assert len({pa.assinatura(x) for x in depois.values()}) == 1


def test_um_desenho_so_e_a_mesma_armadura_no_memorial(cruzados):
    _p, e, esf = cruzados
    assert [d.nome for d in pa.documentos(e, esf, _pedir(e, 0.0))[0]] == ["P1", "P2", "P3"]
    docs, _avisos, feitos = pa.documentos(e, esf, _pedir(e, 10.0))
    assert [(d.nome, d.multiplicador, d.aplicacao["marca"]) for d in docs] == [("P1=P2=P3", 3, "PP1")]
    assert feitos == {q.id for q in e.pilares}
    # o memorial de um pilar só também sai com a armadura do grupo
    p1 = e.pilares[0].id
    [memoria] = pa.pecas_da_memoria(e, esf, _pedir(e, 10.0), pilar_ids={p1})[p1]
    assert memoria.arranjo == _armados(e, esf, 10.0)["P1"].armada.arranjo != _armados(e, esf)["P1"].armada.arranjo


def test_limite_deixa_o_pilar_leve_de_fora(cruzados):
    """O P1 teria mais de 20 % de aço a mais; o P2 e o P3, menos de 10 %."""
    _p, e, esf = cruzados
    antes, todos = _armados(e, esf), _armados(e, esf, 10.0)
    ganha = {n: pa.massa(todos[n]) / pa.massa(antes[n]) - 1.0 for n in antes}
    assert ganha["P1"] > 0.20 and max(ganha["P2"], ganha["P3"]) < 0.10
    depois = _armados(e, esf, 0.10)
    assert pa.assinatura(depois["P2"]) == pa.assinatura(depois["P3"]) != pa.assinatura(antes["P2"])
    assert pa.assinatura(depois["P1"]) == pa.assinatura(antes["P1"])


def test_massa_do_pilar(cruzados):
    """P1: 8 ø 16 de 455 cm (2,0106 cm² cada) e 34 estribos ø 6,3 de 159 cm (0,3117 cm²): (73,19 + 16,85) cm²·m × 0,785 = 70,7 kg."""
    _p, e, esf = cruzados
    a = _armados(e, esf)["P1"]
    assert (a.armada.arranjo.n_barras, a.armada.arranjo.bitola_mm, a.estribo.quantidade, a.estribo.comprimento_cm) == (8, 16.0, 34, 159)
    assert pa.massa(a) == pytest.approx(70.7, abs=0.05)


def test_pilar_recusado_nao_entra_no_grupo(cruzados, monkeypatch):
    _p, e, esf = cruzados
    p2 = e.pilares[1].id
    monkeypatch.setattr(pa.imp, "recusa_pilar", lambda _p, _e, _r, ident: "recusado" if ident == p2 else None)
    antes, depois = _armados(e, esf), _armados(e, esf, 10.0)
    assert pa.assinatura(depois["P2"]) == pa.assinatura(antes["P2"])
    assert pa.assinatura(depois["P1"]) == pa.assinatura(depois["P3"]) != pa.assinatura(depois["P2"])


def _tirantes(e, *areas):
    return {p.id: plg.LigacoesDoPilar((plg.TiranteNaFace(f"C-{p.nome}", "x", a * 1e-4),)) for p, a in zip(e.pilares, areas)}


@pytest.mark.parametrize("na_face", [True, False])
def test_consolo_que_nenhum_arranjo_atende_nao_tira_a_face_dos_outros(cruzados, na_face):
    """Tirante de 9 cm² no P1 e de 60 cm² no P2, que nenhuma face de 40 cm dá: o P1 fica com os 9 cm² na face (2 ø 25 = 9,82 cm²)."""
    _p, e, _esf = cruzados
    _res, esf, _av = pm.dimensionar(_p, e)
    pedir = [*_pedir(e, 10.0), Criterio("pre_moldados_face_do_consolo", na_face, "edifício", e.id)]
    sozinhos, juntos = ({p.nome: x for p, x in pa.armar_pilares(e, esf, c, None, _tirantes(e, 9.0, 60.0))} for c in ([*_pedir(e, 0.0), pedir[-1]], pedir))

    def fracos(armados):
        return {n for n, x in armados.items() if any("a face do pilar tem" in a for a in x.armada.avisos)}
    assert fracos(juntos) <= fracos(sozinhos)
    if na_face:
        assert fracos(juntos) == {"P2"}
        assert plg.area_da_face(juntos["P1"].armada.arranjo, "x") == pytest.approx(9.82e-4, abs=0.01e-4)
    # o aviso da montagem só sai em quem não resiste a ela
    for x in juntos.values():
        assert any("escore-o" in a for a in x.armada.avisos) is not x.armada.montagem.atende


def test_grupo_nao_deixa_pilar_sem_alca(cruzados):
    """Com 260 kN·m, a armadura comum (6 × 2 ø 20) não deixa lugar para a alça que cada um tem sozinho."""
    _p, e, esf = cruzados
    altos = [copy.replace(x, **{k: 260.0 for k in ("Mx", "My") if getattr(x, k) == M}) for x in esf]
    antes, depois = _armados(e, altos), _armados(e, altos, 10.0)
    assert all(x.armada.alca is not None for x in antes.values())
    assert all(x.armada.alca is not None for x in depois.values())


def test_relatorio_por_lance_arma_o_edificio_uma_vez(cruzados, monkeypatch):
    from types import SimpleNamespace

    from estructo.aplicacoes import memorias as mm
    p, e, esf = cruzados
    vezes, pecas = [], pa.pecas_da_memoria
    monkeypatch.setattr(pa, "pecas_da_memoria", lambda *a: vezes.append(a[4]) or pecas(*a))
    monkeypatch.setattr("estructo.pilares.memoria_pilar.memorias_do_processamento", lambda *_a, pecas, **_k: pecas)
    guardadas: dict = {}
    for a_mais, chamadas in ((0.0, 3), (10.0, 1)):
        vezes.clear()
        projeto = SimpleNamespace(criterios=_pedir(e, a_mais))
        monkeypatch.setattr(pm, "opcoes_de_arranque", lambda *_a: None)
        for q in e.pilares:
            proc = SimpleNamespace(pilares={q.id: SimpleNamespace(pilar_id=q.id)}, esforcos=esf, resultados=None)
            feitas = mm.memorias_de_pilares(e, {"pilares": proc, "ligacoes_dos_pilares": {}, "pecas_dos_pilares": guardadas}, projeto=projeto)
            assert q.id in feitas
        assert len(vezes) == chamadas


def test_menor_espacamento_em_cada_altura():
    """Pilar A: c/20 até 3 m e c/10 daí a 6; pilar B: c/15 até 4 m e c/20 daí a 6. Juntos: 15 até 3 e 10 daí a 6."""
    a, b = [(0.0, 3.0, 20.0), (3.0, 6.0, 10.0)], [(0.0, 4.0, 15.0), (4.0, 6.0, 20.0)]
    juntos = pu.apertar(a, b)
    em = {z: next(s for x, y, s in juntos if x < z < y) for z in (1.0, 3.5, 5.0)}
    assert em == {1.0: 15.0, 3.5: 10.0, 5.0: 10.0}


def test_grupo_pela_massa():
    """Massas 100, 95, 60 e 58 com 10 % a mais: 100 com 95 (95 × 1,10 = 104,5 ≥ 100) e 60 com 58; a 30 % nada muda, porque 60 × 1,3 = 78."""
    def juntar(limite):
        novas = ip.igualar([60.0, 100.0, 58.0, 95.0], limite, familia=lambda x: "a", assinatura=lambda x: x, massa=lambda x: x,
                           armar=lambda xs: [max(xs)] * len(xs))
        return novas
    assert juntar(0.10) == juntar(0.30) == [60.0, 100.0, 60.0, 100.0]
    assert juntar(0.80) == [100.0] * 4
    assert juntar(0.01) == [60.0, 100.0, 58.0, 95.0]
