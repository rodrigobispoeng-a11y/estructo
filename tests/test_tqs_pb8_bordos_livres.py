"""PB.8 (rodadas 7 e 8 da OBRA-1, D-1178): bordos livres de laje vão como contorno auxiliar do TQS; bordo dentro de
pilar fecha pelo pilar, sem contorno; a laje que não nasce apaga os contornos dela e as cargas dentro dela não vão.

Geometria à mão (cm): laje 0..400 × 0..300; vigas b = 20 em y = 0 (eixo) e x = 0 (eixo); os bordos x = 400 e y = 300
ficam livres (balanço). Segunda laje com o canto chanfrado (380; 300) → (400; 280), inteiro dentro do pilar 40 × 40
centrado em (390; 290)."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

from estructo.tqs import ida

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)

VIGAS = [{"nome": "V1", "pontos": [[0, 0], [400, 0]], "b": 20.0}, {"nome": "V2", "pontos": [[0, 0], [0, 300]], "b": 20.0}]


def _planta(contorno):
    return {"nome": "Tipo", "vigas": VIGAS, "lajes": [{"nome": "L1", "contorno": contorno}],
            "aberturas": [{"nome": "F2", "laje": "L1", "contorno": []}]}


def test_bordos_sem_viga_sao_livres_e_os_da_viga_nao():
    p = _planta([[0, 0], [400, 0], [400, 300], [0, 300]])
    ida._bordos_livres([p], [], avisos := [])
    assert p["lajes"][0]["bordos_livres"] == [[[400, 0], [400, 300]], [[400, 300], [0, 300]]]
    assert not avisos


def test_bordo_na_face_da_viga_e_junto_ao_pilar_e_apoiado():
    # bordo y = 10 (face da V1) e bordo x = 400 encostado na face do pilar 20 × 300 em x = 410
    p = _planta([[0, 10], [400, 10], [400, 300], [0, 300]])
    pil = [{"lances": [{"planta": "Tipo", "secao": "R", "b": 20.0, "h": 300.0, "angulo": 0.0, "centro": [410, 150]}]}]
    ida._bordos_livres([p], pil, [])
    assert p["lajes"][0]["bordos_livres"] == [[[400, 300], [0, 300]]]


def test_pilar_faceado_no_meio_do_bordo_nao_prende_o_lado_inteiro():
    """VI.11e6: laje lisa com o pilar 30 × 60 faceado no meio do lado x = 400 (sobram 2,40 m de bordo livre): o lado vai inteiro ao TQS.
    Antes o meio dele, na face do pilar, o tirava, e a laje não fechava."""
    p = _planta([[0, 0], [400, 0], [400, 300], [0, 300]])
    pil = [{"lances": [{"planta": "Tipo", "secao": "R", "b": 30.0, "h": 60.0, "angulo": 0.0, "centro": [385, 150]}]}]
    ida._bordos_livres([p], pil, [])
    assert p["lajes"][0]["bordos_livres"] == [[[400, 0], [400, 300]], [[400, 300], [0, 300]]]


def test_chanfro_dentro_do_pilar_fecha_pelo_pilar_sem_contorno():
    """Rodada 8: o contorno dentro do pilar derruba o FXEXTME, e deixar a laje fora pegava lajes boas (L103, L111):
    o bordo inteiro dentro do pilar é apoiado; só o bordo de fato livre leva contorno."""
    p = _planta([[0, 0], [400, 0], [400, 280], [380, 300], [0, 300]])
    pil = [{"lances": [{"planta": "Tipo", "secao": "R", "b": 40.0, "h": 40.0, "angulo": 0.0, "centro": [390, 290]}]}]
    ida._bordos_livres([p], pil, avisos := [])
    assert p["lajes"][0]["bordos_livres"] == [[[400, 0], [400, 280]], [[380, 300], [0, 300]]]
    assert not avisos


class _F:
    def __init__(self, log, aceita=1):
        self.log, self.aceita = log, aceita
        self.create = SimpleNamespace(CreateSlabContour=self._contorno)

    def _contorno(self, *args):
        if len(args) != self.aceita:
            raise TypeError("assinatura")
        obj = SimpleNamespace(Erase=lambda f: self.log.append(("Erase", args)))
        self.log.append(("CreateSlabContour", args))
        return obj


def test_montador_cria_o_contorno_e_apaga_os_da_laje_que_nao_nasce():
    log: list = []
    f = _F(log, aceita=4)                  # o pacote aceita (x1, y1, x2, y2): a 1ª forma falha e a 2ª vale
    m = mt.Montador(None, SimpleNamespace(), log=lambda s: None)
    m._contorno_livre(f, "Tipo", "L1", (400, 0), (400, 300))
    assert log == [("CreateSlabContour", (400, 0, 400, 300))]
    m._laje_falhou(f, "Tipo", "L1")
    assert log[-1] == ("Erase", (400, 0, 400, 300)) and ("Tipo", "L1") in m._lajes_falhas


def test_plano_poe_contornos_e_intersecoes_antes_das_lajes():
    from tests.test_tqs_ida import edificio_exemplo
    ops, _ = mt.plano(ida.pacote(edificio_exemplo()))
    tipos = [op[0] for op in ops if op[1] == "Tipo"]
    i_lj = tipos.index("laje_contorno")
    assert "contorno_livre" in tipos[:i_lj] and tipos[i_lj - 1] == "intersecoes" and tipos[i_lj + 1] == "laje"


def test_cargas_dentro_da_laje_que_nao_nasceu_ficam_fora():
    """Rodada 8: cargas da L201 sem laje embaixo derrubaram o FXEXTME da cobertura."""
    m = mt.Montador(None, SimpleNamespace(), log=lambda s: None)
    m._contorno_laje[("Tipo", "L1")] = [(0, 0), (400, 0), (400, 300), (0, 300)]
    m._lajes_falhas.add(("Tipo", "L1"))
    assert m._em_laje_falha(("carga_concentrada", "Tipo", (100, 100), 1.0, 0.0, ()))
    assert m._em_laje_falha(("carga_linear", "Tipo", (100, 100), (300, 100), 1.0, 0.0, ()))
    assert m._em_laje_falha(("carga_area", "Tipo", ((10, 10), (50, 10), (50, 50), (10, 50)), 1.0, 0.0, (), "A"))
    assert not m._em_laje_falha(("carga_concentrada", "Tipo", (500, 100), 1.0, 0.0, ()))
    assert not m._em_laje_falha(("carga_concentrada", "Cobertura", (100, 100), 1.0, 0.0, ()))


def test_contorno_com_lasca_deixa_a_laje_no_estructo_com_cargas_e_furos():
    """Rodada 9 (L102): o 2º lado volta na diagonal e cruza o último; a laje, o furo e a carga dentro dela ficam."""
    p = _planta([[0, 0], [400, 0], [30, 20], [20, -10], [0, 300]])
    p["cargas"] = [{"tipo": "concentrada", "ponto": [10, 100]}, {"tipo": "concentrada", "ponto": [900, 900]}]
    ida._bordos_livres([p], [], avisos := [])
    assert p["lajes"] == [] and p["aberturas"] == []
    assert p["cargas"] == [{"tipo": "concentrada", "ponto": [900, 900]}]
    assert len(avisos) == 1 and "L1: contorno da laje não é simples" in avisos[0] and "fica no Estructo" in avisos[0]


def test_carga_em_trecho_nao_parte_no_no_de_eixo_reto():
    """V116 (rodada 9): eixo reto com nó no meio; a carga 23 → 132 cm vai numa reta só, como no original."""
    pontos = [(0.0, 0.0), (0.0, 30.0), (0.0, 160.0)]
    assert mt.pedacos_do_trecho(pontos, 23.0, 132.0) == [((0.0, 23.0), (0.0, 132.0))]
    # com dobra no vértice, parte
    assert len(mt.pedacos_do_trecho([(0.0, 0.0), (0.0, 30.0), (100.0, 30.0)], 10.0, 60.0)) == 2


def test_dfs_da_fundacao_vai_no_baserecess_do_bloco_e_dos_pilares():
    from tests.test_tqs_ponte_fundacoes_pb2 import _edificio
    ops, _ = mt.plano(ida.pacote(_edificio()))
    dfs = [op for op in ops if op[0] == "fundacao_dfs"]
    assert dfs == [("fundacao_dfs", "Fundação", "S1", 10.0, ("P1",))]


def test_lasca_sem_cruzamento_deixa_a_laje_no_estructo():
    """Rodada 10 (L102): o 2º lado volta 311 cm com 21 cm de altura; ângulo à mão atan(21/311) = 3,86° < 5°. Na rodada
    EST-PB8E (D-1256) a L102 mandada como está nasceu com outra área e o FXEXTME parou: continua no Estructo."""
    p = _planta([[0, 0], [346, 0], [35, 21], [28, 28], [0, 900]])
    ida._bordos_livres([p], [], avisos := [])
    assert p["lajes"] == []
    assert "lasca de 3.9° no vértice (346; 0)" in avisos[0]


def test_angulo_de_90_nao_e_lasca():
    assert ida._lasca([(0, 0), (400, 0), (400, 300), (0, 300)]) == []


def test_anel_com_corte_de_fechadura_vai_com_o_corte_uma_vez():
    """PB.8e (D-1256, L203): anel 0..1000 × 0..800 em volta do furo 200..800 × 200..600, gravado como um polígono só;
    o corte vai de (0; 0) a (200; 200) e volta passando pelo nó (100; 100). Sem vigas por perto (a V1/V2 do teste
    ficam fora do anel): todos os lados são livres; o corte sai uma vez só, inteiro."""
    anel = [[0, 0], [200, 200], [200, 600], [800, 600], [800, 200], [200, 200], [100, 100], [0, 0],
            [0, 800], [1000, 800], [1000, 0]]
    anel = [[x + 2000, y + 2000] for x, y in anel]
    assert ida._fechadura(anel)
    p = _planta(anel)
    ida._bordos_livres([p], [], avisos := [])
    assert not avisos and [lj["nome"] for lj in p["lajes"]] == ["L1"]
    livres = p["lajes"][0]["bordos_livres"]
    corte = [lado for lado in livres if {tuple(lado[0]), tuple(lado[1])} <= {(2000, 2000), (2100, 2100), (2200, 2200)}]
    assert corte == [[[2000, 2000], [2200, 2200]]]
    assert len(livres) == 4 + 4 + 1                                           # borda de fora, de dentro e o corte


def test_vertice_repetido_sem_corte_continua_no_estructo():
    p = _planta([[0, 0], [400, 0], [400, 300], [0, 0], [0, 300]])
    assert not ida._fechadura(p["lajes"][0]["contorno"])
    ida._bordos_livres([p], [], avisos := [])
    assert p["lajes"] == [] and "vértice repetido" in avisos[0]


def test_canto_de_vigas_iguais_fora_de_pilar_vai_ligado_como_cruzamento():
    """OBRA-2 V130 × V142 e OBRA-3 V204 × V208 (14/35): pontas soltas («B») derrubaram o FXEXTME; o original tem «C»."""
    vigas = [{"nome": "V130", "pontos": [[0, 0], [500, 0]], "b": 14.0, "h": 35.0},
             {"nome": "V142", "pontos": [[500, 0], [500, 400]], "b": 14.0, "h": 35.0}]
    cantos: list = []
    saida = mt.cruzamentos(vigas, "Cob", avisos := [], (), cantos)
    assert cantos == [(500.0, 0.0, "V130", "V142")]
    assert [s for s in saida if s[2]] == []
    assert "ligado como cruzamento" in avisos[0] and "D-1179" in avisos[0]


def test_montador_liga_o_canto_como_cruzamento():
    log: list = []
    M = SimpleNamespace(BEAMCROSSING_CRUZAMENTO=2, BEAMCROSSING_INDEFINIDO=0, BEAMCROSSING_RECEBE=1,
                        BEAMCROSSING_APOIAVIGA=3, TYPE_VIGAS=1)
    nos = {n: SimpleNamespace(nodeX=500.0, nodeY=0.0, crossingType=9) for n in ("V130", "V142")}

    def viga(n):
        return SimpleNamespace(beamIdent=SimpleNamespace(objectTitle=n, objectNumber=0), NumNodes=lambda: 1,
                               GetBeamNode=lambda k: nos[n])
    vs = [viga("V130"), viga("V142")]
    f = SimpleNamespace(util=SimpleNamespace(DoIntersections=lambda: None),
                        iterator=SimpleNamespace(GetNumObjects=lambda t: 2, GetObject=lambda t, i: vs[i]))
    m = mt.Montador(None, M, log=log.append)
    m._cruzamentos(f, "Cob", [], [((500.0, 0.0), "V130", "V142")])
    assert nos["V130"].crossingType == 2 and nos["V142"].crossingType == 2


def test_carga_em_trecho_igual_ate_a_2a_casa_do_ldf():
    from estructo.tqs import atualizar_original as ao
    assert ao._cargas_trecho_iguais([("G", 0.666, 0.0, 100.0)], [("G", 0.67, 0.0, 100.0)])
    assert not ao._cargas_trecho_iguais([("G", 0.666, 0.0, 100.0)], [("G", 0.68, 0.0, 100.0)])


def test_cargas_no_mesmo_trecho_comparam_pela_soma():
    """OBRA-2 V119: G 0,072 e G 0,5 em [23; 149,653] no Estructo; o TQS grava uma de 0,57."""
    from estructo.tqs import atualizar_original as ao
    v = {"pontos": [[0, 0], [300, 0]], "cargas": [{"caso": "G", "valor": 0.072, "trecho": [23, 149.653]},
                                                   {"caso": "G", "valor": 0.5, "trecho": [23, 149.653]}]}
    t = {"pontos": [[0, 0], [300, 0]], "cargas": [{"caso": "G", "valor": 0.57, "trecho": [23, 149.653]}]}
    assert ao._cargas_trecho_iguais(ao._cargas_trecho(v, {"G"}), ao._cargas_trecho(t, {"G"}))


def test_trechos_sobrepostos_comparam_pedaco_a_pedaco():
    """OBRA-3 V902: 0,0225 em [0; 300] e em [200; 500] = 0,0225 | 0,045 | 0,0225; o TQS parte nos nós (0,02 / 0,05 /
    0,02, com o pedaço do meio em dois)."""
    from estructo.tqs import atualizar_original as ao
    v = {"pontos": [[0, 0], [500, 0]], "cargas": [{"caso": "G", "valor": 0.0225, "trecho": [0, 300]},
                                                   {"caso": "G", "valor": 0.0225, "trecho": [200, 500]}]}
    t = {"pontos": [[0, 0], [500, 0]], "cargas": [{"caso": "G", "valor": 0.02, "trecho": [0, 200]},
                                                   {"caso": "G", "valor": 0.045, "trecho": [200, 250]},
                                                   {"caso": "G", "valor": 0.045, "trecho": [250, 300]},
                                                   {"caso": "G", "valor": 0.02, "trecho": [300, 500]}]}
    assert ao._cargas_trecho(v, {"G"}) == [("G", 0.0225, 0, 200), ("G", 0.045, 200, 300), ("G", 0.0225, 300, 500)]
    assert ao._cargas_trecho_iguais(ao._cargas_trecho(v, {"G"}), ao._cargas_trecho(t, {"G"}))


def test_no_de_viga_no_pilar_que_morre_vai_apoia_em_pilar():
    """OBRA-3: a V304 tem nó indefinido no P103, que morre na 03-COBERTURA; o lote perdia o nó e o FXEXTME parava."""
    M = SimpleNamespace(BEAMCROSSING_CRUZAMENTO=2, BEAMCROSSING_INDEFINIDO=0, BEAMCROSSING_RECEBE=1,
                        BEAMCROSSING_APOIAVIGA=3, BEAMCROSSING_APOIAPILAR=4, TYPE_VIGAS=1)
    nos = [SimpleNamespace(nodeX=-23.739, nodeY=966.554, crossingType=0),
           SimpleNamespace(nodeX=286.761, nodeY=966.554, crossingType=0)]
    v = SimpleNamespace(beamIdent=SimpleNamespace(objectTitle="V304", objectNumber=304), NumNodes=lambda: 2,
                        GetBeamNode=lambda k: nos[k])
    f = SimpleNamespace(util=SimpleNamespace(DoIntersections=lambda: None),
                        iterator=SimpleNamespace(GetNumObjects=lambda t: 1, GetObject=lambda t, i: v))
    p103 = ((-36.239, 959.554), (-11.239, 959.554), (-11.239, 973.554), (-36.239, 973.554))
    mt.Montador(None, M, log=lambda s: None)._cruzamentos(f, "03-COBERTURA", [], [], [p103])
    assert [n.crossingType for n in nos] == [4, 0]


def test_plano_marca_os_pilares_que_morrem_na_planta():
    from tests.test_tqs_ida import edificio_exemplo
    ops, _ = mt.plano(ida.pacote(edificio_exemplo()))
    morrem = {op[1]: len(op[2]) for op in ops if op[0] == "pilares_que_morrem"}
    assert morrem == {"Cobertura": 1}          # P1 morre na Cobertura; o P2 (circular, sem contorno) fica de fora
