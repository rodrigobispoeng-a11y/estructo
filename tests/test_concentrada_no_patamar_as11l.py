"""AS.11l: os 2,5 kN nas travessas, nas vigas e nos pilaretes do patamar (D-4448). Oráculo: a estática de cada barra, feita à mão no teste."""
import numpy as np
import pytest

from estructo.aco import concentrada_no_patamar as cp
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_escada_giro as eg
from tests.test_escada_com_giro_as11 import _escada, _guarda_corpo, _mezanino, _verificar
from tests.test_escada_dois_patamares_as11e import _dois, _dos_lados, _tres

P = 1.5 * 2.5                                                 # kN de cálculo


def _caso(**v):
    p, e = _mezanino()
    c = _escada(e, **v)
    quem = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    travessas = sorted(k for k in c.barras if k.startswith("T"))
    quadro = [c.barras[k] for k in (*travessas, *eg.VIGAS)]
    return e, c, quem, cp.NoQuadro(quem, quadro, [c.barras[k] for k in sorted(eg.CANTOS.values())])


def _momento_no_meio(v, k: int, n: int) -> float:
    """kN·m: o do meio do vão menos a média dos das pontas, que é o da barra biapoiada."""
    x, m = v._estacoes[k][1], v._esforcos(k)[n, :, 4]         # noqa: SLF001
    return float(np.interp(x[-1] / 2, x, m)) - (m[0] + m[-1]) / 2


def test_o_momento_da_travessa_a_mao():
    """Biapoiada, sem as pontas: com a força no meio, P·ℓ/4 no lugar de 1,5·q·ℓ²/8. A diferença não depende da rigidez das vigas."""
    e, c, quem, com = _caso()
    barra = next(b for b in e.barras_metalicas if b.id == c.barras["T2"])
    k, n = quem.da_peca(barra.id)[0], quem._nomes.index("ELU1")          # noqa: SLF001
    vao = quem.pecas[k].L
    assert vao == pytest.approx(1.20 - 0.06604, abs=1e-3)
    antes = _momento_no_meio(quem, k, n)
    q = 1.5 * barra.carga_variavel
    trocas = [abs(_momento_no_meio(x, k, n) - antes) for x in com._casos]                          # noqa: SLF001
    assert max(trocas) == pytest.approx(P * vao / 4 - q * vao ** 2 / 8, rel=2e-3)
    # a força nas outras barras deixa esta só com a carga permanente
    fora = [x for x in com._casos if abs(abs(_momento_no_meio(x, k, n) - antes) - q * vao ** 2 / 8) < 1e-3]          # noqa: SLF001
    assert len(fora) == len(com._casos) - 9                              # noqa: SLF001


def test_a_soma_das_pontas_e_a_forca():
    """As duas pontas da travessa levam P e a permanente, no lugar da variável. Com o quadrado encostado numa ponta, ela leva quase tudo."""
    e, c, quem, com = _caso()
    barra = next(b for b in e.barras_metalicas if b.id == c.barras["T1"])
    k, n = quem.da_peca(barra.id)[0], quem._nomes.index("ELU1")          # noqa: SLF001
    vao, q = quem.pecas[k].L, 1.5 * barra.carga_variavel
    pontas = [[-float(x.na_ponta(barra.id, fim)[1][n][2]) for fim in (False, True)] for x in (quem, *com._casos)]     # noqa: SLF001
    total = sum(pontas[0])
    carregados = [p for p in pontas[1:] if sum(p) > total - q * vao + 1.0]
    assert len(carregados) == 9 and all(sum(p) == pytest.approx(total - q * vao + P, rel=1e-3) for p in carregados)
    permanente = (total - q * vao) / 2
    assert max(max(p) for p in carregados) - permanente == pytest.approx(P * (vao - 0.10) / vao, rel=0.03)


def test_nas_ligacoes_entram_as_duas_cargas():
    _e, c, quem, com = _caso()
    nomes, f = com.na_ponta(c.barras["T1"], False)
    antes = quem.na_ponta(c.barras["T1"], False)
    assert nomes[:len(antes[0])] == antes[0] and np.array_equal(f[:len(antes[0])], antes[1])
    assert "ELU1 com 2,5 kN no patamar" in nomes and len(nomes) == len(f) == (1 + len(com._casos)) * len(antes[0])    # noqa: SLF001
    longarina = c.barras["1.LE1"]
    assert com.na_ponta(longarina, True)[0] == quem.na_ponta(longarina, True)[0]


def test_na_verificacao():
    """As três linhas do patamar, sem flecha; as barras do pórtico ficam com o que já tinham."""
    p, e = _mezanino()
    _escada(e)
    linhas = {x.nome: x for x in _verificar(p, e).perfis}
    for nome in ("travessas", "vigas", "pilaretes"):
        x = linhas[f"EL1-{nome}"]
        assert 0.0 < x.aproveitamento < 1.0 and all("2,5 kN" in q.combinacao for q in x.verificacoes) and not any(q.nome.startswith("Flecha") for q in x.verificacoes)
    t = max(linhas[f"EL1-T{k}"].aproveitamento for k in (1, 2, 3))
    assert linhas["EL1-travessas"].aproveitamento > 1.5 * t
    assert not any("2,5 kN" in q.combinacao for q in linhas["EL1-T1"].verificacoes)


def test_a_travessa_fraca_reprova_so_com_a_forca():
    p, e = _mezanino()
    _escada(e, travessa="U 50 × 25 × 2,00")
    linhas = {x.nome: x for x in _verificar(p, e).perfis}
    fortes = [q.aproveitamento for k in (1, 2, 3) for q in linhas[f"EL1-T{k}"].verificacoes if "Flecha" not in q.nome]
    assert max(fortes) < 1.0 < linhas["EL1-travessas"].aproveitamento


def test_sem_portico_avisa(monkeypatch):
    monkeypatch.setattr(cp.NoQuadro, "__bool__", lambda _x: False)
    p, e = _mezanino()
    _escada(e, forma=cj.EM_L)
    assert any("2,5 kN" in x and "EL1" in x for x in _verificar(p, e).avisos)


def test_com_o_guarda_corpo_o_pior_lugar_sai_do_meio():
    """O corrimão com 1,7 kN/m põe momento na ponta da travessa. Só com a distribuída ela atende (0,90); com os 2,5 kN não: 1,03 no pórtico refeito com a força em muitas posições
    (revisão da AS.11l). Só no meio e nas pontas daria 0,94."""
    p, e = _mezanino()
    _guarda_corpo(e, _escada(e), horizontal=1.7)
    # os montantes do patamar nos lugares para os quais o pórtico foi refeito, antes de a AS.11p os afastar do canto
    onde = {"1.M6": (4.185, -3.1092), "1.M7": (4.185, -3.6945), "2.M1": (4.122, -3.79448), "2.M2": (3.39, -3.79448), "2.M3": (2.658, -3.79448), "2.M4": (1.926, -3.79448),
            "3.M1": (1.85902, -3.69448), "3.M2": (1.85902, -3.0985)}
    movidos = [b for b in e.barras_metalicas if b.nome.removeprefix("GC1-") in onde]
    assert len(movidos) == len(onde)
    for b in movidos:
        b.inicio, b.fim = ((*onde[b.nome.removeprefix("GC1-")], q[2]) for q in (b.inicio, b.fim))
    linhas = {x.nome: x for x in _verificar(p, e).perfis}
    assert max(linhas[f"EL1-T{k}"].aproveitamento for k in (1, 2, 3)) < 1.0
    assert linhas["EL1-travessas"].aproveitamento == pytest.approx(1.032, abs=0.01)


def test_cada_patamar_com_a_sua_carga():
    """Na escada de três lances cada patamar tem as três linhas, e a força num não mexe na carga do outro."""
    p, e = _mezanino(altura=4.5)
    c = _tres(e)
    outro = eg.PREFIXOS[1]
    linhas = {x.nome for x in _verificar(p, e).perfis}
    assert {f"EL1-{x}{nome}" for x in ("", outro) for nome in ("travessas", "vigas", "pilaretes")} <= linhas
    quem = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k, n = quem.da_peca(c.barras[f"{outro}T1"])[0], quem._nomes.index("ELU1")                       # noqa: SLF001
    com = cp.NoQuadro(quem, [c.barras[q] for q in ("T1", "V1")], [c.barras[f"{outro}T1"]])
    assert com and all(_momento_no_meio(x, k, n) == pytest.approx(_momento_no_meio(quem, k, n), rel=1e-3) for x in com._casos)    # noqa: SLF001


@pytest.mark.parametrize("folga", (0.06, 0.064, 0.10))
def test_a_forca_fica_dentro_da_barra(folga):
    """No patamar preso no concreto a viga tem um nó a poucos milímetros do lugar da ponta: a força cai na barra certa, e a verificação sai."""
    p, e = _mezanino()
    _dos_lados(e, folga=folga, lados=(-1, 1))
    c = _dois(e)
    quem = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    com = cp.NoQuadro(quem, [i for k, i in c.barras.items() if k in eg.VIGAS or k[0] == "T"], [])
    comprimento = {b.id: x1 - x0 for q in quem.pecas for b, x0, x1 in zip(q.barras, q.x, q.x[1:])}
    assert com and all(-1e-9 <= t <= comprimento[barra] + 1e-6 for barra, t in com._onde)          # noqa: SLF001
    assert any(x.nome == "EL1-travessas" for x in _verificar(p, e).perfis)
