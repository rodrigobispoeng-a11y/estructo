"""D-1845 (VI.10b4e, OBRA-3 R02, 11/12/2026): viga que passa encostada na face do pilar se apoia nele.

Oráculo: o pórtico do TQS V26 da OBRA-3 R02 (ESPACIAL/FOR0001.POR, lido barra a barra) e o EIXO da V118 no
02-SUPERIOR.LDF. A V118 (19/55) tem o eixo em x = 2,0276 e a face em 2,0276 − 0,095 = 1,9326; o P23 (30/30) tem o centro
em x = 1,7826 e a face em 1,7826 + 0,15 = 1,9326: as faces se tocam, sobreposição 0. O LDF lista o P23 entre os apoios
da V118 («30RV112 51N 52P23 53RP109 27P21») e, no .POR, as barras 282 e 284 da V118 chegam ao nó 184, que é o do P23.
A D-1525 pedia 1 cm de sobreposição e deixava a V118 solta no P23.

Caso de teste (o da D-1525): P1 (0; 0), P2 (6; 0) e P3 (3; y), 20 × 20; VA (0; 0)–(6; 0), 30 × 50. Com y = 0,25 a face do
P3 fica em 0,15 = meia largura da viga: encostada, a VA ganha a estação do P3 em s = 3,00 (projeção do centro), ligada
ao nó dele por um trecho rígido de (0; −0,25). Com y = 0,255 sobra 5 mm de folga e a VA passa solta (teste da D-1525).
Na grelha vale a mesma regra (`grelha._estacao_na_largura`)."""
import pytest

from estructo.analitico import grelha
from tests.test_portico_viga_cobre_pilar_d1525 import _gerar, _topo_do_pilar


def test_viga_encostada_na_face_se_apoia_no_pilar():
    snap, p3 = _gerar(0.25)
    topo = _topo_do_pilar(snap, p3)
    ligacoes = [o for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"]
    ids = {o.id for o in ligacoes}
    assert len([b for b in snap.barras if b.offset_i in ids or b.offset_j in ids]) == 2   # a VA dos dois lados
    for o in ligacoes:
        assert o.vetor[1] == pytest.approx(-0.25, abs=1e-9)        # do centro do pilar (y 0,25) ao eixo (y 0)
        assert o.ponto_fisico[0] == pytest.approx(3.0, abs=1e-9)   # estação na projeção do centro
    msg = [d.mensagem for d in snap.diagnosticos if d.codigo == "K2-PILAR-NA-LARGURA"]
    assert msg and "encosta na face do P3" in msg[0] and "D-1845" in msg[0]


def test_grelha_viga_encostada_apoia_na_projecao_do_centro():
    eixo = [(0.0, 0.0), (6.0, 0.0)]
    poli = [(2.9, 0.15), (3.1, 0.15), (3.1, 0.35), (2.9, 0.35)]      # 20 × 20, centro (3; 0,25): face em y = 0,15
    assert grelha._estacao_na_largura(eixo, [0.0, 6.0], 0.30, poli, (3.0, 0.25)) == pytest.approx(3.0)
    folga = [(x, y + 0.005) for x, y in poli]                          # 5 mm de folga: solta
    assert grelha._estacao_na_largura(eixo, [0.0, 6.0], 0.30, folga, (3.0, 0.255)) is None
