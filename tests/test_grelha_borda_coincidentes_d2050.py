"""D-2050 (OBRA-7, 05-GARAGEM, L8008): a ligação pelas bordas (`ligar_pelas_bordas`, T.10) encadeava o vértice da laje
e o nó de apoio do P540 na viga (nó próprio do G7, na mesma posição) numa barra de comprimento zero. A carga da laje
dividia por zero (`cargas._distribuir`), a grelha da planta não resolvia e o pórtico seguia sem as lajes dela: PP
−602 tf e acidental −811 tf no edifício contra o TQS, N dos pilares ~10 % abaixo.

Oráculo (manual): numa borda com nós em t = 0 (dois coincidentes), 0,5 e 1, a cadeia fica com um nó por posição; no
grupo coincidente fica o nó com vínculo, senão o do trecho solto, senão o de menor id; nenhum par consecutivo da cadeia
tem a mesma posição."""
import math

from estructo.analitico.grelha import _cadeia_sem_coincidentes

XYZ = {"Nv": (0.0, 0.0), "Nap": (0.0, 0.0), "Nm": (0.5, 0.0), "Nf": (1.0, 0.0), "Nq": (0.0005, 0.0),
       "Nl": (0.002, 0.0)}


def _cadeia(pontos, apoiados=(), ativos=()):
    return _cadeia_sem_coincidentes(sorted(pontos), XYZ.__getitem__, set(apoiados), set(ativos), 1e-3)


def test_vertice_sobre_o_apoio_fica_so_o_no_do_apoio():
    c = _cadeia([(0.0, "Nv"), (0.0, "Nap"), (0.5, "Nm"), (1.0, "Nf")], apoiados={"Nap"})
    assert [i for _t, i in c] == ["Nap", "Nm", "Nf"]
    assert all(math.dist(XYZ[a], XYZ[b]) > 1e-3 for (_s, a), (_t, b) in zip(c, c[1:]))


def test_sem_apoio_fica_o_no_do_trecho_solto_depois_o_menor_id():
    assert [i for _t, i in _cadeia([(0.0, "Nv"), (0.0, "Nap"), (1.0, "Nf")], ativos={"Nv"})] == ["Nv", "Nf"]
    assert [i for _t, i in _cadeia([(0.0, "Nv"), (0.0, "Nap"), (1.0, "Nf")])] == ["Nap", "Nf"]


def test_tolerancia_de_1_mm():
    """0,5 mm do vértice junta (barra de 0,5 mm seria só ruído na matriz); 2 mm não junta."""
    assert [i for _t, i in _cadeia([(0.0, "Nv"), (0.0005, "Nq"), (1.0, "Nf")])] == ["Nq", "Nf"]
    assert [i for _t, i in _cadeia([(0.0, "Nv"), (0.002, "Nl"), (1.0, "Nf")])] == ["Nv", "Nl", "Nf"]


def test_cadeia_sem_coincidentes_nao_muda():
    pontos = [(0.0, "Nv"), (0.5, "Nm"), (1.0, "Nf")]
    assert _cadeia(pontos) == pontos
