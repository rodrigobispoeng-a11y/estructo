"""J.20b (pedido de 11/11/2026 20h22): cadastro de detalhe típico pela importação de DXF. Oráculo à mão: DXF em cm,
canto de baixo à esquerda em (100; 50) cm; p_m = (p − canto) × 0,01; texto de 5 cm a 1:20 = 2,5 mm de papel (D-89)."""
from __future__ import annotations

import math

import ezdxf
import pytest
from ezdxf.render import mleader

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import importar_dxf_detalhe as imp


def _doc(insunits=5):
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = insunits
    msp = doc.modelspace()
    msp.add_line((100, 50), (200, 50))                                   # 1 m de linha
    msp.add_circle((150, 70), 10)
    msp.add_arc((100, 50), 20, 0, 90)
    msp.add_lwpolyline([(100, 50), (100, 90), (140, 90)], close=True)
    msp.add_text("N1 4 ø10", height=5, rotation=90, dxfattribs={"insert": (120, 60)})
    msp.add_mtext("Gancho", dxfattribs={"insert": (160, 80), "char_height": 2.5})
    dim = msp.add_linear_dim(base=(150, 40), p1=(100, 50), p2=(200, 50))
    dim.render()
    msp.add_aligned_dim(p1=(100, 50), p2=(140, 90), distance=5).render()
    h = msp.add_hatch()
    h.set_solid_fill()
    h.paths.add_polyline_path([(160, 55), (170, 55), (170, 65)])
    msp.add_point((130, 60))
    blk = doc.blocks.new("ESTRIBO")
    blk.add_line((0, 0), (10, 0))
    msp.add_blockref("ESTRIBO", (180, 60))
    return doc


def test_dxf_em_cm_vira_detalhe_em_metros_a_partir_do_canto():
    det, rel = imp.importar(_doc(), "Gancho", "Vigas", escala=20)
    assert rel.unidade == "cm" and rel.da_unidade_do_arquivo
    linhas = [p for p in det.primitivas if p.tipo == "Linha"]
    assert linhas[0].pontos[0] == pytest.approx((0.0, 0.0)) and linhas[0].pontos[1] == pytest.approx((1.0, 0.0))
    circ = next(p for p in det.primitivas if p.tipo == "Círculo")
    assert circ.pontos[0] == pytest.approx((0.5, 0.2)) and circ.raio == pytest.approx(0.1)
    arco = next(p for p in det.primitivas if p.tipo == "Arco")
    assert arco.raio == pytest.approx(0.2) and arco.varredura == pytest.approx(math.pi / 2)
    poli = next(p for p in det.primitivas if p.tipo == "Polilinha")
    assert poli.fechada and poli.pontos[2] == pytest.approx((0.4, 0.4))
    # bloco explodido: a linha do ESTRIBO em (180; 60) → (0,8; 0,1) a (0,9; 0,1)
    assert any(l.pontos[0] == pytest.approx((0.8, 0.1)) and l.pontos[1] == pytest.approx((0.9, 0.1)) for l in linhas)
    textos = {a.texto: a for a in det.anotacoes if a.tipo == "Texto"}
    assert textos["N1 4 ø10"].altura_texto == pytest.approx(2.5)        # 5 cm × 0,01 × 1000 / 20
    assert textos["N1 4 ø10"].angulo == pytest.approx(math.pi / 2)
    assert textos["N1 4 ø10"].pontos[0] == pytest.approx((0.2, 0.1))
    assert textos["Gancho"].altura_texto == pytest.approx(1.25)
    linear = next(a for a in det.anotacoes if a.tipo == "Cota linear")
    assert linear.orientacao == "horizontal" and linear.pontos[1] == pytest.approx((1.0, 0.0))
    assert any(a.tipo == "Cota alinhada" for a in det.anotacoes)
    hach = next(a for a in det.anotacoes if a.tipo == "Hachura")
    assert hach.padrao_hachura == "Sólida" and hach.pontos[0] == pytest.approx((0.6, 0.05))
    assert rel.ignorados["POINT"] == 1 and "POINT" in rel.resumo()
    assert dt.validar_detalhe(det) == []


def test_unidade_escolhida_manda_e_sem_unidade_vale_cm():
    det_m, rel = imp.importar(_doc(insunits=0), "G", "Vigas")
    assert rel.unidade == "cm" and not rel.da_unidade_do_arquivo
    det_mm, rel_mm = imp.importar(_doc(), "G", "Vigas", unidade="mm")
    assert rel_mm.unidade == "mm"
    linha = next(p for p in det_mm.primitivas if p.tipo == "Linha")
    assert linha.pontos[1] == pytest.approx((0.1, 0.0))                  # 100 mm = 0,1 m


def test_polilinha_com_arco_explode_em_linha_e_arco_e_curva_aproxima():
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0, 0, 0, 1.0), (2, 0, 0, 0, 0), (2, 1)], format="xyseb")   # meio círculo de 0 a 2
    msp.add_ellipse((5, 5), major_axis=(1, 0), ratio=0.5)
    det, rel = imp.importar(doc, "E", "Gerais")
    arco = next(p for p in det.primitivas if p.tipo == "Arco")
    assert arco.raio == pytest.approx(1.0) and abs(arco.varredura) == pytest.approx(math.pi)
    elipse = next(p for p in det.primitivas if p.tipo == "Polilinha")
    assert len(elipse.pontos) > 8


def test_arquivo_sem_nada_util_e_recusado(tmp_path):
    doc = ezdxf.new()
    doc.modelspace().add_point((0, 0))
    caminho = tmp_path / "vazio.dxf"
    doc.saveas(caminho)
    with pytest.raises(ValueError, match="nada"):
        imp.importar(caminho, "V", "Gerais")


def test_entidades_espelhadas_com_extrusao_menos_z_entram_no_lugar():
    """Revisão do J.20: o MIRROR do AutoCAD grava extrusão (0, 0, −1); no OCS dessa extrusão x_global = −x. Oráculo à
    mão: círculo com centro OCS (−5; 2) está em (5; 2); arco OCS de centro (−5; 0), raio 1, de 0° a 90° tem as pontas
    globais (4; 0) e (5; 1): no global corre de 90° a 180° (anti-horário a partir de (5; 1))."""
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    msp.add_line((0, 0), (10, 0))
    msp.add_circle((-5, 2), 1, dxfattribs={"extrusion": (0, 0, -1)})
    msp.add_arc((-5, 0), 1, 0, 90, dxfattribs={"extrusion": (0, 0, -1)})
    msp.add_lwpolyline([(-1, 0), (-2, 0), (-2, 1)], dxfattribs={"extrusion": (0, 0, -1)})
    msp.add_text("A", height=0.1, dxfattribs={"insert": (-3, 0.5), "extrusion": (0, 0, -1)})
    msp.add_circle((0, 0), 1, dxfattribs={"extrusion": (1, 0, 0)})          # fora do plano
    det, rel = imp.importar(doc, "M", "Gerais")
    circ = next(p for p in det.primitivas if p.tipo == "Círculo")
    assert circ.pontos[0] == pytest.approx((5.0, 2.0))                      # canto (0; 0) pela linha
    arco = next(p for p in det.primitivas if p.tipo == "Arco")
    assert arco.pontos[0] == pytest.approx((5.0, 0.0))
    assert arco.inicio == pytest.approx(math.pi / 2) and arco.varredura == pytest.approx(math.pi / 2)
    poli = next(p for p in det.primitivas if p.tipo == "Polilinha")
    assert poli.pontos[0] == pytest.approx((1.0, 0.0)) and poli.pontos[2] == pytest.approx((2.0, 1.0))
    texto = det.anotacoes[0]
    assert texto.pontos[0] == pytest.approx((3.0, 0.5)) and texto.angulo == pytest.approx(math.pi)
    assert rel.ignorados["CIRCLE (fora do plano)"] == 1


def test_hachura_de_arestas_retas_entra():
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    msp.add_line((0, 0), (1, 0))
    h = msp.add_hatch()
    caminho = h.paths.add_edge_path()
    for a, b in (((0, 0), (1, 0)), ((1, 0), (1, 1)), ((1, 1), (0, 0))):
        caminho.add_line(a, b)
    det, rel = imp.importar(doc, "H", "Gerais")
    hach = next(a for a in det.anotacoes if a.tipo == "Hachura")
    assert hach.pontos == [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]


# --- J.20d (12/11/2026): biblioteca do escritório (DXFs do TQS) --------------------------------------------------------

def test_solido_vira_hachura_solida_na_ordem_do_contorno():
    """SOLID do DXF guarda os cantos na ordem 1, 2, 4, 3 (o 3º e o 4º trocados, como no AutoCAD). Oráculo à mão:
    quadrado (100; 50)–(110; 60) cm gravado como (100;50), (110;50), (100;60), (110;60) vira o contorno
    (0;0), (0,1;0), (0,1;0,1), (0;0,1) m. Triângulo (3º = 4º canto) fica com 3 pontos."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_solid([(100, 50), (110, 50), (100, 60), (110, 60)])
    msp.add_solid([(120, 50), (130, 50), (125, 60), (125, 60)])
    msp.add_solid([(140, 50), (150, 50), (160, 50), (160, 50)])         # cantos alinhados: sem área, fica de fora
    det, rel = imp.importar(doc, "Seta", "Gerais", escala=50, unidade="cm")
    sol = [a for a in det.anotacoes if a.tipo == "Hachura"]
    assert len(sol) == 2 and all(a.padrao_hachura == "Sólida" for a in sol)
    quad = [tuple(round(c, 9) for c in p) for p in sol[0].pontos]
    assert quad == [(0.0, 0.0), (0.1, 0.0), (0.1, 0.1), (0.0, 0.1)]
    assert len(sol[1].pontos) == 3
    assert rel.importados["sólido"] == 2 and rel.ignorados == {"SOLID (sem área)": 1}


def test_codigos_de_texto_do_cad_viram_simbolos():
    """%%c = Ø, %%d = °, %%p = ± (códigos de controle do DXF, como no AutoCAD e no TQS)."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (10, 0))
    msp.add_text("N1 4 %%c10 a 45%%d %%p1", height=5, dxfattribs={"insert": (0, 5)})
    det, _rel = imp.importar(doc, "Texto", "Gerais", escala=50, unidade="cm")
    assert det.anotacoes[0].texto == "N1 4 Ø10 a 45° ±1"


def _pasta(tmp_path):
    raiz = tmp_path / "biblioteca"
    for pasta, nome, x in (("DETALHES-VIGAS", "GANCHO.DXF", 0), ("DETALHES-VIGAS", "furo.dxf", 5),
                           ("DETALHES-LAJES", "corte.DXF", 9)):
        doc = ezdxf.new("R2010")
        doc.modelspace().add_line((x, 0), (x + 100, 0))
        (raiz / pasta).mkdir(parents=True, exist_ok=True)
        doc.saveas(raiz / pasta / nome)
    (raiz / "DETALHES-PREO").mkdir()
    (raiz / "DETALHES-PREO" / "CORTE-COPIA.DXF").write_bytes((raiz / "DETALHES-LAJES" / "corte.DXF").read_bytes())
    (raiz / "DETALHES-VIGAS" / "quebrado.dxf").write_text("isto não é DXF")
    (raiz / "DETALHES-VIGAS" / "GANCHO.DWG").write_bytes(b"AC1032")
    return raiz


def test_importar_pasta_categoria_por_subpasta_repetidos_e_erros(tmp_path):
    """Oráculo: 5 DXFs em 3 subpastas; o da PREO é cópia byte a byte do de LAJES (fica de fora, repetido), um é
    ilegível (erro, segue para o próximo); DWG não é lido. Categoria pelo nome da subpasta, pelo mapa quando dado."""
    raiz = _pasta(tmp_path)
    b = dt.BibliotecaDetalhes(categorias=[])
    linhas = imp.importar_pasta(raiz, b, escala=50, unidade="cm", categorias={"DETALHES-VIGAS": "Vigas"})
    por_arquivo = {l.arquivo: l for l in linhas}
    assert set(por_arquivo) == {"DETALHES-LAJES/corte.DXF", "DETALHES-PREO/CORTE-COPIA.DXF",
                                "DETALHES-VIGAS/GANCHO.DXF", "DETALHES-VIGAS/furo.dxf", "DETALHES-VIGAS/quebrado.dxf"}
    assert [l.situacao for l in linhas].count("importado") == 3
    assert por_arquivo["DETALHES-PREO/CORTE-COPIA.DXF"].situacao == "repetido"
    assert "DETALHES-LAJES/corte.DXF" in por_arquivo["DETALHES-PREO/CORTE-COPIA.DXF"].resumo
    assert por_arquivo["DETALHES-VIGAS/quebrado.dxf"].situacao == "erro"
    assert sorted((d.categoria, d.nome) for d in b.detalhes) == [("Lajes", "corte"), ("Vigas", "GANCHO"),
                                                                 ("Vigas", "furo")]
    assert all(d.escala == 50 for d in b.detalhes)
    assert b.detalhes[0].primitivas[0].pontos[1] == pytest.approx((1.0, 0.0))     # 100 cm → 1 m
    # de novo: nada entra duas vezes (mesmo nome na mesma categoria)
    linhas2 = imp.importar_pasta(raiz, b, escala=50, unidade="cm", categorias={"DETALHES-VIGAS": "Vigas"})
    assert [l.situacao for l in linhas2].count("importado") == 0 and len(b.detalhes) == 3


@pytest.mark.parametrize("pasta, categoria", [("DETALHES-LAJES", "Lajes"), ("DETALHES-MURO", "Muro"),
                                              ("DET-PISO_2", "Piso"), ("detalhe-reservatórios", "Reservatórios"),
                                              ("Escadas", "Escadas")])
def test_categoria_da_pasta(pasta, categoria):
    assert imp.categoria_da_pasta(pasta) == categoria


def test_chamada_multileader_entra_com_texto_e_linha():
    """P.6h8d: as chamadas (MULTILEADER) do DXF da cortina atirantada traziam o texto («CARGA DE TRABALHO=…»); o
    importador as explode como bloco: o texto e a linha de chamada entram na posição do desenho."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (100, 0))
    ml = msp.add_multileader_mtext("Standard")
    ml.set_content("TIRANTE PROVISÓRIO\\PCARGA = 58 tf", char_height=5)
    ml.add_leader_line(mleader.ConnectionSide.left, [ezdxf.math.Vec2(20, 10)])
    ml.build(insert=ezdxf.math.Vec2(40, 30))
    det, rel = imp.importar(doc, "Chamada", "Contenções", escala=50, unidade="cm")
    textos = " ".join(a.texto for a in det.anotacoes)
    assert "TIRANTE PROVISÓRIO" in textos and "CARGA = 58 tf" in textos
    assert "MULTILEADER" not in rel.ignorados


def test_mtext_entra_uma_linha_por_linha_do_paragrafo():
    """P.6h8d: o MTEXT do modelo da cortina atirantada (itens do método executivo) é um parágrafo quebrado pela largura
    do quadro e por «\\P»; entra uma linha de texto por linha, à esquerda do quadro, de cima para baixo, abaixo do
    ponto de inserção (canto de cima à esquerda, anexo 1)."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (100, 0))
    msp.add_mtext("1 - LIMPEZA DO TERRENO.\\P2 - EXECUÇÃO DAS ESTACAS",
                  dxfattribs={"insert": (10, 200), "char_height": 5, "width": 1000, "attachment_point": 1})
    msp.add_mtext("UM DOIS TRES QUATRO", dxfattribs={"insert": (10, 100), "char_height": 5, "width": 30})
    det, _rel = imp.importar(doc, "Texto", "Gerais", escala=50, unidade="cm", no_canto=False)
    tx = {a.texto: a.pontos[0] for a in det.anotacoes if a.tipo == "Texto"}
    assert set(tx) >= {"1 - LIMPEZA DO TERRENO.", "2 - EXECUÇÃO DAS ESTACAS"}
    (x1, y1), (x2, y2) = tx["1 - LIMPEZA DO TERRENO."], tx["2 - EXECUÇÃO DAS ESTACAS"]
    assert x1 == pytest.approx(0.10) and x2 == pytest.approx(0.10) and y2 < y1 < 2.00
    # quadro de 30 cm: as palavras quebram em mais de uma linha, nenhuma linha com todas
    assert "UM DOIS TRES QUATRO" not in tx and sum(1 for t in tx if t in "UM DOIS TRES QUATRO") >= 2


def test_cota_com_fator_de_escala_proprio_entra_com_o_valor_do_cad():
    """P.6h8d: no DET-TIRANTES a cota do trecho livre é «T.L. = <> m» com DIMLFAC 0,01 num desenho em cm (600 cm →
    «6,00 m», DIMDEC 2, vírgula). O valor que o CAD mostra entra fixo; a cota sem fator continua com a medida viva."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 5
    msp = doc.modelspace()
    msp.add_linear_dim(base=(0, 50), p1=(0, 0), p2=(600, 0), text="T.L. = <> m",
                       override={"dimlfac": 0.01, "dimdec": 2, "dimdsep": 44}).render()
    msp.add_linear_dim(base=(0, -50), p1=(0, 0), p2=(450, 0), override={"dimlfac": 1.0}).render()
    det, _rel = imp.importar(doc, "Cotas", "Gerais", escala=50, unidade="cm")
    textos = sorted(a.texto for a in det.anotacoes if a.tipo == "Cota linear")
    assert textos == ["", "T.L. = 6,00 m"]
