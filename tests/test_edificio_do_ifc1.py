"""IFC.1: o edifício inteiro montado de um IFC de concreto armado, pré-moldado ou aço. Os arquivos são sintéticos (`ifc_estrutura_sintetico`) e os
oráculos são as medidas com que eles foram desenhados; na ida e volta, o oráculo é o edifício-exemplo que foi exportado."""
from __future__ import annotations

import itertools
import math
from pathlib import Path

import ifc_estrutura_sintetico as se
import ifc_metalico_sintetico as si
import numpy as np
import pytest
from shapely.geometry import Polygon
from shapely.ops import unary_union

from estructo.bim import edificio_ifc as ei
from estructo.bim import edificio_ifc_geometria as gm
from estructo.modelo import Obra, Projeto, arquivo, validar
from estructo.modelo import consolos as cs
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm

SEM_OBRA = ("Nome da obra", "Nenhum autor", "TRRF")


def _avisos_do_modelo(e):
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    return [x.mensagem for x in validar(p) if not any(t in x.mensagem for t in SEM_OBRA)]


def _mesma_area(a, b, tol=1e-3):
    return Polygon(a).symmetric_difference(Polygon(b)).area < tol


# --- concreto armado ---------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def armado(tmp_path_factory):
    return ei.importar(se.armado(tmp_path_factory.mktemp("ifc") / "armado.ifc"), "Armado")


def test_pavimentos_pilares_e_fundacoes(armado):
    e = armado.edificio
    assert e.tipo_estrutura == pm.MOLDADA_NO_LOCAL
    assert [(p.nome, p.cota, p.pe_direito) for p in e.pavimentos] == [("Fundação", -1.0, 0.0), ("1º piso", 3.0, 4.0), ("Cobertura", 6.0, 3.0)]
    assert [(p.nome, p.x, p.y) for p in e.pilares] == [("P1", 0, 0), ("P2", 5, 0), ("P3", 0, 4), ("P4", 5, 4)]
    for p in e.pilares:                                  # os dois lances empilhados são um pilar, da fundação à cobertura
        assert (p.nasce_pavimento_id, p.morre_pavimento_id) == (e.pavimentos[0].id, e.pavimentos[2].id)
        medidas = {(round(abs(math.cos(p.angulo)) * x.b + abs(math.sin(p.angulo)) * x.h, 3), round(abs(math.sin(p.angulo)) * x.b + abs(math.cos(p.angulo)) * x.h, 3)) for x in p.lances}
        assert len(p.lances) == 2 and medidas == {(0.20, 0.40)}
        assert p.nasce_em == el.APOIOS_PILAR[3]
    sapatas = e.pavimentos[0].sapatas
    assert [(s.nome, s.origem, s.altura, s.desnivel_topo) for s in sapatas] == [("S1", (0, 0), 0.4, 0), ("S2", (5, 0), 0.4, 0), ("S3", (0, 4), 0.4, 0), ("S4", (5, 4), 0.4, 0)]
    assert all(abs(Polygon(s.contorno).area - 1.2 * 1.5) < 1e-6 and len(s.pilares) == 1 for s in sapatas)
    assert (e.fck, e.fck_pilares, e.fck_fundacoes, e.fundacao) == (30.0, 30.0, 25.0, "Sapatas")


def test_vigas_vao_ao_eixo_dos_pilares(armado):
    _f, piso, cobertura = armado.edificio.pavimentos
    for pav in (piso, cobertura):
        assert [v.nome for v in pav.vigas] == ["V1", "V2", "V3", "V4"] and {(v.b, v.h) for v in pav.vigas} == {(0.15, 0.40)}
        assert [v.pontos for v in pav.vigas] == [[(0, 0), (5, 0)], [(0, 4), (5, 4)], [(0, 0), (0, 4)], [(5, 0), (5, 4)]]
    assert [v.dfs for v in piso.vigas] == [0.10, 0, 0, 0] and not any(v.dfs for v in cobertura.vigas)


def test_lajes_bordo_e_furo(armado):
    piso, cobertura = armado.edificio.pavimentos[1:]
    l1, l2 = piso.lajes
    assert (l1.nome, l1.espessura, l1.rebaixo, l2.nome) == ("L1", 0.12, 0.0, "L2") and not cobertura.lajes
    assert _mesma_area(l1.contorno, se.caixa(0, 0, 5, 4))                 # até o eixo das vigas
    (furo,) = l1.furos
    assert _mesma_area(furo, se.caixa(2.0, 1.5, 3.0, 2.3))
    assert _mesma_area(l2.contorno, se.caixa(0, 4, 5, 5.275), 0.02)        # a varanda: do eixo da V2 à borda da laje
    soltos = [Polygon(l2.contorno).exterior.distance(Polygon(b.pontos + [b.pontos[0]]).exterior if len(b.pontos) > 2 else Polygon(l2.contorno).exterior) for b in piso.bordos]
    assert piso.bordos and max(soltos) < 1e-3
    assert max(q[1] for b in piso.bordos for q in b.pontos) == pytest.approx(5.275)


def test_o_que_nao_entra_fica_no_relatorio(armado):
    fora = armado.relatorio.fora
    assert fora[("IfcStair", "escada sem os degraus no desenho, ou com um degrau só: lance pelo comando Escada")] == 1 and sum(fora.values()) == 2       # a escada e a alvenaria; a porta é acabamento
    assert armado.relatorio.criados == {("Pilar", "concreto"): 4, ("Viga", "concreto"): 8, ("Laje", "concreto"): 2, ("Sapata", "concreto"): 4}


def test_o_modelo_montado_valida_grava_e_volta(armado, tmp_path):
    assert not _avisos_do_modelo(armado.edificio)
    p = Projeto(obra=Obra("Teste"), edificios=[armado.edificio])
    arquivo.salvar(p, tmp_path / "p.estructo")
    volta = arquivo.abrir(tmp_path / "p.estructo").edificios[0]
    assert volta.pavimentos[1].lajes == armado.edificio.pavimentos[1].lajes and volta.pilares == armado.edificio.pilares


def test_pilar_sobre_viga_e_viga_cortada_no_cruzamento(tmp_path):
    """O pilar que o arquivo começa no fundo da viga de transição nasce nela; a viga partida pela que a cruza volta a ser uma só."""
    a = se.Arquivo()
    for nome, z in (("Térreo", 0.0), ("Piso", 3.0), ("Topo", 6.0)):
        a.andar(nome, z)
    for k, (x, y) in enumerate(((0, 0), (8, 0), (4, -3), (4, 3)), 1):
        a.pilar(f"P{k}", x, y, 0.3, 0.3, 0.0, 3.0, andar="Piso")
    a.viga("V1", (0.15, 0), (7.85, 0), 0.20, 0.60, 3.0, andar="Piso")
    a.viga("V2", (4, -2.85), (4, -0.10), 0.20, 0.40, 3.0, andar="Piso")
    a.viga("V2", (4, 0.10), (4, 2.85), 0.20, 0.40, 3.0, andar="Piso")
    a.pilar("P9", 2, 0, 0.2, 0.3, 2.40, 6.0, andar="Topo")
    e = ei.importar(a.gravar(tmp_path / "t.ifc"), "T").edificio
    p9 = next(p for p in e.pilares if p.nome == "P9")
    assert p9.nasce_pavimento_id == e.pavimentos[1].id and p9.nasce_em == el.APOIOS_PILAR[1] and len(p9.lances) == 1
    assert [(v.nome, v.pontos) for v in e.pavimentos[1].vigas] == [("V1", [(0, 0), (8, 0)]), ("V2", [(4, -3), (4, 3)])]


def test_viga_curva_num_corpo_so(tmp_path):
    """Um quarto de círculo de raio 4 m e 20 cm de largura: o eixo fica a 4 m do centro em todos os vértices, com o comprimento do arco."""
    a = se.Arquivo()
    a.andar("Piso", 3.0)
    a.pilar("P1", 4, 0, 0.2, 0.2, 0.0, 3.0, andar="Piso")
    a.pilar("P2", 0, 4, 0.2, 0.2, 0.0, 3.0, andar="Piso")
    ang = [math.radians(90 * k / 12) for k in range(13)]
    a.placa("V1", [(r * math.cos(t), r * math.sin(t)) for r, lado in ((4.1, ang), (3.9, ang[::-1])) for t in lado], 3.0, 0.45, classe="IfcBeam", andar="Piso")
    (v,) = ei.importar(a.gravar(tmp_path / "c.ifc"), "C").edificio.pavimentos[-1].vigas
    assert (v.nome, v.b, v.h) == ("V1", 0.20, 0.45) and len(v.pontos) == 13
    assert all(math.hypot(*q) == pytest.approx(4.0, abs=2e-3) for q in v.pontos)
    assert sum(math.dist(p, q) for p, q in zip(v.pontos, v.pontos[1:])) == pytest.approx(math.pi / 2 * 4.0, rel=2e-3)


def test_marquise_em_volta_do_edificio_vira_duas_lajes(tmp_path):
    """A laje com um miolo não cabe num contorno: as duas partes dela somam a área desenhada, sem cobrir o miolo."""
    a = se.Arquivo()
    a.andar("Piso", 3.0)
    for k, (x, y) in enumerate(((0, 0), (6, 0), (0, 4), (6, 4)), 1):
        a.pilar(f"P{k}", x, y, 0.2, 0.2, 0.0, 3.0, andar="Piso")
    for k, (p, q) in enumerate((((0.1, 0), (5.9, 0)), ((0.1, 4), (5.9, 4)), ((0, 0.1), (0, 3.9)), ((6, 0.1), (6, 3.9))), 1):
        a.viga(f"V{k}", p, q, 0.2, 0.4, 3.0, andar="Piso")
    a.placa("L1", se.caixa(0.1, 0.1, 5.9, 3.9), 3.0, 0.10, andar="Piso")
    a.corpo("IfcSlab", "L2", se.caixa(-1, -1, 7, 5), (0, 0, 2.9), 0.10, furos=[se.caixa(-0.1, -0.1, 6.1, 4.1)], andar="Piso")
    lajes = ei.importar(a.gravar(tmp_path / "m.ifc"), "M").edificio.pavimentos[-1].lajes
    miolo = Polygon(se.caixa(0, 0, 6, 4))
    volta = [Polygon(x.contorno) for x in lajes if x.nome != "L1"]
    assert len(volta) == 2 and sum(q.area for q in volta) == pytest.approx(8 * 6 - 6 * 4, abs=0.02)
    assert all(q.is_valid and q.intersection(miolo).area < 0.01 for q in volta)


# --- pré-moldado ------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def pre(tmp_path_factory):
    return ei.importar(se.pre_moldado(tmp_path_factory.mktemp("ifc") / "pre.ifc"), "Pré", tabela_de_cargas={"COMERC": (1.0, 4.0)})


def test_pilar_pre_moldado_no_calice(pre):
    e = pre.edificio
    assert e.tipo_estrutura == pm.PRE_MOLDADA and [(p.nome, p.cota) for p in e.pavimentos] == [("FUND", 0.0), ("PISO", 4.0)]
    assert [(p.nome, p.x, p.y, p.altura_fundacao, p.calice_parede, p.moldada_no_local) for p in e.pilares] == [
        ("PP1-a", 0, 0, 0.60, 0.15, False), ("PP1-b", 6, 0, 0.60, 0.15, False), ("PP1-c", 0, 5.2, 0.60, 0.15, False), ("PP1-d", 6, 5.2, 0.60, 0.15, False)]
    # a base de 35 cm com o topo 65 cm abaixo do nível, que é o colarinho
    assert {(s.altura, s.desnivel_topo, len(s.pilares)) for s in e.pavimentos[0].sapatas} == {(0.35, 0.65, 1)}


def test_viga_com_dente_e_consolo(pre):
    e, piso = pre.edificio, pre.edificio.pavimentos[1]
    (va, vb, *_outras) = piso.vigas
    assert (va.nome, va.b, va.h, va.pontos, va.dfs) == ("VP1-a", 0.30, 0.60, [(0, 0), (6, 0)], 0.20) and vb.pontos == [(0, 5.2), (6, 5.2)]
    assert (va.dente_inicio_c, va.dente_inicio_h, va.dente_fim_c, va.dente_fim_h) == (0.25, 0.30, 0.25, 0.30)
    (familia,) = e.familias_consolo
    assert (familia.nome, familia.b, familia.comprimento, familia.h_ponta, familia.h_misula) == ("C1", 0.30, 0.25, 0.40, 0.0)
    assert len(piso.consolos) == 4 and {c.rebaixo for c in piso.consolos} == {0.62}
    for c in piso.consolos:                                       # cada um sai da face do pilar dele, para dentro do vão
        p = next(q for q in e.pilares if q.id == c.hospedeiro_id)
        onde = cs.lugar(e, piso, c)
        s = 1 if p.x == 0 else -1
        assert onde.face == pytest.approx((p.x + s * 0.20, p.y)) and onde.direcao == pytest.approx((s, 0), abs=1e-9)


def test_paineis_capa_e_cargas(pre):
    (laje,) = pre.edificio.pavimentos[1].lajes
    n = laje.nervura
    assert (laje.nome, laje.tipo, laje.espessura, n.capa, n.angulo) == ("L1", el.ALVEOLAR, 0.20, 0.05, 90.0)
    assert (n.painel.nome, n.painel.fabricante, len(n.painel.alveolos)) == ("LP15", "FAB", se.FUROS_DO_PAINEL)
    assert n.painel.area == pytest.approx(1.25 * 0.15 - se.FUROS_DO_PAINEL * 0.10 * 0.07, abs=1e-5)       # os alvéolos do arquivo
    assert len(n.paineis) == 4                                                                         # sem painel cortado: a sobra é concretada
    assert [(c.natureza, c.valor) for c in laje.cargas] == [("Permanente", 1.0), ("Variável", 4.0)]
    assert all("fck de saque" in x for x in _avisos_do_modelo(pre.edificio)) and not pre.relatorio.fora


def test_sem_tabela_a_carga_entra_toda_permanente_com_aviso(tmp_path):
    r = ei.importar(se.pre_moldado(tmp_path / "p.ifc"), "P")
    (laje,) = r.edificio.pavimentos[1].lajes
    assert [(c.natureza, c.valor) for c in laje.cargas] == [("Permanente", 5.0)]
    assert any("COMERC" in a and "permanente" in a for a in r.avisos)


def test_painel_cheio_ganha_alveolos_supostos(tmp_path, monkeypatch):
    """D-4591: 15 cm de altura deixam alvéolo de 9 cm; em 1,25 m cabem 9 com 4 cm entre eles."""
    original = se.Arquivo.corpo
    monkeypatch.setattr(se.Arquivo, "corpo", lambda self, *a, **k: original(self, *a, **(k | ({"furos": ()} if a[1] == "PL" else {}))))
    r = ei.importar(se.pre_moldado(tmp_path / "p.ifc"), "P")
    s = r.edificio.pavimentos[1].lajes[0].nervura.painel
    assert len(s.alveolos) == 9 and max(y for _x, y in s.alveolos[0]) - min(y for _x, y in s.alveolos[0]) == pytest.approx(0.09, abs=1e-3)
    assert any("alvéolos supostos" in a for a in r.avisos)


# --- aço, sozinho e com concreto ---------------------------------------------------------------------------------------------------
def test_aco_sai_igual_ao_da_leitura_dedicada(tmp_path):
    from estructo.bim import leitura_aco_ifc as la
    si.gravar(tmp_path / "a.ifc")
    r = ei.importar(str(tmp_path / "a.ifc"), "Aço")
    direto, _avisos = la.edificio(str(tmp_path / "a.ifc"), "Aço")
    e = r.edificio
    assert e.tipo_estrutura == pm.METALICA and [p.cota for p in e.pavimentos] == [p.cota for p in direto.pavimentos]
    assert [(p.x, p.y, p.lances[0].perfil) for p in e.pilares] == [(p.x, p.y, p.lances[0].perfil) for p in direto.pilares]
    assert r.relatorio.criados[("Pilar", "aço")] == 2 and r.relatorio.criados[("Viga", "aço")] == 1 and not r.relatorio.fora


def _com_concreto(caminho, pecas) -> str:
    import ifcopenshell
    si.gravar(caminho)
    f = ifcopenshell.open(str(caminho))
    a = se.Arquivo(f=f, contexto=f.by_type("IfcGeometricRepresentationContext")[0])
    pecas(a)
    return a.gravar(caminho)


def test_aco_com_laje_e_sapata_de_concreto(tmp_path):
    def pecas(a):
        for x in (0.0, 6.0):
            a.corpo("IfcFooting", "S", se.ret(1.0, 1.0), (x, 0, -0.525), 0.5)
    r = ei.importar(_com_concreto(tmp_path / "m.ifc", pecas), "M")
    e = r.edificio
    assert e.tipo_estrutura == pm.METALICA and len(e.pilares) == 2
    assert [(s.origem, s.altura, len(s.pilares)) for s in e.pavimentos[0].sapatas] == [((0, 0), 0.5, 1), ((6, 0), 0.5, 1)]


def test_concreto_com_aco_em_cima(tmp_path):
    """A estrutura mista: o pórtico de aço entra no edifício de concreto, sem mexer na cota dos pavimentos dele."""
    def pecas(a):
        for k, x in enumerate((0.0, 6.0), 1):
            a.pilar(f"P{k}", x, 5.0, 0.3, 0.3, 0.0, 2.95, material="Concreto C30")
        a.viga("V1", (0.15, 5.0), (5.85, 5.0), 0.2, 0.5, 2.95, material="Concreto C30")
    r = ei.importar(_com_concreto(tmp_path / "m.ifc", pecas), "M")
    e = r.edificio
    assert e.tipo_estrutura == pm.MOLDADA_NO_LOCAL
    assert sorted((p.nome, p.x, p.y, bool(p.lances[0].perfil)) for p in e.pilares) == [("P1", 0, 5, False), ("P1M", 0, 0, True), ("P2", 6, 5, False), ("P2M", 6, 0, True)]
    piso = e.pavimentos[-1]
    assert piso.cota == pytest.approx(2.95) and [(v.nome, bool(v.perfil)) for v in piso.vigas] == [("V1", False), ("V1M", True)]
    assert piso.vigas[1].dfs == pytest.approx(0.05)                # o topo da viga de aço está em 2,90
    assert len({x.id for p in e.pavimentos for x in p.vigas} | {p.id for p in e.pilares}) == 6 and e.detalhamentos_metalicos


# --- ida e volta do edifício-exemplo ------------------------------------------------------------------------------------------------
def test_ida_e_volta_do_edificio_exemplo(tmp_path):
    """O edifício-exemplo exportado em IFC e montado de volta: as mesmas vigas, pilares, lajes e fundações, nos mesmos eixos."""
    from estructo.bim import exportar_ifc as ex
    original = arquivo.abrir(Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    ex.exportar_edificio(original, str(tmp_path / "e.ifc"))
    volta = ei.importar(str(tmp_path / "e.ifc"), "Volta").edificio
    assert len(volta.pilares) == len(original.pilares)
    for a in original.pilares:
        b = min(volta.pilares, key=lambda p: math.dist((p.x, p.y), (a.x, a.y)))
        assert a.nome == b.nome
    for pav in original.pavimentos:
        outro = min(volta.pavimentos, key=lambda p: abs(p.cota - pav.cota))
        assert outro.cota == pytest.approx(pav.cota, abs=1e-3)
        retas = lambda p: sorted((v.nome, v.b, v.h) for v in p.vigas if not v.nome.startswith("VA"))
        assert retas(pav) == retas(outro)
        assert [(x.nome, x.espessura, x.rebaixo, len(x.furos)) for x in pav.lajes if pav.nome == "Tipo"] == [(x.nome, x.espessura, x.rebaixo, len(x.furos)) for x in outro.lajes if pav.nome == "Tipo"]
        for a in pav.lajes:
            # na cobertura a V20 invertida corta a laje em duas no arquivo (L2 e L2b)
            b = unary_union([Polygon(x.contorno) for x in outro.lajes if x.nome.rstrip("b") == a.nome])
            assert Polygon(a.contorno).symmetric_difference(b).area < 0.03 * b.area
        assert len(pav.blocos) == len(outro.blocos) and len(pav.sapatas) == len(outro.sapatas)
        assert sum(len(b.estacas) for b in pav.blocos) == sum(len(b.estacas) for b in outro.blocos)


# --- recusas e geometria ------------------------------------------------------------------------------------------------------------
def test_recusa_arquivo_ruim_ou_sem_estrutura(tmp_path):
    (tmp_path / "ruim.ifc").write_text("nada", encoding="utf-8")
    with pytest.raises(ei.ErroEdificioIFC):
        ei.importar(str(tmp_path / "ruim.ifc"))
    a = se.Arquivo()
    a.andar("Térreo", 0.0)
    a.corpo("IfcDoor", "Porta", se.ret(0.8, 0.05), (0, 0, 0), 2.1, andar="Térreo", material="")
    with pytest.raises(ei.ErroEdificioIFC, match="não tem"):
        ei.importar(a.gravar(tmp_path / "porta.ifc"))


def test_corte_de_malha_com_furo():
    """Um tubo quadrado 1,00 × 1,00 com vão de 0,60: o corte tem 1,00 − 0,36 m²."""
    fora, dentro = se.ret(1, 1), se.ret(0.6, 0.6)
    v = np.array([(*p, z) for z in (0.0, 2.0) for p in (*fora, *dentro)], float)
    t = []
    for base in (0, 4):
        for k in range(4):
            a, b = base + k, base + (k + 1) % 4
            t += [(a, b, b + 8), (a, b + 8, a + 8)]
    for z in (0, 8):
        for k in range(4):
            a, b = z + k, z + (k + 1) % 4
            t += [(a, b, b + 4), (a, b + 4, a + 4)]
    c = gm.corte(v, np.array(t), 2, 0.7)
    assert c.area == pytest.approx(0.64) and len(c.interiors) == 1


# --- a tela -------------------------------------------------------------------------------------------------------------------------
def _janela(qtbot):
    pytest.importorskip("PySide6")
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    from tools.bench.capturar_met21b import galpao
    return _janela_com(qtbot, galpao()[0])


def test_o_comando_mostra_a_previa_e_cria(qtbot, tmp_path, monkeypatch):
    j = _janela(qtbot)
    from estructo_ui.janelas import montar_ifc
    from estructo_ui.principal import edificio_do_ifc
    caminho, n, vista = se.armado(tmp_path / "residencia.ifc"), len(j.projeto.edificios), []

    def aceitar(dialogo):
        vista.append(dialogo)
        dialogo.nome.setText("Casa")
        return True
    monkeypatch.setattr(montar_ifc.JanelaMontarIFC, "exec", lambda _d: False)
    assert not edificio_do_ifc.importar(j, caminho) and len(j.projeto.edificios) == n                # cancelou: nada muda
    monkeypatch.setattr(montar_ifc.JanelaMontarIFC, "exec", aceitar)
    assert edificio_do_ifc.importar(j, caminho) and [e.nome for e in j.projeto.edificios[n:]] == ["Casa"]
    (d,) = vista
    linhas = lambda t: [[t.item(r, c).text() for c in range(t.columnCount())] for r in range(t.rowCount())]
    assert ["Pilares", "Concreto", "4"] in linhas(d.criados) and ["1º piso", "3,00", "4", "4", "2", "", "", ""] in linhas(d.pavimentos)
    assert "escada" in d.notas.toPlainText()
    d.nome.setText(j.projeto.edificios[0].nome)
    assert not d.barra.botao_aplicar.isEnabled() and "já tem" in d.barra.motivo.text()
    j.pilha_configuracoes.undo()
    assert len(j.projeto.edificios) == n


# --- a conta peça por peça (revisão independente) ------------------------------------------------------------------------------------
def _quadro(a, pilares=True):
    a.andar("T", 0.0)
    a.andar("P1", 3.0)
    for k, (x, y) in enumerate(((0, 0), (6, 0), (0, 4), (6, 4)) if pilares else (), 1):
        a.pilar(f"P{k}", x, y, 0.3, 0.3, 0, 3, andar="P1")
    return a


def _montar(a, pasta):
    return ei.importar(a.gravar(pasta / "x.ifc"), "Teste")


I_40X60 = [(-.2, -.6), (.2, -.6), (.2, -.45), (.06, -.45), (.06, -.15), (.2, -.15), (.2, 0), (-.2, 0), (-.2, -.15), (-.06, -.15), (-.06, -.45), (-.2, -.45)]
# alma de 20 cm e aba de baixo de 20 cm de altura só do lado direito de quem vai do início para o fim
L_40X60 = [(-.2, -.6), (.2, -.6), (.2, 0), (0, 0), (0, -.4), (-.2, -.4)]
CALHA_60X50 = [(-.3, -.5), (.3, -.5), (.3, 0), (.2, 0), (.2, -.35), (-.2, -.35), (-.2, 0), (-.3, 0)]


@pytest.mark.parametrize(("contorno", "medidas"), [
    (I_40X60, {"secao_peca": "I", "b": .4, "h": .6, "peca_alma": .12, "peca_bs": .4, "peca_hs": .15, "peca_ms": 0, "peca_bi": .4, "peca_hi": .15, "peca_mi": 0}),
    (L_40X60, {"secao_peca": "L invertido", "b": .4, "h": .6, "peca_alma": .2, "peca_hi": .2, "peca_lado": "Direita"}),
    (CALHA_60X50, {"secao_peca": "Calha", "b": .6, "h": .5, "peca_alma": .1, "peca_hi": .15})])
@pytest.mark.parametrize("volta", [False, True])
def test_secao_da_viga_pre_moldada(tmp_path, contorno, medidas, volta):
    """A seção entra com as medidas do desenho, e a peça desenhada no sentido contrário fica com a aba do mesmo lado da planta."""
    from estructo.geometria import secoes_pecas as sp
    a = _quadro(se.Arquivo())
    origem, x, y = ((5.85, 0, 3), (-1, 0, 0), (0, -1, 0)) if volta else ((0.15, 0, 3), (1, 0, 0), (0, 1, 0))
    a.corpo("IfcBeam", "V1", contorno, origem, 5.7, x, y, andar="P1", Pset_PrecastConcreteElementGeneral={"CastingMethod": "PRECAST"})
    r = _montar(a, tmp_path)
    (v,) = r.edificio.pavimentos[1].vigas
    esperado = medidas | ({"peca_lado": "Esquerda"} if volta and "peca_lado" in medidas else {})
    assert {k: getattr(v, k) for k in medidas} == pytest.approx(esperado) if "peca_lado" not in medidas else {k: getattr(v, k) for k in medidas} == esperado
    assert v.pontos == [(0, 0), (6, 0)] and Polygon(sp.contorno(sp.da_viga(v), v.b, v.h)).area == pytest.approx(Polygon(contorno).area, abs=1e-6)
    assert not r.avisos and not r.relatorio.fora


def test_o_que_entra_diferente_do_arquivo_sai_com_aviso(tmp_path):
    a = _quadro(se.Arquivo())
    a.corpo("IfcBeam", "V1", I_40X60, (.15, 0, 3), 5.7, (1, 0, 0), (0, 1, 0), andar="P1")
    a.corpo("IfcBeam", "V2", [(0, 0), (5.7, 0), (5.7, -.4), (0, -.8)], (.15, 4.1, 3), .2, (0, -1, 0), (1, 0, 0), andar="P1")          # mísula de 80 a 40 cm
    a.corpo("IfcColumn", "P8", se.ret(.8, .8), (2, 2, 0), 3., furos=[se.ret(.4, .4)], andar="P1")
    a.corpo("IfcColumn", "P9", [(-.1, 0), (.1, 0), (.4, 3), (-.4, 3)], (4, 2, 0), .3, (0, -1, 0), (1, 0, 0), andar="P1")
    r = _montar(a, tmp_path)
    avisos = "\n".join(r.avisos)
    for trecho, nome in (("não são retangulares", "P1 V1"), ("largura variável", "P1 V2"), ("vazados", "P8"), ("seção muda", "P9")):
        assert any(trecho in x and x.endswith(nome) for x in r.avisos), avisos
    v2 = r.edificio.pavimentos[1].vigas[1]
    alturas = [next((t["h"] for t in v2.secoes_trecho if t["trecho"] == k), v2.h) for k in range(4)]
    assert alturas == pytest.approx([.75, .65, .55, .45], abs=2e-3)                                  # o meio de cada quarto de 80 a 40 cm


def test_parede_com_porta_vira_um_pilar_de_cada_lado(tmp_path):
    a = _quadro(se.Arquivo())
    a.corpo("IfcWall", "PAR1", [(-2.5, 0), (-.5, 0), (-.5, 2.1), (.5, 2.1), (.5, 0), (2.5, 0), (2.5, 3), (-2.5, 3)], (3, 2, 0), .2, (0, 1, 0), (-1, 0, 0), andar="P1")
    r = _montar(a, tmp_path)
    novos = [p for p in r.edificio.pilares if p.titulo_tqs == "PAR1"]
    assert sorted((p.x, round(p.y, 3), p.lances[0].b, p.lances[0].h) for p in novos) == [(1.5, 2.1, 2.0, 0.2), (4.5, 2.1, 2.0, 0.2)]
    assert any("abertura" in x for x in r.avisos)


def test_pecas_sem_desenho_armaduras_e_material_com_aco_no_nome(tmp_path):
    a = _quadro(se.Arquivo(), pilares=False)
    a.pilar("P1", 0, 0, .3, .3, 0, 3, andar="P1", material="Concreto armado, aço CA-50")
    f = a.f
    e = f.create_entity("IfcBeam", GlobalId=a.novo_id(), OwnerHistory=a.dono, Name="V99")
    f.createIfcRelContainedInSpatialStructure(a.novo_id(), a.dono, None, None, [e], a.andares["P1"])
    a.corpo("IfcReinforcingBar", "N1", se.ret(.02, .02), (0, 0, 0), 3., andar="P1")
    a.corpo("IfcBeam", "PT", se.ret(.2, .3), (8, 8, 0), 3., andar="P1")                                 # a viga em pé é pilar
    r = _montar(a, tmp_path)
    assert [(p.nome, p.perfil if hasattr(p, "perfil") else "") for p in r.edificio.pilares] == [("P1", ""), ("P2", "")]
    assert dict(r.relatorio.fora) == {("IfcBeam", "sem desenho no arquivo"): 1, ("IfcReinforcingBar", "armadura: dimensione e detalhe no programa"): 1}


def test_sem_fundacao_o_primeiro_lance_fica(tmp_path):
    a = se.Arquivo()
    for n, z in (("Térreo", 0.), ("P1", 3.), ("P2", 6.)):
        a.andar(n, z)
    for i, n in enumerate(("P1", "P2")):
        for k, x in enumerate((0, 6), 1):
            a.pilar(f"P{k}", x, 0, .3, .3, 3 * i, 3 * i + 3, andar=n)
        a.viga("V1", (.15, 0), (5.85, 0), .2, .5, 3. * i + 3, andar=n)
    a.corpo("IfcBeam", "VI", [(0, 0), (5.7, 1.5), (5.7, 1.), (0, -.5)], (.15, 3, 3), .2, (0, -1, 0), (1, 0, 0), andar="P1")          # inclinada: não cria nível
    e = _montar(a, tmp_path).edificio
    assert [(p.nome, p.cota) for p in e.pavimentos] == [("Térreo", 0), ("P1", 3), ("P2", 6)]
    assert [len(p.lances) for p in e.pilares] == [2, 2]


def test_paredes_de_concreto_no_edificio_de_aco(tmp_path):
    import ifcopenshell
    caminho = str(si.gravar(tmp_path / "aco.ifc") or tmp_path / "aco.ifc")
    f = ifcopenshell.open(caminho)
    a = se.Arquivo(f=f, contexto=f.by_type("IfcGeometricRepresentationContext")[0])
    a.corpo("IfcWall", "PAR1", se.ret(3, .2), (3, 3, 0), 2.9)
    a.corpo("IfcBuildingElementProxy", "Caixa", se.ret(1, 1), (3, 8, 0), 1.)
    r = _montar(a, tmp_path)
    assert r.edificio.tipo_estrutura == pm.METALICA
    parede = next(p for p in r.edificio.pilares if p.nome == "PAR1")
    assert (parede.x, parede.y, parede.lances[0].b, parede.lances[0].h, bool(parede.lances[0].perfil)) == (3, 3, 3.0, 0.2, False)
    assert sum(r.relatorio.fora.values()) == 1


def test_coordenadas_de_topografia_e_predios(tmp_path):
    """Girado 30° a 7 000 km da origem: as medidas continuam as do desenho, ao milímetro."""
    a, ang, (ox, oy) = se.Arquivo(), math.radians(30), (500000., 7000000.)
    R = lambda x, y: (ox + x * math.cos(ang) - y * math.sin(ang), oy + x * math.sin(ang) + y * math.cos(ang))
    a.andar("T", 0.)
    a.andar("P1", 3.)
    for k, (x, y) in enumerate(((0, 0), (6, 0)), 1):
        a.corpo("IfcColumn", f"P{k}", se.ret(.3, .3), (*R(x, y), 0), 3., (0, 0, 1), (math.cos(ang), math.sin(ang), 0), andar="P1")
    a.viga("V1", R(.15, 0), R(5.85, 0), .2, .5, 3., andar="P1")
    r = _montar(a, tmp_path)
    (v,), (p1, p2) = r.edificio.pavimentos[1].vigas, r.edificio.pilares
    assert math.dist(*v.pontos) == pytest.approx(6, abs=1e-3) and math.dist((p1.x, p1.y), (p2.x, p2.y)) == pytest.approx(6, abs=1e-3)
    assert {(x.b, x.h) for p in (p1, p2) for x in p.lances} == {(.3, .3)} and max(abs(p1.x), abs(p1.y)) < 10
    assert any("topografia" in x for x in r.avisos)


def test_toda_peca_de_concreto_entra_ou_aparece_no_relatorio(armado, tmp_path):
    a = _quadro(se.Arquivo("TQS"), pilares=False)
    for n, x in enumerate((0., 6.), 1):
        a.pilar("P", x, 0, .4, .3, 0, 3, andar="P1", **se._tqs(f"PP{n}", n, "P1"))
    a.viga("V", (.22, 0), (5.78, 0), .3, .6, 3., andar="P1", **se._tqs("VP1", 10, "P1", Secao="30x60"))
    a.viga("V", (2, .9), (2.2, .9), .3, .3, 3., andar="P1", **se._tqs("VP1", 10, "P1", Secao="30x60"))      # mesmo número, fora do eixo
    r = _montar(a, tmp_path)
    assert dict(r.relatorio.fora) == {("IfcBeam", "pedaço solto, com o nome de outra viga"): 1}
    assert len(r.relatorio.contadas) == 4


def _lado(pontos):
    """Contorno (ao longo do eixo, cota) de uma viga de 20 cm de largura em y = 0."""
    return pontos, (.15, .1, 3), .2, (0, -1, 0), (1, 0, 0)


PRE = {"Pset_PrecastConcreteElementGeneral": {"CastingMethod": "PRECAST"}}


@pytest.mark.parametrize(("contorno", "texto"), [
    ([(0, 0), (5.7, 0), (5.7, -.9), (3.5, -.9), (3.5, -.5), (0, -.5)], "diferença de volume"),                          # degrau na altura
    ([(0, -.3), (.3, -.3), (.3, 0), (5.7, 0), (5.7, -.6), (0, -.6)], "recorte por cima"),
    ([(0, 0), (5.7, 0), (5.7, -.4), (0, -.9)], "diferença de volume")])                                                    # mísula
def test_viga_pre_moldada_que_nao_cabe_numa_secao_so_sai_com_aviso(tmp_path, contorno, texto):
    a = _quadro(se.Arquivo())
    a.corpo("IfcBeam", "V1", *_lado(contorno), andar="P1", **PRE)
    avisos = _montar(a, tmp_path).avisos
    assert any(texto in x and x.endswith("P1 V1") for x in avisos), avisos


def test_viga_i_pre_moldada_com_blocos_nas_pontas(tmp_path):
    a = _quadro(se.Arquivo())
    for x0, x1, c in ((.15, 1.15, se.caixa(-.2, -.6, .2, 0)), (1.15, 4.85, I_40X60), (4.85, 5.85, se.caixa(-.2, -.6, .2, 0))):
        a.corpo("IfcBeam", "V1", c, (x0, 0, 3), x1 - x0, (1, 0, 0), (0, 1, 0), andar="P1", **(PRE | se._tqs("VP1", 10, "P1", Secao="I")))
    a.f.by_type("IfcApplication")[0].ApplicationFullName = "TQS"
    r = _montar(a, tmp_path)
    (v,) = r.edificio.pavimentos[1].vigas
    assert (v.secao_peca, v.b, v.h, v.peca_alma, v.peca_macico) == ("I", .4, .6, .12, 1.0) and not r.avisos


def test_viga_com_degrau_de_largura_e_furo_na_alma(tmp_path):
    a = _quadro(se.Arquivo())
    a.corpo("IfcBeam", "V1", [(0, -.1), (3.85, -.1), (3.85, -.2), (5.7, -.2), (5.7, .2), (3.85, .2), (3.85, .1), (0, .1)], (.15, 0, 2.5), .5, andar="P1")
    a.corpo("IfcBeam", "V2", [(0, 0), (5.7, 0), (5.7, -.6), (0, -.6)], (.15, 4.1, 3), .2, (0, -1, 0), (1, 0, 0), andar="P1", furos=[se.caixa(2, -.45, 2.4, -.15)])
    r = _montar(a, tmp_path)
    v1, v2 = r.edificio.pavimentos[1].vigas
    assert (v1.b, [(t["trecho"], t["b"]) for t in v1.secoes_trecho]) == (.2, [(1, .4)]) and v1.pontos == [(0, 0), (4, 0), (6, 0)]
    assert (v2.b, v2.h) == (.2, .6) and any("furo na alma" in x and x.endswith("P1 V2") for x in r.avisos)


def test_janela_fora_da_meia_altura_e_capitel_saem_com_aviso(tmp_path):
    a = _quadro(se.Arquivo())
    a.corpo("IfcWall", "PAR1", se.caixa(-2.5, 0, 2.5, 3), (3, 2, 0), .2, (0, 1, 0), (-1, 0, 0), andar="P1", furos=[se.caixa(-1, 1.6, 1, 2.6)])
    a.corpo("IfcColumn", "P9", [(-.2, 0), (.2, 0), (.2, 2.4), (.6, 2.4), (.6, 2.65), (.2, 2.65), (.2, 3), (-.2, 3)], (3, 3.5, 0), .3, (0, -1, 0), (1, 0, 0), andar="P1")
    avisos = _montar(a, tmp_path).avisos
    assert any("janela" in x and x.endswith("PAR1") for x in avisos) and any("seção muda" in x and x.endswith("P9") for x in avisos), avisos


def test_pilares_que_nascem_em_viga_nao_escondem_o_terreo(tmp_path):
    """Dois pilares desde o chão e três que nascem na viga do 1º piso, sem fundação no arquivo."""
    a = se.Arquivo()
    for n, z in (("T", 0.), ("P1", 3.), ("P2", 6.), ("P3", 9.)):
        a.andar(n, z)
    for i, n in enumerate(("P1", "P2", "P3")):
        for k, x in enumerate((0, 12, 3, 6, 9) if i else (0, 12), 1):
            a.pilar(f"P{k}", x, 0, .3, .3, 3 * i, 3 * i + 3, andar=n)
        a.viga("V1", (.15, 0), (11.85, 0), .3, .5 if i else 1., 3. * i + 3, andar=n)
    r = _montar(a, tmp_path)
    e = r.edificio
    assert [p.nome for p in e.pavimentos] == ["T", "P1", "P2", "P3"] and not r.avisos
    assert [len(p.lances) for p in e.pilares] == [3, 3, 2, 2, 2]


@pytest.mark.parametrize("corpos", [1, 2])
@pytest.mark.parametrize(("meio", "fim"), [(3.6, 3.0), (3.6, 3.6)])
def test_telhado_de_duas_aguas_e_rampa_com_patamar(tmp_path, corpos, meio, fim):
    """Duas vigas de 6 m, num corpo só ou em dois, que mudam de inclinação no pilar do meio: cada uma fica com a dela."""
    a = se.Arquivo()
    a.andar("T", 0.)
    a.andar("P1", 3.)
    for k, (x, z) in enumerate(((0, 3.), (6, meio), (12, fim)), 1):
        a.pilar(f"P{k}", x, 0, .3, .3, 0, z - .5, andar="P1")
    partes = [[(0, 3.), (6, meio), (12, fim)]] if corpos == 1 else [[(0, 3.), (6, meio)], [(6, meio), (12, fim)]]
    for q in partes:
        a.corpo("IfcBeam", "V1", [*q, *((x, z - .5) for x, z in reversed(q))], (0, .1, 0), .2, (0, -1, 0), (1, 0, 0), andar="P1")
    r = _montar(a, tmp_path)
    vigas = sorted((v for p in r.edificio.pavimentos for v in p.vigas), key=lambda v: v.pontos[0])
    cota = {v.id: p.cota for p in r.edificio.pavimentos for v in p.vigas}
    topo = lambda v, fim: cota[v.id] - (v.dfs if v.dfs_fim is None or not fim else v.dfs_fim)
    assert [(v.pontos[0][0], v.pontos[-1][0]) for v in vigas] == [(0, 6), (6, 12)]
    assert [x for v in vigas for x in (topo(v, False), topo(v, True))] == pytest.approx([3., meio, meio, fim], abs=5e-3)
    assert [x for x in r.avisos if "topo em outra altura" in x or "volume" in x] == [] and len(r.avisos) == (corpos == 1)


@pytest.mark.parametrize(("topos", "vao"), [((5., 5.9, 5.), 10.), ((5., 6.2, 5.), 10.), ((5., 7.5, 5.), 10.), ((3., 3.6, 4.2, 4.8), 6.)])
def test_telhado_inclinado_apoia_em_todos_os_pilares(tmp_path, topos, vao):
    """Uma e duas águas com mais de 1 m entre os topos: um pavimento só, e cada ponta de viga no centro do pilar dela, no topo dele."""
    a = se.Arquivo()
    a.andar("T", 0.)
    a.andar("P1", topos[0])
    for k, z in enumerate(topos):
        a.pilar(f"P{k + 1}", vao * k, 0, .3, .3, 0, z, andar="P1")
    for k, (z0, z1) in enumerate(itertools.pairwise(topos)):
        i, c = (z1 - z0) / vao, [(vao * k + .15, z0 + .15 * (z1 - z0) / vao), (vao * k + vao - .15, z1 - .15 * (z1 - z0) / vao)]
        assert i
        a.corpo("IfcBeam", f"V{k + 1}", [*c, *((x, z - .5) for x, z in reversed(c))], (0, .1, 0), .2, (0, -1, 0), (1, 0, 0), andar="P1")
    r = _montar(a, tmp_path)
    (_t, piso) = r.edificio.pavimentos
    nos = [(vao * k, z) for k, z in enumerate(topos)]
    esperadas = [(nos[0], nos[-1])] if topos[-1] > topos[-2] else list(itertools.pairwise(nos))                       # uma água: a viga é contínua
    assert [(v.pontos[0][0], v.pontos[-1][0]) for v in piso.vigas] == [(p[0], q[0]) for p, q in esperadas]
    assert [piso.cota - p.desnivel_topo for p in r.edificio.pilares] == pytest.approx(topos, abs=2e-3)
    assert [piso.cota - d for v in piso.vigas for d in (v.dfs, v.dfs_fim)] == pytest.approx([n[1] for par in esperadas for n in par], abs=2e-3)
    assert not r.avisos and not _avisos_do_modelo(r.edificio)


@pytest.mark.parametrize("lado", [.3, .6])
@pytest.mark.parametrize("sobe", [0.9, 1.2, 2.0])
def test_vigas_do_beiral_a_cumeeira_ficam_ligadas(tmp_path, sobe, lado):
    """Beiral em 6,00 e cumeeira `sobe` acima, com a viga inclinada do meio apoiada na do beiral e na da cumeeira, e não em pilar."""
    a = se.Arquivo()
    for n, z in (("T", 0.), ("P1", 3.), ("COB", 6.)):
        a.andar(n, z)
    for i, x in enumerate((0, 8, 16)):
        for j, y in enumerate((0, 6)):
            a.pilar(f"P{2 * i + j + 1}", x, y, lado, lado, 0, 6 + (sobe if x == 8 else 0), andar="COB")
        a.viga(f"V{i + 1}", (x, lado / 2), (x, 6 - lado / 2), .2, .5, 3., andar="P1")
        a.viga(f"VT{i + 1}", (x, lado / 2), (x, 6 - lado / 2), .2, .5, 6 + (sobe if x == 8 else 0), andar="COB")
    for n, (x0, x1) in (("VI1", (0, 8)), ("VI2", (16, 8))):
        d = 1 if x1 > x0 else -1
        c = [(x0 + d * .1, 6 + sobe * .1 / 8), (x1 - d * .1, 6 + sobe * 7.9 / 8)]
        a.corpo("IfcBeam", n, [*c, *((x, z - .4) for x, z in reversed(c))], (0, 3.1, 0), .2, (0, -1, 0), (1, 0, 0), andar="COB")
    r = _montar(a, tmp_path)
    assert [p.nome for p in r.edificio.pavimentos] == ["T", "P1", "COB"] and not r.avisos
    cob = r.edificio.pavimentos[2]
    pontas = {v.nome: sorted((v.pontos[0][0], v.pontos[-1][0])) for v in cob.vigas}
    assert (pontas["VI1"], pontas["VI2"]) == ([0, 8], [8, 16])
    assert cob.cota - next(v for v in cob.vigas if v.nome == "VT2").dfs == pytest.approx(6 + sobe, abs=2e-3)


@pytest.mark.parametrize("com_viga_em_cima", [True, False])
def test_pe_da_rampa_nao_apoia_na_viga_do_piso_de_cima(tmp_path, com_viga_em_cima):
    """A rampa sobe de 3,00 a 6,00: o pé está na viga do P1, 3 m abaixo da viga do P2 que passa no mesmo lugar da planta."""
    a = se.Arquivo()
    for n, z in (("T", 0.), ("P1", 3.), ("P2", 6.)):
        a.andar(n, z)
    for i, x in enumerate((0, 8, 16)):
        for j, y in enumerate((0, 6)):
            a.pilar(f"P{2 * i + j + 1}", x, y, .3, .3, 0, 6, andar="P2")
        a.viga(f"V{i + 1}", (x, .15), (x, 5.85), .2, .5, 3., andar="P1")
        if x != 8 or com_viga_em_cima:
            a.viga(f"U{i + 1}", (x, .15), (x, 5.85), .2, .5, 6., andar="P2")
    c = [(8.1, 3 + 3 * .1 / 8), (15.9, 6 - 3 * .1 / 8)]
    a.corpo("IfcBeam", "R1", [*c, *((x, z - .4) for x, z in reversed(c))], (0, 3.1, 0), .2, (0, -1, 0), (1, 0, 0), andar="P2")
    r = _montar(a, tmp_path)
    rampa = next(v for p in r.edificio.pavimentos for v in p.vigas if v.nome == "R1")
    assert sorted((rampa.pontos[0][0], rampa.pontos[-1][0])) == [pytest.approx(8.1, abs=2e-3), 16]                     # o pé não vai ao eixo da U2
    assert any("outro pavimento; ligue as duas" in x and "R1 (P1 V2)" in x for x in r.avisos)


def test_duas_aguas_so_com_oitoes_e_pilar_largo(tmp_path):
    """As inclinadas chegam aos pilares da cumeeira, e não à viga dela, que começa na outra face do pilar."""
    a = se.Arquivo()
    a.andar("T", 0.)
    a.andar("COB", 5.)
    for i, x in enumerate((0, 8, 16)):
        topo = 6.4 if x == 8 else 5.
        for j, y in enumerate((0, 6)):
            a.pilar(f"P{2 * i + j + 1}", x, y, .6, .6, 0, topo, andar="COB")
        a.viga(f"V{i + 1}", (x, .3), (x, 5.7), .2, .5, topo, andar="COB")
    for k, (x0, x1) in enumerate(((0, 8), (16, 8))):
        d = 1 if x1 > x0 else -1
        c = [(x0 + d * .3, 5 + 1.4 * .3 / 8), (x1 - d * .3, 5 + 1.4 * 7.7 / 8)]
        for y in (0, 6):
            a.corpo("IfcBeam", f"VI{k}{y}", [*c, *((x, z - .4) for x, z in reversed(c))], (0, y + .1, 0), .2, (0, -1, 0), (1, 0, 0), andar="COB")
    r = _montar(a, tmp_path)
    assert [p.nome for p in r.edificio.pavimentos] == ["T", "COB"] and not r.avisos
    assert sorted((v.pontos[0][0], v.pontos[-1][0]) for v in r.edificio.pavimentos[1].vigas if v.nome.startswith("VI")) == [(0, 8), (0, 8), (8, 16), (8, 16)]


def test_viga_da_largura_dos_pilares_vai_e_volta_inteira(tmp_path):
    """Três vãos de 5 m em pilares da largura da viga: o arquivo exportado tem um sólido por vão, e a viga volta inteira."""
    from estructo.bim.exportar_ifc import exportar_edificio
    a = se.Arquivo()
    a.andar("T", 0.)
    a.andar("P1", 3.)
    for j, y in enumerate((0, 5)):
        for i, x in enumerate((0, 5, 10, 15)):
            a.pilar(f"P{4 * j + i + 1}", x, y, .2, .2, 0, 3, andar="P1")
        for k in range(3):
            a.viga(f"V{j + 1}", (5 * k + .1, y), (5 * k + 4.9, y), .2, .5, 3., andar="P1")
    ida = _montar(a, tmp_path).edificio
    exportar_edificio(ida, str(tmp_path / "volta.ifc"))
    r = ei.importar(str(tmp_path / "volta.ifc"), "volta")
    assert [(v.pontos[0][0], v.pontos[-1][0]) for v in r.edificio.pavimentos[1].vigas] == [(0, 15), (0, 15)]
    assert not r.avisos


def test_contorno_que_se_toca_sai_com_aviso(tmp_path):
    """O leitor de IFC fica só com um dos pedaços do perfil que se toca: a viga encurta, e o aviso diz qual."""
    a = se.Arquivo()
    a.andar("T", 0.)
    a.andar("P1", 3.)
    a.pilar("P1", 0, 0, .2, .2, 0, 3, andar="P1")
    x = [14.9, 10.1, 9.9, 5.1, 4.9, .1]                                                             # o contorno entra até a outra face em cada pilar
    contorno = [(x[0], .1), (x[1], .1), (x[1], -.1), (x[2], -.1), (x[2], .1), (x[3], .1), (x[3], -.1), (x[4], -.1), (x[4], .1), (x[5], .1), (x[5], -.1)]
    a.corpo("IfcBeam", "V7", [*contorno, (x[0], -.1)], (0, 0, 2.5), .5, andar="P1")
    r = _montar(a, tmp_path)
    assert any("desenho incompleto" in x and "V7" in x for x in r.avisos)


def test_contornos_simples_da_exportacao():
    """O vazio que encosta na borda abre para fora, sem virar concreto: retângulo de 4 × 2 menos dois vazios de 1 × 1 = 6 m²."""
    from estructo.bim.exportar_ifc import _contornos_simples
    fora = [(0, 0), (4, 0), (4, 2), (0, 2)]
    vazio = lambda x, y: [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
    area = lambda partes: sum(Polygon(c, f).area for c, f in partes)
    assert _contornos_simples(fora, [vazio(.5, .5)]) == [(fora, [vazio(.5, .5)])]                      # o perfil comum sai como está
    for furos in ([vazio(.5, 1e-6), vazio(2, .5)], [vazio(.5, 0), vazio(2, .5)], [vazio(.5, .5), vazio(1.5, .5)]):
        partes = _contornos_simples(fora, furos)
        assert all(Polygon(c, f).is_valid for c, f in partes) and area(partes) == pytest.approx(6, abs=.01)
    (a, _), (b, _) = _contornos_simples(fora, [[(1.5, 0), (2.5, 0), (2.5, 2), (1.5, 2)]])               # o vazio de lado a lado: dois pedaços
    assert Polygon(a).area + Polygon(b).area == pytest.approx(6, abs=.01)
