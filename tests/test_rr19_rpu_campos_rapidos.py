"""RR.19 (15/12/2026): extração dos momentos da RPU mais rápida, com o mesmo resultado.

Oráculo: a própria conta de antes, número a número (igualdade exata, não aproximada):
- `momento_no_corte` só com as barras perto do polígono (`_na_caixa`) dá o mesmo total e os mesmos picos que com todas
  as barras do pavimento, para cortes em várias posições e ângulos (Hypothesis), inclusive barras oblíquas e cortes
  na borda da região;
- dentro de `campos_guardados()` as RPUs da mesma grelha pedem os campos uma vez só, e a envoltória é a mesma; fora
  do bloco nada fica guardado."""
from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from estructo.lajes import esforcos_rpu as er


def _malha():
    """Barras em x e em y a cada 0,5 m num pavimento de 12 × 9 m, e algumas oblíquas, com momentos que variam."""
    campos = []
    for k in range(18):
        y = 0.25 + 0.5 * k
        for x0 in (0.0, 4.0, 8.0):
            xs = [0.0, 1.0, 2.0, 3.0, 4.0]
            campos.append(er.CampoBarra((x0, y), (x0 + 4.0, y), 0.5, xs,
                                        [[math.sin(x0 + x + y), -x * y / 7.0] for x in xs]))
    for k in range(24):
        x = 0.25 + 0.5 * k
        campos.append(er.CampoBarra((x, 0.0), (x, 9.0), 0.5, [0.0, 4.5, 9.0],
                                    [[x / 3.0, 1.0], [-x, 2.0], [x * x / 50.0, 0.5]]))
    for k in range(6):
        campos.append(er.CampoBarra((1.0 + k, 1.0), (3.0 + k, 3.5), 0.4, [0.0, 3.2], [[2.0 + k, -1.0], [-k, 0.3]]))
    return campos


REGIOES = [[(2.0, 2.0), (7.0, 2.0), (7.0, 4.0), (2.0, 4.0)],
           [(5.0, 1.0), (11.5, 3.0), (10.0, 8.5), (6.0, 7.0)],
           [(0.0, 0.0), (12.0, 0.0), (12.0, 9.0), (0.0, 9.0)]]


@settings(max_examples=150, deadline=None)
@given(st.integers(0, 2), st.floats(-1.0, 13.0), st.floats(-1.0, 10.0), st.floats(0.0, math.pi))
def test_so_as_barras_perto_dao_o_mesmo_corte(k, x, y, ang):
    campos, regiao = _malha(), REGIOES[k]
    normal = (math.cos(ang), math.sin(ang))
    perto = er._na_caixa(campos, regiao)
    assert len(perto) <= len(campos)
    assert er.momento_no_corte(perto, (x, y), normal, regiao, 2) == er.momento_no_corte(campos, (x, y), normal,
                                                                                         regiao, 2)


def test_corte_na_borda_e_em_cima_de_uma_barra():
    campos, regiao = _malha(), REGIOES[0]
    perto = er._na_caixa(campos, regiao)
    assert len(perto) < len(campos)
    for origem, normal in (((2.0, 3.0), (1.0, 0.0)), ((7.0, 3.0), (1.0, 0.0)), ((4.0, 2.25), (0.0, 1.0)),
                           ((4.25, 2.0), (1.0, 0.0)), ((4.0, 4.0), (0.0, 1.0))):
        assert er.momento_no_corte(perto, origem, normal, regiao, 2) == er.momento_no_corte(campos, origem, normal,
                                                                                         regiao, 2)


class _Comb:
    def __init__(self, nome, parcelas, finalidade="ELU"):
        self.nome, self.parcelas, self.finalidade = nome, parcelas, finalidade


class _Proc:
    def __init__(self):
        self.snapshot, self.resultados, self.combinacoes = object(), {"G": object()}, [_Comb("ELU1", (("G", 1.4),))]


def test_campos_uma_vez_por_grelha_no_bloco(monkeypatch):
    chamadas = []
    malha = _malha()

    def campos(proc, lajes_ids, finalidade="ELU", extras=()):
        chamadas.append(proc)
        return list(malha), ["ELU1", "ELS"]
    monkeypatch.setattr(er, "campos_da_grelha", campos)
    a, b = _Proc(), _Proc()
    assert er._campos(a, ["L1"], None, ()) == (malha, ["ELU1", "ELS"]) and er._campos(a, ["L1"], None, ())
    assert len(chamadas) == 2                                  # fora do bloco: sempre de novo, nada guardado
    with er.campos_guardados():
        assert er._campos(a, ["L1"], None, ())[0] == malha
        er._campos(a, ["L1"], None, ())
        er._campos(a, ["L1"], None, [_Comb("HIPER", (("G", 1.2),))])     # outra combinação a mais: conta de novo
        er._campos(b, ["L1"], None, ())                                    # outra grelha: conta de novo
        a.combinacoes.append(_Comb("ELU2", (("G", 1.0),)))                 # combinações mudadas: conta de novo
        er._campos(a, ["L1"], None, ())
    assert len(chamadas) == 6
    assert er._CAMPOS["chave"] is None and er._CAMPOS["valor"] is None
