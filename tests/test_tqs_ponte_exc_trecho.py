"""PRE.6i (D-2927): a excentricidade do trecho da viga na ida e na volta da ponte com o TQS.

No LDF o «EXC» é em cm, do eixo ao centro do trecho, positivo à direita do sentido da viga (medido na FOR0003 da OBRA-2,
`test_tqs_exc_por_trecho`). Oráculo à mão: V1 20/50 em +x, com a face de cima em y = 0,15: centro em 0,05, que é o eixo levado ao TQS.
Trecho 1 com 30 cm e centro em 0,12: 7 cm à esquerda do eixo, EXC −7. Com a viga guardada ao contrário, a esquerda vira direita: +7.
"""
import json

import pytest

from estructo.geometria.solidos import solidos_da_viga
from estructo.modelo.elementos import Viga
from estructo.tqs import ida
from tests.test_tqs_atualizar_pb5 import _executar, _ldf, _origem_dois_trechos, _volta
from tests.test_tqs_ponte_pb5 import _edificio, mt

LADOS = {"Eixo": (0.05, 0.12), "Face superior": (0.15, 0.27), "Face inferior": (-0.05, -0.03)}      # as mesmas faces nos três


def _viga(lado):
    da_viga, do_trecho = LADOS[lado]
    return Viga("V1", b=0.20, h=0.50, alinhamento=lado, excentricidade=da_viga, pontos=[(0.0, 0.0), (4.0, 0.0), (9.0, 0.0)],
                secoes_trecho=[{"trecho": 1, "b": 0.30, "h": 0.50, "exc": do_trecho}])


@pytest.mark.parametrize("lado", LADOS)
def test_ida_leva_o_centro_do_trecho_medido_do_eixo_da_viga(lado):
    pacote = json.loads(json.dumps(ida.pacote(_edificio(_viga(lado)))))
    v = pacote["plantas"][1]["vigas"][0]
    assert v["pontos"][0] == pytest.approx([0.0, 5.0])
    assert "exc" not in v["trechos"][0] and v["trechos"][1]["exc"] == pytest.approx(-7.0)
    ops, avisos = mt.plano(pacote)
    (op,) = [o for o in ops if o[0] == "viga_trechos"]
    assert op[4] == ((1, 30.0, 50.0, 0.0, pytest.approx(-7.0)),)
    assert "trecho 2 30/50 DFS 0 EXC -7" in mt.texto_do_plano(ops, avisos)


def test_viga_guardada_ao_contrario_troca_o_sinal():
    pontos, nos = ((0.0, 5.0), (400.0, 5.0), (900.0, 5.0)), [(0.0, 5.0), (400.0, 5.0), (700.0, 5.0), (900.0, 5.0)]
    trechos = ((1, 30.0, 50.0, 0.0, -7.0),)
    assert [(t[0], t[4]) for t in mt.geometria_por_no(pontos, trechos, nos)] == [(1, -7.0), (2, -7.0)]
    assert [(t[0], t[4]) for t in mt.geometria_por_no(pontos, trechos, nos[::-1])] == [(0, 7.0), (1, 7.0)]


def _faces(e):
    v = e.pavimentos[1].vigas[0]
    return [(round(min(y for _x, y in s.contorno), 6), round(max(y for _x, y in s.contorno), 6)) for s in solidos_da_viga(e, v, e.pavimentos[1].id)]


def _original(exc):
    e = _origem_dois_trechos()
    e.pavimentos[1].vigas[0].secoes_trecho = [{"trecho": 1, "b": 0.30, "h": 0.50, "exc": exc}]
    return e


@pytest.mark.parametrize("dims, eixo", [("VC1 S1 20.0/50.0 S2 30.0/50.0 EXC -7.00", "1PA 5N 2PB"),
                                        ("VC1 S1 30.0/50.0 EXC 7.00 S2 20.0/50.0", "2PB 5N 1PA")])
def test_volta_igual_nao_muda_nada_tambem_ao_contrario(tmp_path, dims, eixo):
    _base, plano = _volta(tmp_path, _original(0.07), _ldf(dims).replace("VC1 EIXO 1PA 5N 2PB", f"VC1 EIXO {eixo}"))
    assert plano.diferenca.vazia and plano.conflitos == 0, plano.linhas


def test_excentricidade_mudada_no_tqs_vai_ao_original_e_a_inercia_fica(tmp_path):
    """EXC de −7 para −9: centro do trecho em 0,09, faces de −0,06 a 0,24."""
    e = _original(0.07)
    e.pavimentos[1].vigas[0].secoes_trecho[0]["inercia"] = {"divisor_torcao": 10.0}
    _base, plano = _volta(tmp_path, e, _ldf("VC1 S1 20.0/50.0 S2 30.0/50.0 EXC -9.00"))
    _executar(e, plano.diferenca)
    assert plano.conflitos == 0 and _faces(e) == [(-0.10, 0.10), (-0.06, 0.24)]
    assert e.pavimentos[1].vigas[0].secoes_trecho[0]["inercia"] == {"divisor_torcao": 10.0}


def test_viga_inteira_deslocada_no_tqs(tmp_path):
    """Os dois trechos em 20/50 com EXC 4: centro 4 cm à direita, faces de −0,14 a 0,06."""
    e = _original(0.07)
    _base, plano = _volta(tmp_path, e, _ldf("VC1 S1 20.0/50.0 EXC 4.00 S2 20.0/50.0 EXC 4.00"))
    _executar(e, plano.diferenca)
    v = e.pavimentos[1].vigas[0]
    assert v.secoes_trecho == [] and _faces(e) == [(-0.14, 0.06)] * 2


def test_pacote_antigo_sem_excentricidade_nao_apaga_a_do_estructo(tmp_path):
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs.edificio_pasta import importar, ler_pasta
    from tests.test_tqs_conferir_ida import pasta_montada
    e = _original(0.07)
    base = ida.pacote(e)
    base["plantas"][1]["vigas"][0]["trechos"][1].pop("exc")
    montado, _ = importar(ler_pasta(pasta_montada(tmp_path, ldf_cob=_ldf("VC1 S1 20.0/50.0 S2 30.0/50.0"))), 30.0)
    plano = ao.planejar(e, base, ida.pacote(montado), montado)
    assert plano.diferenca.vazia and plano.conflitos == 0, plano.linhas
