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
