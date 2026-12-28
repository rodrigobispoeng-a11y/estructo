"""MET.22b8: o tubo que passa inteiro no X segura, fora do plano, a emenda do outro (D-3408)."""
import copy
import math

import numpy as np
import pytest

from estructo.aco import relatorio as rl
from estructo.aco import verificacao_chapas_de_no as vc
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from tools.bench.capturar_met21b import galpao


def _critica_da_emenda(n: float, ei: float, a1: float, b1: float, a2: float, b2: float, m: int = 40) -> float:
    """A compressão no tubo emendado que tira o cruzamento do plano: viga de Euler-Bernoulli em elementos finitos (rigidez elástica e geométrica), com a força
    `n` (tração positiva). A rigidez dela no cruzamento se iguala ao empurrão P·(1/a₂ + 1/b₂)."""
    xs = np.concatenate([np.linspace(0, a1, m + 1), a1 + np.linspace(0, b1, m + 1)[1:]])
    k = np.zeros((2 * len(xs), 2 * len(xs)))
    for i, h in enumerate(np.diff(xs)):
        e = ei / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
        g = n / (30 * h) * np.array([[36, 3 * h, -36, 3 * h], [3 * h, 4 * h * h, -3 * h, -h * h], [-36, -3 * h, 36, -3 * h], [3 * h, -h * h, -3 * h, 4 * h * h]])
        k[2 * i:2 * i + 4, 2 * i:2 * i + 4] += e + g
    livres = [j for j in range(len(k)) if j not in (0, len(k) - 2)]
    f = np.zeros(len(k))
    f[2 * m] = 1.0
    return 1 / np.linalg.solve(k[np.ix_(livres, livres)], f[livres])[livres.index(2 * m)] / (1 / a2 + 1 / b2)


def test_no_meio_do_vao_pela_conta_a_mao():
    """10 kN de compressão no que passa e 12 no emendado: 10 + 0,8225·12 = 19,87 kN. Com 5 kN de tração no que passa: 0,8225·(12 − 5) = 5,76 kN. Com 12: nada."""
    meio = (3.6, 3.6)
    assert vc.segura_a_emenda(np.array([-10.0, 5.0, 12.0]), np.array([12.0] * 3), meio, meio) == pytest.approx([19.87, 5.757, 0.0], abs=0.01)


@pytest.mark.parametrize("parte", [0.5, 0.42, 0.3])
@pytest.mark.parametrize("razao", [-0.9, -0.5, 0.0, 1.0, 5.0])
def test_a_favor_da_seguranca_contra_elementos_finitos(parte, razao):
    """Na carga em que o conjunto flamba, a compressão equivalente tem de já ter chegado à de Euler do tubo que passa; no meio do vão e sem tração, sem sobra."""
    ei, vao, outro = 178.0, 7.2, 6.0                                     # kN·m²: TC 88,9 × 3
    a1, a2 = parte * vao, parte * outro
    euler = math.pi ** 2 * ei / vao ** 2
    n = razao * euler
    p = _critica_da_emenda(n, ei, a1, vao - a1, a2, outro - a2)
    conta = float(vc.segura_a_emenda(np.array([n]), np.array([p]), (a1, vao - a1), (a2, outro - a2))[0])
    assert conta >= 0.999 * euler
    if parte == 0.5 and razao <= 0:
        assert conta <= 1.02 * euler


@pytest.fixture(scope="module")
def obra():
    p, e = galpao()
    return p, e, portico_resolvido(p, e, "teste")


def _forcar(monkeypatch, forcas: dict):
    """A normal de cada barra, igual em todas as combinações, sem a flexão."""
    antes = ve.Verificador._esforcos

    def esforcos(s, k, *a, **q):
        esf = antes(s, k, *a, **q)
        if (n := forcas.get(s.pecas[k].rotulo)) is not None:
            esf = np.zeros_like(esf)
            esf[..., 0] = n
        return esf
    monkeypatch.setattr(ve.Verificador, "_esforcos", esforcos)


def _da_emenda(r) -> list:
    c = next(c for c in r.chapas if c.nome == "B13 no cruzamento com B12")
    return [v for v in c.verificacoes if "fora do plano" in v.nome]


def test_os_dois_comprimidos_reprovam_o_que_cada_um_passava(obra, monkeypatch):
    """14 kN em cada um: a barra resiste a 22,6 kN e passa sozinha; segurando a emenda, 14 + 0,8225·14 = 25,5 kN não passa, e a Central diz."""
    p, e, port = obra
    _forcar(monkeypatch, {"B12": -14.0, "B13": -14.0})
    r = ve.verificar(p, e, port)
    sozinha = next(v for q in r.perfis if q.nome == "B12" for v in q.verificacoes if v.nome == "Compressão")
    assert sozinha.ok
    v = next(v for v in _da_emenda(r) if v.nome.startswith("Compressão"))
    assert v.solicitante == pytest.approx(14 * (1 + math.pi ** 2 / 12), rel=0.005) and not v.ok
    assert v.resistente == pytest.approx(sozinha.resistente)
    assert any(a.codigo == rl.CHAPA and "fora do plano" in a.mensagem and "B13 no cruzamento com B12" in a.mensagem for a in rl.avisos_dos_perfis(p, e, r))


def test_o_que_passa_tracionado_segura(obra, monkeypatch):
    p, e, port = obra
    _forcar(monkeypatch, {"B12": 14.0, "B13": -14.0})
    assert not _da_emenda(ve.verificar(p, e, port))


def test_emendado_tracionado_nao_pede_nada(obra, monkeypatch):
    p, e, port = obra
    _forcar(monkeypatch, {"B12": -14.0, "B13": 14.0})
    assert not _da_emenda(ve.verificar(p, e, port))


def test_a_flexao_do_tubo_entra_junto(obra):
    """No galpão, o peso próprio dobra B12: além da compressão, sai a combinada, maior do que ela."""
    p, e, port = obra
    vs = {v.nome.split(" do tubo")[0]: v for v in _da_emenda(ve.verificar(p, e, port))}
    assert set(vs) == {"Compressão", "Axial com flexão"} and vs["Axial com flexão"].aproveitamento > vs["Compressão"].aproveitamento


def test_so_a_tracao_nao_tem_a_conta():
    p, e = copy.deepcopy(galpao())
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.so_tracao = True
    r = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    assert not any("fora do plano" in v.nome for c in r.chapas for v in c.verificacoes)
