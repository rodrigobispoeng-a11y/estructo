"""Q.8b7: «Por quê?» das barras da treliça do bloco (árvore de explicação, PLANEJAMENTO 7.3)."""
from __future__ import annotations


import numpy as np
import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos import por_que as pq
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _duas_estacas():
    est = (Estaca("E1", -0.6, 0, 0.4), Estaca("E2", 0.6, 0, 0.4))
    b = Bloco("B", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est,
              (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=1400)}, com_peso_proprio=False), beta=1.0, d_linha=0.1)
    return b, res


def _todos(item):
    yield item
    for f in item.filhos:
        yield from _todos(f)


def test_tirante_as_pela_formula_a_mao():
    """Caso de 2 estacas do test_b3_duas_estacas_igual_a_blevot: T = 500 kN (= 50,99 tf).
    À mão: fyd = 500/1,15 = 434,78 MPa; As = 500 kN / 434 783 kPa = 1,15e-3 m² = 11,50 cm²."""
    b, res = _duas_estacas()
    (t,) = [r for r in res.barras if r.barra.tipo == "tirante"]
    nome = pq.nome_barra(res, t)
    arv = pq.explicar(res, b, nome, combinacao="C = 1,0·N")
    assert arv.titulo == nome and "tração" in arv.valor
    assert_tf = f"{500 / 9.80665:.2f}".replace(".", ",")
    assert assert_tf in arv.valor
    as_item = next(i for i in _todos(arv) if i.titulo.startswith("Armadura necessária"))
    assert as_item.valor == "11,50 cm²"
    assert any(f.valor == "434,78 MPa" for f in as_item.filhos)


def test_soma_no_no_e_nula_e_confere_com_o_solver():
    """Conferência independente do solver: em cada nó, força externa + Σ t·u = 0 (u do nó para o outro extremo)."""
    b, res = _duas_estacas()
    for k in range(len(res.modelo.nos)):
        ext, parcelas, soma = pq.equilibrio_no(res, k)
        assert np.linalg.norm(soma) == pytest.approx(0.0, abs=1e-6 * (1 + np.linalg.norm(ext)))
    b4 = Bloco("B4", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.1,
               tuple(Estaca(f"E{i}", x, y, 0.4) for i, (x, y) in
                     enumerate(((-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)), 1)),
               (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)
    r4 = bt.calcular(b4, Carregamento("C", {"P1": Esforcos(N=2000, My=100)}, com_peso_proprio=False))
    for k in range(len(r4.modelo.nos)):
        _, _, soma = pq.equilibrio_no(r4, k)
        assert np.linalg.norm(soma) < 1e-4


def test_biela_tensoes_e_limites_da_classe():
    """Biela P1.x–E1: tensões das extremidades iguais às do resultado; limite do nó da estaca (CCT, um tirante no
    caso de 2 estacas) = 0,72·αv2·fcd = 0,72·0,9·25/1,4 = 11,57 MPa."""
    b, res = _duas_estacas()
    verif = vn.verificar(res, b)
    biela = next(r for r in res.barras if r.barra.tipo == "biela" and r.forca < 0)
    arv = pq.explicar(res, b, pq.nome_barra(res, biela), verif=verif)
    tens = [i for i in arv.filhos if i.titulo.startswith("Tensão")]
    assert len(tens) == 2
    esperado = {f"{biela.sigma_topo / 1000:.2f}".replace(".", ","), f"{biela.sigma_base / 1000:.2f}".replace(".", ",")}
    assert {t.valor.split()[0] for t in tens} == esperado
    limites = [f.valor for t in tens for f in t.filhos if f.titulo.startswith("Limite")]
    assert f"{0.72 * (1 - 25 / 250) * 25 / 1.4:.2f}".replace(".", ",") + " MPa" in limites
    theta = next(f for i in arv.filhos if i.titulo == "Geometria" for f in i.filhos if f.titulo.startswith("Ângulo"))
    assert theta.valor == f"{biela.theta:.1f}°".replace(".", ",")
    assert "Equilíbrio do nó" in pq.texto(arv)


def test_barra_inexistente():
    b, res = _duas_estacas()
    with pytest.raises(KeyError):
        pq.explicar(res, b, "Tirante X–Y")


def test_no_da_estaca_classe_limite_e_tensao():
    """2 estacas: o nó da estaca ancora o tirante (um) → CCT; limite fcd3 = 0,72·0,9·25/1,4 = 11,57 MPa (à mão);
    a tensão governante é a maior entre a biela que chega e a pressão de contato N/2/A."""
    b, res = _duas_estacas()
    verif = vn.verificar(res, b)
    no_e = next(n for n in res.modelo.nos if n.tipo == "estaca")
    arv = pq.explicar_no(res, b, no_e.id, verif, combinacao="C")
    assert arv.filhos[1].valor == "CCT"
    assert arv.filhos[2].valor == "11,57 MPa"
    v = verif.no(no_e.id)
    gov = arv.filhos[3]
    assert gov.valor == f"{v.sigma / 1000:.2f} MPa".replace(".", ",")
    valores = [float(f.valor.split()[0].replace(",", ".")) for f in gov.filhos]
    assert max(valores) == pytest.approx(v.sigma / 1000, abs=0.006)
    with pytest.raises(KeyError):
        pq.explicar_no(res, b, "X9", verif)


def test_reacao_soma_vertical_igual_as_acoes():
    """Equilíbrio global conferido fora do método: N = 1400 kN em 2 estacas verticais → 700 kN cada (à mão) e a soma
    das componentes verticais = 1400 kN = 142,76 tf."""
    from estructo.fundacoes.blocos.reacoes import rigido_6gl
    b, _ = _duas_estacas()
    carga = Carregamento("C", {"P1": Esforcos(N=1400)}, com_peso_proprio=False)
    reac = rigido_6gl(b, carga)
    arv = pq.explicar_reacao(reac, b, "E1", combinacao="C")
    assert arv.valor.startswith(f"{700 / 9.80665:.2f}".replace(".", ","))
    eq = next(i for i in arv.filhos if i.titulo.startswith("Equilíbrio global"))
    total = f"{1400 / 9.80665:.2f}".replace(".", ",")
    assert [f.valor.split()[0] for f in eq.filhos[:2]] == [total, total]
