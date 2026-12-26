"""PB.7 (T.13, ponte Estructo ↔ TQS sem perda): muros de arrimo, cortinas de estacas e empuxo nos dois sentidos
(D-1175). Oráculos à mão.

Muro M1 reto de (0; 0) a (4; 0) m na planta «Subsolo» (cota 0), aterro à direita, H = 3,0, h = 0,4, a = 0,3,
t = 0,20 (prismático), topo na planta; «Fundação» na cota −3,0. Aterro Rankine γ = 18 kN/m³, φ' = 30°, c' = 0,
q = 10 kPa, sem NA. O aterro vai do topo da base (z = −2,6) à superfície (z = 0), Hf = 2,6 m.

- eixo da viga-cortina: a face livre na linha (L-INT, x_ref = a) e o meio do fuste a t/2 = 0,10 m para o lado do
  aterro (direita da linha de (0; 0) a (4; 0), y negativo): (0; −10) → (400; −10) cm; b = 20, h = H − h = 260 cm;
- sem laje no topo: Ka = tg²(45° − 15°) = 1/3 (Das, Principles of Foundation Engineering, 7ª ed., cap. 7);
  p(−2,6) = 18·2,6/3 = 15,6 kPa, triângulo até 0 em z = 0. No intervalo [−3; 0] (L = 3):
  R = 15,6·2,6/2 = 20,28 kN/m; braço do centroide sobre z = −3: 0,4 + 2,6/3 = 1,26667 m → M = 25,688 kN·m/m;
  trapézio de mesma R e M: pt = 6M/L² − 2R/L = 17,12533 − 13,52 = 3,60533 kPa; pb = 2R/L − pt = 9,91467 kPa;
  em tf/m² (÷ 9,80665): 1,01102 e 0,36764. Sobrecarga K·q = 10/3 kPa de −2,6 a 0: R = 8,6667, M = 8,6667·1,7 =
  14,7333 → pt = 9,82222 − 5,77778 = 4,04444, pb = 1,73333 kPa → 0,17675 e 0,41242 tf/m²;
- com laje no topo (o pórtico do Estructo trava o topo, S.7b4): repouso K0 = 1 − sen 30° = 0,5 (Jaky, 1944), os
  valores × 1,5: g = 14,872 → 1,51652 e 5,408 → 0,55146; q = 2,6 → 0,26513 e 6,06667 → 0,61863 tf/m².
"""
import json
import math
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as co
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs import ida_muros as im
from estructo.tqs import volta as vt
from estructo.tqs.ldf import ler_ldf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

TF = 9.80665


def _edificio(laje: bool = False, cortina: bool = False, caso: bool = False) -> Edificio:
    ed = Edificio("PB7", "Residencial", pavimentos=[Pavimento("Fundação", -3.0, 1.0, "Fundação"),
                                                    Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=10.0, nivel_agua=None)
    sub = ed.pavimentos[1]
    sub.muros.append(mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4,
                             largura_base=2.0, ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=True,
                             lado_aterro="Direito"))
    # PB.8 (D-1178): o muro precisa de apoio na planta (pilar ou viga), senão fica no Estructo; P1 e P2 nas pontas
    for nome, x in (("P1", 0.0), ("P2", 4.0)):
        ed.pilares.append(el.Pilar(nome, x=x, y=0.0, insercao="Centro", nasce_pavimento_id=ed.pavimentos[0].id,
                                   morre_pavimento_id=sub.id, lances=[el.LancePilar(sub.id, 0.20, 0.20)]))
    if laje:
        sub.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)], espessura=0.12))
    if cortina:
        sub.cortinas.append(co.CortinaEstacas(nome="CE1", pontos=[(0.0, 8.0), (6.0, 8.0)], largura_viga=0.80,
                                              altura_viga=0.75, dfs=0.20))
    if caso:
        from estructo.modelo.casos_carga import CasoCarga
        ed.casos_carga.append(CasoCarga("Paredes", "Permanente"))
    return ed


def _pacote(ed):
    return json.loads(json.dumps(ida.pacote(ed, Projeto(edificios=[ed]))))


def _muro(pac):
    (m,) = next(p for p in pac["plantas"] if p["nome"] == "Subsolo")["muros"]
    return m


# ---------------------------------------------------------------------------------------------- trapézio equivalente

def test_trapezio_equivalente_tem_a_mesma_resultante_e_o_mesmo_momento():
    # uniforme de 2 kPa de 0 a 3: o próprio diagrama
    assert im.trapezio_equivalente([(0.0, 2.0), (3.0, 2.0)], 0.0, 3.0) == pytest.approx((2.0, 2.0, False))
    # triângulo de 15,6 kPa em −2,6 a 0 em 0, intervalo [−3; 0] (oráculo do cabeçalho)
    pb, pt, ajustado = im.trapezio_equivalente([(-2.6, 15.6), (0.0, 0.0)], -3.0, 0.0)
    assert (pb, pt, ajustado) == pytest.approx((9.914667, 3.605333, False), abs=1e-6)
    # diagrama já linear (0 na base, 6 no topo): o trapézio é ele mesmo
    assert im.trapezio_equivalente([(0.0, 0.0), (3.0, 6.0)], 0.0, 3.0)[:2] == pytest.approx((0.0, 6.0))


@pytest.mark.propriedade
@given(st.lists(st.tuples(st.floats(0.0, 3.0), st.floats(0.0, 50.0)), min_size=2, max_size=6))
def test_trapezio_equivalente_conserva_resultante_e_momento(pontos):
    """Propriedade (estática do intervalo): sem ajuste, o trapézio tem a R e o M do diagrama; com ajuste, a R."""
    diag = sorted(pontos)
    R, M = im._integral(diag, 0.0, 3.0)
    pb, pt, ajustado = im.trapezio_equivalente(diag, 0.0, 3.0)
    assert 3.0 * (pb + pt) / 2.0 == pytest.approx(R, abs=1e-6)
    if not ajustado:
        assert 9.0 * (pb / 6.0 + pt / 3.0) == pytest.approx(M, abs=1e-6)


def test_trapezio_com_ponta_negativa_vira_triangulo_de_mesma_resultante():
    """Carga concentrada no terço de baixo de [0; 3] (1 kPa de 0 a 0,5): R = 0,5, M = 0,125; pt = 6·0,125/9 −
    1/3 = −0,25 < 0 → triângulo com zero no topo e pb = 2R/L = 1/3."""
    pb, pt, ajustado = im.trapezio_equivalente([(0.0, 1.0), (0.5, 1.0), (0.5, 0.0), (3.0, 0.0)], 0.0, 3.0)
    assert ajustado and pt == 0.0 and pb == pytest.approx(1.0 / 3.0)


# ---------------------------------------------------------------------------------------------- ida

def test_muro_vai_como_viga_cortina_no_eixo_do_fuste():
    m = _muro(_pacote(_edificio()))
    assert m["pontos"] == [[0.0, -10.0], [400.0, -10.0]]
    assert (m["b"], m["h"], m["dfs"], m["aterro_a_esquerda"]) == (20.0, 260.0, 0.0, False)


def test_empuxo_sem_laje_ativo_de_rankine_pelo_trapezio_equivalente():
    (e,) = _muro(_pacote(_edificio()))["empuxo"]
    assert (e["base"], e["topo"]) == ("Fundação", "Subsolo")
    assert e["g"] == pytest.approx([9.914667 / TF, 3.605333 / TF], abs=1e-5)
    assert e["q"] == pytest.approx([1.733333 / TF, 4.044444 / TF], abs=1e-5)


def test_empuxo_com_laje_no_topo_em_repouso_como_o_portico():
    (e,) = _muro(_pacote(_edificio(laje=True)))["empuxo"]
    assert e["g"] == pytest.approx([14.872 / TF, 5.408 / TF], abs=1e-5)
    assert e["q"] == pytest.approx([2.6 / TF, 6.066667 / TF], abs=1e-5)


def test_cortina_vai_so_com_a_viga_de_coroamento():
    pac = _pacote(_edificio(cortina=True))
    sub = next(p for p in pac["plantas"] if p["nome"] == "Subsolo")
    (c,) = sub["cortinas"]
    # eixo = linha das estacas prolongada Ø/2 + 0,10 m em cada ponta (D-456): Ø 0,60 padrão → 0,40 m
    assert c["pontos"] == [[-40.0, 800.0], [640.0, 800.0]]
    assert (c["b"], c["h"], c["dfs"]) == (80.0, 75.0, 20.0)
    assert any("CE1" in a and "coroamento" in a for a in pac["avisos"])
    assert not any("fora desta fatia" in a for a in pac["avisos"])


def test_montagem_lanca_viga_cortina_e_empuxo_no_caso_empu():
    pac = _pacote(_edificio(laje=True, cortina=True, caso=True))
    ops, avisos = mt.plano(pac)
    assert ("caso_empuxo", 5) in ops
    (caso,) = [op for op in ops if op[0] == "caso"]
    assert caso[1] == 6                                   # o caso do usuário depois do EMPU (D-1175)
    m1 = next(op for op in ops if op[0] == "viga" and op[2] == "M1")
    assert (m1[3], m1[4], m1[6], m1[7]) == (901, "M1", 20.0, 260.0)
    ce = next(op for op in ops if op[0] == "viga" and op[2] == "CE1")
    assert ce[3] == 902
    assert ("viga_detalhe", "Subsolo", "M1", True, True) in ops
    assert ("viga_detalhe", "Subsolo", "CE1", False, True) in ops
    (emp,) = [op for op in ops if op[0] == "empuxo"]
    topo, base, nome, a, b, (pb, pt) = emp[1:]
    assert (topo, base, nome) == ("Subsolo", "Fundação", "M1")
    # aterro à direita da linha → a carga vai invertida, com o solo à esquerda (hipótese D-1175), e afastada do eixo
    # (y = −10) para o lado do aterro de 20/2 + 15 = 25 cm: no eixo da viga o FXEXTME para (variantes EST-PB7A–D)
    assert (a, b) == ((400.0, -35.0), (0.0, -35.0))
    # permanente = solo + sobrecarga (o EMPU do TQS é permanente)
    assert (pb, pt) == pytest.approx(((14.872 + 2.6) / TF, (5.408 + 6.066667) / TF), abs=1e-5)
    assert any("sobrecarga" in x and "EMPU" in x for x in avisos)
    # com o P1 e o P2 nas pontas do muro (PB.8, D-1178) a carga de empuxo tem pilar perto e não há aviso
    assert not any("nenhum pilar" in x for x in avisos)
    texto = mt.texto_do_plano(ops, avisos)
    assert "empuxo do muro M1 de Fundação a Subsolo" in texto


def test_sem_muro_nao_liga_o_empu_e_os_casos_seguem_no_5():
    ed = _edificio(caso=True)
    ed.pavimentos[1].muros.clear()
    ops, _ = mt.plano(_pacote(ed))
    assert not [op for op in ops if op[0] == "caso_empuxo"]
    assert next(op for op in ops if op[0] == "caso")[1] == 5


class _Carga:
    def __init__(self):
        self.valores = {}

    def SetLoad(self, tipo):
        self.tipo = tipo

    def SetMainLoad(self, k, v):
        self.valores[("g", k)] = v

    def SetLiveLoad(self, k, v):
        self.valores[("q", k)] = v


def test_montador_grava_o_empuxo_no_objeto_atual_e_cria_pela_linha():
    class Atual:
        topLoad, baseLoad = _Carga(), _Carga()

    class Modelo:
        class current:
            class globalSoilpress:
                soilPressureLoad = Atual()

    criados = []

    class Planta:
        class create:
            @staticmethod
            def CreateSoilPressureLoad(*a):
                criados.append(a)

    class M:
        LOADTYPE_DISARE = 0
    m = mt.Montador.__new__(mt.Montador)
    m.M, m.casos_grelha, m.caso_empuxo, m.log = M, (1, 5), 5, lambda _t: None
    m._empuxo(Modelo, Planta, ("empuxo", "Subsolo", "Fundação", "M1", (400.0, -10.0), (0.0, -10.0), (1.5, 0.5)))
    atual = Modelo.current.globalSoilpress.soilPressureLoad
    assert (atual.topFloorName, atual.baseFloorName) == ("Subsolo", "Fundação")
    assert atual.baseLoad.valores == {("g", 1): 0.0, ("q", 1): 0.0, ("g", 5): 1.5, ("q", 5): 0.0}
    assert atual.topLoad.valores[("g", 5)] == 0.5 and atual.topLoad.tipo == 0
    assert criados == [(400.0, -10.0, 0.0, -10.0)]


# ---------------------------------------------------------------------------------------------- volta

LDF_CORTINA = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  V901   'PAR1' EIXO 1P1 2P2
  P1 1 NAS
  P2 2 NAS
FIM
DIMENSOES
  V901   S1 19.0/340.0 COBR 4.00 CORTINA
  P1 R 20.000/20.000 BASE 10.000000,10.000000
  P2 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""


def test_ldf_com_cortina_marca_simula_cortina_e_volta_na_ida():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    planta = ler_ldf(LDF_CORTINA, TF)
    e, _avisos = edificio_de_ldf("T", [PlantaTQS("Terreo", "Térreo", 0.0, 3.0, planta)], 30.0)
    (v,) = e.pavimentos[0].vigas
    assert v.simula_cortina and (v.b, v.h) == (0.19, 3.40)
    (vp,) = ida.pacote(e)["plantas"][0]["vigas"]
    assert vp["cortina"] is True
    ops, _ = mt.plano(json.loads(json.dumps(ida.pacote(e))))
    assert ("viga_detalhe", "Terreo", vp["nome"], True, False) in ops


def _montado_com_viga(ed, h=260.0, dfs=0.0, b=20.0):
    """O edifício como o TQS o devolve: o muro virou a viga-cortina «M1» (a importação lê «CORTINA»)."""
    tqs = _pacote(ed)
    sub = next(p for p in tqs["plantas"] if p["nome"] == "Subsolo")
    m = sub.pop("muros")[0]
    sub["vigas"].append({"id": "x", "nome": "M1", "pontos": m["pontos"], "b": b, "h": h, "dfs": dfs,
                         "nivel_auxiliar": 0, "cargas": [], "apoios": [], "cortina": True})
    return tqs


def test_volta_sem_mudanca_nao_cria_viga_nem_mexe_no_muro():
    ed = _edificio()
    base = _pacote(ed)
    at = ao.planejar(ed, base, _montado_com_viga(ed), ed)
    assert at.vazia, at.linhas


def test_volta_muda_altura_e_dfs_do_muro_pela_viga_cortina():
    ed = _edificio()
    base = _pacote(ed)
    at = ao.planejar(ed, base, _montado_com_viga(ed, h=240.0, dfs=10.0), ed)
    (d,) = [x.depois for x in at.diferenca.alterados]
    assert isinstance(d, mu.Muro)
    assert d.altura == pytest.approx(2.80) and d.dfs == pytest.approx(0.10)
    assert not at.diferenca.criados


def test_volta_muro_trapezoidal_com_b_mudado_fica_para_a_mao():
    ed = _edificio()
    ed.pavimentos[1].muros[0].espessura_base = 0.30
    base = _pacote(ed)
    at = ao.planejar(ed, base, _montado_com_viga(ed, b=30.0), ed)
    assert any(t == "Fica" and "trapezoidal" in x for t, x in at.linhas)
    assert not at.diferenca.alterados


def test_volta_sem_a_viga_cortina_nao_apaga_o_muro():
    ed = _edificio()
    base = _pacote(ed)
    tqs = _pacote(ed)
    next(p for p in tqs["plantas"] if p["nome"] == "Subsolo").pop("muros")
    at = ao.planejar(ed, base, tqs, ed)
    assert not at.diferenca.apagados
    assert any(t == "Fica" and "M1" in x for t, x in at.linhas)


def test_volta_le_as_cargas_de_empuxo_e_avisa_as_soltas():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    e, _ = edificio_de_ldf("T", [PlantaTQS("Terreo", "Térreo", 0.0, 3.0, ler_ldf(LDF_CORTINA, TF))], 30.0)
    avisos = []
    vt._empuxos(e, [{"planta": "Terreo", "inicio": [400.0, 0.0], "fim": [0.0, 0.0], "topo": "Terreo",
                     "base": "Fundacao"},
                    {"planta": "Terreo", "inicio": [0.0, 500.0], "fim": [400.0, 500.0], "topo": "Terreo",
                     "base": "Fundacao"}], avisos)
    assert any("2 carga(s) de empuxo" in a and "1 sobre viga-cortina" in a for a in avisos)
    assert sum("sem viga-cortina embaixo" in a for a in avisos) == 1


# Linhas no formato do LDF da rodada EST-PB7B (06/12/2026, «CARGAS CASO 5» do Piso 1: duas linhas com o « -» de
# continuação), com a viga-cortina «EMCONTSOL»
LDF_EMPUXO = LDF_CORTINA.replace("COBR 4.00 CORTINA", "COBR 4.00 CORTINA EMCONTSOL") + """CARGAS CASO 5
   EMPUXO        0.000000,      0.000000;     400.000000,      0.000000 -
         PLTOPO 'Piso 1' 1.81 PLBASE 'Fundação' 2.10
   EMPUXO        0.000000,    500.000000;     400.000000,    500.000000 -
         PLTOPO 'Piso 1' 0.50 PLBASE 'Fundação' 1.00
FIM
"""


def test_ldf_le_a_carga_de_empuxo_e_o_contato_com_o_solo():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    planta = ler_ldf(LDF_EMPUXO, TF)
    assert not [a for a in planta.avisos if "EMPUXO" in a]
    e1, e2 = planta.empuxos
    assert e1.caso == 5 and e1.pontos == ((0.0, 0.0), (4.0, 0.0)) and (e1.topo, e1.base) == ("Piso 1", "Fundação")
    # tf/m² × 9,80665 (D-17) = kN/m²
    assert e1.valor_topo == pytest.approx(1.81 * TF) and e1.valor_base == pytest.approx(2.10 * TF)
    e, avisos = edificio_de_ldf("T", [PlantaTQS("Terreo", "Térreo", 0.0, 3.0, planta)], 30.0)
    (v,) = e.pavimentos[0].vigas
    assert v.ambiente == "Solo" and v.simula_cortina
    assert any("2 carga(s) de empuxo" in a and "1 sobre viga-cortina" in a for a in avisos)
    (solta,) = [a for a in avisos if "sem viga-cortina embaixo" in a]
    assert f"{1.0 * TF:g} → {0.5 * TF:g} kN/m²" in solta


def test_volta_nao_pareia_o_muro_com_viga_comum_no_mesmo_eixo():
    ed = _edificio()
    base = _pacote(ed)
    tqs = _montado_com_viga(ed, h=240.0)
    sub = next(p for p in tqs["plantas"] if p["nome"] == "Subsolo")
    (vc,) = [v for v in sub["vigas"] if v["nome"] == "M1"]
    vc["nome"], vc["cortina"] = "V901", False       # o TQS perdeu a marca: viga comum, não contenção
    at = ao.planejar(ed, base, tqs, ed)
    assert not [x for x in at.diferenca.alterados if isinstance(x.depois, mu.Muro)]
    assert any(t == "Fica" and "M1" in x for t, x in at.linhas)


def test_detalhe_da_viga_vem_logo_depois_da_viga_antes_das_cargas_em_trecho():
    """O Montador grava o detalhe no último objeto criado: a carga em trecho (PB.5) não pode vir antes."""
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    e, _ = edificio_de_ldf("T", [PlantaTQS("Terreo", "Térreo", 0.0, 3.0, ler_ldf(LDF_EMPUXO, TF))], 30.0)
    dados = json.loads(json.dumps(ida.pacote(e)))
    (v,) = dados["plantas"][0]["vigas"]
    v["cargas"].append({"caso": dados["casos"][0]["nome"] if dados.get("casos") else "G", "valor": 1.0,
                        "trecho": [0.0, 100.0]})
    ops, _ = mt.plano(dados)
    tipos = [o[0] for o in ops if o[0] in ("viga", "viga_detalhe", "carga_linear")]
    assert tipos[:3] == ["viga", "viga_detalhe", "carga_linear"]


def test_muro_sem_pilar_nem_viga_na_planta_fica_no_estructo():
    """PB.8 (D-1178, rodada EST-PB8-MN-MUROS): viga-cortina solta para o FXEXTME. Sem os pilares das pontas, o M1
    de (0; 0) a (4; 0) não passa por pilar nem toca viga do Subsolo: fica no Estructo, com aviso; com uma viga que o
    cruza em x = 2, vai."""
    ed = _edificio()
    ed.pilares.clear()
    pac = _pacote(ed)
    sub = next(p for p in pac["plantas"] if p["nome"] == "Subsolo")
    assert "muros" not in sub
    assert any("muro M1: não passa por pilar nem toca viga" in a for a in pac["avisos"])
    ed.pavimentos[1].vigas.append(el.Viga("V1", b=0.15, h=0.40, pontos=[(2.0, -2.0), (2.0, 2.0)]))
    assert _muro(_pacote(ed))["nome"] == "M1"
