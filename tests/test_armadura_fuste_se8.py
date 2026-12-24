"""SE.8a: a armadura do fuste com os esforços do modelo conjunto. O motor (`fundacalc.armadura`) tem os testes dele; aqui, o que entra nele."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.estacas.fundacalc import armadura as ar
from estructo.fundacoes.interacao import armadura_fuste as af
from estructo.fundacoes.interacao.discretizada import EsforcosFuste
from tests.test_modelo_conjunto_se7 import quatro


def _estaca():
    ed, projeto, m = quatro({"PP": [(0.0, 1000.0)], "Variável": [(150.0, 200.0)]})
    e = mbl.todas_as_estacas(projeto, ed)[m.elementos[0].id]
    return m, e.fonte.res, e.fonte.par


def _caso(n, m, v, nos=9):
    z = np.arange(nos, dtype=float)
    zero, zn = np.zeros(nos), np.zeros(nos - 1)
    perfil = np.maximum(1.0 - z / 4.0, 0.0)
    return EsforcosFuste(z, zero, zero, zero, zn + n, zn + 0.6 * v, zn + 0.8 * v, 0.6 * m * perfil, 0.8 * m * perfil)


def test_pontos_com_resultantes_e_esforcos_caracteristicos():
    [p, *_] = af.pontos_do_fuste(_caso(700.0, 50.0, 20.0), 1.5, 1.4)
    assert (p.s, p.z, p.n, p.m, p.v) == pytest.approx((0.0, 1.5, 500.0, 50.0 / 1.4, 20.0 / 1.4))


def test_filtro_nao_perde_o_ponto_que_governa():
    """Nuvem sorteada numa seção: o maior aproveitamento de todos os pontos é o dos filtrados, com armadura e na seção simples."""
    _m, res, par = _estaca()
    sorteio = np.random.default_rng(7)
    nuvem = [af.Ponto(0.0, 1.5, float(n), float(m), float(v)) for n, m, v in
             zip(sorteio.uniform(-150, 900, 150), sorteio.uniform(0, 60, 150), sorteio.uniform(0, 80, 150))]
    poucos = af.que_governam(nuvem, res.geometria.d)
    assert len(poucos) < 40
    a, maior = ar.Armadura(6, 16.0, 6.3, 18.0, comprimento_m=6.0), max(nuvem, key=lambda p: p.m)
    # o Vc depende do maior momento do trecho: o mesmo nas duas contas
    r = [ar.verificar(res, a, par, ar.Cargas(fz=500.0), af._Winkler(tuple(dict.fromkeys([*q, maior])))) for q in (nuvem, poucos)]
    assert r[1].uso_flexao == pytest.approx(r[0].uso_flexao) and r[1].uso_cisalhamento == pytest.approx(r[0].uso_cisalhamento)


@pytest.mark.parametrize("arranca, quase_sem_momento", [((-40.0, 30.0, 60.0), (-30.0, 0.5, 56.0)), ((-60.0, 20.0, 85.0), (-40.0, 0.5, 80.0))])
def test_cortante_na_tracao_sem_linha_neutra_na_secao(arranca, quase_sem_momento):
    """NBR 6118, 17.4.2.2: na flexo-tração Vc = Vc0 com a linha neutra na seção (M > |N|·D/8) e zero fora dela. O ponto de menos tração e menos
    cortante, mas quase sem momento, é o que governa: não pode ser trocado pelo mais tracionado. D = 0,40: |N|·D/8 = 1,5 e 2,0 kN·m > 0,5."""
    _m, res, par = _estaca()
    perfil = np.maximum(1.0 - np.arange(8) / 3.0, 0.0)            # o cortante some a 3 m, dentro da gaiola
    trio = [replace(c, vx=c.vx * perfil, vy=c.vy * perfil) for c in (_caso(*arranca), _caso(*quase_sem_momento), _caso(420.0, 60.0, 10.0))]
    a = af.dimensionar(res, par, trio, 300.0, -10.0, 6.0)
    if a.adotada is not None:
        todos = tuple(p for c in trio for p in af.pontos_do_fuste(c, 1.5, 1.4))
        assert ar.verificar(res, a.adotada, par, ar.Cargas(fz=-10.0), af._Winkler(todos)).uso_cisalhamento <= 1.0
    nuvem = [af.Ponto(0.0, 1.5, n / 1.4, m / 1.4, v / 1.4) for n, m, v in (arranca, quase_sem_momento, (420.0, 60.0, 10.0))]
    assert nuvem[1] in af.que_governam(nuvem, 0.40)


def test_filtro_em_muitas_nuvens_tracionadas():
    _m, res, par = _estaca()
    a, sorteio = ar.Armadura(6, 16.0, 6.3, 18.0, comprimento_m=res.geometria.comprimento), np.random.default_rng(11)
    for _ in range(40):
        nuvem = [af.Ponto(0.0, 1.5, float(n), float(m), float(v)) for n, m, v in
                 zip(sorteio.uniform(-150, 100, 30), sorteio.uniform(0, 8, 30), sorteio.uniform(0, 80, 30))]
        maior = max(nuvem, key=lambda p: p.m)
        r = [ar.verificar(res, a, par, ar.Cargas(fz=-10.0), af._Winkler(tuple(dict.fromkeys([*q, maior])))) for q in
             (nuvem, af.que_governam(nuvem, res.geometria.d))]
        assert r[1].uso_flexao == pytest.approx(r[0].uso_flexao) and r[1].uso_cisalhamento == pytest.approx(r[0].uso_cisalhamento)


def test_so_as_bitolas_disponiveis():
    _m, res, par = _estaca()
    a = af.dimensionar(res, par, [_caso(420.0, 0.0, 0.0)], 300.0, 300.0, 6.0, bitolas=(10.0, 16.0)).adotada
    assert a.phi_l_mm in (10.0, 16.0)


def test_pouca_carga_da_a_minima():
    """Compressão pequena e sem momento: a armadura mínima de 0,4 % Ac = 5,03 cm² em 6 barras: 6 ø12,5 (6 ø10 = 4,71)."""
    _m, res, par = _estaca()
    a = af.dimensionar(res, par, [_caso(420.0, 0.0, 0.0)], 300.0, 300.0, 6.0).adotada
    assert (a.n_barras, a.phi_l_mm, a.comprimento_m) == (6, 12.5, 6.0)


def test_momento_aumenta_e_tracao_arma_tudo():
    _m, res, par = _estaca()
    pouco, muito = (af.dimensionar(res, par, [_caso(420.0, m, 10.0)], 300.0, 300.0, 6.0) for m in (5.0, 110.0))
    assert muito.adotada.as_cm2 > pouco.adotada.as_cm2 and af.razao(muito) <= 1.0
    tracionada = af.dimensionar(res, par, [_caso(-100.0, 0.0, 0.0)], 100.0, -70.0, 4.0)
    assert tracionada.adotada.comprimento_m == pytest.approx(res.geometria.comprimento)
    # só tração: As·fyd resiste
    assert tracionada.adotada.as_cm2 * 50.0 / 1.15 >= 100.0
    assert af.dimensionar(res, par, [_caso(420.0, 900.0, 10.0)], 300.0, 300.0, 6.0).adotada is None


def _atende(m, res, par, a, estaca, bloco):
    for c in m.combinacoes:
        if c.finalidade == cb.ELU:
            esf = m.esforcos(bloco, c.nome)[estaca]
            r = ar.verificar(res, a.adotada, par, ar.Cargas(fz=300.0), af._Winkler(tuple(af.pontos_do_fuste(esf, 1.5, 1.4))))
            assert r.uso_flexao <= af.razao(a) + 1e-9


def test_cada_estaca_com_a_sua_ou_uma_por_bloco():
    """Cada armadura atende à sua estaca em cada combinação de ELU, com todos os nós; a do bloco atende a todas."""
    m, res, par = _estaca()
    e = m.elementos[0]
    for i in range(len(e.estacas)):
        a = m.armadura(e.id, i)
        assert a.adotada is not None and a is m.armadura(e.id, i) and not any("Padm" in v.item for v in a.verificacoes)      # guardada
        _atende(m, res, par, a, i, e.id)
    aco = [m.armadura(e.id, i).adotada.as_cm2 for i in range(len(e.estacas))]
    assert e.tipo == "Hélice contínua" and aco[m.armadura_que_governa(e.id)] == max(aco)
    m._gaiolas[e.id][2]["uma_por_bloco"] = True
    junta = m.armadura(e.id, 0)
    assert all(m.armadura(e.id, i) is junta for i in range(len(e.estacas)))
    for i in range(len(e.estacas)):
        _atende(m, res, par, junta, i, e.id)


def test_quatro_barras_so_pelo_criterio():
    """Ø40, 0,4 % Ac = 5,03 cm²: com 4 barras, 4 ø16 = 8,04 cm² (4 ø12,5 = 4,91 não chega); no padrão, 6 da NBR 6118, 18.4.2.1."""
    _m, res, par = _estaca()
    padrao, quatro_barras = (af.dimensionar(res, par, [_caso(420.0, 0.0, 0.0)], 300.0, 300.0, 6.0, barras_min=n) for n in (6, 4))
    assert padrao.adotada.n_barras == 6 and (quatro_barras.adotada.n_barras, quatro_barras.adotada.phi_l_mm) == (4, 16.0)
    v = next(v for v in quatro_barras.verificacoes if v.item == "Número de barras")
    assert v.ok and (v.limite, v.referencia) == ("≥ 4", "critério do projeto")
