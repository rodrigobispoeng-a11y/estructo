"""AS.2e: o IFC como sai do Advance Steel: a seção extrudada, cortada por planos, com uma abertura para cada furo e recorte, o nome do perfil na
seção e a marca só em `Reference`. O arquivo é sintético; os volumes esperados são contas de área × comprimento feitas aqui."""
from __future__ import annotations

import math

import ifc_metalico_sintetico as si
import numpy as np
import pytest

from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import leitura_aco_ifc as la
from estructo.bim import solidos_ifc as so
from estructo.modelo import pecas_detalhadas as pd

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
VIGA, PILAR, CANTONEIRA = "W 310x38.7", "W 200x71.0(H)", "L 40x40x2,00mm"
AREA_DA_VIGA = 2 * 165.0 * 9.7 + (310.0 - 2 * 9.7) * 5.8               # sem o raio entre a alma e a mesa
FURO, RECORTE = 17.88, (50.0, 80.0)                                    # ø; ao longo da viga e na altura
SOBRA = 100.0                                                          # a extrusão passa disto em cada ponta, e o plano corta


class _Advance(si._Arquivo):
    def __init__(self, programa="Advance Steel") -> None:
        super().__init__()
        self.f.by_type("IfcApplication")[0].ApplicationFullName = programa

    def eixos(self, o=(0, 0, 0), z=Z, x=X):
        d = self.f.createIfcDirection
        return self.f.createIfcAxis2Placement3D(self.pt(*o), d([float(v) for v in z]), d([float(v) for v in x]))

    def secao_i(self, nome, h, b, tw, tf):
        return self.f.createIfcIShapeProfileDef("AREA", nome, self.f.createIfcAxis2Placement2D(self.pt(0, 0), None), b, h, tw, tf, None)

    def secao(self, nome, contorno):
        return self.f.createIfcArbitraryClosedProfileDef("AREA", nome, self.f.createIfcPolyline([self.pt(*p) for p in (*contorno, contorno[0])]))

    def extrudar(self, secao, comprimento, de=0.0):
        return self.f.createIfcExtrudedAreaSolid(secao, self.eixos((0, 0, de)), self.f.createIfcDirection(list(Z)), comprimento)

    def cortar(self, solido, z, normal):
        """Fica o lado para onde a normal aponta. O ponto do plano fica longe da peça, como no Advance Steel."""
        plano = self.f.createIfcPlane(self.eixos((-26000.0, 9000.0, z), normal))
        return self.f.createIfcBooleanClippingResult("DIFFERENCE", solido, self.f.createIfcHalfSpaceSolid(plano, True))

    def produto(self, classe, nome, solidos, origem=(0, 0, 0), z=Z, x=X, perfil="", referencia="", material="", tipo="SweptSolid"):
        f = self.f
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(self.contexto, "Body", tipo, solidos)])
        e = f.create_entity(classe, self.novo_id(), self.dono, nome, perfil or None, None, f.createIfcLocalPlacement(None, self.eixos(origem, z, x)), forma)
        for conjunto, props in (("Pset_BeamCommon", {"Reference": referencia}), ("ProfileProperties", {"Section": perfil})):
            valores = [f.createIfcPropertySingleValue(k, None, f.createIfcLabel(v), None) for k, v in props.items() if v]
            if valores:
                f.createIfcRelDefinesByProperties(self.novo_id(), self.dono, None, None, [e], f.createIfcPropertySet(self.novo_id(), self.dono, conjunto, None, valores))
        if material:
            f.createIfcRelAssociatesMaterial(self.novo_id(), self.dono, None, None, [e], f.createIfcMaterial(material))
        return e

    def abrir(self, e, solido, o, z, x):
        f = self.f
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(self.contexto, "Body", "SweptSolid", [solido])])
        a = f.createIfcOpeningElement(self.novo_id(), self.dono, None, None, "Opening", f.createIfcLocalPlacement(e.ObjectPlacement, self.eixos(o, z, x)), forma)
        f.createIfcRelVoidsElement(self.novo_id(), self.dono, None, None, e, a)

    def viga(self, comprimento, origem, z=X, x=Y, referencia="", furos=True, perfil=VIGA):
        """Quatro furos na alma e um recorte na mesa de cima, na primeira ponta."""
        s = self.extrudar(self.secao_i(perfil, 310.0, 165.0, 5.8, 9.7), comprimento + 2 * SOBRA, -SOBRA)
        s = self.cortar(self.cortar(s, 0.0, Z), comprimento, (0, 0, -1))
        e = self.produto("IfcBeam", "Viga Secundária", [s], origem, z, x, perfil, referencia, "A572-GR 50", "Clipping")
        if furos:
            circulo = self.f.createIfcCircleProfileDef("AREA", None, self.f.createIfcAxis2Placement2D(self.pt(0, 0), None), FURO / 2)
            for y in (-35.0, 35.0):
                for s_ in (60.0, comprimento - 60.0):
                    self.abrir(e, self.extrudar(circulo, 6.8), (-3.4, y, s_), X, Y)
            c, a = RECORTE
            self.abrir(e, self.extrudar(self.secao(None, [(-200, 155 - a), (200, 155 - a), (200, 400), (-200, 400)]), 3000.0), (0, 0, c - 3000.0), Z, X)
        return e

    def pilar(self, altura, origem):
        s = self.extrudar(self.secao_i(PILAR, 216.0, 206.0, 10.2, 17.4), altura)
        return self.produto("IfcColumn", "Column", [s], origem, perfil=PILAR, material="A572-GR 50")

    def cantoneira(self, comprimento, origem):
        s = self.extrudar(self.secao(CANTONEIRA, [(0, 0), (40, 0), (40, 2), (2, 2), (2, 40), (0, 40)]), comprimento)
        return self.produto("IfcMember", "Truss_DiagonalElement#1", [s], origem, X, Y, CANTONEIRA, material="A36")


def _gravar(a, pasta, nome="advance.ifc") -> str:
    a.f.write(str(pasta / nome))
    return str(pasta / nome)


def _volume(faces) -> float:
    """Teorema da divergência com os contornos já ligados aos furos."""
    o = faces[0][0]
    return sum(float((f[0] - o) @ (np.cross(f - f[0], np.roll(f, -1, 0) - f[0]).sum(0) / 2)) / 3 for f in faces)


def _portico(a, referencia=True):
    for x in (0.0, 6000.0):
        a.pilar(3000.0, (x, 0, 0))
    a.viga(5760.0, (120.0, 0, 2845.0), referencia="v.1" if referencia else "")
    a.viga(5760.0, (120.0, 5000.0, 2845.0), referencia="v.1" if referencia else "")
    a.cantoneira(1500.0, (500.0, 800.0, 1000.0)), a.cantoneira(1500.0, (500.0, 1800.0, 1000.0)), a.cantoneira(1700.0, (500.0, 2800.0, 1000.0))


def test_volume_da_viga_cortada_furada_e_recortada(tmp_path):
    a = _Advance()
    a.viga(5760.0, (0, 0, 0))
    corpo, = la._corpos(_gravar(a, tmp_path))
    c, alto = RECORTE
    n = _lados_do_furo(corpo)
    furo = n / 2 * math.sin(2 * math.pi / n) * (FURO / 2) ** 2         # o círculo entra como polígono inscrito de n lados
    recorte = c * (165.0 * 9.7 + (alto - 9.7) * 5.8)
    assert _volume(corpo.faces) == pytest.approx(AREA_DA_VIGA * 5760.0 - recorte - 4 * furo * 5.8, rel=1e-6)
    assert np.ptp(corpo.pontos, axis=0) == pytest.approx([5760.0, 165.0, 310.0], abs=0.01)


def _lados_do_furo(corpo) -> int:
    """Quantos lados tem o furo."""
    return max(len(f) for face in corpo.faces for f in la.separar_furos(face)[1])


def test_malha_geral_da_o_mesmo_volume(tmp_path, monkeypatch):
    a = _Advance()
    a.viga(3000.0, (0, 0, 0))
    caminho = _gravar(a, tmp_path)
    rapido, = la._corpos(caminho)
    monkeypatch.setattr(so.Solidos, "faces", lambda *x: None)
    geral, = la._corpos(caminho)
    assert _volume(rapido.faces) == pytest.approx(_volume(geral.faces), rel=1e-4)


def test_furos_no_lugar_e_recorte_nas_faces(tmp_path):
    a = _Advance()
    a.viga(5760.0, (120.0, 0, 2845.0), referencia="v.1")
    peca, = la.ler(_gravar(a, tmp_path)).detalhamento.pecas
    parte, = peca.partes
    assert (parte.tipo, parte.nome, parte.marca, parte.aco) == (pd.PERFIL, "W 310 × 38,7", "v.1", "A572-GR 50")
    assert sorted((round(f[0]), round(f[2])) for f in parte.furos) == [(60, -35), (60, 35), (5700, -35), (5700, 35)]
    assert {round(f[6], 1) for f in parte.furos} == {17.9} and not parte.vazios
    na_ponta = [p[2] for f in parte.faces for p in f if abs(p[0]) < 0.05]
    assert max(na_ponta) == pytest.approx(155.0 - RECORTE[1], abs=0.05)            # o recorte tirou o alto da ponta


def test_perfis_marcas_e_edificio(tmp_path):
    a = _Advance()
    _portico(a)
    lida = la.ler(_gravar(a, tmp_path))
    por_nome = {}
    for p in lida.detalhamento.pecas:
        por_nome.setdefault(p.partes[0].nome, []).append(p)
    assert {k: sorted(len(p.lugares) for p in v) for k, v in por_nome.items()} == {"W 200 × 71,0": [2], "W 310 × 38,7": [2], CANTONEIRA: [1, 2]}
    assert por_nome["W 310 × 38,7"][0].marca == "v.1"
    assert por_nome["W 200 × 71,0"][0].marca == "PL1"                   # sem marca no arquivo, a do programa
    e, avisos = la.montar(lida, "Obra")
    assert len(e.pilares) == 2 and sum(len(p.vigas) for p in e.pavimentos) == 2
    assert not e.barras_metalicas and any("3 peça(s) não se ligam" in x for x in avisos)          # as cantoneiras estão soltas no ar (AS.2i)


def test_reference_so_e_marca_no_advance_steel(tmp_path):
    a = _Advance("Outro programa")
    _portico(a)
    assert "v.1" not in {p.marca for p in la.ler(_gravar(a, tmp_path)).detalhamento.pecas}


def test_laje_e_concreto_de_referencia(tmp_path):
    a = _Advance()
    _portico(a)
    a.produto("IfcBeam", "Cladding_profile#1", [a.extrudar(a.secao("CONCRETO 140mm", si._ret(820, 140)), 3000.0)], (0, 0, 3070.0), X, Y, "CONCRETO 140mm", material="C25/30")
    a.produto("IfcBuildingElementProxy", "", [a.extrudar(a.secao(None, si._ret(900, 900)), 2000.0), a.extrudar(a.secao(None, si._ret(500, 500)), 4000.0)],
              (9000.0, 0, 0), material="Sem")
    lida = la.ler(_gravar(a, tmp_path))
    partes = [(p.elemento, x.tipo) for p in lida.detalhamento.pecas for x in p.partes]
    assert partes.count((pd.AVULSA, pd.CONCRETO)) == 1 and not any(t == pd.CHAPA for _e, t in partes)
    assert any("1 objeto(s) genérico(s)" in x for x in lida.avisos)


def test_sem_perfil_responde_antes_da_geometria(tmp_path, monkeypatch):
    a = _Advance()
    a.produto("IfcPlate", "PLATE", [a.extrudar(a.secao(None, si._ret(300, 200)), 10.0)])
    a.produto("IfcBeam", "Sem nome", [a.extrudar(a.secao(None, si._ret(300, 200)), 10.0)])
    monkeypatch.setattr(so.Solidos, "faces", lambda *x: pytest.fail("fez geometria"))
    with pytest.raises(la.ErroIFCMetalico, match="não tem perfis"):
        la.ler(_gravar(a, tmp_path))


def test_corte_por_semiespaco_limitado_usa_a_malha_geral(tmp_path):
    a = _Advance()
    s = a.extrudar(a.secao_i(VIGA, 310.0, 165.0, 5.8, 9.7), 1000.0)
    limite = a.f.createIfcPolyline([a.pt(*p) for p in ((-500, -500), (500, -500), (500, 500), (-500, 500), (-500, -500))])
    meio = a.f.createIfcPolygonalBoundedHalfSpace(a.f.createIfcPlane(a.eixos((0, 0, 100.0))), True, a.eixos((0, 0, -500.0)), limite)
    a.produto("IfcBeam", "V", [a.f.createIfcBooleanClippingResult("DIFFERENCE", s, meio)], perfil=VIGA, tipo="Clipping")
    corpo, = la._corpos(_gravar(a, tmp_path))
    assert _volume(corpo.faces) == pytest.approx(AREA_DA_VIGA * 900.0, rel=1e-4)


def test_iguais_dividem_a_conta(tmp_path):
    a = _Advance()
    for k in range(5):
        a.viga(3000.0, (0, 1000.0 * k, 0))
    corpos = la._corpos(_gravar(a, tmp_path))
    assert len({id(c.faces) for c in corpos}) == 1


def test_chapa_dobrada_sem_medida_no_nome(tmp_path):
    a = _Advance()
    a.pilar(3000.0, (0, 0, 0))
    a.produto("IfcMember", "FoldedCleat#1", [a.extrudar(a.secao(None, [(0, 0), (70, 0), (70, 6.3), (6.3, 6.3), (6.3, 50), (0, 50)]), 110.0)], (500, 0, 0), material="A36")
    chapa, = (x for p in la.ler(_gravar(a, tmp_path)).detalhamento.pecas for x in p.partes if x.tipo == pd.CHAPA)
    assert chapa.espessura == 6.3


def test_reler_o_mesmo_arquivo_nao_muda_nada(tmp_path):
    from estructo.modelo import Obra, Projeto
    a = _Advance()
    _portico(a)
    caminho = _gravar(a, tmp_path)
    e, _avisos = la.edificio(caminho, "Obra")
    p = Projeto(obra=Obra("Teste"), edificios=[e])
    crua = la.ler_sem_marcas(caminho)
    antes = {q.marca for q in e.detalhamentos_metalicos[0].pecas}
    achado = ri.candidato(p.edificios, crua, e)
    ri.revisar(achado[0], crua, achado[1], p.criterios)
    assert {q.marca for q in la.dar_marcas(crua, e.detalhamentos_metalicos[0]).detalhamento.pecas} == antes


@pytest.mark.parametrize("nome, certo", [("W 200x71.0(H)", "W 200 × 71,0"), ("U 150x50x2,65mm", "U 150 × 50 × 2,65"), ("Met 150x50x2,00mm", "TR 150 × 50 × 2,00"),
                                         ("Met 50x50x2,00mm", "TQ 50 × 2,00"), ("CS 400X146", "CS 400 × 146"), (CANTONEIRA, "")])
def test_nome_do_perfil(nome, certo):
    assert la.perfil_do_catalogo(nome) == certo


# --- os IFC de outros programas continuam como eram ---
def _outro(tmp_path, nome, secao, material="A572", identificador="Body"):
    a = _Advance("Outro programa")
    e = a.produto("IfcBeam", nome, [a.extrudar(secao(a), 3000.0)], (0, 0, 3000.0), X, Y, material=material)
    e.Representation.Representations[0].RepresentationIdentifier = identificador
    return _gravar(a, tmp_path)


@pytest.mark.parametrize("secao, identificador", [("I_1", "Body"), (None, "Brep")])
def test_perfil_no_nome_do_corpo(tmp_path, secao, identificador):
    caminho = _outro(tmp_path, "W310X38.7", lambda a: a.secao_i(secao, 310.0, 165.0, 5.8, 9.7), identificador=identificador)
    assert [v[1] for v in la.ler(caminho).vigas] == ["W 310 × 38,7"]


def test_propriedade_section_que_nao_e_perfil(tmp_path):
    a = _Advance("Outro programa")
    a.produto("IfcBeam", "W310X38.7", [a.extrudar(a.secao_i(None, 310.0, 165.0, 5.8, 9.7), 3000.0)], (0, 0, 3000.0), X, Y, perfil="Setor B")
    assert [v[1] for v in la.ler(_gravar(a, tmp_path)).vigas] == ["W 310 × 38,7"]


@pytest.mark.parametrize("material", ["", "C25", "fck 25 MPa", "Concreto C25", "C25/30"])
def test_estrutura_de_concreto_nao_e_metalica(tmp_path, material):
    caminho = _outro(tmp_path, "V1", lambda a: a.secao("V 20x50", si._ret(200, 500)), material)
    with pytest.raises(la.ErroIFCMetalico, match="não tem perfis"):
        la.ler(caminho)


def test_chapa_com_rebaixo_fica_com_a_espessura_inteira(tmp_path):
    a = _Advance()
    a.pilar(3000.0, (0, 0, 0))
    degrau = [(0, 0), (300, 0), (300, 17), (260, 17), (260, 20), (0, 20)]
    a.produto("IfcPlate", "Chapa", [a.extrudar(a.secao(None, degrau), 200.0)], (900, 0, 0), material="A36")
    chapa, = (x for p in la.ler(_gravar(a, tmp_path)).detalhamento.pecas for x in p.partes if x.tipo == pd.CHAPA)
    assert (chapa.nome, chapa.espessura) == ("Ch 300 × 200 × 20", 20.0)


def test_objeto_generico_de_outro_programa_fica(tmp_path):
    a = _Advance("Outro programa")
    a.pilar(3000.0, (0, 0, 0))
    a.produto("IfcBuildingElementProxy", "Console", [a.extrudar(a.secao(None, si._ret(400, 400)), 500.0)], (2000, 0, 0))
    lida = la.ler(_gravar(a, tmp_path))
    assert sum(x.tipo == pd.CHAPA for p in lida.detalhamento.pecas for x in p.partes) == 1 and not any("genérico" in x for x in lida.avisos)


def test_plano_inclinado_com_concordancia_falsa(tmp_path):
    """O plano a 45° que passa por (0, 0, 500) e tira o lado da normal (0, 1, 1): fica z + y < 500, em média 500 mm de peça."""
    a = _Advance()
    s = a.extrudar(a.secao_i(VIGA, 310.0, 165.0, 5.8, 9.7), 1000.0)
    plano = a.f.createIfcPlane(a.eixos((0, 0, 500.0), (0, 1, 1)))
    a.produto("IfcBeam", "V", [a.f.createIfcBooleanClippingResult("DIFFERENCE", s, a.f.createIfcHalfSpaceSolid(plano, False))], perfil=VIGA, tipo="Clipping")
    corpo, = la._corpos(_gravar(a, tmp_path))
    assert _volume(corpo.faces) == pytest.approx(AREA_DA_VIGA * 500.0, rel=1e-6)
    assert np.ptp(corpo.locais[:, 2]) == pytest.approx(655.0, abs=0.01)


def test_arquivo_em_metro(tmp_path):
    a = _Advance()
    a.viga(3000.0, (0, 0, 0))
    em_mm, = la._corpos(_gravar(a, tmp_path))
    a.f.by_type("IfcSIUnit")[0].Prefix = None
    for p in a.f.by_type("IfcCartesianPoint"):
        p.Coordinates = [x / 1000 for x in p.Coordinates]
    for x in a.f.by_type("IfcExtrudedAreaSolid"):
        x.Depth /= 1000
    for x in a.f.by_type("IfcCircleProfileDef"):
        x.Radius /= 1000
    for x in a.f.by_type("IfcIShapeProfileDef"):
        for n in ("OverallWidth", "OverallDepth", "WebThickness", "FlangeThickness"):
            setattr(x, n, getattr(x, n) / 1000)
    em_metro, = la._corpos(_gravar(a, tmp_path, "metro.ifc"))
    assert _volume(em_metro.faces) == pytest.approx(_volume(em_mm.faces), rel=1e-6)


def test_faces_planas_com_abertura_saem_furadas(tmp_path):
    a = _Advance()
    a.corpo("IfcPlate", "PLATE 300x200x10", si._ret(300, 200), 10.0, (0, 0, 0), Z, X, si._marcas("M1", "P1", "PLATE 300x200x10", "A36"))
    a.pilar(3000.0, (3000.0, 0, 0))
    chapa = a.f.by_type("IfcPlate")[0]
    circulo = a.f.createIfcCircleProfileDef("AREA", None, a.f.createIfcAxis2Placement2D(a.pt(0, 0), None), 11.0)
    a.abrir(chapa, a.extrudar(circulo, 20.0), (50.0, 0, -5.0), Z, X)
    x, = (x for p in la.ler(_gravar(a, tmp_path)).detalhamento.pecas for x in p.partes if x.tipo == pd.CHAPA)
    assert [f[6] for f in x.furos] == [pytest.approx(22.0, abs=0.1)]
