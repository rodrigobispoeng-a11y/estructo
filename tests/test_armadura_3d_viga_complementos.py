"""Viga no 3D, complementos (frente «Detalhe de armadura em 3D», P.4e3d2e3, 24/11/2026): barras dobradas de suspensão
e da cortante, grampos de suspensão e de ancoragem e o reforço dos furos no lugar real (hipóteses na D-554, itens 16
a 20). Viga 20 × 50 de 5 m dos testes da V.6 (c = 2,5 cm, estribo ø5); o modelo em cm, x = s + 10 (origem no pilar de
20 cm, −0,10 m; −0,06 no caso da laje). Oráculos à mão no próprio teste; os dados do arranjo vêm do `armacao`."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from estructo.aplicacoes import viga_desenho as vd                       # noqa: E402
from estructo.colisao import colocacao as co                             # noqa: E402
from estructo.colisao import ocorrencias as oc                           # noqa: E402
from estructo.vigas import armacao as am                                 # noqa: E402
from estructo.vigas import dimensionamento as dm                         # noqa: E402
from estructo.vigas.entrada import FuroNaViga                            # noqa: E402
from estructo.vigas.esforcos import DIGITADO, EsforcoViga                # noqa: E402
from test_vigas_v6_armacao import _biapoiada, _par, _viga                # noqa: E402


def _doc(res, arm):
    doc = vd.documento(res, arm, "V1")
    return doc.aplicacao["modelo_3d"], co.do_documento(doc)


def _pl(pontos):
    return [c for q in pontos for c in q]


def _pecas(m, chave):
    return [p for p in m["pecas"] if chave in p["id"]]


def _graves(col):
    return [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"]


def _suspensa(grampo: bool):
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 100.0, 0.15, 0.40)],
                 am.ParametrosArmacao(suspensao_grampo=grampo))
    return res, arm


def test_dobrada_de_suspensao_a_mao():
    """Uma dobrada ø12,5 em s = 2,5 m, no meio da seção (o corte do arranjo a põe em y = 10); os pontos do 2D com
    x = 100·s + 10: (1,32485; 46,375) → (142,485; 46,375), (2,425; 3,625) → (252,5; 3,625) etc. Sem achado."""
    res, arm = _suspensa(False)
    m, col = _doc(res, arm)
    (p,) = _pecas(m, "dobrada")
    d = arm.dobradas[0]
    assert _pl(p["pontos"]) == pytest.approx(_pl([(100 * s + 10, 10.0, z) for s, z in d.pontos()]), abs=1e-4)
    assert p["pontos"][2] == pytest.approx((252.5, 10.0, 3.625)) and p["pontos"][0][0] == pytest.approx(142.4848, abs=1e-4)
    assert not _graves(col) and not m["avisos"]


def test_grampo_de_suspensao_abraca_as_barras_a_mao():
    """2 grampos ø10 (largura 14, gancho 12) entre s = 2,25 e 2,75: x = 225 + 12,5 + 10 = 247,5 e 272,5 (longe dos
    estribos de 231,2 e 250,4: 2,9 cm > (11,5 + 5,75)/20). As barras de canto embaixo ø12,5 em c + φt + φ/2 = 3,625;
    o grampo por fora delas: perna em 3,625 − 0,625 − 0,5 = 2,5 (e 20 − 2,5 = 17,5), fundo em z = 2,5; em cima por
    cima das barras ø10 (eixo 50 − 3,5 = 46,5): 46,5 + 0,5 + 0,5 = 47,5; gancho para dentro 12 − 0,5 = 11,5 → 14,0 e
    6,0; pino = ø da barra de canto (12,5). Cobrimento 2,5 + 0,5 − 1,0 = 2,0 cm, aceito pelo Eng. Rodrigo na zona de suspensão (D-554 item
    18, 24/11/2026): sem achado."""
    res, arm = _suspensa(True)
    m, col = _doc(res, arm)
    g = _pecas(m, "grampo")
    assert [p["pontos"][0][0] for p in g] == pytest.approx([247.5, 272.5])
    assert _pl(q[1:] for q in g[0]["pontos"]) == pytest.approx(_pl([(14.0, 47.5), (2.5, 47.5), (2.5, 2.5), (17.5, 2.5),
                                                                    (17.5, 47.5), (6.0, 47.5)]), abs=1e-6)
    assert g[0]["pino"] == 12.5 and g[0]["papel"] == "estribo"
    assert g[0]["cobrimento_aceito"] == pytest.approx(2.0)
    assert not _graves(col)


def test_grampo_de_ancoragem_apoiado_na_camada_a_mao():
    """Viga com laje (t = 12 cm), q = 24: grampo ø10 no P1 de s = −0,035 a 0,445, origem −0,06 m: a curva em
    x = −3,5 + 6 + 0,5 = 3,0, as pontas em 44,5 + 6 = 50,5; pernas por dentro dos estribos encostadas:
    y = 2,5 + 0,5 + 11,5/20 = 3,575 e 16,425; apoiado na 1ª camada ø12,5 (eixo 3,625) com as envolventes:
    z = 3,625 + (14,375 + 11,5)/20 = 4,91875. Contato declarado com as barras de baixo; sem achado."""
    res = dm.dimensionar_viga(_viga([0.0, 5.0], t=0.12), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    m, col = _doc(res, arm)
    g = _pecas(m, "grampo")
    assert len(g) == 2
    assert _pl(g[0]["pontos"]) == pytest.approx(_pl([(50.5, 3.575, 4.91875), (3.0, 3.575, 4.91875),
                                                     (3.0, 16.425, 4.91875), (50.5, 16.425, 4.91875)]), abs=1e-6)
    assert g[1]["pontos"][1] == pytest.approx((509.0, 3.575, 4.91875), abs=1e-6)
    assert not _graves(col)


def test_dobradas_da_cortante_com_lugar_reservado_a_mao():
    """D-554 item 17 (Eng. Rodrigo, 24/11/2026): o arranjo reserva a vaga das dobradas na 1ª camada, logo depois dos
    cantos, e a coluna acima dela fica livre. q = 50: dobradas ø12,5 2 no P1 e 2 no P2 (não se sobrepõem: 2 vagas);
    8 barras ø12,5 de positivo. Em bw = 20, 4 por camada, de 3,625 a 16,375 a cada 4,25: cantos 3,625 e 16,375, vagas
    7,875 e 12,125; as colunas das vagas ficam vazias nas camadas de cima, então as 8 barras vão aos cantos de 4
    camadas (3,625; 6,875; 10,125; 13,375). As dobradas em y = 7,875 e 12,125, o trecho de baixo na 1ª camada
    (z = 3,625), os pontos do 2D com x = 100·s + 10. Sem conflito com as dobradas; ficam o C1 das pernas dos ganchos
    das duas N2 empilhadas no canto e o C4 da camada de cima no apoio, achados do arranjo."""
    import test_vigas_v6c3c_dobradas_cortante as tc
    res = tc._res(50, dobradas=True)
    arm = am.armar_viga(res)
    corte = next(cc for cc in am.cortes(arm, res) if cc.rotulo.startswith("Vão") or cc.s == pytest.approx(2.5))
    assert sorted({q.x for q in corte.barras if q.y < 25}) == pytest.approx([3.625, 16.375])
    assert sorted({q.y for q in corte.barras if q.y < 25}) == pytest.approx([3.625, 6.875, 10.125, 13.375])
    m, col = _doc(res, arm)
    d = _pecas(m, "dobrada")
    assert [p["pontos"][0][1] for p in d] == pytest.approx([7.875, 12.125, 7.875, 12.125])
    dc = arm.dobradas_cortante[0]
    assert _pl(d[0]["pontos"]) == pytest.approx(_pl([(100 * s + 10, 7.875, z) for s, z in dc.pontos()]), abs=1e-4)
    assert d[0]["pontos"][3] == pytest.approx((69.125, 7.875, 3.625))
    assert not [o for o in _graves(col) if any("dobrada" in i for i in o.ids) and o.classe != "C4"]


def test_furo_reforco_a_mao():
    """Furo 30 × 15 com topo a 17,5 cm em s = 1,5 (x 145 a 175, z 17,5 a 32,5); peças do arranjo: barras ø8 2 em cima
    (reto 118) e ø10 3 embaixo (106; eram 5 ø8, bitola maior pela D-554 item 20), estribos dos banzos ø5 3 × (15 × 12),
    suspensão ø5 2 por lado.
    - estribo do banzo de cima: eixo de 50 − 2,5 − 0,25 = 47,25 a 47,25 − (12 − 0,5) = 35,75 (3 cm do furo), em
      x = 145 + (i + 0,5)·10 = 150, 160, 170; o de baixo de 2,75 a 14,25;
    - barras de canto tangentes por dentro da dobra (pino máx(3·5; 8) = 15 mm): (15 + 5)/2 − (15 − 8)/(2√2) =
      7,52513 mm → y = 2,75 + 0,752513 = 3,502513, z = 35,75 + 0,752513 = 36,502513; de x = 160 − 59 + 0,4 = 101,4 a
      218,6; embaixo, ø10 (pino máx(15; 10) = 15): (15 + 5)/2 − (15 − 10)/(2√2) = 8,23223 mm → z = 14,25 − 0,823223 =
      13,426777; a do meio apoiada na perna, (5 + 10)/2 = 7,5 mm → z = 14,25 − 0,75 = 13,5;
    - suspensão: o 1º com o cobrimento até o furo, 2,5 + 0,25 = 2,75 → 142,25 e 177,75; o 2º 5 cm depois, 137,25 e
      182,75; gancho para fora do furo;
    - concreto em 4 blocos em volta do furo. Sem achado (o C4 das 5 barras ø8 em 20 cm saiu com a bitola maior)."""
    v = replace(_viga([0.0, 5.0]), furos=(FuroNaViga("F1", 1.5, 0.30, 0.15, 0.175),))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    m, col = _doc(res, arm)
    assert m["furos"] == [{"nome": "F1", "x0": 145.0, "x1": 175.0, "z0": 17.5, "z1": 32.5, "circular": False}]
    est = {p["id"].split(":")[0]: [] for p in m["pecas"] if p["uso"] == "estribo"}
    for p in m["pecas"]:
        if p["uso"] == "estribo":
            est[p["id"].split(":")[0]].append(p)
    sup = [p for p in est["N7"]]
    assert [p["pontos"][0][0] for p in sup] == pytest.approx([150.0, 160.0, 170.0])
    assert [sup[0]["pontos"][0][2], sup[0]["pontos"][2][2]] == pytest.approx([35.75, 47.25])
    assert [est["N8"][0]["pontos"][0][2], est["N8"][0]["pontos"][2][2]] == pytest.approx([2.75, 14.25])
    dcm = ((15 + 5) / 2 - (15 - 8) / (2 * math.sqrt(2))) / 10
    b = _pecas(m, "N5:furo")
    assert _pl(b[0]["pontos"]) == pytest.approx(_pl([(101.4, 2.75 + dcm, 35.75 + dcm), (218.6, 2.75 + dcm, 35.75 + dcm)]),
                                                abs=1e-6)
    assert b[0]["pontos"][0][1] == pytest.approx(3.502513, abs=1e-6)
    i = _pecas(m, "N6:furo")
    assert len(i) == 3 and i[1]["pontos"][0][1:] == pytest.approx((10.0, 13.5), abs=1e-9)
    dc10 = ((15 + 5) / 2 - (15 - 10) / (2 * math.sqrt(2))) / 10
    assert i[0]["pontos"][0][2] == pytest.approx(13.426777, abs=1e-6) == 14.25 - dc10
    s = est["N9"]
    assert [p["pontos"][0][0] for p in s] == pytest.approx([142.25, 177.75, 137.25, 182.75])
    assert [p["sentido"] for p in s] == [-1.0, 1.0, -1.0, 1.0]
    assert len(col.hospedeiros) == 4
    assert not _graves(col)
