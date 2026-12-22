"""D-1528 (10/12/2026): a viga com o eixo fora da seção do pilar (D-1523/D-1525) chega ao nó do pilar só pelo trecho
rígido, sem o trecho flexível P1; a viga com o eixo dentro do pilar continua com a P1.

Oráculo: o pórtico do TQS V26 da OBRA-9 reconstruída em Modelo IV (ESPACIAL/FOR0001.POR, pasta privada). A V211
(30/40) passa 1 cm fora do P12 (14/40) e 2,8 cm fora do P26 (Ø 40); a V207 (19/50) passa 2 cm fora do P26: as barras
283, 284, 301, 303, 304 e 305 ligam direto ao nó do pilar com offset rígido, sem barra P1. A V205 (14/50), com o eixo
dentro do P12, chega ao pilar pela P1 273 (RIGID, 0,10 m).

Caso: o mesmo da D-1525 (VA 30/50 sobre P1, P2 e P3 20/20). Com o P3 em y = 0,20 (eixo fora, largura entra 5 cm) as
barras da VA no P3 não têm mola; no P1 e no P2 (eixo dentro) têm.
"""
from test_portico_viga_cobre_pilar_d1525 import _gerar, _topo_do_pilar


def _barras_no(snap, no_id):
    off = {o.id: o for o in snap.offsets if o.no_analitico == no_id and o.motivo == "ligacao_viga_pilar"}
    return [(b, b.offset_i in off, b.offset_j in off) for b in snap.barras if b.offset_i in off or b.offset_j in off]


def test_eixo_fora_do_pilar_sem_trecho_flexivel():
    snap, p3 = _gerar(0.20)
    barras = _barras_no(snap, _topo_do_pilar(snap, p3).id)
    assert len(barras) == 2
    for b, no_i, no_j in barras:
        assert (b.mola_i if no_i else b.mola_j) is None


def test_eixo_dentro_do_pilar_continua_com_p1():
    snap, p3 = _gerar(0.20)
    pontas = [b.mola_i is not None or b.mola_j is not None for b in snap.barras
              if b.tipo == "portico" and b.origem and b.origem[0].motivo == "trecho_viga"]
    assert sum(pontas) >= 2          # as pontas da VA no P1 e no P2
