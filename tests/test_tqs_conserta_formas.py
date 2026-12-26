"""VI.11j: a busca das peças que param o FXEXTME (`tools/tqs_ponte/conserta_formas.py`), sem o TQS."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import conserta_formas as cf  # noqa: E402

CARGAS = ("cargas", "vigas")


def _dados():
    return {"plantas": [{"nome": "Cima", "aberturas": [{"nome": "F1"}, {"nome": "F2"}],
                         "vigas": [{"nome": f"V{i}", "cargas": [{"valor": 10 * i + j} for j in range(3)]} for i in range(4)]}],
            "pilares": [{"nome": "P1", "nasce": "Cima"}, {"nome": "P2", "nasce": "Baixo"}]}


def test_devolve_tudo_menos_as_pecas_que_param():
    """12 cargas em 4 vigas; a planta só passa sem a V0[2] e a V3[1]: saem as duas e voltam as outras dez."""
    pecas = cf.itens(_dados(), "Cima", CARGAS)
    ruins = {(CARGAS, "V0", 2), (CARGAS, "V3", 1)}
    assert len(pecas) == 12 and set(cf.culpados(pecas, lambda fora: ruins <= set(fora))) == ruins


def test_duas_pecas_que_so_param_juntas_perdem_uma():
    """A F1 e a F2 só param juntas: basta uma ficar fora."""
    pecas = cf.itens(_dados(), "Cima", ("aberturas", ""))
    assert len(cf.culpados(pecas, lambda fora: len(fora) >= 1)) == 1


def test_sem_tira_so_as_pecas_pedidas_e_nao_muda_a_ida():
    d = _dados()
    e = cf.sem(d, "Cima", [(CARGAS, "V1", 0), (("aberturas", ""), "", 1), (("pilares", ""), "", "P1")])
    assert [c["valor"] for c in e["plantas"][0]["vigas"][1]["cargas"]] == [11, 12]
    assert e["plantas"][0]["aberturas"] == [{"nome": "F1"}] and [p["nome"] for p in e["pilares"]] == ["P2"]
    assert d == _dados()


def test_cargas_das_lajes_vao_por_caso():
    """As cargas da laje são um dicionário por caso: sai o caso pedido e o campo segue dicionário."""
    d = {"plantas": [{"nome": "Cima", "lajes": [{"nome": "L1", "cargas": {"G": 0.1, "Q": 0.3}}, {"nome": "L2", "cargas": {}}]}]}
    g = ("cargas", "lajes")
    assert cf.itens(d, "Cima", g) == [(g, "L1", "G"), (g, "L1", "Q")]
    assert [x["cargas"] for x in cf.sem(d, "Cima", [(g, "L1", "Q")])["plantas"][0]["lajes"]] == [{"G": 0.1}, {}]
    assert cf.descrever(d, "Cima", (g, "L1", "Q"))["peca"] == 0.3
