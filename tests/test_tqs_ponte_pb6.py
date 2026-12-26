"""PB.6 (T.13, ponte Estructo ↔ TQS sem perda): viga fictícia (FIC) e pilares fictícios (PF) gerados pelo TQS, pilar
fictício do usuário, apoios da escada, níveis auxiliares (PAX) e escadas nos dois sentidos (D-1174).
LDF inventados no formato dos reais (V904 e L8001 do edifício do escritório, EST-ENC-FICTICIA); oráculos à mão."""
import copy
import itertools
import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import ERRO, NivelAuxiliar, Obra, Projeto, validar
from estructo.modelo.elementos import Viga
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs import volta as vt
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

pytestmark = pytest.mark.usefixtures("escada_em_projecao")   # D-1676: oráculos na projeção horizontal

FATOR = 9.80665

# Planta de baixo (cota 0): V1 de 30/50 entre P1 (0; 0) e P2 (300; 0) cm, topo na planta.
BAIXO = """GEOMETRIA
 1 0.0, 0.0
 2 300.0, 0.0
  V1 EIXO 1P1 2P2
  P1 1 NAS
  P2 2 NAS
FIM
DIMENSOES
  V1 S1 30.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
FIM
"""

# Planta de cima (cota 2,80): V2 20/40 de (0; 400) a (300; 400) na planta; o lance E1 com o pé a 2,80 m abaixo (DFS
# 280 nos cantos 3 e 4, sobre a V1 de baixo, y = 0) e o topo na planta (DFS 0 nos cantos 1 e 2, sobre a V2, y = 400);
# o TQS gera a VF fictícia (FIC) a 2,80 m sobre a V1 com PF nas pontas.
CIMA = """GEOMETRIA
 1 0.0, 0.0
 2 300.0, 0.0
 3 100.0, 400.0
 4 200.0, 400.0
 5 0.0, 400.0
 6 300.0, 400.0
 7 100.0, 0.0
 8 200.0, 0.0
  V2 EIXO 5N 6N
  VF EIXO FIC 2 7    7 PF 0 0 30.00 30.00 0 DFS 280.00    8 PF 0 0 30.00 30.00 0 DFS 280.00
  P1 1 MOR
  P2 2 MOR
  P3 5 NAS
  L8001 'E1' GRE LANCE 25.00 17.50 16 AREA 40000.0 -
     INC 400.00 100.00 0.00 280.00 2 0 90.00    3 LIV DFS 0.00    4 -
     LIV DFS 0.00    8 LIV DFS 280.00    7 LIV DFS 280.00 ANG 0.000
FIM
DIMENSOES
  V2 S1 20.0/40.0
  VF S1 30.0/30.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P3 R 20.000/20.000 BASE 10.000000,10.000000
  L8001 12.000 PAX -1
FIM
CARGAS CASO 4
   L8001   ADI 0.30
FIM
"""

TOPO = """GEOMETRIA
 1 0.0, 400.0
  P3 1 MOR FICTICIO
FIM
DIMENSOES
  P3 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""


def _importar():
    plantas = [PlantaTQS("Baixo", "Outro", 0.0, 2.80, ler_ldf(BAIXO, FATOR)),
               PlantaTQS("Cima", "Outro", 2.80, 2.80, ler_ldf(CIMA, FATOR)),
               PlantaTQS("Topo", "Outro", 5.60, 2.80, ler_ldf(TOPO, FATOR))]
    return edificio_de_ldf("PB6", plantas, 25.0)


def test_ficticia_nao_entra_e_a_escada_apoia_na_viga_real():
    """A VF (FIC) não vira viga. O lance: pé no meio de 7–8 = (1,50; 0) a 2,80 abaixo de «Cima» = cota 0, sobre o eixo
    da V1 de «Baixo» (topo na cota 0, distância 0 ≤ 0,15 + 0,10): apoio Início na V1. Topo no meio de 3–4 = (1,50; 4)
    na cota 2,80, sobre o eixo da V2 (topo 2,80): apoio Fim na V2. Os dois articulados."""
    e, avisos = _importar()
    baixo, cima = e.pavimentos[0], e.pavimentos[1]
    assert [v.nome for v in cima.vigas] == ["V2"]
    (esc,) = cima.escadas
    assert esc.nome == "E1"
    assert [c for q in esc.pontos for c in q] == pytest.approx([1.5, 0.0, 1.5, 4.0])
    assert (esc.desnivel_inicio, esc.desnivel_fim) == pytest.approx((2.80, 0.0))
    v1 = next(v for v in baixo.vigas if v.nome == "V1")
    v2 = cima.vigas[0]
    assert [(a.elemento_id, a.tipo, a.extremo, a.ligacao) for a in esc.apoios] == [
        (v1.id, "Viga", "Início", "Articulada"), (v2.id, "Viga", "Fim", "Articulada")]
    assert any("Cima VF: viga fictícia (FIC) gerada pelo TQS" in a for a in avisos)
    assert any("Cima E1: pé apoiado na V1 de Baixo" in a for a in avisos)
    assert not [p for p in validar(Projeto(obra=Obra("PB6"), edificios=[e])) if p.severidade == ERRO]


def test_sem_viga_real_a_ponta_fica_sem_apoio_e_cita_a_ficticia():
    """Sem a V1 embaixo, o pé fica sem apoio; o aviso cita a VF, onde o TQS o apoia."""
    sem_v1 = BAIXO.replace("  V1 EIXO 1P1 2P2\n", "").replace("  V1 S1 30.0/50.0\n", "")
    plantas = [PlantaTQS("Baixo", "Outro", 0.0, 2.80, ler_ldf(sem_v1, FATOR)),
               PlantaTQS("Cima", "Outro", 2.80, 2.80, ler_ldf(CIMA, FATOR)),
               PlantaTQS("Topo", "Outro", 5.60, 2.80, ler_ldf(TOPO, FATOR))]
    e, avisos = edificio_de_ldf("PB6", plantas, 25.0)
    (esc,) = e.pavimentos[1].escadas
    assert [a.extremo for a in esc.apoios] == ["Fim"]
    assert any("Cima E1: pé sem viga de apoio no nível dele (o TQS o apoia na viga fictícia VF)" in a for a in avisos)


def test_pilar_ficticio_entra_sem_detalhar():
    """«P3 … MOR FICTICIO» (EST-ENC-FICTICIA): pilar fictício do TQS (ColumnDetailing.isFictitious) → Detalhar
    desligado; os outros seguem detalhados."""
    e, avisos = _importar()
    assert {p.nome: (p.ficticio, p.detalhar) for p in e.pilares} == {
        "P1": (False, True), "P2": (False, True), "P3": (True, False)}
    assert any("P3: pilar fictício do TQS; importado com «Detalhar» desligado" in a for a in avisos)


# ---------------------------------------------------------------------------------------------------------- ida

def _escada_cargas(pacote, planta, viga):
    pl = next(p for p in pacote["plantas"] if p["nome"] == planta)
    v = next(x for x in pl["vigas"] if x["nome"] == viga)
    return {c["caso"]: c for c in v["cargas"] if c.get("escada")}


def test_ida_leva_a_metade_da_escada_em_cada_ponta_na_viga_de_apoio():
    """Q: ADI 0,30 tf/m² × 4,00 m² (1,00 × 4,00 em projeção) = 1,20 tf; metade em cada ponta, na largura de 1,00 m:
    0,60 tf/m, no trecho 100–200 cm da V1 (pé, planta Baixo) e da V2 (topo, Cima). G: o peso próprio da escada (o TQS
    não vê o lance), metade do somatório do Estructo (γ · volume do lance, `escadas.volume`, γ = 25 kN/m³) por ponta."""
    from estructo.modelo import escadas as esc
    e, _ = _importar()
    pac = ida.pacote(e)
    e1 = e.pavimentos[1].escadas[0]
    g = round(25.0 * esc.volume(e1) / 2 / 1.0 / FATOR, 6)
    for planta, viga in (("Baixo", "V1"), ("Cima", "V2")):
        c = _escada_cargas(pac, planta, viga)
        assert c["Q"]["valor"] == pytest.approx(0.60) and c["Q"]["trecho"] == pytest.approx([100.0, 200.0])
        assert c["G"]["valor"] == pytest.approx(g) and c["G"]["escada"] == "E1"
    (reg,) = next(p for p in pac["plantas"] if p["nome"] == "Cima")["escadas"]
    assert (reg["nome"], reg["largura"], reg["desnivel_inicio"], reg["desnivel_fim"]) == ("E1", 100.0, 280.0, 0.0)
    assert [(a["elemento"], a["extremo"]) for a in reg["apoios"]] == [("V1", "Início"), ("V2", "Fim")]
    assert not any("escadas fora desta fatia" in a for a in pac["avisos"])


def test_montagem_lanca_a_carga_da_escada_como_carga_linear_e_o_pilar_ficticio():
    """A carga da escada na V1 vira carga linear do TQS de (100; 0) a (200; 0), Q 0,60 tf/m; o P3 fictício ganha
    isFictitious = 1 e isDetailable = 0."""
    e, _ = _importar()
    ops, _avisos = mt.plano(json.loads(json.dumps(ida.pacote(e))))
    lin = [op for op in ops if op[0] == "carga_linear" and op[1] == "Baixo"]
    assert [(op[2], op[3], op[5]) for op in lin if op[5]] == [((100.0, 0.0), (200.0, 0.0), pytest.approx(0.60))]
    assert ("pilar_detalhe", "P3", True, False) in ops


def test_g_e_q_da_ponta_no_mesmo_trecho_vao_numa_carga_so():
    """Rodada EST-PB6C: a G e a Q da escada na V1 (mesmo trecho 100–200 cm) em dois objetos derrubam o FXEXTME; vão
    num objeto só, com a permanente e a acidental juntas."""
    e, _ = _importar()
    ops, _avisos = mt.plano(json.loads(json.dumps(ida.pacote(e))))
    lin = [op for op in ops if op[0] == "carga_linear" and op[1] == "Baixo" and op[2] == (100.0, 0.0)]
    assert len(lin) == 1 and lin[0][4] > 0 and lin[0][5] == pytest.approx(0.60)


def test_cargas_lineares_da_planta_na_mesma_linha_vao_juntas():
    juntas = mt._distribuidas_juntas([
        {"tipo": "linear", "caso": "G", "valor": 0.5, "pontos": [[0, 0], [100, 0]]},
        {"tipo": "linear", "caso": "Q", "valor": 0.2, "pontos": [[0, 0], [100, 0]]},
        {"tipo": "linear", "caso": "Q", "valor": 0.3, "pontos": [[0, 0], [100, 0]], "nivel_auxiliar": 1},
        {"tipo": "concentrada", "caso": "G", "fz": 1.0, "ponto": [0, 0]}])
    assert [c.get("itens") for c in juntas] == [[("G", 0.5), ("Q", 0.2)], [("Q", 0.3)], None]


def test_cargas_por_area_no_mesmo_poligono_vao_juntas():
    """D-3792: G e Q no mesmo polígono, em cargas separadas, paravam o FXEXTME (OBRA-12); a do outro nível e a de outro
    polígono seguem sozinhas."""
    q1, q2 = [[0, 0], [100, 0], [100, 50], [0, 50]], [[0, 0], [100, 0], [100, 60], [0, 60]]
    juntas = mt._distribuidas_juntas([
        {"tipo": "area", "caso": "G", "valor": 0.10, "poligono": q1}, {"tipo": "area", "caso": "Q", "valor": 0.72, "poligono": q1},
        {"tipo": "area", "caso": "Q", "valor": 0.30, "poligono": q2},
        {"tipo": "area", "caso": "Q", "valor": 0.40, "poligono": q1, "nivel_auxiliar": 1}])
    assert [c["itens"] for c in juntas] == [[("G", 0.10), ("Q", 0.72)], [("Q", 0.30)], [("Q", 0.40)]]


def test_vigas_de_niveis_auxiliares_diferentes_nao_se_apoiam():
    """D-3790: V1 (0; 0)–(400; 0) e V2 (200; −200)–(200; 200) cruzam em planta; em níveis diferentes não há apoio, no
    mesmo nível a mais alta recebe."""
    v1 = {"nome": "V1", "pontos": [[0, 0], [400, 0]], "b": 14, "h": 50}
    v2 = {"nome": "V2", "pontos": [[200, -200], [200, 200]], "b": 14, "h": 30}
    assert [c[2:4] for c in mt.cruzamentos([v1, v2], "Cima", [])] == [("V1", "V2")]
    assert mt.cruzamentos([v1, {**v2, "nivel_auxiliar": 1}], "Cima", []) == []


def test_niveis_auxiliares_vao_como_pisos_auxiliares_do_tqs():
    """PAX 1 a 1,40 m abaixo de «Cima»: op de pisos auxiliares da planta (índice 1, desnível 1,40 m) e a viga VP do
    nível com o piso auxiliar 1 logo depois dela."""
    e, _ = _importar()
    cima = e.pavimentos[1]
    cima.niveis_auxiliares.append(NivelAuxiliar(1, 1.40, "patamar"))
    cima.vigas.append(Viga("VP", b=0.15, h=0.40, pontos=[(0.0, 2.0), (3.0, 2.0)], nivel_auxiliar=1))
    pac = ida.pacote(e)
    assert next(p for p in pac["plantas"] if p["nome"] == "Cima")["niveis_auxiliares"] == [
        {"numero": 1, "desnivel": 140.0, "nome": "patamar"}]
    ops, _ = mt.plano(json.loads(json.dumps(pac)))
    assert ("pisos_auxiliares", 1, "Cima", ((1, 1.40),)) in ops
    k = next(i for i, op in enumerate(ops) if op[0] == "viga" and op[2] == "VP")
    assert ops[k + 1] == ("pax", "Cima", "viga", "VP", 1)
    assert "PISOS AUXILIARES de Cima: PAX 1 a 1.4 m abaixo" in mt.texto_do_plano(ops, [])


class _Plantas:
    """FloorsPlan falso do TQSBuild: guarda os pisos auxiliares como a API (índice 0..n − 1, m)."""
    def __init__(self):
        self.n, self.d, self.inclinados = {}, {}, {}

    def SetSlopedElements(self, i, v):
        self.inclinados[i] = v

    def SetAuxiliaryFloorsNumber(self, i, n):
        self.n[i] = n

    def GetAuxiliaryFloorsNumber(self, i):
        return self.n.get(i, 0)

    def SetAuxiliaryFloorUnderneath(self, i, k, m):
        self.d[(i, k)] = m

    def GetAuxiliaryFloorUnderneath(self, i, k):
        return self.d[(i, k)]


def test_montador_grava_os_pisos_auxiliares_com_o_numero_sem_nivel_em_zero():
    """PAX 2 a 0,70 m sem PAX 1 no Estructo: 2 pisos, rebaixos [0, 0,70] m (o PAX k no índice k − 1)."""
    fp, log = _Plantas(), []
    m = mt.Montador.__new__(mt.Montador)
    m.log, m.desnivel_pax = log.append, {}
    m._pisos_auxiliares(fp, ("pisos_auxiliares", 3, "Tipo", ((2, 0.70),)))
    assert fp.n == {3: 2} and fp.d == {(3, 0): 0.0, (3, 1): 0.70}
    # sonda PB.6: sem «contém elementos inclinados» o TQS não grava o PAX
    assert fp.inclinados == {3: 1}


class _Geometria:
    recess = 10.0


class _VigaTQS:
    def __init__(self):
        self.geo = _Geometria()

    def GetBeamGeometry(self):
        return self.geo


def test_ponta_obliqua_a_viga_leva_o_total_da_meia_escada():
    """E2 da rodada EST-PB6B: pé de 1,00 m em x (12–13; 7,5) sobre a VP a 45°: o trecho projetado na VP tem
    1,00 × cos 45° = 0,7071 m; a carga por metro × trecho = a metade do peso da escada (o mesmo que 1,00 m na reta)."""
    from tools.edificio_teste_tqs import projeto_teste
    from estructo.modelo.elementos import Escada

    def cargas(pontos_vp):
        e = projeto_teste(sem_perda=True).edificios[0]
        p3 = next(p for p in e.pavimentos if p.nome == "Piso 3")
        p3.niveis_auxiliares.append(NivelAuxiliar(1, 1.50, "patamar"))
        p3.vigas.append(Viga("VP", b=0.15, h=0.40, pontos=pontos_vp, nivel_auxiliar=1))
        p3.lajes = [lj for lj in p3.lajes if lj.nome != "L6"]
        p3.escadas.append(Escada("E2", pontos=[(12.5, 7.5), (12.5, 5.0)], largura=1.00, espessura=0.12,
                                 espelho=1.5 / 9, piso=2.5 / 8, desnivel_inicio=1.50, desnivel_fim=0.0))
        pl = next(p for p in ida.pacote(e)["plantas"] if p["nome"] == "Piso 3")
        vp = next(v for v in pl["vigas"] if v["nome"] == "VP")
        return [(c["valor"], (c["trecho"][1] - c["trecho"][0]) / 100) for c in vp["cargas"] if c.get("escada")]

    (obliqua,) = cargas([(10.0, 5.0), (15.0, 10.0)])
    (reta,) = cargas([(10.0, 7.5), (15.0, 7.5)])
    assert obliqua[1] == pytest.approx(0.5 ** 0.5, abs=1e-3) and reta[1] == pytest.approx(1.0)
    assert obliqua[0] * obliqua[1] == pytest.approx(reta[0] * reta[1], rel=1e-4)


def test_padrao_leva_o_nivel_auxiliar_como_rebaixo_no_nivel_da_planta():
    """Rodada EST-PB6B: o FXEXTME para numa planta com PAX gravado. Padrão: sem PAX no TQS; a VP do PAX 1 a 1,40 m
    com DFS 10 cm vai no nível da planta com rebaixo 10 + 140 = 150 cm; nada vai ao FloorsPlan."""
    log = []
    m = mt.Montador.__new__(mt.Montador)
    m.log, m.desnivel_pax, m.pax_gravado, m.pax_na_api = log.append, {}, {}, False
    m._pax_no_rebaixo(("pisos_auxiliares", 1, "Cima", ((1, 1.40),)))
    assert m.pax_gravado == {"Cima": False}
    vp = _VigaTQS()
    m._sem_pax("Cima", "viga", "VP", 1, vp)
    assert vp.geo.recess == pytest.approx(150.0)


def test_viga_de_nivel_auxiliar_nao_divide_a_laje_da_planta():
    """Rodada EST-PB6B: a VP 1,5 m abaixo, em diagonal P8–P14 no Piso 3 do edifício de teste, cruzava a L6 e a ida a
    dividia; a viga do PAX não divide (a mesma viga no nível da planta divide)."""
    from tools.edificio_teste_tqs import projeto_teste

    def avisos(nivel):
        e = projeto_teste(sem_perda=True).edificios[0]
        p3 = next(p for p in e.pavimentos if p.nome == "Piso 3")
        p3.niveis_auxiliares.append(NivelAuxiliar(1, 1.50, "patamar"))
        p3.vigas.append(Viga("VP", b=0.15, h=0.40, pontos=[(10.0, 5.0), (15.0, 10.0)], nivel_auxiliar=nivel))
        return " ".join(a for a in ida.pacote(e)["avisos"] if a.startswith("Piso 3:") and "cruzada" in a)

    assert "L6" in avisos(0) and "L6" not in avisos(1)


# -------------------------------------------------------------------------------------------------------- volta

def test_volta_sem_pax_no_tqs_desconta_o_desnivel_do_nivel_auxiliar():
    """A VP do PAX 1 (1,40 m) montada como rebaixo volta do TQS com DFS 140 cm e sem PAX: não é mudança. Com DFS
    150 cm no TQS, o original fica com DFS 10 cm, ainda no nível 1."""
    e, _ = _importar()
    cima = e.pavimentos[1]
    cima.niveis_auxiliares.append(NivelAuxiliar(1, 1.40, "patamar"))
    cima.vigas.append(Viga("VP", b=0.15, h=0.40, pontos=[(0.0, 2.0), (3.0, 2.0)], nivel_auxiliar=1))
    base = ida.pacote(e)
    tqs = copy.deepcopy(base)
    pc = next(p for p in tqs["plantas"] if p["nome"] == "Cima")
    pc.pop("niveis_auxiliares")
    vp = next(v for v in pc["vigas"] if v["nome"] == "VP")
    vp["nivel_auxiliar"], vp["dfs"], vp["nome"] = 0, 140.0, "V10"          # o TQS renumera a VP (rodada EST-PB6C)
    assert ao.planejar(e, base, tqs, e).vazia
    vp["dfs"] = 150.0
    at = ao.planejar(e, base, tqs, e)
    (depois,) = [x.depois for x in at.diferenca.alterados if getattr(x.depois, "nome", "") == "VP"]
    assert depois.dfs == pytest.approx(0.10) and depois.nivel_auxiliar == 1


def test_carga_da_escada_que_volta_na_viga_nao_vira_carga_do_original():
    """O TQS devolve a carga da escada como carga em trecho da V1 (sem a marca): não é mudança. Uma carga nova de
    Q 0,50 tf/m de 0 a 100 cm na V1 é: só ela vai ao original (0,50 × 9,80665 = 4,903325 kN/m, 0 a 1 m)."""
    e, _ = _importar()
    base = ida.pacote(e)
    tqs = copy.deepcopy(base)
    for p in tqs["plantas"]:
        for v in p["vigas"]:
            for c in v["cargas"]:
                if c.pop("escada", None):
                    c["valor"] = round(c["valor"], 2)        # o LDF escreve 2 casas (rodada EST-PB6C)
    assert ao.planejar(e, base, tqs, e).vazia
    v1 = next(v for v in next(p for p in tqs["plantas"] if p["nome"] == "Baixo")["vigas"] if v["nome"] == "V1")
    v1["cargas"].append({"caso": "Q", "valor": 0.50, "trecho": [0.0, 100.0]})
    at = ao.planejar(e, base, tqs, e)
    (depois,) = [x.depois for x in at.diferenca.alterados if getattr(x.depois, "nome", "") == "V1"]
    assert [(c.natureza, c.valor, c.trecho) for c in depois.cargas] == [("Variável", pytest.approx(4.903325),
                                                                          (0.0, 1.0))]


def test_volta_le_o_desnivel_do_pax_pela_api():
    """volta.json com pisos auxiliares [1,35] m em «Cima», onde a VP está no PAX 1 deduzido a 1,40: fica 1,35."""
    e, _ = _importar()
    cima = e.pavimentos[1]
    cima.niveis_auxiliares.append(NivelAuxiliar(1, 1.40, "PAX 1"))
    cima.vigas.append(Viga("VP", pontos=[(0.0, 2.0), (3.0, 2.0)], nivel_auxiliar=1))
    avisos = []
    vt._pisos_auxiliares(e, [{"nome": "Cima", "pisos_auxiliares": [1.35]}, {"nome": "Baixo", "pisos_auxiliares": []}],
                         avisos)
    assert cima.niveis_auxiliares[0].desnivel == pytest.approx(1.35)
    assert any("desnível do PAX 1 do TQS, 1.350 m (deduzido 1.400 m)" in a for a in avisos)


def test_pilar_ficticio_vai_e_volta_pela_fusao():
    """O TQS marcou o P1 como fictício (base e original não): o original passa a fictício."""
    e, _ = _importar()
    base = ida.pacote(e)
    tqs = copy.deepcopy(base)
    next(p for p in tqs["pilares"] if p["nome"] == "P1")["ficticio"] = True
    at = ao.planejar(e, base, tqs, e)
    (depois,) = [x.depois for x in at.diferenca.alterados if getattr(x.depois, "nome", "") == "P1"]
    assert depois.ficticio is True


_PARFOR = """    12.000          Larg mín de vigas cm
    14.000          Larg min absoluta pilares cm
    19.000          Larg min recomend pilares cm
   360.000          Área mínima de pilares cm2
     7.000          Esp min absoluta lajes cm
     8.000          Esp min lajes cm
    15.000          Esp min lajes protendidas
    16.000          Esp min lajes planas
    14.000          Esp min lajes planas c/capit
    10.000          Espessura mínima de laje em balanço cm
"""


def test_minimos_do_parfor_descem_ate_a_menor_peca(tmp_path):
    """D-3794: pilar 12 × 30 (12 < 14 desce; 360 cm² = mínimo fica), viga de 14 (≥ 12 fica), maciças de 9 e 15 cm e
    treliçada de 16 (não conta): planas e balanço descem a 9; protendida de 15 fica; o recomendado não muda."""
    (tmp_path / "PARFOR.DAT").write_text(_PARFOR, encoding="cp1252")
    dados = {"pilares": [{"lances": [{"secao": "R", "b": 12.0, "h": 30.0}, {"secao": "P"}]}],
             "plantas": [{"vigas": [{"b": 14.0}], "lajes": [{"espessura": 9.0}, {"espessura": 8.0, "nervura": {}}]},
                         {"protendido": True, "vigas": [], "lajes": [{"espessura": 15.0}]}]}
    dados["plantas"][0]["lajes"][1]["nervura"] = {"capa": 4.0}
    mudou = mt.baixar_minimos(tmp_path, dados)
    valores = [float(ln.split()[0]) for ln in (tmp_path / "PARFOR.DAT").read_text(encoding="cp1252").splitlines()]
    assert valores == [12, 12, 19, 360, 7, 8, 15, 9, 9, 9]
    assert len(mudou) == 4
    assert mt.baixar_minimos(tmp_path, dados) == []


def _viga(nome, *pontos, b=20.0, h=50.0, **k):
    return {"nome": nome, "pontos": [list(q) for q in pontos], "b": b, "h": h, "dfs": 0.0, "apoios": [], **k}


def test_ponta_a_poucos_centimetros_do_no_vizinho_vai_ate_ele():
    """D-3795: a V2 chega na V1 em x = 300 e a V3, do outro lado, em x = 303: vão de 3 cm na V1. A V3 (200 cm, mais curta que a V2,
    de 400) leva a ponta a x = 300; a outra ponta dela fica. Dentro de um pilar nada muda."""
    vigas = [_viga("V1", (0, 0), (600, 0)), _viga("V2", (300, 0), (300, 400)), _viga("V3", (303, 0), (303, -200))]
    novas, avisos = mt.unir_nos_proximos(vigas, [], "Cima")
    assert novas[2]["pontos"] == [(300, 0), (303, -200)] and [v["pontos"] for v in novas[:2]] == [
        [(0, 0), (600, 0)], [(300, 0), (300, 400)]]
    assert len(avisos) == 1 and "V3" in avisos[0] and "3.0 cm" in avisos[0]
    assert vigas[2]["pontos"][0] == [303, 0]                         # a ida recebida não muda


def test_vertice_proprio_a_poucos_centimetros_do_vizinho_sai():
    """D-3795: V1 com vértice próprio em x = 300 e 303 (sem viga em nenhum): sai um deles, e as pontas ficam."""
    novas, avisos = mt.unir_nos_proximos([_viga("V1", (0, 0), (300, 0), (303, 0), (600, 0))], [], "Cima")
    assert novas[0]["pontos"][0] == (0, 0) and novas[0]["pontos"][-1] == (600, 0) and len(novas[0]["pontos"]) == 3
    assert len(avisos) == 1


def test_carga_linear_repetida_encurta_com_o_mesmo_total():
    """D-3796: a segunda carga de 100 cm no mesmo eixo vai de 1 a 99 cm (98 cm) com 2,0 · 100/98 = 2,040816 tf/m: total 2,0 tf. A de
    outra planta e a de outro lugar não mudam."""
    a, b = (0.0, 0.0), (100.0, 0.0)
    ops = [("carga_linear", "Cima", a, b, 2.0, 0.5, ()), ("carga_linear", "Cima", b, a, 2.0, 0.5, ()),
           ("carga_linear", "Baixo", a, b, 2.0, 0.5, ()), ("viga", "Cima", "V1")]
    r = mt.afastar_linhas_iguais(ops)
    assert [r[0], r[2], r[3]] == [ops[0], ops[2], ops[3]]
    _, _, c, d, g, q, _ = r[1]
    assert (c, d) == (pytest.approx((99.0, 0.0)), pytest.approx((1.0, 0.0)))
    assert g == pytest.approx(2.040816, abs=1e-6) and g * 98.0 == pytest.approx(200.0) and q * 98.0 == pytest.approx(50.0)


def test_terceira_viga_do_mesmo_no_se_apoia_em_quem_ja_recebe():
    """D-3797: V1 (h 60) contínua recebe a V2 e a V3, que terminam no mesmo ponto dela, uma de cada lado: dois cruzamentos."""
    vigas = [_viga("V1", (0, 0), (600, 0), h=60.0), _viga("V2", (300, 0), (300, 400)), _viga("V3", (300, 0), (300, -400))]
    r = mt.cruzamentos(vigas, "Cima", [])
    assert {(s[2], s[3]) for s in r} == {("V1", "V2"), ("V1", "V3")}


def test_numero_das_fundacoes_sai_so_com_a_opcao():
    """D-3798: a opção tira o número fixo das fundações; o resto delas fica."""
    dados = {"plantas": [{"fundacoes": [{"nome": "B1", "numero_tqs": 8001, "altura": 50.0}, {"nome": "B2"}]}, {}]}
    mt.sem_numero_de_fundacao(dados)
    assert dados["plantas"][0]["fundacoes"] == [{"nome": "B1", "altura": 50.0}, {"nome": "B2"}]


def test_vigas_com_folga_na_altura_nao_se_apoiam():
    """D-3799: V1 com DFS 176 cm (topo a −176) passa sob o encontro da V2 com a V3 (DFS −20, h 40: fundo a −20). Só a V2 e a V3
    se ligam; com a V1 em DFS 10 (10 a 40, dentro de −20 a 20) ela volta a receber a V3."""
    vigas = [_viga("V1", (0, 0), (600, 0), h=30.0, dfs=176.0), _viga("V2", (300, 0), (600, 0), h=60.0, dfs=-20.0),
             _viga("V3", (300, 0), (300, 400), h=40.0, dfs=-20.0)]
    assert [(s[2], s[3]) for s in mt.cruzamentos(vigas, "Cima", [])] == [("V2", "V3")]
    vigas[0]["dfs"] = 10.0
    assert ("V1", "V3") in [(s[2], s[3]) for s in mt.cruzamentos(vigas, "Cima", [])]


def test_carga_linear_de_milimetros_nao_vai():
    """D-3796: o pedaço de 0,02 cm sai; o de 3 cm (a OBRA-1 passa com um deles) fica."""
    ops = [("carga_linear", "Cima", (0.0, 0.0), (0.02, 0.0), 2.0, 0.0, ()), ("carga_linear", "Cima", (0.0, 0.0), (3.0, 0.0), 2.0, 0.0, ())]
    assert mt.afastar_linhas_iguais(ops) == ops[1:]
    assert mt.afastar_linhas_iguais([ops[0], ("pax", 1), ops[1], ("pax", 2)]) == [ops[1], ("pax", 2)]


def test_altura_no_ponto_do_encontro_na_rampa_e_no_trecho():
    """D-3799: V1 (DFS 100, h 50: 100 a 150) no fim da V2 (h 40), que chega em x = 300. Com a V2 em rampa de DFS 0 a 100, no
    encontro ela vai de 100 a 140: tocam-se; no meio da rampa (DFS 50, 50 a 90) não. O mesmo com dois trechos, 0 e 100."""
    v1 = _viga("V1", (0, 0), (600, 0), dfs=100.0)
    rampa = _viga("V2", (300, -400), (300, 0), h=40.0, dfs_fim=100.0)
    assert [s[2:4] for s in mt.cruzamentos([v1, rampa], "Cima", [])] == [("V1", "V2")]
    assert mt.cruzamentos([v1, _viga("V2", (300, -200), (300, 200), h=40.0, dfs_fim=100.0)], "Cima", []) == []
    trechos = [{"trecho": 0, "b": 20.0, "h": 40.0, "dfs": 0.0}, {"trecho": 1, "b": 20.0, "h": 40.0, "dfs": 100.0}]
    degraus = _viga("V2", (300, -400), (300, -200), (300, 0), h=40.0, trechos=trechos)
    assert [s[2:4] for s in mt.cruzamentos([v1, degraus], "Cima", [])] == [("V1", "V2")]
    assert mt.cruzamentos([v1, {**degraus, "trechos": [{**t, "dfs": 100.0 - t["dfs"]} for t in trechos]}],
                          "Cima", []) == []


def test_apoio_escolhido_vale_entre_niveis_e_alturas():
    """D-3790 e D-3799: a V1 escolhida como apoio da V2 no Estructo recebe a V2, também de outro nível ou com folga."""
    v1, v2 = _viga("V1", (0, 0), (600, 0), dfs=176.0), _viga("V2", (300, 0), (300, 400), nivel_auxiliar=1)
    assert mt.cruzamentos([v1, v2], "Cima", []) == []
    assert [s[2:4] for s in mt.cruzamentos([v1, {**v2, "apoios": ["V1"]}], "Cima", [])] == [("V1", "V2")]


def _papeis(*vigas):
    """O papel de cada viga no nó, igual em todas as ordens da lista: conjunto dos apoios (quem recebe, quem se apoia)."""
    (r,) = {frozenset(s[2:4] for s in mt.cruzamentos(copy.deepcopy(list(o)), "Cima", [])) for o in itertools.permutations(vigas)}
    assert not {a for a, _ in r} & {b for _, b in r}                 # nenhuma recebe e se apoia no mesmo nó
    return set(r)


def test_no_mesmo_no_valem_a_escolha_o_t_e_a_altura_em_qualquer_ordem():
    """D-3797, no ponto (300; 0): a V1 (h 60) termina ali, a V2 (h 50) também e a V3 é contínua: a V3 recebe as duas, mais alta ou
    mais baixa que elas. Com a V3 também terminando ali (h 30), a V1 recebe as duas; se ela se apoia na V3 por escolha, a V3 recebe as
    duas. Com V1 e V2 iguais e a V3 contínua não sobra canto."""
    v1, v2 = _viga("V1", (0, 0), (300, 0), h=60.0), _viga("V2", (300, 0), (600, 200))
    for h in (80.0, 30.0):
        assert _papeis(v1, v2, _viga("V3", (300, -400), (300, 400), h=h)) == {("V3", "V1"), ("V3", "V2")}
    ponta = _viga("V3", (300, 0), (300, 400), h=30.0)
    assert _papeis(v1, v2, ponta) == {("V1", "V2"), ("V1", "V3")}
    assert _papeis({**v1, "apoios": ["V3"]}, v2, ponta) == {("V3", "V1"), ("V3", "V2")}
    cantos: list = []
    mt.cruzamentos([{**v1, "h": 50.0}, v2, _viga("V3", (300, -400), (300, 400), h=80.0)], "Cima", [], (), cantos)
    assert cantos == []


def test_duas_que_passam_e_uma_que_termina_no_no():
    """D-3797 com a D-991: a V1 (h 60) e a V3 (h 30) passam, a V2 termina: a V1, mais alta, recebe as duas. Com V1 e V3 iguais as duas
    recebem a V2, e o aviso pede quem recebe quem entre elas."""
    v2 = _viga("V2", (300, 0), (600, 300), h=40.0)
    v1, v3 = _viga("V1", (0, 0), (600, 0), h=60.0), _viga("V3", (300, -300), (300, 300), h=30.0)
    assert _papeis(v1, v2, v3) == {("V1", "V3"), ("V1", "V2")}
    assert _papeis(v1, v2, {**v3, "h": 60.0}) == {("V1", "V2"), ("V3", "V2")}
    mt.cruzamentos([v1, v2, {**v3, "h": 60.0}], "Cima", avisos := [])
    assert len(avisos) == 1 and "V1 × V3" in avisos[0] and "defina no TQS" in avisos[0]


def _avisos_do_no(*vigas):
    mt.cruzamentos(list(vigas), "Cima", avisos := [])
    return avisos


def test_no_com_escolha_que_deixa_viga_sem_apoio_ou_invertida_avisa():
    """D-3797: a V3 se apoia na V2 por escolha e a V1 passa pelo mesmo ponto: a V1 e a V2 recebem a V3, e o aviso pede quem recebe
    quem entre elas. Com a V3 no eixo da V1, só a V2 a recebe e a V1 fica apoiada na ponta da V2, com aviso. Quando
    a V2, que passa, se apoia só na V1 por escolha, a V3, no prolongamento da V1, fica sem apoio definido, com aviso."""
    passa = _viga("V1", (0, 0), (600, 0), h=60.0)
    v2, v3 = _viga("V2", (300, 0), (300, 300)), _viga("V3", (300, -300), (300, 0), apoios=["V2"])
    assert _papeis(passa, v2, v3) == {("V2", "V3"), ("V1", "V3")}
    (a,) = _avisos_do_no(passa, v2, v3)
    assert "V1 × V2" in a and "as duas recebem" in a
    ponta = _viga("V3", (600, 0), (300, 0), h=60.0, apoios=["V2"])                # no eixo da V1: só a V2 a recebe
    baixa = _viga("V1", (600, 0), (0, 0), h=40.0)
    v2 = _viga("V2", (0, -300), (300, 0), h=60.0)
    assert _papeis(baixa, v2, ponta) == {("V2", "V3"), ("V2", "V1")}
    (a,) = _avisos_do_no(baixa, v2, ponta)
    assert "a V1 passa e ficou apoiada na V2" in a
    a = _avisos_do_no(_viga("V1", (0, 0), (300, 0), h=60.0), _viga("V3", (300, 0), (600, 0), h=60.0),
                      _viga("V2", (300, -300), (300, 300), h=40.0, apoios=["V1"]))
    assert len(a) == 1 and "a V3 fica sem apoio definido" in a[0]


def test_escolhas_que_se_contrariam_no_no_avisam():
    """D-3797: a V1 se apoia na V3 por escolha e a V2 na V1, no mesmo nó: a V1 não pode receber e se apoiar. Vale uma, a outra avisa."""
    vigas = [_viga("V1", (-300, 0), (300, 0), h=60.0, apoios=["V3"]), _viga("V2", (0, 0), (200, 200), h=60.0, apoios=["V1"]),
             _viga("V3", (0, 0), (0, -300), h=30.0)]
    assert _papeis(*vigas) == {("V1", "V2"), ("V1", "V3")}
    (a,) = _avisos_do_no(*vigas)
    assert "a escolha V1 apoiada em V3 não vale" in a


def test_aviso_diz_mais_alta_so_da_mais_alta():
    """D-991: a V1 (h 60) recebe a V2 (h 40) no canto, com o aviso da mais alta; a V2 escolhida para receber a V4 (h 30), com a V1 no
    mesmo canto, não ganha esse texto."""
    v1, v2 = _viga("V1", (0, 0), (300, 0), h=60.0), _viga("V2", (300, 0), (300, 300), h=40.0)
    assert "V1 (mais alta) recebe V2" in _avisos_do_no(v1, v2)[0]
    v4 = _viga("V4", (300, 0), (600, 100), h=30.0, apoios=["V2"])
    assert not any("V2 (mais alta) recebe V1" in a for a in _avisos_do_no(v1, v2, v4))


def test_escolha_entre_vigas_no_mesmo_eixo_vale_no_no_com_outras():
    """D-3797 (OBRA-12): a V7 (h 110) continua a V6 (h 30) e se apoia nela por escolha; a V17 chega no mesmo ponto. A V6 recebe as duas."""
    assert _papeis(_viga("V6", (0, 0), (300, 0), h=30.0), _viga("V7", (300, 0), (600, 0), h=110.0, apoios=["V6"]),
                   _viga("V17", (300, -200), (300, 0), h=30.0, apoios=["V6"])) == {("V6", "V7"), ("V6", "V17")}


def test_vigas_que_chegam_na_viga_movida_so_na_ponta_vao_junto():
    """D-3795: a V5 (303; 0)–(303; 400) leva as duas pontas a x = 300, uma por vez, e a V6, que chega no meio dela, vai junto. Com só a
    ponta de baixo movida, a V6 fica no meio da V5 inclinada, em x = 301,5. Nos dois casos a V5 segue recebendo a V6."""
    v = [_viga("V1", (0, 0), (600, 0)), _viga("V2", (0, 400), (600, 400)), _viga("V3", (300, -500), (300, 0)),
         _viga("V4", (300, 400), (300, 900)), _viga("V5", (303, 0), (303, 400)), _viga("V6", (303, 200), (600, 200))]
    for vigas, x in ((v, 300.0), (v[:3] + v[4:], 301.5)):
        novas, avisos = mt.unir_nos_proximos(vigas, [], "Cima")
        assert novas[-1]["pontos"] == [pytest.approx((x, 200.0)), (600, 200)] and not any("ficou" in a for a in avisos)
        assert ("V5", "V6") in [s[2:4] for s in mt.cruzamentos(novas, "Cima", [])]


def test_vigas_levadas_em_cadeia_menos_as_de_outro_nivel_e_as_pontas_em_pilar():
    """D-3795: a V5 anda 3 cm; a V6 chega na V5 e a V7 na ponta da V6 que está na V5: as duas andam. A V8 chega na V5 dentro de um
    pilar, e a VC, no patamar, chega na VD, que está no mesmo eixo da V5: nenhuma anda e a VD segue recebendo a VC."""
    v = [_viga("V1", (0, 0), (600, 0)), _viga("V2", (0, 400), (600, 400)), _viga("V3", (300, -500), (300, 0)),
         _viga("V4", (300, 400), (300, 900)), _viga("V5", (303, 0), (303, 400)), _viga("V6", (303, 200), (600, 260)),
         _viga("V7", (315, 202.42424242424244), (315, 390)), _viga("V8", (0, 100), (303, 100)),
         _viga("VD", (303, -100), (303, 500), h=60.0, nivel_auxiliar=1), _viga("VC", (0, 200), (303, 200), nivel_auxiliar=1)]
    novas, avisos = mt.unir_nos_proximos(v, [(303.0, 100.0, 5.0)], "Cima")
    p = {n["nome"]: n["pontos"] for n in novas}
    assert p["V5"] == [(300, 0), (300, 400)] and p["V6"][0] == pytest.approx((300.0, 200.0))
    # V7: a 12 cm da ponta da V6 em x, 12/297 do comprimento dela; a V6 vai de (300; 200) a (600; 260)
    assert p["V7"][0] == pytest.approx((300 + 300 * 12 / 297, 200 + 60 * 12 / 297)) and p["V7"][1] == (315, 390)
    assert p["V8"] == [(0, 100), (303, 100)] and p["VC"] == [(0, 200), (303, 200)] and p["VD"] == [(303, -100), (303, 500)]
    assert ("VD", "VC") in [s[2:4] for s in mt.cruzamentos(novas, "Cima", [])] and not any("deixaram" in a for a in avisos)


def test_viga_que_anda_inteira_vai_so_de_lado():
    """D-3795: a V2 (0; 103)–(400; 103) cruza a V1, a 45°, a 4,24 cm da ponta dela em (100; 100). Desce 3 cm, sem correr no eixo, e
    segue chegando na V3 e na V4."""
    v = [_viga("V1", (300, 300), (100, 100)), _viga("V2", (0, 103), (400, 103)), _viga("V3", (0, 0), (0, 300), h=60.0),
         _viga("V4", (400, 0), (400, 120), h=60.0)]
    novas, avisos = mt.unir_nos_proximos(v, [], "Cima")
    assert novas[1]["pontos"] == [pytest.approx((0.0, 100.0)), pytest.approx((400.0, 100.0))]
    assert novas[2]["pontos"] == [(0, 0), (0, 300)] and not any("deixaram" in a for a in avisos)
    assert {("V3", "V2"), ("V4", "V2")} <= {s[2:4] for s in mt.cruzamentos(novas, "Cima", [])}


def test_encontro_perdido_no_ajuste_avisa(monkeypatch):
    """D-3795: a V5 leva a V6 junto; sem isso (a V6 fica a 3 cm dela) o aviso tem de aparecer."""
    v = [_viga("V1", (0, 0), (600, 0)), _viga("V2", (0, 400), (600, 400)), _viga("V3", (300, -500), (300, 0)),
         _viga("V4", (300, 400), (300, 900)), _viga("V5", (303, 0), (303, 400)), _viga("V6", (303, 200), (600, 200))]
    monkeypatch.setattr(mt, "_levar", lambda w, pontos, *_: w.update(pontos=pontos))
    _novas, avisos = mt.unir_nos_proximos(v, [], "Cima")
    assert any("V5 × V6 deixaram de se encontrar" in a for a in avisos)


def test_ponta_que_ja_esta_no_no_de_destino_fica():
    """D-3795: a V7 já chega na V5 no nó (400; 470); a V9, a 0,6 cm, vai até ele e a V7 não sai do lugar."""
    v = [_viga("V5", (400, 0), (400, 700)), _viga("V7", (400, 470), (800, 470)), _viga("V9", (400, 470.6), (600, 350))]
    novas, avisos = mt.unir_nos_proximos(v, [], "Cima")
    assert [n["pontos"][0] for n in novas] == [(400, 0), (400, 470), pytest.approx((400, 470))] and not any("deixaram" in a for a in avisos)


def test_unir_nos_proximos_termina():
    """D-3795: três vigas a 1 e 2 cm uma da outra se empurrariam para sempre; cada uma anda uma vez por causa da mesma vizinha."""
    vigas = [_viga("V1", (304, 200), (304, 403)), _viga("V2", (303, 203), (303, 403)), _viga("V3", (303, 202), (603, 202))]
    _novas, avisos = mt.unir_nos_proximos(vigas, [], "Cima")
    assert 0 < len(avisos) <= 9                              # 3 vigas × 3 vizinhanças, no máximo


def test_viga_que_anda_inteira_leva_as_que_chegam_nela():
    """D-3795: a V3 cruza a V1 a 3 cm da ponta (x = 297 e 300) e anda 3 cm inteira. A V4, que termina nela, vai junto e segue apoiada; a
    V5, do outro lado, também, e não traz a V3 de volta. A outra ponta delas fica."""
    vigas = [_viga("V1", (0, 0), (300, 0)), _viga("V3", (297, -200), (297, 200)),
             _viga("V4", (0, 100), (297, 100)), _viga("V5", (297, 100), (600, 100))]
    novas, avisos = mt.unir_nos_proximos(vigas, [], "Cima")
    assert [v["pontos"] for v in novas] == [[(0, 0), (300, 0)], [(300, -200), (300, 200)],
                                            [(0, 100), (300, 100)], [(300, 100), (600, 100)]]
    assert len(avisos) == 1 and "V3" in avisos[0] and "3.0 cm" in avisos[0]


def test_pilar_que_nasce_em_pilar_e_marcado_depois_dos_nos():
    """D-3791: o P1 nasce em pilar acima da fundação: vai «Vinculado no solo» e a marca vem numa op à parte, que a montagem
    aplica só depois de definir os nós das vigas. Na fundação nada muda."""
    e, _ = _importar()
    d = ida.pacote(e)
    pil = d["pilares"][0]
    ordem = [p["nome"] for p in d["plantas"]]
    pil["nasce_em"], pil["nasce"] = mt.NASCE_EM_FUNDACAO, ordem[1]
    ops, _ = mt.plano(d)
    lanca = next(op for op in ops if op[0] == "pilar" and op[2] == pil["nome"])
    assert "Vinculado no solo" in lanca and ("pilar_nasce_em_pilar", pil["nome"]) in ops
    fonte = Path(mt.__file__).read_text(encoding="utf-8")
    assert fonte.index("self._nos_e_trechos(piso, ops)") < fonte.index("NASCEPIFU\n                self.log")
    assert "D-3791" in mt.texto_do_plano(ops, [])


def test_carga_por_area_no_mesmo_poligono_comecando_noutro_vertice():
    """D-3792: o mesmo quadrado, a partir do outro vértice e ao contrário, é a mesma carga."""
    q = [[0, 0], [100, 0], [100, 100], [0, 100]]
    juntas = mt._distribuidas_juntas([{"tipo": "area", "caso": "G", "valor": 0.1, "poligono": q},
                                    {"tipo": "area", "caso": "Q", "valor": 0.2, "poligono": q[2::-1] + q[3:]}])
    assert [c["itens"] for c in juntas] == [[("G", 0.1), ("Q", 0.2)]]


def test_vizinha_de_outro_nivel_auxiliar_nao_faz_vao_curto():
    """D-3795: a V3 a 3 cm da V2, no patamar (outro nível), não tem nó na V1: ninguém anda."""
    vigas = [_viga("V1", (0, 0), (600, 0)), _viga("V2", (300, 0), (300, 400)),
             _viga("V3", (303, 0), (303, -200), nivel_auxiliar=1)]
    novas, avisos = mt.unir_nos_proximos(vigas, [], "Cima")
    assert not avisos and [v["pontos"] for v in novas] == [[tuple(q) for q in v["pontos"]] for v in vigas]
