"""IFC.2: escadas, rampas e contenções do IFC. Os arquivos são sintéticos e os oráculos são as medidas com que eles foram desenhados; na ida e
volta, o oráculo é o edifício-exemplo que foi exportado."""
from __future__ import annotations

import itertools
import math
from pathlib import Path

import ifc_estrutura_sintetico as se
import pytest
from shapely.geometry import LineString, Point, Polygon

from estructo.analitico import escadas as ae
from estructo.analitico import rampas as ra
from estructo.bim import edificio_ifc as ei
from estructo.bim import edificio_ifc_geometria as gm
from estructo.modelo import Obra, Projeto, arquivo, validar
from estructo.modelo import escadas as esc
from estructo.modelo import muros as mu

E, P, H = 3.0 / 18, 0.28, 0.12                 # 18 espelhos em 3,00 m, 2e + p = 61 cm


def _erros(e):
    return [x.mensagem for x in validar(Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])) if x.severidade == "erro" or "scada" in x.mensagem]


def _quadro(a, x1=6.0, y1=4.0, piso=3.0, laje=None):
    """Quatro pilares 20 × 20 e quatro vigas 20 × 40 em volta de (0, 0)–(x1, y1), do nível 0 ao piso."""
    a.andar("Térreo", 0.0)
    a.andar("Piso", piso)
    for k, (x, y) in enumerate(((0, 0), (x1, 0), (0, y1), (x1, y1)), 1):
        a.pilar(f"P{k}", x, y, 0.2, 0.2, 0.0, piso, andar="Piso")
    for k, (p, q) in enumerate((((0.1, 0), (x1 - 0.1, 0)), ((0.1, y1), (x1 - 0.1, y1)), ((0, 0.1), (0, y1 - 0.1)), ((x1, 0.1), (x1, y1 - 0.1))), 1):
        a.viga(f"V{k}", p, q, 0.2, 0.4, piso, andar="Piso")
    if laje:
        a.placa("L1", laje, piso, 0.12, andar="Piso")


def _montar(a, tmp_path, nome="e"):
    return ei.importar(a.gravar(tmp_path / f"{nome}.ifc"), nome)


def _em_u(a, conjunto=True, patamar="IfcSlab", vigas=True):
    """De 0 a 3,00: nove espelhos para +x, patamar de 1,20 em 1,50 e nove de volta, até a viga V3 (eixo em x = 0, face em 0,10). Os lances têm
    1,20 de largura, com 10 cm entre eles; a viga do patamar tem 15 × 30, no eixo x = 0,10 + 8·0,28 + 1,20 + 0,075."""
    x0, meio = 0.10, 0.10 + 8 * P
    um = a.lance("Lance 1", (x0, 1.0), (1, 0), 9, E, P, H, 1.2, 0.0, andar="" if conjunto else "Piso")
    dois = a.lance("Lance 2", (meio, 2.3), (-1, 0), 9, E, P, H, 1.2, 1.5, andar="" if conjunto else "Piso")
    pat = a.placa("Patamar", se.caixa(meio, 0.4, meio + 1.2, 2.9), 1.5, 0.14, classe=patamar, andar="" if conjunto else "Piso")
    if conjunto:
        a.juntar("IfcStair", "E1", [um, dois, pat])
    if vigas:
        for y in (0.0, 4.0):
            a.pilar(f"PE{y:.0f}", meio + 1.275, y, 0.15, 0.2, 0.0, 1.5, andar="Piso")
        a.viga("VE1", (meio + 1.275, 0.1), (meio + 1.275, 3.9), 0.15, 0.30, 1.5, andar="Piso")


# --- escadas -------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("conjunto", [True, False])
def test_escada_em_u_com_patamar(tmp_path, conjunto):
    a = se.Arquivo()
    _quadro(a)
    _em_u(a, conjunto)
    r = _montar(a, tmp_path)
    e = r.edificio
    assert [p.cota for p in e.pavimentos] == [0.0, 3.0]                    # o patamar e a viga dele não fazem pavimento
    piso = e.pavimentos[1]
    um, dois = piso.escadas
    for x in (um, dois):
        assert (x.tipo, x.largura, esc.numero_de_espelhos(x)) == ("Lisa", 1.2, 9)
        assert (x.espelho, x.piso, x.espessura) == (pytest.approx(E, abs=1e-5), pytest.approx(P, abs=1e-4), pytest.approx(H, abs=1e-3))
    meio = 0.10 + 8 * P
    assert um.pontos == [(0.10, 1.0), pytest.approx((meio, 1.0))] and dois.pontos == [pytest.approx((meio, 2.3)), pytest.approx((0.10, 2.3))]
    assert (um.desnivel_inicio, um.desnivel_fim, dois.desnivel_inicio, dois.desnivel_fim) == (3.0, 1.5, 1.5, 0.0)
    (pat,) = [x for x in piso.lajes if x.patamar]
    (nivel,) = piso.niveis_auxiliares
    assert (pat.nivel_auxiliar, nivel.desnivel, pat.espessura, pat.rebaixo) == (nivel.numero, 1.5, 0.14, 0.0)
    assert Polygon(pat.contorno).symmetric_difference(Polygon(se.caixa(meio, 0.4, meio + 1.275, 2.9))).area < 1e-3          # até o eixo da viga
    (ve,) = [v for v in piso.vigas if v.nivel_auxiliar]
    assert (ve.nome, ve.b, ve.h, ve.dfs) == ("VE1", 0.15, 0.30, 0.0) and [p[1] for p in ve.pontos] == [pytest.approx(0.0), pytest.approx(4.0)]
    v3 = next(v for v in piso.vigas if v.nome == "V3")
    assert [(x.elemento_id, x.tipo, x.extremo) for x in dois.apoios] == [(v3.id, "Viga", "Fim")] and not um.apoios
    assert r.relatorio.criados[("Escada", "concreto")] == 2 and not r.relatorio.fora and not r.relatorio.diferentes
    assert not _erros(e)


def test_as_cargas_da_escada_chegam_a_grelha(tmp_path):
    """As quatro pontas dos lances caem numa grelha: as do meio na do patamar, a de cima na do piso; a do pé, no térreo, vai ao chão."""
    a = se.Arquivo()
    _quadro(a)
    _em_u(a)
    e = _montar(a, tmp_path).edificio
    onde = {(x.nome, x.ponta): x.grelha for x in ae.pontas(e, pelos_patamares=False)}
    piso = e.pavimentos[1]
    n1, n2 = (x.nome for x in piso.escadas)
    assert onde[(n1, "topo")] == onde[(n2, "pé")] == (piso.id, 1, 1) and onde[(n2, "topo")] == (piso.id, 1, 0)


def test_patamar_solto_sem_vigas_liga_os_dois_lances(tmp_path):
    """D-3006: sem viga no patamar, a análise lê os dois lances e o patamar como uma escada em U; para isso as pontas têm de encostar."""
    a = se.Arquivo()
    _quadro(a)
    _em_u(a, vigas=False)
    e = _montar(a, tmp_path).edificio
    piso = e.pavimentos[1]
    (pat,) = [x for x in piso.lajes if x.patamar]
    assert pat.id in ae.patamares_soltos(e, piso.id)
    assert all(x.conjunto is not None for x in ae.pontas(e) if x.fator and x.ponta in ("pé", "topo") and not x.patamares and x.especial)
    assert any(x.conjunto is not None for x in ae.pontas(e))


def test_escada_num_corpo_so_com_patamar(tmp_path):
    """A escada reta com patamar no meio, num IfcStair só: 5 espelhos, patamar de 1,12 e 5 espelhos. O corpo tem a laje do patamar com 12 cm."""
    hv = H * math.hypot(1, E / P)
    k = 4 * P
    dobra = 5 * P + (hv - H) * P / E                                   # onde o fundo do lance de baixo encontra o do patamar
    pts = [(0, -hv), (dobra, 5 * E - H), (k + 1.12, 5 * E - H), (k + 1.12, 5 * E - hv), (2 * k + 1.12, 9 * E - hv)]
    for j in range(4, 0, -1):
        pts += [(k + 1.12 + j * P, (5 + j) * E), (k + 1.12 + (j - 1) * P, (5 + j) * E)]
    pts += [(k + 1.12, 5 * E), (k, 5 * E)]
    for j in range(4, 0, -1):
        pts += [(j * P, j * E), ((j - 1) * P, j * E)]
    a = se.Arquivo()
    _quadro(a, piso=10 * E)
    a.lance("E7", (6.0 - 0.10 - 2 * k - 1.12, 2.0), (1, 0), 0, E, P, H, 1.0, 0.0, classe="IfcStair", perfil=pts, andar="Piso")
    r = _montar(a, tmp_path)
    piso = r.edificio.pavimentos[1]
    assert [(esc.numero_de_espelhos(x), x.espessura) for x in piso.escadas] == [(5, pytest.approx(H, abs=1e-3))] * 2
    (pat,) = [x for x in piso.lajes if x.patamar]
    assert Polygon(pat.contorno).area == pytest.approx(1.12 * 1.0, abs=2e-3) and pat.espessura == pytest.approx(H, abs=1e-3)
    assert piso.escadas[1].apoios[0].extremo == "Fim" and not _erros(r.edificio)
    assert not any("volume" in t for t in r.relatorio.diferentes)


def test_degrau_rente_a_chegada_vira_faixa_de_laje(tmp_path):
    """D-4596: o arquivo desenha o degrau da cota do piso; o lance fica com os mesmos 18 espelhos e o degrau vai até o eixo da viga."""
    a = se.Arquivo()
    _quadro(a, x1=8.0)
    a.lance("E1", (7.9 - 18 * P, 2.0), (1, 0), 18, E, P, H, 1.2, 0.0, rente=True, andar="Piso")
    r = _montar(a, tmp_path)
    piso = r.edificio.pavimentos[1]
    (x,) = piso.escadas
    assert esc.numero_de_espelhos(x) == 18 and (x.desnivel_inicio, x.desnivel_fim) == (3.0, 0.0) and x.pontos[1][0] == pytest.approx(7.9 - P)
    (faixa,) = [q for q in piso.lajes if q.patamar]
    assert not faixa.nivel_auxiliar and Polygon(faixa.contorno).symmetric_difference(Polygon(se.caixa(7.9 - P, 1.4, 8.0, 2.6))).area < 1e-3
    assert any("faixa de laje" in t for t in r.relatorio.diferentes) and not _erros(r.edificio)


def test_revestimento_diferente_no_primeiro_e_no_ultimo_espelho(tmp_path):
    """D-4595: o piso de baixo tem 5 cm de revestimento e os degraus 2: o primeiro espelho de concreto tem e + 3 cm e o último, e − 3 (o piso de
    cima também tem 5)."""
    n, e = 18, 3.0 / 18
    base = se.perfil_do_lance(n, e, P, H)
    pts = [(s, z + 0.03 if z > -0.01 and not (s == 0 and z == 0) else z) for s, z in base]
    a = se.Arquivo()
    _quadro(a, x1=8.0)
    a.lance("E1", (7.9 - 17 * P, 2.0), (1, 0), n, e, P, H, 1.2, 0.0, perfil=pts, andar="Piso")
    (x,) = _montar(a, tmp_path).edificio.pavimentos[1].escadas
    assert (x.desnivel_inicio, x.desnivel_fim) == (3.0, 0.0) and esc.numero_de_espelhos(x) == n
    assert esc.espelhos_de_concreto(x)[0] == pytest.approx(e + 0.03, abs=2e-4) and esc.espelhos_de_concreto(x)[-1] == pytest.approx(e - 0.03, abs=2e-3)


def test_escada_plissada(tmp_path):
    n, t = 10, 0.12
    cima = [q for k in range(1, n) for q in (((k - 1) * P, k * E), (k * P, k * E))]
    baixo = [q for k in range(n - 1, 0, -1) for q in ((k * P + (t if k < n - 1 else 0), k * E - t), ((k - 1) * P + t, k * E - t))]
    pts = [(0, 0), *cima, *baixo, (t, 0)]
    a = se.Arquivo()
    _quadro(a, piso=n * E)
    a.lance("E1", (5.9 - 9 * P, 2.0), (1, 0), n, E, P, t, 1.2, 0.0, perfil=pts, andar="Piso")
    (x,) = _montar(a, tmp_path).edificio.pavimentos[1].escadas
    assert (x.tipo, x.espessura, esc.numero_de_espelhos(x)) == ("Plissada", pytest.approx(t, abs=1e-3), n)


def test_escadas_que_ficam_de_fora_dizem_por_que(tmp_path):
    n = 10
    a = se.Arquivo()
    _quadro(a, piso=n * E)
    degraus = [q for k in range(n - 1, 0, -1) for q in ((k * P, k * E), ((k - 1) * P, k * E))]
    a.lance("Cheia", (1, 1), (1, 0), n, E, P, H, 0.8, 0.0, perfil=[(0, 0), (9 * P, 0), *degraus], andar="Piso")
    partes = [a.placa(f"D{k}", se.caixa(1 + (k - 1) * P, 2.0, 1 + k * P, 2.8), k * E, 0.06, classe="IfcStairFlight", andar="Piso") for k in range(1, 3)]
    assert len(partes) == 2
    leque = []
    for k in range(6):
        t0, t1 = (math.radians(15 * j) for j in (k, k + 1))
        leque.append([(3 + r * math.cos(t), 2 + r * math.sin(t)) for r, t in ((0.5, t0), (1.5, t0), (1.5, t1), (0.5, t1))])
    f = a.f
    corpos = [a.placa("x", q, (k + 1) * E, (k + 1) * E - 0.0, classe="IfcStair", andar="Piso") for k, q in enumerate(leque)]
    corpos[0].Representation.Representations[0].Items = [s for c in corpos for s in c.Representation.Representations[0].Items]
    for k, c in enumerate(corpos):                                # os sólidos ficam todos no primeiro corpo, cada um com a sua altura
        if k:
            for rel in (*c.ContainedInStructure, *c.HasAssociations):
                f.remove(rel)
            f.remove(c)
    corpos[0].Name = "Leque"
    fora = _montar(a, tmp_path).relatorio.fora
    textos = " | ".join(m for _c, m in fora)
    assert "cheia até o chão" in textos and "leque" in textos and "sem os degraus" in textos


@pytest.mark.parametrize("espelhos, pisos, aviso", [
    ([E] * 8 + [E + 0.03, E - 0.03] + [E] * 8, [P] * 17, True),
    ([E] * 18, [0.25] * 9 + [0.33] * 8, True),
    ([E] * 18, [P] * 17, False),
])
def test_degraus_desiguais_entram_com_a_media_e_fecham_o_desnivel(tmp_path, espelhos, pisos, aviso):
    a = se.Arquivo()
    _quadro(a, x1=10.0)
    s, z = [0.0, *itertools.accumulate(pisos)], [0.0, *itertools.accumulate(espelhos)]
    hv = H * math.hypot(1, E / P)
    perfil = [(0, -hv), *((s[j], z[j] - hv) for j in range(1, 18)), *(q for j in range(17, 0, -1) for q in ((s[j], z[j]), (s[j - 1], z[j])))]
    a.lance("E1", (9.9 - s[-1], 2.0), (1, 0), 18, E, P, H, 1.2, 0.0, perfil=perfil, andar="Piso")
    r = _montar(a, tmp_path)
    (x,) = r.edificio.pavimentos[1].escadas
    assert esc.numero_de_espelhos(x) == 18 and x.espelho == pytest.approx(3.0 / 18, abs=1e-5) and x.piso == pytest.approx(s[-1] / 17, abs=1e-4)
    assert (x.desnivel_inicio, x.desnivel_fim) == (3.0, 0.0)
    assert any("desiguais" in t for t in r.relatorio.diferentes) is aviso


def test_conjunto_com_desenho_proprio_nao_dobra_a_escada(tmp_path):
    """O IfcStair repete, no corpo dele, o que as partes já desenham."""
    a = se.Arquivo()
    _quadro(a)
    _em_u(a)
    conjunto = a.f.by_type("IfcStair")[0]
    conjunto.Representation = a.f.by_type("IfcStairFlight")[0].Representation
    conjunto.ObjectPlacement = a.f.by_type("IfcStairFlight")[0].ObjectPlacement
    r = _montar(a, tmp_path)
    assert len(r.edificio.pavimentos[1].escadas) == 2 and any("repetido nas partes" in m for _c, m in r.relatorio.fora)


@pytest.mark.parametrize("parte", ["guarda-corpo", "patamar"])
def test_corpo_do_conjunto_que_as_partes_nao_repetem_entra(tmp_path, parte):
    """Os dois lances no corpo do IfcStair e só o guarda-corpo, ou só o patamar, como parte."""
    a = se.Arquivo()
    _quadro(a)
    meio = 0.10 + 8 * P
    um = a.lance("E1", (0.10, 1.0), (1, 0), 9, E, P, H, 1.2, 0.0, classe="IfcStair", andar="Piso")
    dois = a.lance("x", (0.10 + 0.0, 2.3), (1, 0), 9, E, P, H, 1.2, 0.0, classe="IfcStair", andar="Piso")
    # o segundo lance no sistema do primeiro: 1,30 m para o lado, no mesmo sentido
    f = a.f
    solido = dois.Representation.Representations[0].Items[0]
    solido.Position = f.createIfcAxis2Placement3D(a.pt(0, 0, -1.3), None, None)
    um.Representation.Representations[0].Items = [*um.Representation.Representations[0].Items, solido]
    for rel in (*dois.ContainedInStructure, *dois.HasAssociations):
        f.remove(rel)
    f.remove(dois)
    if parte == "patamar":
        q = a.placa("Patamar", se.caixa(meio, 0.4, meio + 1.2, 2.9), 1.5, 0.14)
    else:
        q = a.corpo("IfcRailing", "GC", se.ret(0.05, 2), (1, 1, 0), 1.0)
    f.createIfcRelAggregates(a.novo_id(), a.dono, None, None, um, [q])
    r = _montar(a, tmp_path)
    piso = r.edificio.pavimentos[1]
    assert len(piso.escadas) == 2 and sum(x.patamar for x in piso.lajes) == (parte == "patamar") and not r.relatorio.fora


def test_bocel_nao_e_piso_desigual(tmp_path):
    """Bocel de 3 cm em todos os degraus: o piso continua 28 cm."""
    a = se.Arquivo()
    _quadro(a, x1=10.0)
    n, b, hv = 12, 0.03, H * math.hypot(1, E / P)
    perfil = [(0, -hv), ((n - 1) * P, (n - 1) * E - hv)]
    for k in range(n - 1, 0, -1):
        perfil += [(k * P, k * E), ((k - 1) * P - b, k * E), ((k - 1) * P - b, k * E - 0.03), ((k - 1) * P, k * E - 0.03)]
    a.lance("E1", (2, 2), (1, 0), n, E, P, H, 1.2, 3 - n * E, perfil=perfil, andar="Piso")
    r = _montar(a, tmp_path)
    (x,) = r.edificio.pavimentos[1].escadas
    assert x.piso == pytest.approx(P, abs=1e-4) and not any("desiguais" in t for t in r.relatorio.diferentes)


# --- rampas --------------------------------------------------------------------------------------------------------------------------
def test_rampa_reta_entre_pavimentos(tmp_path):
    """De 0 a 3,00 em 15 m (20 %), 3 m de largura e 15 cm na perpendicular, do térreo à face da viga V3."""
    cs = math.cos(math.atan(0.2))
    a = se.Arquivo()
    _quadro(a)
    a.corpo("IfcRamp", "R1", [(-15.1, 0.0), (-15.1, -0.15 / cs), (-0.1, 3 - 0.15 / cs), (-0.1, 3.0)], (0, 3.5, 0), 3.0, (0, -1, 0), (1, 0, 0), andar="Piso")
    r = _montar(a, tmp_path)
    e = r.edificio
    piso = e.pavimentos[1]
    (lj,) = piso.lajes
    assert lj.nome == "R1" and lj.espessura == pytest.approx(0.15, abs=1e-3) and lj.rampa_apoiada == [True, False]
    assert Polygon(lj.contorno).symmetric_difference(Polygon(se.caixa(-15.1, 0.5, 0.0, 3.5))).area < 1e-3              # o topo no eixo da viga
    (pe, d_pe), (topo, d_topo) = ra.extremos(lj)
    assert (d_pe, d_topo) == (pytest.approx(3.0), pytest.approx(0.0)) and pe == pytest.approx((-15.1, 2.0)) and topo == pytest.approx((0.0, 2.0))
    assert r.relatorio.criados[("Rampa", "concreto")] == 1 and not r.relatorio.fora and not _erros(e)


def test_rampa_com_patamar_num_corpo_so(tmp_path):
    """Duas rampas de 7,5 m a 20 % com 2 m de patamar entre elas, em 1,50."""
    cs = math.cos(math.atan(0.2))
    hv = 0.15 / cs
    a = se.Arquivo()
    _quadro(a)
    de_cima = [(-17.1, 0.0), (-9.6, 1.5), (-7.6, 1.5), (-0.1, 3.0)]
    a.corpo("IfcRamp", "R1", [*[(x, z - hv) for x, z in de_cima], *de_cima[::-1]], (0, 3.5, 0), 3.0, (0, -1, 0), (1, 0, 0), andar="Piso")
    r = _montar(a, tmp_path)
    piso = r.edificio.pavimentos[1]
    rampas = [x for x in piso.lajes if x.rampa]
    (pat,) = [x for x in piso.lajes if x.patamar]
    assert len(rampas) == 2 and [n.desnivel for n in piso.niveis_auxiliares] == [1.5] and pat.nivel_auxiliar == 1
    assert sorted(tuple(d for _q, d in ra.extremos(x)) for x in rampas) == [(1.5, 0.0), (3.0, 1.5)]
    assert Polygon(pat.contorno).area == pytest.approx(6.0, abs=1e-2) and pat.espessura == pytest.approx(hv, abs=2e-3)
    assert not _erros(r.edificio) and not any("volume" in t for t in r.relatorio.diferentes)


def _malha(a, pontos, h, classe, nome, andar="Piso"):
    """Placa com a face de cima em `pontos` (x, y, z) e altura vertical h."""
    f, n = a.f, len(pontos)
    v = [[float(q) for q in p] for p in (*pontos, *((x, y, z - h) for x, y, z in pontos))]
    faces = [list(range(1, n + 1)), list(range(2 * n, n, -1)), *([i + 1, i + 1 + n, (i + 1) % n + 1 + n, (i + 1) % n + 1] for i in range(n))]
    corpo = f.createIfcPolygonalFaceSet(f.createIfcCartesianPointList3D(v), True, [f.createIfcIndexedPolygonalFace(q) for q in faces], None)
    e = a.placa(nome, se.caixa(0, 0, 1, 1), 1.0, 1.0, classe=classe, andar=andar)
    e.ObjectPlacement = f.createIfcLocalPlacement(None, f.createIfcAxis2Placement3D(a.pt(0, 0, 0), None, None))
    e.Representation.Representations[0].Items = [corpo]
    e.Representation.Representations[0].RepresentationType = "Tessellation"
    return e


@pytest.mark.parametrize("num_corpo_so", [True, False])
def test_rampa_com_patamar_e_vigas_laterais(tmp_path, num_corpo_so):
    """A mesma rampa com 2,80 de laje entre duas vigas de 20 × 50: a espessura é a da laje e cada viga entra em três trechos."""
    hv = 0.15 / math.cos(math.atan(0.2))
    pts = [(-17.1, 0.0), (-9.6, 1.5), (-7.6, 1.5), (-0.1, 3.0)]
    a = se.Arquivo()
    _quadro(a)
    partes = []
    if num_corpo_so:
        a.corpo("IfcRamp", "R1", [*[(x, z - hv) for x, z in pts], *pts[::-1]], (0, 3.4, 0), 2.8, (0, -1, 0), (1, 0, 0), andar="Piso")
    for k, ((x0, z0), (x1, z1)) in enumerate(itertools.pairwise(pts)):
        faixa = lambda y0, y1: [(x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)]                       # noqa: B023
        if not num_corpo_so:
            partes.append(_malha(a, faixa(0.6, 3.4), hv, "IfcSlab" if k == 1 else "IfcRampFlight", f"T{k}", ""))
        for y in (0.5, 3.5):
            _malha(a, faixa(y - 0.1, y + 0.1), 0.5, "IfcBeam", f"VR{k}-{y:.0f}")
    if partes:
        a.juntar("IfcRamp", "R", partes)
    piso = _montar(a, tmp_path).edificio.pavimentos[1]
    rampas = [x for x in piso.lajes if x.rampa]
    (pat,) = [x for x in piso.lajes if x.patamar]
    assert len(rampas) == 2 and len(piso.vigas) == 4 + 2 * 3
    assert [x.espessura for x in rampas] == pytest.approx([0.15, 0.15], abs=1e-3) and pat.espessura == pytest.approx(hv, abs=2e-3)
    # do eixo de uma viga ao da outra: 3,00 m
    assert sorted(Polygon(x.contorno).area for x in rampas) == [pytest.approx(7.5 * 3.0, abs=1e-2), pytest.approx(7.6 * 3.0, abs=1e-2)]


def test_patamar_preso_em_rampas_de_ponta_solta_continua_sem_apoio(tmp_path):
    hv = 0.15 / math.cos(math.atan(0.2))
    pts = [(-30.0, 0.6), (-25.0, 1.6), (-23.0, 1.6), (-20.0, 2.2)]                                            # as duas pontas no ar
    a = se.Arquivo()
    _quadro(a)
    a.corpo("IfcRamp", "R1", [*[(x, z - hv) for x, z in pts], *pts[::-1]], (0, 3.5, 0), 3.0, (0, -1, 0), (1, 0, 0), andar="Piso")
    assert any("sem apoio" in x for x in _erros(_montar(a, tmp_path).edificio))


def test_rampa_cheia_no_solo_fica_de_fora(tmp_path):
    a = se.Arquivo()
    _quadro(a)
    a.corpo("IfcRamp", "R1", [(-5.1, 0.0), (-0.1, 0.0), (-0.1, 1.0)], (0, 3.5, 0), 3.0, (0, -1, 0), (1, 0, 0), andar="Piso")
    assert any("cheia até o chão" in m for _c, m in _montar(a, tmp_path).relatorio.fora)


# --- contenções ----------------------------------------------------------------------------------------------------------------------
L_INT = [(0, 0), (1.8, 0), (1.8, 0.3), (0.65, 0.3), (0.60, 3.3), (0.40, 3.3), (0.40, 0.3), (0, 0.3)]           # a = 0,40; fuste de 20 a 25 cm; talão de 1,15


def _garagem(a, secao=L_INT, nome="Cortina 1", x=-0.60 - 0.0, classe="IfcWall", espelhar=False, **mais):
    """O quadro com uma contenção ao longo de x = 0, do lado de fora: a terra fica em x < 0. `secao` em (distância para a terra, z)."""
    a.andar("Térreo", 0.0)
    a.andar("Piso", 3.0)
    for k, y in enumerate((0, 6), 1):
        a.pilar(f"P{k}", 5, y, 0.2, 0.2, 0.0, 3.0, andar="Piso")
    a.viga("V1", (5, 0.1), (5, 5.9), 0.2, 0.4, 3.0, andar="Piso")
    for k, y in enumerate((0, 6), 2):
        a.viga(f"V{k}", (0.0, y), (4.9, y), 0.2, 0.4, 3.0, andar="Piso")
    a.placa("L1", se.caixa(0.0, 0.1, 4.9, 5.9), 3.0, 0.12, andar="Piso")
    if secao:
        a.corpo(classe, nome, secao, (0.40, 0.0, -0.30), 6.0, (0, 1, 0), (-1, 0, 0), andar="Piso", **mais)          # x local aponta para −x


@pytest.mark.parametrize("nome", ["Cortina 1", "Parede 7"])
def test_muro_em_l_com_talao(tmp_path, nome):
    """Dito no nome ou só pela forma do corpo: a seção, a linha na face livre do fuste (x = 0) e a terra em x < 0."""
    a = se.Arquivo()
    _garagem(a, nome=nome)
    r = _montar(a, tmp_path)
    e = r.edificio
    (pav,) = [p for p in e.pavimentos if p.muros]
    (m,) = pav.muros
    assert pav.cota == 3.0 and len(e.pilares) == 2
    assert (m.tipologia, m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_topo, m.espessura_base, m.dfs, m.dente) == (
        "L-INT", 3.3, 0.3, 1.8, 0.4, 0.2, 0.25, 0.0, False)
    assert sorted(m.pontos) == [pytest.approx((0, 0)), pytest.approx((0, 6))]
    meio = mu.paralela(m.pontos, mu.deslocamento_esquerda(m, m.ponta + 1.0))
    assert all(x == pytest.approx(-1.0) for x, _y in meio)                          # 1 m para dentro da terra a partir da face livre
    assert mu.volume(m) == pytest.approx(6.0 * (1.8 * 0.3 + (0.20 + 0.25) / 2 * 3.0), rel=1e-6)
    assert m.integrado and r.relatorio.criados[("Muro", "concreto")] == 1 and not r.relatorio.fora
    assert any("lado da terra" in t for t in r.relatorio.diferentes) and not any("volume" in t for t in r.relatorio.diferentes)
    (lj,) = pav.lajes                                                                # a laje e as vigas param no meio do topo do fuste
    assert min(x for x, _y in lj.contorno) == pytest.approx(-0.10, abs=2e-3)
    assert [min(q[0] for q in v.pontos) for v in pav.vigas if v.nome != "V1"] == pytest.approx([-0.10, -0.10], abs=2e-3)
    assert not _erros(e)


def test_muro_de_divisa_com_dente(tmp_path):
    """L-EXT: sem talão, a = B − t; a linha fica na divisa, que é a face da terra (x = −0,25)."""
    a = se.Arquivo()
    _garagem(a, [(-1.15, 0), (-0.2, 0), (-0.2, -0.35), (0.1, -0.35), (0.1, 0), (0.65, 0), (0.65, 3.3), (0.40, 3.3), (0.40, 0.3), (-1.15, 0.3)], "Muro de arrimo")
    (m,) = [x for p in _montar(a, tmp_path).edificio.pavimentos for x in p.muros]
    assert (m.tipologia, m.largura_base, m.ponta, m.espessura_base, m.altura, m.altura_base) == ("L-EXT", 1.8, 1.55, 0.25, 3.3, 0.3)
    assert (m.dente, m.dente_largura, m.dente_altura, m.dente_posicao) == (True, 0.3, 0.35, 0.95)
    assert all(x == pytest.approx(-0.25) for x, _y in m.pontos)


def test_muro_com_a_sapata_corrida_noutra_peca(tmp_path):
    a = se.Arquivo()
    _garagem(a, [(0.40, 0.3), (0.60, 0.3), (0.60, 3.3), (0.40, 3.3)], "Parede", ArrimoTeste={"x": 1.0}, material="Concreto C30")
    a.corpo("IfcFooting", "S1", se.caixa(-1.4, 0, 0.4, 6), (0, 0, -0.3), 0.3, andar="Térreo")
    a.f.by_type("IfcWall")[0].ObjectType = "Retaining wall 20"
    r = _montar(a, tmp_path)
    e = r.edificio
    (m,) = [x for p in e.pavimentos for x in p.muros]
    assert (m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_topo) == (3.3, 0.3, 1.8, 0.4, 0.2)
    assert not any(p.sapatas for p in e.pavimentos) and not r.relatorio.fora                       # a sapata não entra duas vezes


def test_muro_sem_base_ganha_a_de_pre_dimensionamento(tmp_path):
    """Das, Principles of Foundation Engineering, 7ª ed., Fig. 8.3b, com H = 3,00: base e ponta de 0,1 H = 0,30 e B de 0,6 H = 1,80."""
    a = se.Arquivo()
    _garagem(a, [(0.40, 0.3), (0.60, 0.3), (0.60, 3.3), (0.40, 3.3)], "Contenção")
    r = _montar(a, tmp_path)
    (m,) = [x for p in r.edificio.pavimentos for x in p.muros]
    assert (m.altura, m.altura_base, m.largura_base, m.ponta) == (3.3, 0.3, 1.8, 0.3)
    assert any("pré-dimensionamento" in t for t in r.relatorio.diferentes)


def test_contencao_em_dois_subsolos_e_em_l_na_planta(tmp_path):
    """Duas paredes empilhadas, com a laje de 12 cm entre elas, são um muro só; o corpo com um canto é uma linha com três pontos."""
    a = se.Arquivo()
    for n, z in (("S2", -6.0), ("S1", -3.0), ("Térreo", 0.0)):
        a.andar(n, z)
    for k, (x, y) in enumerate(((4, 4), (6, 4), (4, 6)), 1):
        a.pilar(f"P{k}", x, y, 0.2, 0.2, -6.0, 0.0, andar="Térreo")
    a.viga("V1", (4.1, 4), (5.9, 4), 0.2, 0.4, 0.0, andar="Térreo")
    a.viga("V2", (4.1, 4), (5.9, 4), 0.2, 0.4, -3.0, andar="S1")
    canto = [(0, 0), (8, 0), (8, 0.25), (0.25, 0.25), (0.25, 8), (0, 8)]
    a.placa("Cortina S2", canto, -3.12, 2.88, classe="IfcWall", andar="S2")
    a.placa("Cortina S1", canto, 0.0, 3.0, classe="IfcWall", andar="S1")
    e = _montar(a, tmp_path).edificio
    assert [p.cota for p in e.pavimentos] == [-6.0, -3.0, 0.0]
    (m,) = e.pavimentos[-1].muros
    assert len(m.pontos) == 3 and m.altura - m.altura_base == pytest.approx(6.0) and m.espessura_topo == 0.25
    fora = mu.paralela(m.pontos, mu.deslocamento_esquerda(m, m.ponta + 0.5))                # para o lado da terra
    assert min(x for x, _y in fora) < 0 and min(y for _x, y in fora) < 0


def _um_muro(tmp_path, secao, nome="Cortina 1"):
    a = se.Arquivo()
    _garagem(a, secao, nome)
    r = _montar(a, tmp_path)
    return [x for p in r.edificio.pavimentos for x in p.muros], r


@pytest.mark.parametrize("secao, pe, topo, base, aviso", [
    # fuste de 35 cm até 1,50 e de 20 cm daí para cima: o engrossamento não é base
    ([(0, 0), (1.8, 0), (1.8, 0.3), (0.75, 0.3), (0.75, 1.5), (0.6, 1.5), (0.6, 3.3), (0.4, 3.3), (0.4, 0.3), (0, 0.3)], 0.35, 0.20, 0.3, "muda de espessura"),
    # capeamento de 35 × 20 no topo de um fuste de 20
    ([(0, 0), (1.8, 0), (1.8, 0.3), (0.6, 0.3), (0.6, 3.1), (0.75, 3.1), (0.75, 3.3), (0.4, 3.3), (0.4, 0.3), (0, 0.3)], 0.20, 0.20, 0.3, "muda de espessura"),
    # console de 15 cm no topo, com a face de baixo inclinada
    ([(0, 0), (1.8, 0), (1.8, 0.3), (0.6, 0.3), (0.6, 2.9), (0.75, 3.05), (0.75, 3.3), (0.4, 3.3), (0.4, 0.3), (0, 0.3)], 0.20, 0.20, 0.3, "muda de espessura"),
    # base de 25 cm nas bordas e 35 no fuste: (1,80 · 0,25 + 0,10 · (1,80 + 0,20) / 2) / 1,80 = 0,306
    ([(0, 0), (1.8, 0), (1.8, 0.25), (0.6, 0.35), (0.6, 3.3), (0.4, 3.3), (0.4, 0.35), (0, 0.25)], 0.20, 0.20, 0.306, "topo inclinado ou com mísula"),
])
def test_secoes_que_o_muro_simplifica(tmp_path, secao, pe, topo, base, aviso):
    (m,), r = _um_muro(tmp_path, secao)
    assert (m.altura, m.largura_base, m.ponta, m.espessura_base, m.espessura_topo) == (3.3, 1.8, 0.4, pe, topo)
    assert m.altura_base == pytest.approx(base, abs=1e-3) and any(aviso in t for t in r.relatorio.diferentes)


def test_fuste_engrossado_sem_base_nao_vira_base(tmp_path):
    """40 cm embaixo e 25 em cima, sem base: 1,6 vez a espessura."""
    (m,), r = _um_muro(tmp_path, [(0.40, 0.3), (0.80, 0.3), (0.80, 1.5), (0.65, 1.5), (0.65, 3.3), (0.40, 3.3)])
    assert (m.espessura_base, m.espessura_topo, m.altura - m.altura_base) == (0.40, 0.25, pytest.approx(3.0))
    assert any("pré-dimensionamento" in t for t in r.relatorio.diferentes)


@pytest.mark.parametrize("elevacao", [
    [(0, 0), (6, 0), (6, 1.5), (0, 3)],                                                          # topo inclinado, de 3,00 a 1,50
    [(0, 0), (6, 0), (6, 3), (3.5, 3), (3.5, 0.9), (2.5, 0.9), (2.5, 3), (0, 3)],                # abertura de 1 m até o topo, no meio
])
def test_muro_de_topo_variavel_entra_inteiro_com_a_altura_maior(tmp_path, elevacao):
    a = se.Arquivo()
    _garagem(a, None)
    a.corpo("IfcWall", "Cortina", elevacao, (-0.25, 0, 0), 0.25, (1, 0, 0), (0, 1, 0), andar="Piso")
    r = _montar(a, tmp_path)
    (m,) = [x for p in r.edificio.pavimentos for x in p.muros]
    assert LineString(m.pontos).length == pytest.approx(6.0) and m.altura - m.altura_base == pytest.approx(3.0)
    assert any("topo inclinado ou em degraus" in t for t in r.relatorio.diferentes)


def test_contencoes_empilhadas_de_comprimentos_diferentes_sao_dois_muros(tmp_path):
    a = se.Arquivo()
    _garagem(a, None)
    a.placa("Cortina baixa", se.caixa(-0.25, 0, 0, 12), 0.0, 3.0, classe="IfcWall", andar="Piso")
    a.placa("Cortina alta", se.caixa(-0.25, 0, 0, 5), 3.0, 3.0, classe="IfcWall", andar="Piso")
    muros = [x for p in _montar(a, tmp_path).edificio.pavimentos for x in p.muros]
    assert sorted(LineString(x.pontos).length for x in muros) == [pytest.approx(5.0), pytest.approx(12.0)]


def test_muro_em_anel_fica_de_fora_com_o_motivo(tmp_path):
    """Quatro paredes em volta, num corpo só."""
    a = se.Arquivo()
    _garagem(a, None)
    a.placa("Cortina", se.caixa(-0.25, -2, 8, 9), 3.0, 3.0, classe="IfcWall", andar="Piso", furos=[se.caixa(0, -1.75, 7.75, 8.75)])
    r = _montar(a, tmp_path)
    assert not any(p.muros for p in r.edificio.pavimentos)
    assert any("dá a volta toda" in motivo for _c, motivo in r.relatorio.fora)


def test_muro_de_borda_com_base_larga_e_sem_nome_e_contencao(tmp_path):
    (m,), _r = _um_muro(tmp_path, [(0, 0), (3.2, 0), (3.2, 0.4), (0.9, 0.4), (0.8, 3.3), (0.5, 3.3), (0.5, 0.4), (0, 0.4)], "Parede 1")
    assert (m.largura_base, m.altura_base, m.espessura_topo, m.espessura_base) == (3.2, 0.4, 0.3, 0.4)


def test_parede_de_dentro_com_base_entra_como_pilar_parede(tmp_path):
    """T invertido no meio do edifício, com concreto dos dois lados e sem nome de contenção."""
    a = se.Arquivo()
    _quadro(a, x1=10.0)
    a.corpo("IfcWall", "Parede 9", [(-0.8, 0), (0.8, 0), (0.8, 0.3), (0.1, 0.3), (0.1, 3.0), (-0.1, 3.0), (-0.1, 0.3), (-0.8, 0.3)],
            (5.0, 1.0, 0.0), 2.0, (0, 1, 0), (-1, 0, 0), andar="Piso")
    r = _montar(a, tmp_path)
    assert not any(p.muros for p in r.edificio.pavimentos) and len(r.edificio.pilares) == 5
    assert any("paredes de dentro" in t for t in r.relatorio.diferentes)


def test_parede_comum_continua_pilar_parede(tmp_path):
    a = se.Arquivo()
    _quadro(a)
    a.corpo("IfcWall", "Muro básico: Estrutural 20", se.ret(0.2, 2.0), (3, 2, 0.0), 3.0, andar="Piso")
    e = _montar(a, tmp_path).edificio
    assert len(e.pilares) == 5 and not any(p.muros for p in e.pavimentos)


# --- ida e volta e a tela --------------------------------------------------------------------------------------------------------------
def test_ida_e_volta_da_escada_e_do_muro_do_edificio_exemplo(tmp_path):
    from estructo.bim import exportar_ifc as ex
    original = arquivo.abrir(Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    ex.exportar_edificio(original, str(tmp_path / "e.ifc"))
    r = ei.importar(str(tmp_path / "e.ifc"), "Volta")
    (antes,) = [m for p in original.pavimentos for m in p.muros]
    (m,) = [m for p in r.edificio.pavimentos for m in p.muros]
    campos = ("nome", "tipologia", "altura", "altura_base", "largura_base", "ponta", "espessura_topo", "espessura_base", "dente")
    assert [getattr(m, c) for c in campos] == [getattr(antes, c) for c in campos]
    dele, outro = (Polygon([*mu.paralela(x.pontos, mu.deslocamento_esquerda(x, 0.0)), *mu.paralela(x.pontos, mu.deslocamento_esquerda(x, x.largura_base))[::-1]]) for x in (antes, m))
    assert dele.symmetric_difference(outro).area < 1e-2                                          # a mesma base na planta, com a terra do mesmo lado
    (e1,) = [x for p in original.pavimentos for x in p.escadas]
    voltas = [(p, x) for p in r.edificio.pavimentos for x in p.escadas]
    assert len(voltas) == 6                                                                     # uma por repetição do Tipo
    for p, x in voltas:
        for c in ("largura", "espessura", "espelho", "piso", "desnivel_inicio", "desnivel_fim", "tipo"):
            assert getattr(x, c) == (getattr(e1, c) if isinstance(getattr(e1, c), str) else pytest.approx(getattr(e1, c), abs=1e-3)), (p.nome, c)
        assert LineString(x.pontos).hausdorff_distance(LineString(e1.pontos)) < 2e-3
        # no exemplo o pé fica 12 cm acima do Térreo, sem viga nessa cota
        assert {a.extremo for a in x.apoios} == ({"Fim"} if p.cota == 3.0 else {"Início", "Fim"})


def test_eixo_do_contorno_em_l():
    eixo, t = gm.eixo_do_contorno(Polygon([(0, 0), (8, 0), (8, 0.25), (0.25, 0.25), (0.25, 8), (0, 8)]))
    assert t == 0.25 and len(eixo) == 3 and min(Point(0.125, 0.125).distance(Point(q)) for q in eixo) < 1e-9


def test_a_grelha_leva_as_rampas_e_o_patamar_solto_juntos(tmp_path):
    """D-4597: o patamar entre duas rampas não é laje sem apoio; a grelha da planta leva os três juntos."""
    from estructo.analitico import grelha
    cs = math.cos(math.atan(0.2))
    de_cima, hv = [(-17.1, 0.0), (-9.6, 1.5), (-7.6, 1.5), (-0.1, 3.0)], 0.15 / cs
    a = se.Arquivo()
    _quadro(a)
    a.corpo("IfcRamp", "R1", [*[(x, z - hv) for x, z in de_cima], *de_cima[::-1]], (0, 3.5, 0), 3.0, (0, -1, 0), (1, 0, 0), andar="Piso")
    e = _montar(a, tmp_path).edificio
    piso = e.pavimentos[1]
    assert len(ra.grupo(e, piso.id)) == 1 and not ra.ligacoes_perdidas(e, piso.id)
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    s = grelha.carregada(p, e, piso.id)
    donos = {b.origem[0].elemento_id for b in s.barras if b.tipo == "grelha_laje"}
    assert donos == {x.id for x in piso.lajes}


def test_subsolo_com_escada_rampa_e_contencao(tmp_path):
    """Tudo junto, com o volume de cada peça igual ao desenhado e sem nenhum erro de consistência."""
    r = ei.importar(se.com_escada_rampa_e_contencao(tmp_path / "s.ifc"), "Subsolo")
    e = r.edificio
    assert [p.cota for p in e.pavimentos] == [-3.0, 0.0, 3.0] and not r.relatorio.fora
    conta = {k[0]: n for k, n in r.relatorio.criados.items()}
    # em cada piso, três vigas contínuas num sentido e quatro no outro; e uma viga por patamar de escada
    assert conta == {"Pilar": 12, "Viga": 2 * (3 + 4) + 2, "Laje": 10, "Patamar": 3, "Rampa": 2, "Escada": 4, "Muro": 1, "Sapata": 12}
    (m,) = e.pavimentos[1].muros
    assert m.pontos == [(-0.35, -0.1), (-0.35, 8.35), (12.1, 8.35)] and (m.lado_aterro, m.ponta, m.largura_base, m.altura) == ("Esquerdo", 0.23, 1.78, 3.35)
    # o fuste de 25 cm no eixo x = −0,475 e y = 8,475, e a base de 1,78 no eixo dela
    fuste = 0.25 * 3.0 * ((8.475 + 0.10) + (12.10 + 0.475))
    base = 1.78 * 0.35 * ((9.01 + 0.10) + (12.10 + 1.01))
    assert mu.volume(m) == pytest.approx(fuste + base, rel=1e-6)
    assert not _erros(e)
