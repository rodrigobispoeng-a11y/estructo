"""Template particular do escritório: carimbo com o logotipo, simbologia e notas padrão de fôrmas (pedidos do Eng.
Rodrigo de 07/12/2026 13h40–13h46 Cuiabá: «adicione as notas padrão de fôrmas», «deixe as notas exatamente iguais ao
template», «os campos que são variáveis: fck, cobrimento, etc; entram como campos atualizados de acordo com o projeto,
automaticamente», «assim como dados do cliente, numero da folha, etc», «data»; o template fica numa pasta particular,
fora do repositório).

O template real não vem ao repositório (público): os testes montam um sintético com as mesmas faixas (carimbo até
188,3 mm, simbologia de 194,3 a 232,2 mm, notas acima de 261,6 mm) e os rótulos das notas do escritório.

Oráculos (à mão):
- Eci = αE · 5600 · √fck (NBR 6118 8.2.8, αE = 1 do granito): fck 30 → 30 672 MPa = 30,7 GPa; fck 25 → 28,0 GPa;
  fck 35 → 33 130 MPa = 33,1 GPa.
- Cobrimento nominal da NBR 6118:2023 tabela 7.2, CAA II, Δc = 10 mm: laje 25 mm, viga/pilar 30 mm, em contato com o
  solo 30 mm; em contato com a água, os da CAA IV (nota c), viga/pilar 50 mm. O valor do usuário vale por cima (45 mm
  no solo).
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import folha as fl
from estructo.desenho import planta_folha as plf
from estructo.desenho import template_escritorio as te
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_tabela_consumo_sobre_carimbo_07_12 import _gerar


def _template(caminho):
    dxf = ezdxf.new("R2018")
    msp = dxf.modelspace()
    msp.add_lwpolyline([(0, 0), (175, 0), (175, 163.3), (0, 163.3)], close=True)          # o carimbo
    msp.add_text("LOCAL:", dxfattribs={"height": 2.5, "insert": (5.8, 119.25)})
    for nome in ("WSE", "WSEHATC"):
        dxf.layers.add(nome)
    logo = dxf.blocks.new("LOGOWSE")
    logo.add_line((0, 0), (10, 0), dxfattribs={"layer": "WSE"})
    letreiro = logo.add_hatch(color=141, dxfattribs={"layer": "WSEHATC"})
    letreiro.paths.add_polyline_path([(0, 2), (10, 2), (10, 6), (0, 6)])
    msp.add_blockref("LOGOWSE", (60, 140))
    msp.add_text("Localização", dxfattribs={"height": 1.5, "insert": (160.0, 139.8)})
    msp.add_mtext("{\\fLucida Sans Unicode|b1|i0|c0|p34;Av. Exemplo, 1\\PTel. (00) 0000-0000}",
                  dxfattribs={"char_height": 2.5, "insert": (86.7, 137.4), "width": 133.8})
    msp.add_lwpolyline([(0, 165.3), (175, 165.3), (175, 188.3), (0, 188.3)], close=True)   # revisões
    msp.add_lwpolyline([(0, 194.3), (175, 194.3), (175, 226.3), (0, 226.3)], close=True)   # simbologia
    msp.add_text("SIMBOLOGIA", dxfattribs={"height": 4, "insert": (70, 220)})
    h = msp.add_hatch(color=9)
    h.paths.add_polyline_path([(0, 226.3), (175, 226.3), (175, 232.2), (0, 232.2)])
    msp.add_text("CONSUMO PREVISTO DE MATERIAIS", dxfattribs={"height": 4, "insert": (50, 255)})  # fica de fora
    linhas = [("- Estacas (escavadas), sapatas e blocos:", "fck = 25 MPa (Eci = 28,0 GPa)"),
              ("- Pilares, vigas e lajes", "fck = 30 MPa (Eci = 30,6 GPa)"),
              ("- Vigas/lajes protendidas:", "fck = 40 MPa (Eci = 33,1 GPa)"),
              ("- Estacas, sapatas e blocos:", "c = 4,0 cm"),
              ("- Reservatórios de concreto (paredes e lajes):", "c = 4,5 cm"),
              ("- Piscinas/espelhos d'água:", "c = 4,0 cm"),
              ("- Pilares:", "c = 2,5 cm"), ("- Vigas e lajes:", "c = 2,0 cm"), ("- Escadas:", "c = 2,5 cm"),
              ("- Escadas: ", "100 kgf/m² / 300 kgf/m²")]
    y = 420.0
    for rot, val in linhas:
        msp.add_text(rot, dxfattribs={"height": 3, "insert": (4.1, y)})
        msp.add_text(val, dxfattribs={"height": 3, "insert": (113.2, y)})
        y -= 5.0
    msp.add_text("-      NBR 6118.2023 - Projeto de estruturas de concreto - Procedimento;",
                 dxfattribs={"height": 3, "insert": (7.1, 275.4)})
    msp.add_text("25%%%", dxfattribs={"height": 2.5, "insert": (140, 500)})
    msp.add_text("NOTAS:", dxfattribs={"height": 4, "insert": (3.9, 565.4)})
    dxf.saveas(caminho)
    return caminho


@pytest.fixture
def com_template(tmp_path, monkeypatch):
    monkeypatch.setenv(te.VARIAVEL, str(_template(tmp_path / te.NOME_ARQUIVO)))
    return tmp_path


def _textos(dxf):
    return [t.dxf.text for t in dxf.modelspace().query("TEXT")]


def test_sem_template_tudo_como_antes():
    from estructo.desenho import carimbo as cb
    assert te.caminho() is None and not te.disponivel(CriteriosPranchas())
    assert cb.altura_escritorio(CriteriosPranchas()) == pytest.approx(cb.ALTURA_ESCRITORIO)
    assert te.notas(None) is None and te.carimbo() is None


def test_notas_com_os_campos_do_projeto(com_template):
    from tests.test_planta_corte_na_folha_27_11 import _edificio
    _p, ed, _pav, _h = _edificio()
    ed.fck = ed.fck_pilares = 30.0
    ed.fck_fundacoes, ed.fck_protendidos = 25.0, 35.0
    ed.caa, ed.controle_rigoroso, ed.norma = "II", False, "NBR 6118:2023"
    textos = _textos(te.notas(ed))
    assert "fck = 25 MPa (Eci = 28,0 GPa)" in textos
    assert "fck = 30 MPa (Eci = 30,7 GPa)" in textos
    assert "fck = 35 MPa (Eci = 33,1 GPa)" in textos
    assert textos.count("c = 3,0 cm") == 2                # solo e pilares (CAA II)
    assert textos.count("c = 5,0 cm") == 2                # reservatórios e piscinas (CAA IV)
    assert "c = 3,0 cm / 2,5 cm" in textos and "- Vigas / lajes:" in textos     # viga 30, laje 25 (D-1301)
    assert textos.count("c = 2,5 cm") == 1                # as escadas (laje)
    assert "100 kgf/m² / 300 kgf/m²" in textos            # a carga das escadas fica a do template
    assert "25%" in textos and "CONSUMO PREVISTO DE MATERIAIS" not in textos
    ed.cobrimentos_usuario = {"em contato com o solo": 45.0}
    ed.fck_pilares = 35.0
    textos = _textos(te.notas(ed))
    assert "c = 4,5 cm" in textos and textos.count("c = 3,0 cm") == 1
    assert "- Pilares / vigas e lajes:" in textos and "fck = 35 MPa / 30 MPa" in textos


def test_data_do_carimbo_como_no_template():
    assert te.data_do_carimbo("12/12/2025", "mês/aaaa") == "dezembro/2025"
    assert te.data_do_carimbo("2026-03-07", "mês/aaaa") == "março/2026"


def test_data_do_carimbo_dia_mes_ano_por_padrao():
    """EO.5 (D-1350): a emissão real da OBRA-3 escreve «02/12/2026»; é o padrão do critério «Data no carimbo»."""
    from estructo.modelo.pranchas import CriteriosPranchas
    assert CriteriosPranchas().formato_data == "dd/mm/aaaa"
    assert te.data_do_carimbo("2/12/2026") == "02/12/2026"
    assert te.data_do_carimbo("2026-03-07") == "07/03/2026"


def test_folha_de_formas_leva_simbologia_tabela_e_notas(com_template):
    from tests.test_planta_corte_na_folha_27_11 import _edificio
    projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    folha = _gerar(ed, hist, pav, c)
    docs = {d.id: d for d in ed.documentos}
    vistas = {docs[v.documento_id].tipo: v for v in fl.vistas_da_folha(ed, folha.id)}
    assert {plf.TIPO_SIMBOLOGIA, plf.TIPO_TABELA, plf.TIPO_NOTAS} <= set(vistas)
    p = fl.papel_da_folha(folha, c)
    assert p.carimbo[3] - p.carimbo[1] == pytest.approx(te.TOPO_CARIMBO)
    caixa = {k: fl.caixa_no_papel(v, docs[v.documento_id]) for k, v in vistas.items()}
    s, t, n = caixa[plf.TIPO_SIMBOLOGIA], caixa[plf.TIPO_TABELA], caixa[plf.TIPO_NOTAS]
    assert s[0] == pytest.approx(p.carimbo[0]) and s[2] == pytest.approx(p.carimbo[2])
    assert s[1] == pytest.approx(p.carimbo[1] + te.FAIXA_SIMBOLOGIA[0])          # 6 mm acima das revisões
    assert t[1] == pytest.approx(s[3])                                           # a tabela na faixa escura
    assert n[1] == pytest.approx(t[3]) and n[0] == pytest.approx(p.carimbo[0])   # as notas sobre a tabela
    assert not fl.vistas_em_conflito(ed, folha, c)


def test_carimbo_do_template_na_folha(com_template):
    from estructo.desenho import carimbo as cb
    from estructo.desenho import saida_folha as sf
    from tests.test_planta_corte_na_folha_27_11 import _edificio
    projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    folha = _gerar(ed, hist, pav, c)
    dxf = sf.dxf_da_folha(projeto, ed, folha, c)
    assert te.NOME_BLOCO_CARIMBO in dxf.blocks
    camadas = {e.dxf.layer for e in dxf.blocks[te.NOME_BLOCO_CARIMBO]}
    assert camadas and all(x.startswith(te.PREFIXO_CAMADA) for x in camadas)
    elementos = cb.desenhar(fl.papel_da_folha(folha, c), cb.dados_do_carimbo(projeto, ed, folha, c), c)
    assert not [e for e in elementos if e.tipo in ("linha", "faixa") or e.rotulo]       # quadros e rótulos: do template
    assert any(e.campo == "folha" for e in elementos)                                   # o número da folha, do projeto


def test_endereco_abaixo_do_logo_em_swiss_721_cn(com_template):
    """Pedido do Eng. Rodrigo (07/12/2026 15h00): o texto abaixo do logotipo sai em Swiss 721 Cn BT, sem a fonte
    forçada no próprio texto (\\fLucida Sans Unicode…;) que vinha no DXF."""
    dxf = te.carimbo()
    (m,) = [t for t in dxf.modelspace().query("MTEXT") if "Av. Exemplo" in t.text]
    assert "\\f" not in m.text
    assert m.dxf.style == te.ESTILO_SWISS_CN
    assert dxf.styles.get(te.ESTILO_SWISS_CN).dxf.font == "swissc.ttf"


def test_qr_da_localizacao_sobre_o_texto(com_template, tmp_path, monkeypatch):
    """Pedido do Eng. Rodrigo (07/12/2026 15h13): «faltou o QR code da localização». O OLE do template não traz a
    imagem; o QR sai do link particular, em vetor, com o lado do OLE (11,85 mm), centrado sobre «Localização»."""
    from ezdxf import bbox
    assert not [e for e in te.carimbo().modelspace().query("SOLID")]          # sem o link, nada
    link = tmp_path / te.ARQUIVO_LOCALIZACAO
    link.write_text("https://exemplo.invalido/mapa\n", encoding="utf-8")
    monkeypatch.setenv(te.VARIAVEL_LOCALIZACAO, str(link))
    dxf = te.carimbo()
    solidos = list(dxf.modelspace().query("SOLID"))
    assert solidos
    q = bbox.extents(solidos)
    (t,) = [t for t in dxf.modelspace().query("TEXT") if t.dxf.text == "Localização"]
    te.fontes_substitutas(dxf)                                                   # medido como na emissão
    c = bbox.extents([t], fast=False)
    assert abs(q.size.x - te.LADO_QR_LOCALIZACAO) < 1e-6 and abs(q.size.y - te.LADO_QR_LOCALIZACAO) < 1e-6
    assert abs(q.center.x - c.center.x) < 1e-6          # texto centrado sob o QR
    assert abs(q.extmin.y - (c.extmax.y + te.FOLGA_QR_LOCALIZACAO)) < 1e-6


def test_logotipo_em_degrade(com_template):
    """Pedido do Eng. Rodrigo (07/12/2026 15h32): «o logo tem degradê». O letreiro chapado (ACI 141) vira faixas
    horizontais, claras em cima e pretas embaixo, cobrindo a mesma altura."""
    from ezdxf import bbox
    msp = te.carimbo().modelspace()
    assert not [e for e in msp.query("INSERT") if e.dxf.name == te.BLOCO_LOGOTIPO]
    faixas = [h for h in msp.query("HATCH") if h.dxf.layer.upper().endswith("WSEHATC")]
    assert len(faixas) == te.FAIXAS_DEGRADE
    caixa = bbox.extents(faixas)
    assert abs(caixa.extmin.y - 142.0) < 1e-6 and abs(caixa.extmax.y - 146.0) < 1e-6   # 140 + 2 e 140 + 6
    alto = max(faixas, key=lambda h: bbox.extents([h]).center.y)
    baixo = min(faixas, key=lambda h: bbox.extents([h]).center.y)
    soma = lambda c: sum((c >> s) & 255 for s in (16, 8, 0))
    assert soma(alto.dxf.true_color) > 600 and soma(baixo.dxf.true_color) < 30
