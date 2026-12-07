"""PB.8d (ponte TQS sem perda, D-1255): treliçada de contorno não retangular, numeração das fundações e nó de
amarração do bloco de vários pilares. Edifícios inventados; oráculos à mão em cada teste."""
import json

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje
from estructo.modelo.formas_nervura import FormaNervura
from estructo.tqs import ida

# treliçada TR12 h 12, intereixo 42, bloco de 33 × 120 (o enchimento conferido no ENCHTRE.DAT, S.5d)
FORMA = FormaNervura("TR12 h 12 i 42", "teste", "unidirecional", 0.12, 0.42, 0.33, 0.33, comprimento=1.20)
TRAPEZIO = [(0.0, 0.0), (5.0, 0.0), (4.0, 3.0), (0.0, 3.0)]


def _edificio(vazios):
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    laje = Laje("L1", tipo="Treliçada", contorno=TRAPEZIO, espessura=0.16)
    laje.nervura = NervuraLaje(FORMA, 0.04, 0.0, 0.0, vazios)
    tipo.lajes.append(laje)
    return Edificio("N", pavimentos=[fund, tipo])


def test_trelicada_nao_retangular_vai_com_os_blocos_da_laje():
    """Trapézio (0;0)–(5;0)–(4;3)–(0;3) com três blocos: dois inteiros (medidas 0 = as da fôrma: 120 ao longo da
    vigota e 33 de largura) e um cortado junto da borda inclinada com 60 cm ao longo da vigota. Vão os três VNERV, pelo
    centro em cm, com as medidas: (100; 50) 120 × 33, (220; 50) 120 × 33, (340; 92) 60 × 33. Nervura LNX = 42 − 33 = 9;
    a laje não sai maciça."""
    e = _edificio([VazioLaje((1.0, 0.5)), VazioLaje((2.2, 0.5)), VazioLaje((3.4, 0.92), 0.60, 0.0)])
    pac = json.loads(json.dumps(ida.pacote(e)))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["trelicada"] and n["catalogo_tqs"] == ["EPS LEV Unidirecional", "H12/33/120"]
    assert n["x"] == pytest.approx([9.0, 33.0, 0.0])
    assert [(v["centro"], v["dx"], v["dy"]) for v in n["vazios"]] == [
        ([100.0, 50.0], 120.0, 33.0), ([220.0, 50.0], 120.0, 33.0), ([340.0, 92.0], 60.0, 33.0)]
    assert not any("maciça" in a or "não retangular" in a for a in pac["avisos"])


def test_trelicada_nao_retangular_sem_blocos_sai_macica_com_aviso():
    """Sem blocos lançados o TQS não discretiza a treliçada em grelha (S.5d): sai maciça, com o aviso de distribuir."""
    pac = ida.pacote(_edificio([]))
    assert "nervura" not in pac["plantas"][1]["lajes"][0]
    assert any("não retangular sem os blocos" in a for a in pac["avisos"])
    assert any("treliçada sai como maciça" in a for a in pac["avisos"])


def test_trelicada_lida_do_tqs_volta_com_os_vnerv_o_enchimento_e_a_linha_trelicada():
    """As treliçadas das OBRA-1/2/3 saíam maciças na ida (enchimento «EPS Unidirecional» «H12/40/100» fora da tabela
    conferida no S.5d). A laje do LDF do T.10l (L1, NERV LNX 9 DNX 40, «TRELICADA 'EPS Unidirecional' 'H12/40/100'
    3 10.0 3.0 13.0 3.0 0», três VNERV de 100, 100 e 60 × 40) volta com o enchimento da obra, a linha TRELICADA como
    estava e os três VNERV nos mesmos centros (cm) e tamanhos: (−4800; −100) 100 × 40, (−4700; −100) 100 × 40,
    (−4600; −100) 60 × 40. Nervura LNX = 49 − 40 = 9 (intereixo = DNX + LNX/2·2 = 49)."""
    from types import SimpleNamespace

    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from tests.test_tqs_montar import _Gravador, mt
    from tests.test_tqs_trelicada_t10l import BASE, FATOR, TOPO
    topo = TOPO.replace("'H12/40/100' 1 0.0 3.0", "'H12/40/100' 3 10.0 3.0")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR, tolerante=True)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, FATOR, tolerante=True))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    laje = e.pavimentos[1].lajes[0]
    assert laje.nervura.dados_tqs == {"trelicada": ["EPS Unidirecional", "H12/40/100"],
                                      "numeros": [3.0, 10.0, 3.0, 13.0, 3.0, 0.0]}
    pac = json.loads(json.dumps(ida.pacote(e)))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["catalogo_tqs"] == ["EPS Unidirecional", "H12/40/100"]
    assert n["x"] == pytest.approx([9.0, 40.0, 0.0]) and n["intereixo"] == pytest.approx(49.0)
    assert n["linha_trelicada"] == [3.0, 10.0, 3.0, 13.0, 3.0, 0.0]
    assert [(v["centro"], v["dx"], v["dy"]) for v in n["vazios"]] == [
        ([pytest.approx(-4800.0), pytest.approx(-100.0)], 100.0, 40.0),
        ([pytest.approx(-4700.0), pytest.approx(-100.0)], 100.0, 40.0),
        ([pytest.approx(-4600.0), pytest.approx(-100.0)], 60.0, 40.0)]
    assert not any(laje.nome in a and "maciça" in a for a in pac["avisos"])
    ops, _ = mt.plano(pac)
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), Polygon=lambda mod: _Gravador(log, "pol"),
                        SLABTYPE_MACICA=0, SLABTYPE_NERVUR=1, SLABTYPE_TRELIC=2, TPLOAD_CARLAJ=1)
    mt.Montador(None, M, log=lambda s: None).modelo([op for op in ops if op[0] == "laje"])
    geo = "mod.floors.GetFloor.current.floorSlabData.slabGeometry"
    assert (f"{geo}.mouldID", "=", "H12/40/100") in log
    assert [c for c in log if c[0] == f"{geo}.latticeTraverseRibEvery"][-1][2] == 3
    assert [c for c in log if c[0] == f"{geo}.latticeTraverseWidth"][-1][2] == 10.0
    assert len([c for c in log if len(c) == 2 and c[0].endswith("create.CreateSlabMould")]) == 3


def test_vigota_a_89_999_graus_e_a_de_90():
    """OBRA-2 L104/L105: ANG 89,999 no LDF; a vigota é a de 90° (tolerância 0,01°), não sai maciça por isso."""
    e = _edificio([VazioLaje((1.0, 0.5))])
    e.pavimentos[1].lajes[0].nervura.angulo = 89.999
    pac = ida.pacote(e)
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["angulo"] == 90.0 and len(n["vazios"]) == 1
