"""DXF com entidade numa camada que não está na tabela de camadas (válido no formato; o ezdxf não a cria): a prancha de cabos
usa a tinta padrão e a linha contínua, sem cair (revisão do código, 24/12/2026)."""
import ezdxf

from estructo.protensao.vigacalc import protensao_editor as ped


def test_camada_nao_declarada_usa_o_padrao():
    doc = ezdxf.new()
    linha = doc.modelspace().add_line((0, 0), (1, 0), dxfattribs={"layer": "SEM_TABELA"})
    assert ped._cor(doc, linha) is None and ped._tipo_linha(doc, linha) == ""
