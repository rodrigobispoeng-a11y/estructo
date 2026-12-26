"""Layers do DXF das plantas no modelo do escritório (20/12/2026, Eng. Rodrigo, «LAYERS-DXF.dxf»: «quero que as layers
do DXF saiam exatamente nesse modelo, com as mesmas cores, espessura e layers como padrão»).

Oráculo: a tabela de layers do DXF modelo enviado pelo Eng. Rodrigo, lida à mão no AutoCAD/ezdxf e copiada aqui
(não do JSON do programa): 78 layers, todas com espessura «Padrão» (lineweight −3); por exemplo VIGAS cor 7,
PILARES 13, PILHACH 1, NOMEVIGA/NOMEPIL/NOMELAJE 113, DIMVIGA/DIMPIL/DIMLAJE 3, COTAS 12, EIXOS 170 com o tipo
ESTILO_TQS_0004, VIGAINV 7 com ESTILO_TQS_0001, BLOCOEPS 9, PROJEÇÃO 1 DASHED, VIEWPORT 252 congelada e não plotável,
HACHURA_SOLO cor verdadeira 14533786.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import config_dwg as cd
from estructo.desenho import layers_escritorio as le
from estructo.desenho import planta_dxf as pd
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

# (nome, cor, tipo de linha) das 78 layers do modelo, na ordem do arquivo
MODELO = [
    ("0", 7, "CONTINUOUS"), ("VIGAS", 7, "CONTINUOUS"), ("PILNASC", 13, "CONTINUOUS"), ("PILARES", 13, "CONTINUOUS"),
    ("PILMOR", 13, "CONTINUOUS"), ("PILHACH", 1, "CONTINUOUS"), ("NOMEVIGA", 113, "CONTINUOUS"),
    ("NOMEPIL", 113, "CONTINUOUS"), ("NOMELAJE", 113, "CONTINUOUS"), ("DIMVIGA", 3, "CONTINUOUS"),
    ("DIMPIL", 3, "CONTINUOUS"), ("DIMLAJE", 3, "CONTINUOUS"), ("LINCORTES", 8, "CONTINUOUS"),
    ("PARSLAJE", 30, "CONTINUOUS"), ("SECVIGA", 40, "CONTINUOUS"), ("TEXTOS", 3, "CONTINUOUS"),
    ("59", 122, "CONTINUOUS"), ("HACHURA", 9, "CONTINUOUS"), ("200", 7, "ESTILO_TQS_0002"),
    ("VIGAINV", 7, "ESTILO_TQS_0001"), ("EIXOS", 170, "ESTILO_TQS_0004"), ("BLOCOEPS", 9, "CONTINUOUS"),
    ("COTAS", 12, "CONTINUOUS"), ("226", 2, "CONTINUOUS"), ("237", 6, "CONTINUOUS"), ("DIRLAJE", 11, "CONTINUOUS"),
    ("VAZIOS", 4, "CONTINUOUS"), ("PILVAR", 13, "CONTINUOUS"), ("VIEWPORT", 252, "CONTINUOUS"),
    ("DEFPOINTS", 7, "CONTINUOUS"), ("HACHURA_GERAL", 9, "CONTINUOUS"), ("FERRO", 160, "CONTINUOUS"),
    ("INDICACAO", 1, "CONTINUOUS"), ("TITULOS", 124, "CONTINUOUS"), ("LINHAS", 3, "CONTINUOUS"),
    ("HACHURA_DFS", 9, "CONTINUOUS"), ("FERROLONG", 4, "CONTINUOUS"), ("HACH", 8, "CONTINUOUS"),
    ("LINHACOTA", 3, "CONTINUOUS"), ("HACHURA_CONCRETO", 9, "CONTINUOUS"), ("DETALHES", 1, "CONTINUOUS"),
    ("HACHURA_SOLO", 31, "CONTINUOUS"), ("Objeto", 7, "CONTINUOUS"), ("Trama", 7, "CONTINUOUS"),
    ("Parede", 7, "CONTINUOUS"), ("Laje", 7, "CONTINUOUS"), ("Zona", 7, "CONTINUOUS"), ("Escada", 7, "CONTINUOUS"),
    ("Janela", 7, "CONTINUOUS"), ("Porta", 7, "CONTINUOUS"), ("Pilar", 7, "CONTINUOUS"), ("Viga", 7, "CONTINUOUS"),
    ("Linha", 7, "CONTINUOUS"), ("Cotas de Nível", 7, "CONTINUOUS"), ("Elevação", 7, "CONTINUOUS"),
    ("Texto", 7, "CONTINUOUS"), ("Plano de Corte", 7, "CONTINUOUS"), ("Malha", 7, "CONTINUOUS"),
    ("Guarda-Corpo", 7, "CONTINUOUS"), ("221", 7, "CONTINUOUS"), ("MET-PERFIS", 150, "CONTINUOUS"),
    ("TEXTARM", 50, "CONTINUOUS"), ("FERROCORTE", 6, "CONTINUOUS"), ("WSE", 7, "CONTINUOUS"),
    ("WSEHATC", 141, "CONTINUOUS"), ("TITEIXOS", 201, "CONTINUOUS"), ("73", 3, "CONTINUOUS"),
    ("SAPATAS", 2, "CONTINUOUS"), ("FUROVIGA", 253, "ESTILO_TQS_0001"), ("TEXTO_FURO", 253, "CONTINUOUS"),
    ("61", 59, "CONTINUOUS"), ("71", 6, "CONTINUOUS"), ("PROJEÇÃO", 1, "DASHED"), ("TEXTOSREF", 113, "CONTINUOUS"),
    ("_Espessura 3", 10, "CONTINUOUS"), ("SECVIGA2", 40, "CONTINUOUS"), ("62", 129, "CONTINUOUS"),
    ("INSPIL", 3, "CONTINUOUS"),
]


def _tabela(dxf):
    return [(l.dxf.name, l.dxf.color, l.dxf.linetype) for l in dxf.layers]


def _confere_tabela(dxf):
    tabela = _tabela(dxf)
    nomes = [n.upper() for n, *_ in tabela]
    assert [(n.upper(), c, t.upper()) for n, c, t in tabela if n.upper() in {m[0].upper() for m in MODELO}] == \
        [(n.upper(), c, t.upper()) for n, c, t in MODELO]
    assert len(set(nomes)) == len(nomes)
    for l in dxf.layers:
        assert l.dxf.lineweight == -3, l.dxf.name                 # espessura «Padrão»: a pena pela CTB
    assert dxf.layers.get("VIEWPORT").is_frozen() and not dxf.layers.get("VIEWPORT").dxf.plot
    assert not dxf.layers.get("DEFPOINTS").dxf.plot
    assert dxf.layers.get("HACHURA_SOLO").dxf.true_color == 14533786
    for tipo in ("ESTILO_TQS_0001", "ESTILO_TQS_0002", "ESTILO_TQS_0004", "DASHED"):
        assert tipo in dxf.linetypes


def test_modelo_do_programa_e_o_do_escritorio():
    m = le.modelo()
    assert [(l.nome, l.cor, l.tipo_linha.upper()) for l in m.layers] == [(n, c, t.upper()) for n, c, t in MODELO]
    assert all(l.espessura == -3 for l in m.layers)
    nomes = {l.nome for l in m.layers}
    from estructo.desenho import esquema_plotagem as ep
    for objeto, partes in ep.PARTES.items():                        # toda parte da planta tem layer do modelo
        for parte in partes:
            assert m.layer_da_parte(objeto, parte) in nomes, (objeto, parte)


QUADRADO = ((0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0))


def test_partes_vao_para_as_layers_do_modelo_bylayer(tmp_path):
    tracos = [pd.Traco("Viga", "face", "linha", (QUADRADO,), True),
              pd.Traco("Viga", "oculta", "linha", (QUADRADO,), True),
              pd.Traco("Pilar", "contorno", "linha", (QUADRADO,), True),
              pd.Traco("Pilar", "titulo", "texto", (((0.5, 0.5),),), texto="P1", altura=0.12),
              pd.Traco("Viga", "titulo", "texto", (((0.5, 0.5),),), texto="V1", altura=0.12),
              pd.Traco("Laje", "titulo", "texto", (((0.5, 0.5),),), texto="L1", altura=0.12),
              pd.Traco("Eixo", "linha", "linha", (((0, 0), (5, 0)),)),
              pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (2.0, 0.0), (1.0, 0.5)),), padrao="linear"),
              pd.Traco("Laje", "desnivel_negativo", "hachura", (QUADRADO,), padrao="SOLID")]
    caminho = tmp_path / "p.dxf"
    pd.gravar(tracos, cd.padrao(), caminho, layers_escritorio=True)
    dxf = ezdxf.readfile(str(caminho))
    _confere_tabela(dxf)
    msp = dxf.modelspace()
    assert {e.dxf.text: e.dxf.layer for e in msp.query("TEXT")} == {"P1": "NOMEPIL", "V1": "NOMEVIGA",
                                                                    "L1": "NOMELAJE"}
    camadas = {e.dxf.layer.upper() for e in msp}
    assert camadas <= {n.upper() for n, *_ in MODELO}
    assert {"VIGAS", "VIGAINV", "PILARES", "EIXOS", "COTAS", "HACHURA_DFS"} <= camadas
    for e in msp:
        assert e.dxf.get("color", 256) == 256 and not e.dxf.hasattr("true_color")
        assert e.dxf.get("lineweight", -1) == -1
        assert e.dxf.get("linetype", "BYLAYER").upper() == "BYLAYER"


def test_sem_o_padrao_o_dxf_interno_nao_muda():
    """O PDF e a tela leem o DXF interno (layers PILAR-CONTORNO...): sem pedir, nada muda."""
    dxf, _ = pd.gravar([pd.Traco("Pilar", "contorno", "linha", (QUADRADO,), True)], cd.padrao())
    assert {e.dxf.layer for e in dxf.modelspace()} == {"PILAR-CONTORNO"}


def test_layerst_e_bloco_tracejado_da_locacao():
    """Os nomes do LAYERST.DAT do TQS (DESNIVEL, ESCADAVISTA) e o bloco tracejado da locação (D-1603) também vão para
    o modelo; o bloco continua tracejado pela entidade."""
    dxf = ezdxf.new("R2018")
    msp = dxf.modelspace()
    for nome in ("DESNIVEL", "ESCADAVISTA", "BLOCO-CONTORNO-TRACEJADO", "VIGA-FACE_SOBRE_HACHURA", "OUTRA"):
        dxf.layers.add(nome)
        msp.add_line((0, 0), (1, 0), dxfattribs={"layer": nome})
    le.aplicar(dxf, cd.padrao())
    assert [e.dxf.layer for e in msp] == ["HACHURA_DFS", "VIGAS", "SAPATAS", "VIGAS", "OUTRA"]
    assert msp[2].dxf.linetype == "ESTILO_TQS_0001"
    assert "OUTRA" in dxf.layers                                     # sem correspondência, fica como estava


def test_planta_do_exemplo_exportada_nas_layers_do_escritorio(janela_planta, tmp_path):
    janela, _planta, _ed, tipo = janela_planta
    caminho = tmp_path / "tipo.dxf"
    assert janela.exportar_planta_dxf(str(caminho))
    dxf = ezdxf.readfile(str(caminho))
    _confere_tabela(dxf)
    msp = dxf.modelspace()
    assert {e.dxf.text for e in msp.query("TEXT[layer=='NOMELAJE']")} == {lj.nome for lj in tipo.lajes}
    assert {e.dxf.text for e in msp.query("TEXT[layer=='NOMEVIGA']")} == {v.nome for v in tipo.vigas}
    assert msp.query("LWPOLYLINE[layer=='PILARES']") and msp.query("LINE[layer=='VIGAS']")
    assert {e.dxf.layer.upper() for e in msp} <= {n.upper() for n, *_ in MODELO}
    assert "padrão do escritório" in janela.statusBar().currentMessage()


# LY.2 (20/12/2026): as 83 layers das pranchas de armação do escritório, copiadas à mão da prancha 015 (iguais nas
# 004, 007, 025, 026 e na de sapatas): (nome, cor ACI, tipo de linha), na ordem da prancha
MODELO_ARMACAO = [("0", 7, "CONTINUOUS"), ("INDICACAO", 1, "CONTINUOUS"), ("TEXTARM", 50, "CONTINUOUS"),
                  ("LINHACOTA", 3, "CONTINUOUS"), ("FERROLONG", 4, "CONTINUOUS"), ("TITCORTE", 113, "CONTINUOUS"),
                  ("6", 6, "CONTINUOUS"), ("TITULOS", 124, "CONTINUOUS"), ("BLOCOEPS", 9, "CONTINUOUS"),
                  ("LINHAS", 3, "CONTINUOUS"), ("10", 10, "CONTINUOUS"), ("11", 11, "CONTINUOUS"),
                  ("12", 12, "CONTINUOUS"), ("13", 13, "CONTINUOUS"), ("HACHURA", 9, "CONTINUOUS"),
                  ("15", 15, "CONTINUOUS"), ("16", 7, "CONTINUOUS"), ("FERRO", 160, "CONTINUOUS"),
                  ("18", 4, "CONTINUOUS"), ("19", 5, "CONTINUOUS"), ("20", 4, "CONTINUOUS"), ("21", 2, "CONTINUOUS"),
                  ("22", 1, "CONTINUOUS"), ("23", 7, "CONTINUOUS"), ("24", 6, "CONTINUOUS"), ("25", 1, "CONTINUOUS"),
                  ("26", 3, "CONTINUOUS"), ("27", 4, "CONTINUOUS"), ("28", 4, "CONTINUOUS"), ("30", 4, "CONTINUOUS"),
                  ("100", 1, "CONTINUOUS"), ("101", 9, "CONTINUOUS"), ("102", 7, "CONTINUOUS"),
                  ("103", 2, "CONTINUOUS"), ("104", 11, "CONTINUOUS"), ("105", 3, "CONTINUOUS"),
                  ("106", 5, "CONTINUOUS"), ("107", 3, "CONTINUOUS"), ("108", 5, "CONTINUOUS"),
                  ("109", 3, "CONTINUOUS"), ("197", 3, "CONTINUOUS"), ("198", 2, "CONTINUOUS"),
                  ("199", 6, "CONTINUOUS"), ("200", 7, "ESTILO_TQS_0002"), ("201", 7, "ESTILO_TQS_0001"),
                  ("202", 7, "CONTINUOUS"), ("203", 7, "ESTILO_TQS_0001"), ("204", 7, "ESTILO_TQS_0003"),
                  ("205", 5, "ESTILO_TQS_0004"), ("206", 15, "CONTINUOUS"), ("207", 2, "CONTINUOUS"),
                  ("208", 5, "CONTINUOUS"), ("210", 15, "ESTILO_TQS_0002"), ("211", 7, "ESTILO_TQS_0001"),
                  ("214", 15, "CONTINUOUS"), ("215", 2, "CONTINUOUS"), ("216", 3, "CONTINUOUS"),
                  ("217", 3, "CONTINUOUS"), ("218", 2, "CONTINUOUS"), ("219", 15, "CONTINUOUS"),
                  ("220", 10, "CONTINUOUS"), ("221", 11, "CONTINUOUS"), ("222", 12, "CONTINUOUS"),
                  ("223", 6, "CONTINUOUS"), ("224", 1, "CONTINUOUS"), ("225", 15, "CONTINUOUS"),
                  ("226", 2, "CONTINUOUS"), ("227", 10, "CONTINUOUS"), ("228", 11, "CONTINUOUS"),
                  ("229", 12, "CONTINUOUS"), ("230", 6, "CONTINUOUS"), ("231", 3, "CONTINUOUS"),
                  ("232", 12, "CONTINUOUS"), ("233", 4, "CONTINUOUS"), ("234", 13, "CONTINUOUS"),
                  ("235", 5, "CONTINUOUS"), ("236", 2, "CONTINUOUS"), ("237", 6, "CONTINUOUS"),
                  ("238", 12, "CONTINUOUS"), ("239", 11, "CONTINUOUS"), ("240", 11, "CONTINUOUS"),
                  ("241", 12, "CONTINUOUS"), ("Defpoints", 7, "CONTINUOUS")]


def test_modelo_das_pranchas_de_armacao():
    m = le.modelo("armaduras")
    assert [(l.nome, l.cor, l.tipo_linha) for l in m.layers] == MODELO_ARMACAO
    assert all(l.espessura == -3 for l in m.layers)
    assert not next(l for l in m.layers if l.nome == "Defpoints").plotavel


def test_prancha_de_armacao_exportada_na_tabela_do_escritorio(tmp_path):
    """A folha de armação gravada sai com as 83 layers na ordem e nas cores do modelo; as entidades ficam onde
    estavam (TEXTARM, FERRO...) e uma layer usada fora do modelo continua no arquivo."""
    from estructo.desenho import saida_folha as sf
    from tests.test_fluxo_emissao_p7p import _projeto
    projeto, e, folha = _projeto()
    caminho = tmp_path / "arm.dxf"
    montada = sf.dxf_da_folha(projeto, e, folha)
    antes = {x.dxf.layer for x in montada.modelspace()}
    sf.exportar_dxf(projeto, e, folha, caminho, montada=montada)
    dxf = ezdxf.readfile(str(caminho))
    nomes = [l.dxf.name for l in dxf.layers]
    assert [n.upper() for n in nomes[:83]] == [n.upper() for n, *_ in MODELO_ARMACAO]
    for nome, cor, tipo in MODELO_ARMACAO:
        camada = dxf.layers.get(nome)
        assert (camada.color, camada.dxf.linetype.upper()) == (cor, tipo.upper())
        assert camada.dxf.lineweight == -3
    assert {x.dxf.layer for x in dxf.modelspace()} == antes
    assert set(nomes) >= antes
    assert {x.dxf.layer for x in montada.modelspace()} == antes                  # o documento do PDF não muda


def test_eixo_tracejado_no_pdf_da_planta(monkeypatch, tmp_path):
    """LY.3 (20/12/2026, «os eixos não estão saindo pontilhados no PDF»): na folha da planta o $LTSCALE é o da planta
    (500) e o ezdxf aplica o padrão já no papel. Oráculo à mão: o eixo (EIXO_PRINCIPAL pela layer) precisa de escala
    efetiva 1 no PDF, ciclo de 20,32 mm de papel (5,08 + 4,064 + 1,016 + 4,064 + 1,016 + 5,08); antes saía 500 (ciclo
    de 10 m: linha cheia). O DASHED da cubeta (padrão do acad.lin, sem medida de papel) fica como estava; depois do
    PDF o ltscale da entidade volta."""
    import ezdxf.addons.drawing as dr
    from reportlab.pdfgen import canvas

    from estructo.desenho import planta_dxf as pd
    from estructo.desenho import saida_folha as sf
    doc = ezdxf.new("R2018", setup=True)
    doc.header["$LTSCALE"] = 500.0
    doc.linetypes.add(pd.LINHA_EIXO_PRINCIPAL, pattern=list(pd.PADRAO_EIXO_PRINCIPAL))
    doc.layers.add("EIXO-LINHA", linetype=pd.LINHA_EIXO_PRINCIPAL)
    doc.layers.add("CUBETA-INTERNO", linetype="DASHED")
    bloco = doc.blocks.new(sf.BLOCO_PLANTA)
    eixo = bloco.add_line((0, 0), (20000, 0), dxfattribs={"layer": "EIXO-LINHA"})
    cubeta = bloco.add_line((0, 100), (2000, 100), dxfattribs={"layer": "CUBETA-INTERNO"})
    doc.modelspace().add_blockref(sf.BLOCO_PLANTA, (10, 10), dxfattribs={"xscale": 0.02, "yscale": 0.02})
    vistos = {}
    original = dr.Frontend

    class Espiao(original):
        def draw_layout(self, *a, **k):
            for nome, e in (("eixo", eixo), ("cubeta", cubeta)):
                p = self.ctx.resolve_all(e)
                vistos[nome] = p.linetype_scale
            return super().draw_layout(*a, **k)
    monkeypatch.setattr(dr, "Frontend", Espiao)
    c = canvas.Canvas(str(tmp_path / "f.pdf"))
    sf.desenhar_no_canvas(c, doc)
    assert vistos["eixo"] == pytest.approx(1.0)
    assert sum(abs(v) for v in pd.PADRAO_EIXO_PRINCIPAL[1:]) * vistos["eixo"] == pytest.approx(20.32)
    assert vistos["cubeta"] == pytest.approx(500.0)
    assert eixo.dxf.get("ltscale", 1.0) == 1.0


def test_tipos_de_linha_do_modelo_no_arquivo_entregue():
    """LY.3: no arquivo entregue os tipos de linha são os do modelo (ESTILO_TQS_0004 = 2,0: 0,5 −0,4 0,1 −0,4 0,1 −0,5,
    ESTILO_TQS_0001 = 1,0: 0,7 −0,3) e o $LTSCALE vai na razão do modelo (desenho em cm 1:50 com $LTSCALE 5): a planta
    em cm 1:50 grava 50 → 5."""
    dxf, _ = pd.gravar([pd.Traco("Eixo", "linha", "linha", (((0.0, 0.0), (10.0, 0.0)),), False)], cd.padrao(),
                       unidade="cm", escala=50.0, layers_escritorio=True)
    assert dxf.header["$LTSCALE"] == pytest.approx(5.0)
    assert dxf.layers.get("EIXOS").dxf.linetype == "ESTILO_TQS_0004"
    tags = dxf.linetypes.get("ESTILO_TQS_0004").pattern_tags.tags
    assert [round(t.value, 6) for t in tags if t.code in (40, 49)] == [2.0, 0.5, -0.4, 0.1, -0.4, 0.1, -0.5]
    tags = dxf.linetypes.get("ESTILO_TQS_0001").pattern_tags.tags
    assert [round(t.value, 6) for t in tags if t.code in (40, 49)] == [1.0, 0.7, -0.3]


def test_a_tabela_do_modelo_so_durante_a_gravacao_em23(tmp_path):
    """EM.23: o arquivo sai com a tabela do modelo, como lido de novo e regravado (a rota de antes), e o documento em
    memória volta às mesmas layers e tipos de linha, que o PDF lê depois."""
    dxf = ezdxf.new("R2018", setup=True)
    dxf.layers.get("0").dxf.color = 5
    for nome, cor in (("FERRO", 1), ("MINHA", 33), ("SEM-USO", 2)):
        dxf.layers.add(nome, color=cor, linetype="DASHED")
        if nome != "SEM-USO":
            dxf.modelspace().add_line((0, 0), (1, 1), dxfattribs={"layer": nome})
    retrato = lambda d: [[(e.dxf.name, e.dxf.handle, e.dxfattribs().get("color"), id(e)) for e in t]     # noqa: E731
                         for t in (d.layers, d.linetypes)]
    dxf.saveas(tmp_path / "antes.dxf")
    antes, no_banco = retrato(dxf), len(dxf.entitydb)
    with le.tabela_do_modelo(dxf, "armaduras"):
        dxf.saveas(tmp_path / "novo.dxf")
    assert retrato(dxf) == antes and len(dxf.entitydb) == no_banco
    assert not dxf.audit().has_errors
    relido = ezdxf.readfile(tmp_path / "antes.dxf")
    le.aplicar_tabela(relido, "armaduras")
    novo = ezdxf.readfile(tmp_path / "novo.dxf")
    assert _tabela(novo) == _tabela(relido)
    assert {n.dxf.name for n in novo.linetypes} == {n.dxf.name for n in relido.linetypes}
    assert "MINHA" in novo.layers and not novo.audit().has_errors
