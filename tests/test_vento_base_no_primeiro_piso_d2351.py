"""VI.11z19 (D-2351): a meia faixa de vento abaixo do 1º piso entra no nó do 1º piso, como o TQS V26.

Oráculo do TQS: FOR0001.POR da obra-padrão (V26), casos 5 a 8: nenhuma força nos nós da base (z = 0) e, no 1º piso
(z = 3), a soma das duas meias faixas vizinhas mais a meia faixa de baixo (90°: 38,49 kN = 25,67 + 12,84, os dois
números do Estructo para o piso e para a base).

Caso reduzido (o modelo de `test_vento_portico`, pisos 0, 3 e 6 m, faixas de 3 m com F = q·1,2·2,7·3 no vento 0°):
à mão, com o critério ligado, o 1º piso (3 m) recebe F (metade de cada faixa) + F/2 (a meia faixa de baixo) = 1,5·F,
o de 6 m F/2 e a base nada; a soma das reações em X continua −2·F (a força inteira do vento).
"""
import pytest
from test_vento_portico import _modelo, _q

from estructo.analitico import combinacoes as cm
from estructo.analitico import portico
from estructo.analitico import vento as vt
from estructo.modelo import Criterio

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240")


def _forcas_por_cota(s, caso):
    nos = {n.id: n for n in s.nos}
    saida = {}
    for c in s.cargas_nodais:
        if c.caso == caso:
            z = round(nos[c.no].z, 6)
            saida[z] = saida.get(z, 0.0) + c.forca[0]
    return saida


def test_meia_faixa_de_baixo_no_primeiro_piso():
    proj, ed = _modelo()
    snap = portico.gerar(proj, ed)
    casos, _ = vt.casos_do_edificio(proj, ed)
    s, avisos = vt.com_vento(snap, ed, casos, base_no_primeiro_piso=True)
    assert avisos == []
    f = _q() * 1.2 * 2.7 * 3.0
    por_cota = _forcas_por_cota(s, "Vento 0° +e")
    assert por_cota.get(0.0, 0.0) == pytest.approx(0.0)
    assert por_cota[3.0] == pytest.approx(1.5 * f, rel=1e-6)
    assert por_cota[6.0] == pytest.approx(0.5 * f, rel=1e-6)
    r = cm.resolver_casos(s)["Vento 0° +e"]
    assert sum(v[0] for v in r.reacoes.values()) == pytest.approx(-2 * f, rel=1e-6)


def test_criterio_padrao_como_o_tqs():
    from estructo import criterios as cr
    d = cr.POR_CHAVE["vento_base_no_primeiro_piso"]
    assert d.tipo == "sim/não" and d.padrao is True                # padrão: como o TQS
    proj, ed = _modelo()
    assert vt.base_no_primeiro_piso(proj, ed) is False             # a fixture volta ao padrão de antes (no pé)
    proj.criterios.append(Criterio("vento_base_no_primeiro_piso", True, "edifício", ed.id))
    assert vt.base_no_primeiro_piso(proj, ed) is True
