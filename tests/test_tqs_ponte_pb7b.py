"""PB.7b (T.13, ponte Estructo ↔ TQS sem perda): reações das lajes que travam a cortina de estacas e o pilar «Simula
cortina» (D-1176). Oráculos à mão (estática).

Caso do P.6h7b (`tests/test_cortina_p6h7b.py`): Térreo (cota 0) e Subsolo 01 (cota −3), quadro de vigas 20 × 50 de
4,00 × 2,50 m com laje e pilares 20 × 20 nos cantos (0; 0), (4; 0), (4; 2,5), (0; 2,5); cortina CE1 integrada de
(0; −0,5) a (L; −0,5), solo contido do lado y < 0: a cortina empurra as lajes para +y. H = 6 m: travam o Térreo e o
Subsolo 01. A força em cada laje é F = Rk_m · L (kN), com Rk_m a reação por metro da fase final da própria cortina
(`dimensionar_cortina`, isolada, conferida com o MuroCalc no P.6h7a), na direção +y, no meio do trecho.

- L = 4: a resultante passa em x = 2,00 = x do centro dos 4 pilares (2,00; 1,25); M_c = (2 − 2)·F = 0; cada pilar
  recebe F/4 em +y e nada em x (corpo rígido no plano, D-685). Em tf: ÷ 9,80665.
- L = 2: a resultante passa em x = 1,00; M_c = (1 − 2)·F = −F; Σr² = 4·(2² + 1,25²) = 22,25 m²; pilar i:
  Fx_i = −M_c·(y_i − 1,25)/22,25, Fy_i = F/4 + M_c·(x_i − 2)/22,25. Conferido pela soma das forças (ΣFx = 0,
  ΣFy = F) e do momento em torno da origem (Σ(x_i·Fy_i − y_i·Fx_i) = 1,00·F).
"""
import copy
import json
import math
import sys
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct
from estructo.modelo import elementos as el
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs.ldf import ler_ldf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

TF = 9.80665
CENTROS = {"P1": (0.0, 0.0), "P2": (4.0, 0.0), "P3": (4.0, 2.5), "P4": (0.0, 2.5)}


def _caso(L=4.0, integrado=True, pilares=True):
    ed = Edificio("Subsolo", "Residencial", pavimentos=[Pavimento("Fundação", -7.0, 1.0, "Fundação"),
                                                        Pavimento("Subsolo 01", -3.0, 4.0, "Subsolo"),
                                                        Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    proj = Projeto(edificios=[ed])
    for pav in ed.pavimentos[1:]:
        eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
                 "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
        for nome, pts in eixos.items():
            pav.vigas.append(el.Viga(nome, id=f"{nome}-{pav.nome}", b=0.20, h=0.50, pontos=pts))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    fund, topo = ed.pavimentos[0], ed.pavimentos[2]
    if pilares:
        for nome, (x, y) in CENTROS.items():
            p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=topo.id)
            el.sincronizar_lances(ed, p)
            for lc in p.lances:
                lc.b, lc.h = 0.20, 0.20
            ed.pilares.append(p)
    c = ct.CortinaEstacas(nome="CE1", id="CE1", pontos=[(0.0, -0.5), (L, -0.5)], lado_contido="Direito",
                          tipologia="Justaposta", diametro=0.60, espacamento=0.60, altura_escavacao=6.0, gama=18.0,
                          phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0, metodo="Rankine", integrado=integrado,
                          largura_viga=0.80)
    topo.cortinas.append(c)
    return proj, ed, c


def _F(proj, ed, c, L):
    """{nome da planta: F (kN)} pela própria cortina isolada (o oráculo do P.6h7b)."""
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    fase = [f for f in r.trechos[0].analise["resumo"]["fases"] if f.get("final")][-1]
    nomes = {0.0: "Térreo", -3.0: "Subsolo 01"}
    return {nomes[round(0.0 - x["cota"], 6)]: x["Rk_m"] * L for x in fase["reacoes"] if x.get("tipo") == "laje"}


def _pacote(proj, ed):
    return json.loads(json.dumps(ida.pacote(ed, proj)))


def _planta(pac, nome):
    return next(p for p in pac["plantas"] if p["nome"] == nome)


# ------------------------------------------------------------------------------------------------------------- ida

def test_reacao_simetrica_reparte_igual_pelos_quatro_pilares():
    proj, ed, c = _caso()
    F = _F(proj, ed, c, 4.0)
    assert sorted(F) == ["Subsolo 01", "Térreo"]
    pac = _pacote(proj, ed)
    for planta, f in F.items():
        (r,) = _planta(pac, planta)["reacoes_cortina"]
        assert r["cortina"] == "CE1"
        assert (r["fx"], r["fy"]) == (pytest.approx(0.0, abs=1e-6), pytest.approx(f / TF, rel=1e-5))
        assert r["ponto"] == pytest.approx([200.0, 0.0], abs=1e-3)       # na linha de ação x = 2,00 m
        por = {q["pilar"]: q for q in r["cargas"]}
        assert sorted(por) == ["P1", "P2", "P3", "P4"]
        for nome, (x, y) in CENTROS.items():
            assert por[nome]["ponto"] == pytest.approx([x * 100, y * 100])
            assert por[nome]["fx"] == pytest.approx(0.0, abs=1e-6)
            assert por[nome]["fy"] == pytest.approx(f / 4 / TF, rel=1e-5)
    assert any("reação das lajes" in a and "caso EMPU" in a for a in pac["avisos"])


def test_reacao_fora_do_centro_conserva_forca_e_momento():
    proj, ed, c = _caso(L=2.0)
    F = _F(proj, ed, c, 2.0)
    pac = _pacote(proj, ed)
    for planta, f in F.items():
        (r,) = _planta(pac, planta)["reacoes_cortina"]
        cargas = r["cargas"]
        fx = sum(q["fx"] for q in cargas)
        fy = sum(q["fy"] for q in cargas)
        m = sum(q["ponto"][0] / 100 * q["fy"] - q["ponto"][1] / 100 * q["fx"] for q in cargas)
        assert fx == pytest.approx(0.0, abs=1e-5)
        assert fy == pytest.approx(f / TF, rel=1e-5)
        assert m == pytest.approx(1.0 * f / TF, rel=1e-5)
        # a fórmula à mão do cabeçalho, pilar P2 (4; 0): Mc = −F, Fx = F·(0 − 1,25)/22,25, Fy = F/4 − F·2/22,25
        p2 = next(q for q in cargas if q["pilar"] == "P2")
        assert p2["fx"] == pytest.approx(f * (-1.25) / 22.25 / TF, rel=1e-5)
        assert p2["fy"] == pytest.approx((f / 4 - f * 2.0 / 22.25) / TF, rel=1e-5)


def test_cortina_isolada_nao_leva_reacao_nem_liga_o_empu():
    proj, ed, _c = _caso(integrado=False)
    pac = _pacote(proj, ed)
    assert not any(p.get("reacoes_cortina") for p in pac["plantas"])
    ops, _ = mt.plano(pac)
    assert not any(op[0] == "caso_empuxo" for op in ops)


def test_sem_pilares_a_reacao_vai_inteira_na_linha_de_acao():
    proj, ed, c = _caso(pilares=False)
    F = _F(proj, ed, c, 4.0)
    pac = _pacote(proj, ed)
    (r,) = _planta(pac, "Térreo")["reacoes_cortina"]
    (q,) = r["cargas"]
    # linha de ação x = 2,00; o ponto dela mais perto do meio da cortina (2,00; −0,50)
    assert q["ponto"] == pytest.approx([200.0, -50.0], abs=1e-3)
    assert q["fy"] == pytest.approx(F["Térreo"] / TF, rel=1e-5)
    assert any("menos de dois pilares" in a for a in pac["avisos"])


# ------------------------------------------------------------------------------------------------------- montagem

def test_montagem_lanca_concentradas_so_com_fx_fy_no_caso_empu():
    proj, ed, c = _caso()
    from estructo.modelo.casos_carga import CasoCarga
    ed.casos_carga.append(CasoCarga("Paredes", "Permanente"))
    F = _F(proj, ed, c, 4.0)
    pac = _pacote(proj, ed)
    ops, _ = mt.plano(pac)
    assert ("caso_empuxo", 5) in ops                       # só cortina, sem muro: o EMPU liga (D-1176)
    assert ("caso", 6, "Paredes", False, None) in [op[:5] for op in ops if op[0] == "caso"]
    conc = [op for op in ops if op[0] == "carga_concentrada" and op[1] == "Térreo"]
    assert len(conc) == 4
    for op in conc:
        assert (op[3], op[4]) == (0.0, 0.0)                # sem FZ
        (adic,) = op[5]                                    # FX = 0 não vai
        assert adic[:2] == ("FY", 5) and adic[2] == pytest.approx(F["Térreo"] / 4 / TF, rel=1e-5) and adic[3] == 0.0
    assert {op[2] for op in conc} == {(0.0, 0.0), (400.0, 0.0), (400.0, 250.0), (0.0, 250.0)}


class _Carga:
    def __init__(self):
        self.main, self.live = {}, {}

    def SetAlpha(self, k, v):
        pass

    def SetMainLoad(self, k, v):
        self.main[k] = v

    def SetLiveLoad(self, k, v):
        self.live[k] = v


def test_montador_grava_fy_no_caso_empu_e_zera_o_fz():
    """A carga atual da planta recebe FY = valor no caso 5 e zero nos outros casos e componentes."""
    cargas = {}

    class _Dados:
        def GetLoad(self, t):
            return cargas.setdefault(t, _Carga())

    class _Atual:
        floorLoadData = _Dados()

    class _Piso:
        current = _Atual()

    class _M:
        TPLOAD_FORCFX, TPLOAD_FORCFY, TPLOAD_FORCFZ, TPLOAD_FORCMX, TPLOAD_FORCMY = 1, 2, 3, 4, 5

    m = mt.Montador.__new__(mt.Montador)
    m.M, m.casos_grelha = _M, (1, 5)
    m._carga(_Piso(), _M.TPLOAD_FORCFZ, 0.0, 0.0, (("FY", 5, 0.75, 0.0),), componentes=tuple(m.COMPONENTES))
    assert cargas[2].main == {1: 0.0, 5: 0.75}
    assert cargas[3].main == {1: 0.0, 5: 0.0} and cargas[1].main == {1: 0.0, 5: 0.0}


# ----------------------------------------------------------------------------------------- pilar «Simula cortina»

class _Det:
    isCurtain = 0
    columnExposure = 0


class _Col:
    def __init__(self):
        self.columnDetailing = _Det()


def test_pilar_simula_cortina_vai_na_ida_e_o_montador_grava():
    proj, ed, _c = _caso(integrado=False)
    p1 = ed.pilares[0]
    p1.simula_cortina, p1.ambiente = True, "Solo"
    pac = _pacote(proj, ed)
    pp = next(p for p in pac["pilares"] if p["nome"] == "P1")
    assert pp["cortina"] is True and pp["solo"] is True
    assert "cortina" not in next(p for p in pac["pilares"] if p["nome"] == "P2")
    ops, _ = mt.plano(pac)
    assert ("pilar_cortina", "P1", True, False) in ops
    k = max(i for i, op in enumerate(ops) if op[0] == "pilar" and op[2] == "P1")
    assert ops.index(("pilar_cortina", "P1", True, False)) > k
    _ops, avisos = mt.plano(pac)
    assert any("P1: pilar em contato com o solo" in a for a in avisos)
    col, log = _Col(), []
    m = mt.Montador.__new__(mt.Montador)
    m.log = log.append
    m._pilar_cortina(col, ("pilar_cortina", "P1", True, False))
    assert col.columnDetailing.isCurtain == 1


LDF_PILAR = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  V1 EIXO 1P1 2P2
  P1 1 NAS CORTINA EMCONTSOL
  P2 2 NAS
FIM
DIMENSOES
  V1 S1 20.0/50.0
  P1 R 20.000/20.000 BASE 10.000000,10.000000
  P2 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""


def test_ldf_com_pilar_cortina_importa_e_volta_na_ida():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    cima = LDF_PILAR.replace("1 NAS CORTINA", "1 MOR CORTINA").replace("P2 2 NAS", "P2 2 MOR")
    e, _ = edificio_de_ldf("T", [PlantaTQS("Baixo", "Outro", 0.0, 3.0, ler_ldf(LDF_PILAR, TF)),
                                 PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(cima, TF))], 30.0)
    p1, p2 = sorted(e.pilares, key=lambda p: p.nome)
    assert p1.simula_cortina and p1.ambiente == "Solo"
    assert not p2.simula_cortina and p2.ambiente == "Normal"
    pp = next(p for p in ida.pacote(e)["pilares"] if p["nome"] == "P1")
    assert pp["cortina"] and pp["solo"]


def test_pilar_simula_cortina_volta_pela_fusao():
    """O TQS marcou o P2 como «Simula cortina» (base e original não): o original muda. O contato com o solo do pilar
    não existe na API do TQS (rodada EST-PB7BQ): fica o do Estructo."""
    proj, ed, _c = _caso(integrado=False)
    base = _pacote(proj, ed)
    tqs = copy.deepcopy(base)
    p2 = next(p for p in tqs["pilares"] if p["nome"] == "P2")
    p2["cortina"], p2["solo"] = True, True
    at = ao.planejar(ed, base, tqs, ed)
    (depois,) = [x.depois for x in at.diferenca.alterados if getattr(x.depois, "nome", "") == "P2"]
    assert depois.simula_cortina is True and depois.ambiente == "Normal"
    assert any("simula cortina" in str(linha) for linha in at.linhas)


def test_pilar_no_solo_que_volta_sem_a_marca_fica_no_solo():
    """Rodada EST-PB7BQ: o P15 «Solo» voltou do TQS sem o contato com o solo (a API não o tem): nada muda."""
    proj, ed, _c = _caso(integrado=False)
    ed.pilares[0].simula_cortina, ed.pilares[0].ambiente = True, "Solo"
    base = _pacote(proj, ed)
    tqs = copy.deepcopy(base)
    next(p for p in tqs["pilares"] if p["nome"] == "P1").pop("solo")
    assert ao.planejar(ed, base, tqs, ed).vazia


def test_volta_sem_mudanca_com_pilar_cortina_e_reacoes_fica_vazia():
    """As cargas de reação são do Estructo (a cortina não volta do TQS) e o pilar não mudou: nada a atualizar."""
    proj, ed, _c = _caso()
    ed.pilares[0].simula_cortina = True
    base = _pacote(proj, ed)
    at = ao.planejar(ed, base, copy.deepcopy(base), ed)
    assert at.vazia, at.linhas


def test_criterio_de_diafragma_nao_muda_a_ida():
    """Com o diafragma mestre-escravo no Estructo a ida é a mesma (o TQS tem o diafragma dele): força e momento."""
    proj, ed, c = _caso(L=2.0)
    proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    F = _F(proj, ed, c, 2.0)
    (r,) = _planta(_pacote(proj, ed), "Térreo")["reacoes_cortina"]
    assert sum(q["fy"] for q in r["cargas"]) == pytest.approx(F["Térreo"] / TF, rel=1e-5)


def test_ldf_le_fx_fy_mx_my_da_concentrada_e_da_carga_no_pilar():
    """Rodada EST-PB7B: o TQS V26 grava `L1 CON 23 1.00 FOR 0.20; 0.30; 0.50; 0.40;` e, no pilar, `P15 0.00 FX 0.00 FY
    4.22 MX 0.00 MY 0.00` (tf, tf·m). O valor é o FZ; as outras vão em `horizontais` (FX, FY, MX, MY), × 9,80665."""
    from estructo.tqs.ldf import _componentes
    assert _componentes("1.00 FOR 0.20; 0.30; 0.50; 0.40;") == ("1.00 ", (0.20, 0.30, 0.50, 0.40))
    assert _componentes("1.00 FOR 0.; 0.; 0.50; 0.;")[1] == (0.0, 0.0, 0.50, 0.0)
    assert _componentes("0.00 FX 0.00 FY 4.22 MX 0.00 MY 0.00") == ("0.00 ", (0.0, 4.22, 0.0, 0.0))
    texto = LDF_PILAR + """CARGAS CASO 3
  V1 CON 1 1.00 FOR 0.20; 0.30; 0.50; 0.40;
  P2 0.00 FX 0.00 FY 4.22 MX 0.00 MY 0.00
FIM
"""
    planta = ler_ldf(texto, TF)
    con, pil = planta.cargas
    assert (con.tipo, con.valor) == ("CON", pytest.approx(1.00 * TF))
    assert con.horizontais == pytest.approx((0.20 * TF, 0.30 * TF, 0.50 * TF, 0.40 * TF))
    assert (pil.tipo, pil.valor) == ("PIL", 0.0) and pil.horizontais == pytest.approx((0.0, 4.22 * TF, 0.0, 0.0))
    assert not any("não lida" in a for a in planta.avisos)


def test_viga_que_termina_na_viga_de_coroamento_apoia_nela():
    """Rodada EST-PB7B (variantes P e C): a V9 que termina na viga de coroamento da CE1 ficou com o nó solto e o FXEXTME
    parou. A viga de coroamento entra nos cruzamentos: encontro em T, a CE1 recebe a viga que termina nela."""
    proj, ed, _c = _caso(integrado=False)
    topo = ed.pavimentos[2]
    topo.vigas.append(el.Viga("V9", id="V9", b=0.20, h=0.50, pontos=[(2.0, 2.5), (2.0, -0.5)]))
    ops, _ = mt.plano(_pacote(proj, ed))
    assert ("cruzamento", "Térreo", (200.0, -50.0), "CE1", "V9") in ops


def test_laje_cruzada_por_viga_que_termina_na_cortina_sai_dividida():
    """Rodada EST-PB7B: a V9 (x = 2,00) cruza a L1 do quadro de (0; −0,5) a (4; 2,5) e termina na viga de coroamento da
    CE1 (y = −0,5), sem viga do Estructo nessa borda. O TQS fecha os painéis pela viga de coroamento e divide a laje;
    a ida divide igual: duas lajes de 2,00 × 3,00 m."""
    proj, ed, _c = _caso(integrado=False)
    topo = ed.pavimentos[2]
    topo.lajes = [el.Laje("L1", contorno=[(0.0, -0.5), (4.0, -0.5), (4.0, 2.5), (0.0, 2.5)], espessura=0.12)]
    topo.vigas = [v for v in topo.vigas if v.nome != "V1"]
    for v in topo.vigas:
        if v.nome in ("V3", "V4"):                      # as laterais chegam à linha da cortina
            v.pontos = [(v.pontos[0][0], -0.5), v.pontos[1]]
    topo.vigas.append(el.Viga("V9", id="V9", b=0.20, h=0.50, pontos=[(2.0, 2.5), (2.0, -0.5)]))
    lajes = _planta(_pacote(proj, ed), "Térreo")["lajes"]
    from estructo.geometria import poligonos as pg
    assert sorted(abs(pg.area([tuple(q) for q in lj["contorno"]])) for lj in lajes) == pytest.approx([60000.0, 60000.0])
    assert {v["nome"] for v in _planta(_pacote(proj, ed), "Térreo")["vigas"]} == {"V2", "V3", "V4", "V9"}
