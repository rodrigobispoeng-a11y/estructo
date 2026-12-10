"""Exceções do solver que voltam de um processo de trabalho (07/12/2026, obras FERNANDO e RAQUEL da emissão real).

Oráculo: o contrato do pickle (a exceção refeita tem o mesmo tipo, a mesma mensagem e os mesmos dados) e o do
`ProcessPoolExecutor` (a exceção de uma tarefa volta no futuro dela; o pool continua de pé para as outras tarefas)."""
import pickle
from concurrent.futures import ProcessPoolExecutor

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as sn

DIAG = [ct.Diagnostico("erro", "S2-MOLA-REGRA", "mola de pilar fictício sem fórmula conferida", "V1")]


def test_bloqueado_volta_inteiro_pelo_pickle():
    e = pickle.loads(pickle.dumps(sn.Bloqueado(DIAG)))
    assert isinstance(e, sn.Bloqueado)
    assert e.diagnosticos == DIAG
    assert str(e) == "S2-MOLA-REGRA: mola de pilar fictício sem fórmula conferida"


def test_conflito_volta_inteiro_pelo_pickle():
    e = pickle.loads(pickle.dumps(sn._Conflito("C1", "dois apoios")))
    assert (type(e), e.codigo, str(e)) == (sn._Conflito, "C1", "dois apoios")


def test_mecanismo_localizado_volta_inteiro_pelo_pickle():
    """RAQUEL (07/12/2026): a grelha do 02-SUPERIOR quase singular; o snapshot não vai junto, a mensagem e os locais sim."""
    from types import SimpleNamespace as NS
    from estructo.analitico.solver import nucleo as nu
    no = NS(id="N1", x=0.0, y=0.0, z=0.0, origem=[NS(elemento_id="V101")])   # A2: a ordem dos nós vem da geometria
    e0 = sn.MecanismoLocalizado(NS(nos=[no], barras=(), cascas=()), nu.Mecanismo("resíduo alto", (2, 99)))
    e = pickle.loads(pickle.dumps(e0))
    assert type(e) is sn.MecanismoLocalizado and isinstance(e, nu.Mecanismo)
    assert (str(e), e.gls, e.locais) == (str(e0), (2, 99), e0.locais)
    assert e.locais[0][0] == "N1" and e.locais[1][0] == "interno"


def _bloqueia(_):
    raise sn.Bloqueado(DIAG)


def _dobro(x):
    return 2 * x


def test_bloqueado_num_processo_nao_quebra_o_pool():
    with ProcessPoolExecutor(1) as ex:
        f = ex.submit(_bloqueia, 0)
        erro = f.exception(timeout=60)
        assert isinstance(erro, sn.Bloqueado) and erro.diagnosticos == DIAG
        assert ex.submit(_dobro, 21).result(timeout=60) == 42
