"""Estribos abertos e fechados (pedido do Eng. Rodrigo, 18/11/2026; D-407).

NBR 6118:2023: 18.3.3.2 (o ramo horizontal envolve a armadura tracionada; se a face oposta também puder ser tracionada,
fecha-se ali) e 18.3.4 (com torção, estribos fechados). Critério desligado por padrão (`estribo_aberto`).

Oráculo (à mão), viga 20/50, c = 2,5 cm, φt = 5 mm:
- medidas externas: b = 20 − 5 = 15 cm, h = 50 − 5 = 45 cm; gancho a 135° por ponta: máx(5φ; 5 cm) + 2,5φ = 5 + 1,25
  = 6,25 cm (9.4.6.1);
- fechado: 2·(15 + 45) + 2·6,25 = 132,5 → 133 cm; aberto (U): 2·45 + 15 + 2·6,25 = 117,5 → 118 cm;
- biapoiada: M ≥ 0 em todo o vão, sem torção → aberto; contínua de dois vãos: M < 0 junto ao apoio central → fechado.
"""
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _dois_vaos, _par, _viga


def test_padrao_fechado():
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    (e,) = am.armar_viga(res).estribos
    assert not e.aberto and e.comprimento == 133


def test_biapoiada_com_o_criterio_ligado_sai_aberto():
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(estribo_aberto=True))
    (e,) = arm.estribos
    assert e.aberto and e.comprimento == 118
    assert any(p.marca == arm.marca(e) and p.comprimento_cm == 118 for p in arm.posicoes())


def test_continua_fecha_onde_ha_momento_negativo():
    res = dm.dimensionar_viga(_viga([0.0, 5.0, 10.0]), EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(estribo_aberto=True))
    assert all(not e.aberto for e in arm.estribos)
    assert any("estribos fechados (momento negativo" in a for a in arm.avisos)


def test_desenho_do_estribo_aberto():
    from estructo.aplicacoes import viga_desenho as vd
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(estribo_aberto=True))
    doc = vd.documento(res, arm, "V1")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "C=118" in textos
