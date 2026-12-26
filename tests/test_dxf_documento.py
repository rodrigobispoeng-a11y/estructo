"""P.5a: exportação do documento de desenho em DXF por níveis, com a identidade dos objetos em XDATA."""
import json
import math

import ezdxf
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import dxf_documento as dx
from estructo.desenho.camadas import ler_texto
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.relacao_ferros import TabelaFerros
from estructo.modelo.elementos import DesenhoPlanta


def _doc():
    est = Ferro(pontos=[(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)], bitola=5.0, aco="60A", uso="estribo",
                fechada=True, marca=2, faixa=[(0.5, 0.0), (0.5, 1.8), 0.2], tipo="estribo")
    return dd.DocumentoDesenho(nome="Viga V1", escala=50, niveis=[dd.NivelDesenho(1, "Geral"),
                                                                    dd.NivelDesenho(7, "Ferros e textos")],
                               objetos=[
        dd.ObjetoDesenho(1, Primitiva("Linha", [(0.0, -0.5), (2.0, -0.5)]), id="L"),
        dd.ObjetoDesenho(1, Primitiva("Polilinha", [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)], fechada=True), id="P"),
        dd.ObjetoDesenho(1, Primitiva("Círculo", [(3.0, 0.0)], raio=0.25), id="C"),
        dd.ObjetoDesenho(1, Primitiva("Arco", [(3.0, 1.0)], raio=0.5, inicio=0.0, varredura=math.pi / 2), id="A"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.0, 2.0)], texto="VIGA V1",
                                                   altura_texto=2.5), id="T"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Cota linear", pontos=[(0.0, -0.5), (2.0, -0.5),
                                                                              (1.0, -0.8)]), id="CL"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Tag", pontos=[(4.0, 4.0), (4.5, 4.5)], texto="A"), id="TG"),
        dd.ObjetoDesenho(7, ferro=est, id="F"),
        dd.ObjetoDesenho(7, tabela=TabelaFerros(origem=(5.0, 2.0)), id="TAB"),
    ])


def _xdata(e):
    return [v for _, v in e.get_xdata(dx.APLICACAO)] if e.has_xdata(dx.APLICACAO) else None


def _por_id(dxf):
    grupos = {}
    for e in dxf.modelspace():
        x = _xdata(e)
        if x:
            grupos.setdefault(x[1], []).append((e, x))
    return grupos


def test_camadas_por_nivel_com_a_cor_do_numero():
    dxf, _ = dx.exportar(_doc())
    assert dxf.layers.get("N001-Geral").color == 1
    assert dxf.layers.get("N007-Ferros_e_textos").color == 7
    assert dxf.header["$INSUNITS"] == 5                         # cm
    grupos = _por_id(dxf)
    # a linha da faixa do ferro vai para a camada própria, preta (pedido do Eng. Rodrigo, 15/11/2026)
    assert {e.dxf.layer for e, _ in grupos["F"]} == {"N007-Ferros_e_textos", "N007-Ferros_e_textos - faixa"}
    assert dxf.layers.get("N007-Ferros_e_textos - faixa").color == 7
    assert {e.dxf.layer for e, _ in grupos["L"]} == {"N001-Geral"}


def test_camada_pela_tabela_de_conversao_do_tipo():
    # o detalhe típico usa a tabela de fôrmas (D-134): nível 7 → FERROS
    tabelas = {"formas": ler_texto("FERROS,7,0,3\nGERAL,1,0,7\n", "formas")}
    dxf, _ = dx.exportar(_doc(), tabelas=tabelas)
    assert "FERROS" in dxf.layers and "GERAL" in dxf.layers


def test_geometria_em_cm():
    dxf, _ = dx.exportar(_doc())
    g = _por_id(dxf)
    (linha, _), = g["L"]
    assert linha.dxftype() == "LINE"
    assert tuple(linha.dxf.start)[:2] == pytest.approx((0.0, -50.0)) and tuple(linha.dxf.end)[:2] == pytest.approx((200.0, -50.0))
    (pol, _), = g["P"]
    assert pol.dxftype() == "LWPOLYLINE" and pol.closed
    assert [tuple(p)[:2] for p in pol.get_points("xy")] == [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0)]
    (c, _), = g["C"]
    assert c.dxf.radius == pytest.approx(25.0)
    (a, _), = g["A"]
    assert (a.dxf.radius, a.dxf.start_angle, a.dxf.end_angle) == pytest.approx((50.0, 0.0, 90.0))


def test_textos_do_ferro_em_romans_com_a_altura_de_papel():
    dxf, _ = dx.exportar(_doc())
    assert dxf.styles.get("Romans").dxf.font == "romans.shx"
    textos = [e for e, _ in _por_id(dxf)["F"] if e.dxftype() == "TEXT"]
    assert sorted(t.dxf.text for t in textos) == ["10 N2 ø 5 C/20", "N2 ø 5 C=122"]
    # faixa 1,7 mm e chamada 2,0 mm de papel a 1:50: 8,5 cm e 10 cm
    assert sorted(t.dxf.height for t in textos) == pytest.approx([8.5, 10.0])
    assert {t.dxf.style for t in textos} == {"Romans"}


def test_texto_e_cota():
    g = _por_id(dx.exportar(_doc())[0])
    (t, _), = g["T"]
    assert t.dxftype() == "TEXT" and t.dxf.text == "VIGA V1" and t.dxf.height == pytest.approx(12.5)   # 2,5 mm × 50
    (d, _), = g["CL"]
    assert d.dxftype() == "DIMENSION"
    assert d.get_measurement() == pytest.approx(200.0)                                 # 2 m em cm
    # P.6h8d: o CAD mostra a medida × DIMLFAC; o estilo EZDXF tem 100 (desenho em m): a cota tem que mostrar cm
    assert d.override().get("dimlfac") == pytest.approx(1.0)
    (dm, _), = _por_id(dx.exportar(_doc(), unidade="mm")[0])["CL"]                     # a folha: o documento em mm
    assert dm.get_measurement() * dm.override().get("dimlfac") == pytest.approx(200.0)


def test_anotacao_sem_desenho_no_dxf_vai_como_ponto_e_conta_no_relatorio():
    dxf, rel = dx.exportar(_doc())
    (p, _), = _por_id(dxf)["TG"]
    assert p.dxftype() == "POINT" and tuple(p.dxf.location)[:2] == pytest.approx((400.0, 400.0))
    assert rel.so_ponto["Tag"] == 1 and "Tag" in rel.resumo()


def test_identidade_em_xdata_e_objetos_no_dicionario():
    doc = _doc()
    dxf, _ = dx.exportar(doc)
    g = _por_id(dxf)
    guardados = dxf.rootdict[dx.DICIONARIO_OBJETOS]
    for o in doc.objetos:
        assert all(x == ["id", o.id] for _, x in g[o.id])               # na entidade, só o id
        assert json.loads("".join(v for _, v in guardados[o.id].tags))["id"] == o.id
    cab = json.loads("".join(v for _, v in dxf.rootdict[dx.APLICACAO].tags))
    assert (cab["nome"], cab["escala"], cab["unidade"]) == ("Viga V1", 50, "cm")
    assert [n["numero"] for n in cab["niveis"]] == [1, 7] and cab["ordem"] == [o.id for o in doc.objetos]


def test_objeto_grande_nao_vai_para_o_xdata(tmp_path):
    # revisão da P.5: o AutoCAD aceita cerca de 16 KB de XDATA por entidade; a hachura de 2000 pontos passa disso no
    # JSON, que vai para o dicionário; a entidade leva só o id
    pts = [(math.cos(2 * math.pi * k / 2000), math.sin(2 * math.pi * k / 2000)) for k in range(2000)]
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Hachura", pontos=pts), id="H")])
    caminho = tmp_path / "h.dxf"
    dxf, _ = dx.exportar(doc, caminho)
    assert len("".join(v for _, v in dxf.rootdict[dx.DICIONARIO_OBJETOS]["H"].tags)) > 16000
    (h, x), = _por_id(dxf)["H"]
    assert x == ["id", "H"]
    lido, _ = dx.abrir(caminho)
    assert dd.para_dict(lido)["objetos"] == dd.para_dict(doc)["objetos"]


def test_objeto_com_o_desenho_apagado_no_cad_volta():
    # D-148: os dados do Estructo são a fonte; apagar no CAD o desenho do ferro não apaga o ferro
    doc = _doc()
    dxf, _ = dx.exportar(doc)
    for e, _x in _por_id(dxf)["F"]:
        dxf.modelspace().delete_entity(e)
    lido, _ = dx.abrir(dxf)
    assert dd.para_dict(lido) == dd.para_dict(doc)


def test_grava_e_o_ezdxf_le_de_volta(tmp_path):
    caminho = tmp_path / "v1.dxf"
    dx.exportar(_doc(), caminho, unidade="mm")
    lido = ezdxf.readfile(str(caminho))
    assert lido.header["$INSUNITS"] == 4
    (linha, _), = _por_id(lido)["L"]
    assert tuple(linha.dxf.end)[:2] == pytest.approx((2000.0, -500.0))


def test_unidade_invalida_e_documento_invalido():
    with pytest.raises(ValueError):
        dx.exportar(_doc(), unidade="pol")
    doc = _doc()
    doc.objetos[0].nivel = 99
    with pytest.raises(dd.DocumentoInvalido):
        dx.exportar(doc)


# --- P.5b: reabrir ---------------------------------------------------------------------------------------------------
def test_reabrir_volta_o_documento_igual(tmp_path):
    doc = _doc()
    caminho = tmp_path / "v1.dxf"
    dx.exportar(doc, caminho)
    lido, rel = dx.abrir(caminho)
    assert dd.para_dict(lido) == dd.para_dict(doc)          # ferros, tabela, anotações, níveis, ids e ordem
    assert rel.do_estructo == {"primitiva": 4, "anotacao": 3, "ferro": 1, "tabela": 1}
    assert not rel.de_fora


def test_entidade_mexida_no_cad_volta_como_no_estructo(tmp_path):
    # D-148: o JSON do XDATA é a fonte; mover a linha do ferro no CAD não muda o ferro reaberto
    doc = _doc()
    dxf, _ = dx.exportar(doc)
    for e, _x in _por_id(dxf)["F"]:
        if e.dxftype() == "LINE":
            e.translate(100.0, 0.0, 0.0)
    lido, _ = dx.abrir(dxf)
    assert next(o for o in lido.objetos if o.id == "F").ferro == doc.objetos[7].ferro


def test_desenho_feito_no_cad_entra_como_desenho_simples_no_nivel_da_camada():
    doc = _doc()
    dxf, _ = dx.exportar(doc)
    msp = dxf.modelspace()
    msp.add_line((0.0, 300.0), (100.0, 300.0), dxfattribs={"layer": "N007-Ferros_e_textos"})   # cm
    dxf.layers.add("CAD-NOVA", color=3)
    msp.add_circle((50.0, 50.0), 10.0, dxfattribs={"layer": "CAD-NOVA"})
    msp.add_ellipse((0, 0), major_axis=(10, 0), ratio=0.5, dxfattribs={"layer": "CAD-NOVA"})
    msp.add_mesh(dxfattribs={"layer": "CAD-NOVA"})
    lido, rel = dx.abrir(dxf)
    novos = lido.objetos[len(doc.objetos):]
    linha = next(o for o in novos if o.primitiva is not None and o.primitiva.tipo == "Linha")
    assert linha.nivel == 7 and linha.primitiva.pontos == [pytest.approx((0.0, 3.0)), pytest.approx((1.0, 3.0))]
    circ = next(o for o in novos if o.primitiva is not None and o.primitiva.tipo == "Círculo")
    nivel = lido.nivel(circ.nivel)
    assert nivel.nome == "CAD-NOVA" and circ.nivel not in (1, 7)
    assert circ.primitiva.raio == pytest.approx(0.10) and tuple(circ.primitiva.pontos[0]) == pytest.approx((0.5, 0.5))
    assert rel.camadas_novas == ["CAD-NOVA"] and rel.ignorados["MESH"] == 1
    assert "Desenho simples" in rel.resumo()


def test_dxf_de_fora_abre_como_desenho_simples():
    dxf = ezdxf.new("R2018")
    dxf.header["$INSUNITS"] = 4                                        # mm
    dxf.layers.add("FORMA")
    dxf.modelspace().add_lwpolyline([(0, 0), (200, 0), (200, 500)], dxfattribs={"layer": "FORMA"})
    dxf.modelspace().add_text("V1", height=50, dxfattribs={"layer": "FORMA"}).set_placement((100, 600))
    lido, rel = dx.abrir(dxf, nome="Viga de fora", escala=25)
    assert (lido.nome, lido.escala) == ("Viga de fora", 25)
    pol = next(o for o in lido.objetos if o.primitiva is not None)
    assert pol.primitiva.pontos == [pytest.approx((0.0, 0.0)), pytest.approx((0.2, 0.0)), pytest.approx((0.2, 0.5))]
    txt = next(o for o in lido.objetos if o.anotacao is not None).anotacao
    assert txt.altura_texto == pytest.approx(2.0)                      # 50 mm a 1:25 = 2 mm de papel
    assert not rel.do_estructo and lido.nivel(pol.nivel).nome == "FORMA"
    assert [n.nome for n in lido.niveis] == ["Geral", "FORMA"]


def test_registro_ilegivel_ou_ausente_e_contado():
    dxf, _ = dx.exportar(_doc())
    guardados = dxf.rootdict[dx.DICIONARIO_OBJETOS]
    guardados["L"].reset([(1, "{quebrado")])
    guardados.remove("P")
    lido, rel = dx.abrir(dxf)
    assert rel.ignorados["objeto do Estructo ilegível"] == 1
    assert rel.ignorados["objeto do Estructo sem registro"] == 1
    assert rel.ignorados["entidade do Estructo sem objeto"] == 1       # a polilinha de P ficou sem objeto
    assert all(o.id not in ("L", "P") for o in lido.objetos)


def test_camada_so_com_o_que_nao_entra_nao_cria_nivel():
    dxf, _ = dx.exportar(_doc())
    dxf.layers.add("SO-MALHA")
    dxf.modelspace().add_mesh(dxfattribs={"layer": "SO-MALHA"})
    lido, rel = dx.abrir(dxf)
    assert rel.ignorados["MESH"] == 1 and rel.camadas_novas == []
    assert all(n.nome != "SO-MALHA" for n in lido.niveis)
