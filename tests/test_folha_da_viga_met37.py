"""MET.37: a folha da viga com a folga de cada ponta, a distância de eixo a eixo dos apoios e o símbolo da solda da chapa de topo.

Oráculo, na mão: pilares a cada 5 m, viga de 4754 mm já com as chapas de topo e centrada no vão: (5000 - 4754)/2 = 123 mm em cada ponta.
Chapa de topo de 230 mm com furos a 105 mm: (230 - 105)/2 = 62,5 mm; de 145 mm num perfil de 100 mm: (145 - 100)/2 = 22,5 mm.
"""
import dataclasses

import pytest
from shapely.geometry import LineString, MultiLineString

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_apoios as ma
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_vistas as mv
from estructo.desenho import cotas_metalica as ct
from tests.test_macros_metalicas_met20d import _completo


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, fb.fabricacao(e, p.criterios)


def _textos(d):
    return [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]


def test_folga_de_cada_ponta_ate_o_eixo_do_pilar(obra):
    marca = next(m for m in obra[2].vigas if m.marca == "VM.1")
    assert len(marca.pecas) == 6
    for q in marca.pecas:                                         # também junto dos pilares soldados pelo editor
        assert ma.folgas(obra[2], q) == pytest.approx((123.0, 123.0), abs=0.01)


def test_sem_apoio_nao_ha_folga(obra):
    f = dataclasses.replace(obra[2], pilares=[], vigas=obra[2].vigas)
    assert ma.folgas_da_marca(f, next(m for m in f.vigas if m.marca == "VM.1")) is None


def test_folha_da_viga(obra):
    p, e, _f = obra
    d = next(d for d in md.documentos(e, p.criterios)[0] if d.aplicacao.get("marca") == "VM.1")
    t = _textos(d)
    assert t.count("123") == 2 and t.count("5000") == 1 and t.count("DE EIXO A EIXO DOS APOIOS") == 1
    assert t.count("62,5") == 2 and t.count("22,5") == 2
    [solda] = [o.anotacao.conteudo for o in d.objetos if o.anotacao is not None and o.anotacao.tipo == "Solda"]
    assert solda["abaixo"]["tamanho"] == "3" and solda["contorno"] and "TÍP." in solda["cauda"]          # filete de 3 mm em todo o contorno


def test_corte_na_altura_da_elevacao(obra):
    """Rodrigo, 26/12/2026: «Alinhe a seção com a elevação». O furo da chapa de topo no corte e o traço dele na elevação ficam no mesmo y."""
    p, e, _f = obra
    d = next(d for d in md.documentos(e, p.criterios)[0] if d.aplicacao.get("marca") == "VM.1")
    no_corte = {round(o.primitiva.pontos[0][1], 4) for o in d.objetos if o.primitiva is not None and o.nivel == mv.N_FURO and o.primitiva.tipo == "Círculo"}
    na_elevacao = {round(o.primitiva.pontos[0][1], 4) for o in d.objetos if o.primitiva is not None and o.nivel == mv.N_FURO and o.primitiva.tipo == "Linha"
                   and o.primitiva.pontos[0][1] == pytest.approx(o.primitiva.pontos[1][1], abs=1e-6)}
    assert len(no_corte) == 2 and no_corte <= na_elevacao


def test_a_linha_de_chamada_para_antes_do_desenho():
    """Rodrigo, 26/12/2026: «Ajuste a linha de cota para interromper antes de encontrar o desenho». Na mão, em 1:10: 1 mm de papel são 10 mm."""
    assert ct.comeco_da_chamada((0.0, 0.0), (0.0, 0.10), 0.01) == pytest.approx((0.0, 0.01))
    assert ct.comeco_da_chamada((0.0, 0.0), (0.016, 0.0), 0.01) == pytest.approx((0.008, 0.0))          # a curta perde só a metade
    for fim in ((0.0, 0.10), (0.016, 0.0), (0.06, 0.08)):
        assert ct.ponto_medido(ct.comeco_da_chamada((0.0, 0.0), fim, 0.01), fim, 0.01) == pytest.approx((0.0, 0.0), abs=1e-12)


def test_nenhuma_chamada_encosta_na_viga(obra):
    p, e, _f = obra
    d = next(d for d in md.documentos(e, p.criterios)[0] if d.aplicacao.get("marca") == "VM.1")
    retas = {n: [o.primitiva.pontos for o in d.objetos if o.primitiva is not None and o.nivel == n and o.primitiva.tipo == "Linha"] for n in (mv.N_COTA, mv.N_PERFIL, mv.N_CHAPA)}
    peca = MultiLineString([q for n in (mv.N_PERFIL, mv.N_CHAPA) for q in retas[n] if q[0] != q[1]])
    longas = [LineString(q) for q in retas[mv.N_COTA] if abs(q[0][0] - q[1][0]) < 1e-9 and abs(q[0][1] - q[1][1]) > 0.004 * d.escala]
    assert len(longas) > 8 and min(x.distance(peca) for x in longas) == pytest.approx(ct.FOLGA_DA_CHAMADA_MM * d.escala / 1000, rel=0.01)
