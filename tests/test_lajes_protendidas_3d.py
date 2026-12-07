"""LP.8: cabos das lajes protendidas em 3D (vista espacial) e no IFC. Oráculos à mão sobre o edifício-exemplo (lajes de
10 cm com o topo na cota 0 do Térreo): a altura do cabo pela interpolação linear das alturas gravadas, as cordoalhas
abertas a 8 cm nas placas e encostadas a 15 mm (a capa) no feixe, a ponta de 90 cm na ativa, a cunha da passiva a
2,2 cm da face, a tabela 7.2 da NBR 6118 (laje protendida, CAA II: 30 mm) e as contas do IfcTendon (P0 ÷ Ap)."""
from __future__ import annotations

import math

import pytest

from estructo.lajes import cabos_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl

ALTURAS = [(0.0, 5.0), (0.5, 4.0), (1.0, 5.0)]          # cm acima do fundo: 5 → 4 → 5


def _edificio(n_cordoalhas=2, alturas=ALTURAS, forca=300.0):
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    y = round((min(ys) + max(ys)) / 2, 3)
    x0, x1 = min(xs) + 0.5, max(xs) - 0.5                 # o cabo inteiro dentro da laje L1
    c = pl.CaboLaje(nome="Cabo 5", numero=5, indice=1, rpu_id="r5", pontos=[(x0, y), (x1, y)],
                    cordoalhas=n_cordoalhas, bitola=12.7, forca_p0=forca, ancoragem_inicio="Ativa",
                    ancoragem_fim="Passiva", alturas=list(alturas))
    cm.aplicar(ed, cm.criar(ed, c, pav.id))
    return proj, ed, pav, c


def test_altura_e_abertura_das_cordoalhas():
    """Topo da laje 0, espessura 10 cm → fundo −0,10 m. A 0,70 m do início (cabo de 3,50 m, fração 0,2) a altura é
    5 + (4 − 5)·0,4 = 4,6 cm → z = −0,054; no meio, 4 cm → −0,06; na placa, 5 cm → −0,05. Feixe de 2: na placa (s = 0)
    as cordoalhas ficam a ±4 cm do eixo; no meio, a ±7,5 mm."""
    _proj, ed, pav, c = _edificio()
    res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA)
    assert res.avisos == [] and len(res.cordoalhas) == 2
    L = pl.comprimento_do_cabo(c)
    x0, y = c.pontos[0]
    for cord, lado in zip(res.cordoalhas, (-1, 1)):
        por_x = {round(p[0] - x0, 4): p for p in cord.pontos}
        assert L == pytest.approx(3.5) and por_x[0.7][2] == pytest.approx(-0.054, abs=1e-6)
        assert por_x[round(L / 2, 4)][2] == pytest.approx(-0.06, abs=1e-6)
        assert por_x[round(L / 2, 4)][1] - y == pytest.approx(lado * 0.0075, abs=1e-6)
        assert cord.pontos[0][1] - y == pytest.approx(lado * 0.04, abs=1e-6)       # na placa ativa (início)
        assert cord.pontos[0][2] == pytest.approx(-0.05, abs=1e-6)                # 5 cm acima do fundo −0,10
    # peso da abertura: 1 até 65 cm, 0 depois de 65 + 50 cm, a meio da transição 0,5 (curva suave simétrica)
    assert c3.peso_aberto(0.30, L, True, False) == 1.0 and c3.peso_aberto(1.20, L, True, False) == 0.0
    assert c3.peso_aberto(0.90, L, True, False) == pytest.approx(0.5)
    assert c3.peso_aberto(L - 0.30, L, False, True) == 1.0 and c3.peso_aberto(L - 0.30, L, True, False) == 0.0


def test_ponta_de_90_cm_na_ativa_e_cunha_na_passiva():
    """Ativa no início: a ponta para o macaco vai 0,90 m para fora, na horizontal, na altura da placa; a passiva no fim
    acaba na cunha, 2,2 cm para dentro da face. Uma placa por cordoalha em cada ponta (2 × 2), em pé, com u para
    dentro e A × B = U."""
    _proj, ed, pav, c = _edificio()
    res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA, ponta=0.90)
    (x0, y), (x1, _y) = c.pontos
    assert len(res.pontas) == 2
    for _id, (fora, face) in res.pontas:
        assert face[0] == pytest.approx(x0) and fora[0] == pytest.approx(x0 - 0.90)
        assert fora[2] == face[2] == pytest.approx(-0.05, abs=1e-6)
    for cord in res.cordoalhas:
        assert cord.pontos[-1][0] == pytest.approx(x1 - 0.022) and cord.pontos[0][0] == pytest.approx(x0)
    assert sorted((a.ponta, a.tipo) for a in res.ancoragens) == [("fim", "P")] * 2 + [("inicio", "A")] * 2
    ini = next(a for a in res.ancoragens if a.ponta == "inicio")
    fim = next(a for a in res.ancoragens if a.ponta == "fim")
    assert ini.direcao == pytest.approx((1.0, 0.0)) and fim.direcao == pytest.approx((-1.0, 0.0))
    A, B, U = c3.base_em_pe(fim.direcao)
    assert tuple(A) == (0.0, 0.0, 1.0) and tuple(U) == pytest.approx((-1.0, 0.0, 0.0))
    import numpy as np
    assert tuple(np.cross(A, B)) == pytest.approx(tuple(U))
    sem_ponta = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA, ponta=0.0)
    assert sem_ponta.pontas == []


def test_multiplicador_estica_as_alturas_a_partir_do_topo():
    """Vista espacial com o multiplicador 10 (o padrão do TQS): z' = topo − 10·(topo − z). A 0,70 m, z = −0,054 →
    −0,54; o fundo da laje −0,10 → −1,00; na placa −0,05 → −0,50."""
    _proj, ed, pav, c = _edificio()
    res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA, multiplicador=10.0)
    L = pl.comprimento_do_cabo(c)
    x0 = c.pontos[0][0]
    p = next(q for q in res.cordoalhas[0].pontos if abs(q[0] - x0 - 0.7) < 1e-6)
    assert L == pytest.approx(3.5) and p[2] == pytest.approx(-0.54, abs=1e-6)
    assert res.cordoalhas[0].pontos[0][2] == pytest.approx(-0.50, abs=1e-6)
    laje = next(q for q in res.concreto if q.tipo == "Laje" and q.elemento_id == pav.lajes[0].id)
    assert laje.z1 == pytest.approx(0.0) and laje.z0 == pytest.approx(-1.0)


def test_cabo_sem_perfil_vai_para_o_aviso():
    _proj, ed, pav, c = _edificio(alturas=[])
    res = c3.cabos_3d(ed, pav, ocorrencia=None)
    assert res.cordoalhas == [] and res.avisos == ["F5.1: sem perfil gravado (gere os cabos pela elevação da RPU)"]


def test_cobrimento_da_laje_protendida():
    """NBR 6118:2023, tabela 7.2, laje de concreto protendido: CAA I 25, II 30, III 40, IV 50 mm."""
    _proj, ed, _pav, _c = _edificio()
    for caa, mm in (("I", 25), ("II", 30), ("III", 40), ("IV", 50)):
        ed.caa, ed.caa_nota_a, ed.caa_nota_b = caa, False, False
        assert c3.cobrimento_dos_cabos(ed) == pytest.approx(mm / 1000.0)


def test_colocacao_para_a_janela_3d_e_as_colisoes():
    """Cordoalhas do mesmo cabo encostadas (contato esperado); concreto da ocorrência com o cobrimento; ancoragens (uma
    malha por material) e pontas como peças de vista. Com o cabo a 4 cm do fundo no meio, o aço fica a 4 − 0,635 =
    3,37 cm da face: passa nos 30 mm; baixando o perfil para 3 cm, fica a 2,37 cm e o C3 acusa."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.colisao import colocacao as co
    from estructo.colisao import propostas as pr
    _proj, ed, pav, _c = _edificio()
    res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA)
    barras, hosp, contatos, pecas = co.barras_cabos_laje(res, nomes_dos_elementos(ed), 0.030)
    assert [b.id for b in barras] == ["F5.1 C1", "F5.1 C2"] and contatos == {frozenset(("F5.1 C1", "F5.1 C2"))}
    assert all(b.uso == b.papel == "cordoalha" and b.envolvente == 15.0 for b in barras)
    assert all(h.cobrimento == 0.030 for h in hosp) and any(h.id == "L1" for h in hosp)
    assert {p.elemento_id for p in pecas} == {"ancoragens", "pontas"}
    assert [i for i, _p in pr.SessaoColisao(barras, hosp, tuple(contatos)).pendentes() if i.classe == "C3"] == []
    _proj, ed, pav, _c = _edificio(alturas=[(0.0, 5.0), (0.5, 3.0), (1.0, 5.0)])
    res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA)
    barras, hosp, contatos, _pecas = co.barras_cabos_laje(res, nomes_dos_elementos(ed), 0.030)
    c3s = [i for i, _p in pr.SessaoColisao(barras, hosp, tuple(contatos)).pendentes() if i.classe == "C3"]
    assert c3s and all("23.7 mm < 30 mm" in i.mensagem for i in c3s)


def test_ifc_com_tendoes_e_ancoragens():
    """IFC com armaduras: uma IfcTendon por cordoalha (STRAND, Ø 12,7 mm, Ap 98,7 mm², P0 = 300/2 = 150 kN =
    150 000 N, PreStress = 150 000 / 98,7e-6 = 1,5198e9 Pa, μ 0,08, acomodação 10 mm) e uma IfcTendonAnchor por placa
    (TENSIONING_END na ativa, FIXED_END na passiva), no andar do Térreo."""
    import ifcopenshell
    import ifcopenshell.geom
    import numpy as np

    from estructo.bim.exportar_ifc import exportar_edificio
    proj, ed, pav, c = _edificio()
    import tempfile
    from pathlib import Path
    caminho = Path(tempfile.mkdtemp()) / "lp8.ifc"
    exportar_edificio(ed, caminho, proj, armaduras=True)
    f = ifcopenshell.open(str(caminho))
    ts, ans = f.by_type("IfcTendon"), f.by_type("IfcTendonAnchor")
    assert len(ts) == 2 and len(ans) == 4
    t = ts[0]
    assert (t.PredefinedType, t.SteelGrade) == ("STRAND", "CP 190 RB")
    assert t.NominalDiameter == pytest.approx(0.0127) and t.CrossSectionArea == pytest.approx(98.7e-6)
    assert t.TensionForce == pytest.approx(150_000.0) and t.PreStress == pytest.approx(150_000.0 / 98.7e-6)
    assert t.FrictionCoefficient == pytest.approx(0.08) and t.AnchorageSlip == pytest.approx(0.010)
    assert t.ContainedInStructure[0].RelatingStructure.Name == pav.nome
    assert sorted(a.PredefinedType for a in ans) == ["FIXED_END"] * 2 + ["TENSIONING_END"] * 2
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    v = np.array(ifcopenshell.geom.create_shape(s, t).geometry.verts).reshape(-1, 3)
    (x0, _y), (x1, _y1) = c.pontos
    assert v[:, 0].min() == pytest.approx(x0, abs=0.01) and v[:, 0].max() == pytest.approx(x1 - 0.022, abs=0.01)
    assert v[:, 2].min() == pytest.approx(-0.06 - 0.0075, abs=1e-3)               # meio: 4 cm, capa de 15 mm
    sem = Path(tempfile.mkdtemp()) / "sem.ifc"
    exportar_edificio(ed, sem, proj, armaduras=False)
    assert not ifcopenshell.open(str(sem)).by_type("IfcTendon")
