"""BCF 2.1 dos itens da compatibilização (28/11/2026).

Oráculos à mão: câmera em (10, 0, 0) olhando o foco (0, 0, 0) → CameraDirection (−1, 0, 0); plano de corte em z = 3
que mantém o lado de baixo (normal −Z) → Direction (0, 0, +1) (na BCF aponta para o invisível); caixa de 0 a 2 em x,
y, z → seis planos com Direction para fora. Um BCF escrito à mão, como o de outro programa (com namespace e status
«Closed»), entra com os nomes do Estructo.
"""
from __future__ import annotations

import zipfile
import xml.etree.ElementTree as ET

import pytest

from estructo.bim.bcf import (ErroBCF, corte_dos_planos, data_br, data_iso, exportar_bcf, guid, importar_bcf, mesclar,
                              planos_bcf)
from estructo.modelo.anotacoes import Anotacao, Comentario, Marcacao, validar_anotacao

CAM = {"foco": (0.0, 0.0, 0.0), "posicao": (10.0, 0.0, 0.0), "cima": (0.0, 0.0, 1.0), "ortogonal": False,
       "campo": 49.0}


def _anotacao():
    return Anotacao("Prumada AF-1 na viga", descricao="Furo ou desvio", categoria="Correção", status="Em análise",
                    autor="Rodrigo", data="27/11/2026", origem="Vista 3D", disciplina="EST × HID", camera=dict(CAM),
                    marcacoes=[Marcacao("Seta", [(0.0, 0.0, 0.0), (1.0, 2.0, 3.0)]),
                               Marcacao("Nuvem", [(0, 0, 0), (1, 1, 1)])],
                    comentarios=[Comentario("Hidráulica propõe desvio", "Ana", "28/11/2026")],
                    estado={"corte": {"tipo": "plano", "ponto": (0.0, 0.0, 3.0), "normal": (0.0, 0.0, -1.0),
                                      "direcao": "Z"}})


def test_datas_e_guid():
    assert data_iso("27/11/2026") == "2026-11-27T00:00:00Z"
    assert data_br("2026-11-27T14:30:00+00:00") == "27/11/2026" and data_br("2026-11-27T14:30:00Z") == "27/11/2026"
    a = _anotacao()
    assert guid(a.id) == a.id and guid("abc") == guid("abc") != guid("abd")


def test_planos_com_direcao_para_o_invisivel():
    assert planos_bcf({"tipo": "plano", "ponto": (0, 0, 3), "normal": (0, 0, -1)}) == [((0, 0, 3), (0.0, 0.0, 1.0))]
    caixa = planos_bcf({"tipo": "caixa", "minimo": (0, 0, 0), "maximo": (2, 2, 2)})
    assert len(caixa) == 6 and ((0, 0, 0), (-1.0, 0.0, 0.0)) in caixa and ((2, 2, 2), (0.0, 0.0, 1.0)) in caixa
    assert corte_dos_planos(caixa) == {"tipo": "caixa", "minimo": (0, 0, 0), "maximo": (2, 2, 2)}


def test_exporta_no_formato_da_2_1(tmp_path):
    a = _anotacao()
    caminho = tmp_path / "compat.bcfzip"
    assert exportar_bcf([a], caminho, lambda _a: b"\x89PNG\r\n\x1a\nfalso") == 1
    with zipfile.ZipFile(caminho) as z:
        nomes = set(z.namelist())
        assert {"bcf.version", f"{a.id}/markup.bcf", f"{a.id}/viewpoint.bcfv", f"{a.id}/snapshot.png"} <= nomes
        versao = ET.fromstring(z.read("bcf.version"))
        assert versao.get("VersionId") == "2.1"
        markup = ET.fromstring(z.read(f"{a.id}/markup.bcf"))
        vista = ET.fromstring(z.read(f"{a.id}/viewpoint.bcfv"))
    topico = markup.find("Topic")
    assert topico.get("Guid") == a.id and topico.get("TopicStatus") == "In Progress"
    assert topico.get("TopicType") == "Correção"
    # ordem do markup.xsd: Title, Labels, CreationDate, CreationAuthor, Description
    assert [e.tag for e in topico] == ["Title", "Labels", "CreationDate", "CreationAuthor", "Description"]
    assert topico.findtext("Labels") == "EST × HID"
    c = markup.find("Comment")
    assert [e.tag for e in c] == ["Date", "Author", "Comment", "Viewpoint"]
    assert c.findtext("Comment") == "Hidráulica propõe desvio" and c.findtext("Author") == "Ana"
    assert markup.find("Viewpoints/Snapshot").text == "snapshot.png"
    cam = vista.find("PerspectiveCamera")
    assert [float(cam.find("CameraDirection").findtext(k)) for k in "XYZ"] == [-1.0, 0.0, 0.0]
    assert float(cam.findtext("FieldOfView")) == 49.0
    assert [e.tag for e in vista] == ["PerspectiveCamera", "Lines", "ClippingPlanes"]     # ordem do visinfo.xsd
    plano = vista.find("ClippingPlanes/ClippingPlane")
    assert [float(plano.find("Direction").findtext(k)) for k in "XYZ"] == [0.0, 0.0, 1.0]
    assert len(vista.findall("Lines/Line")) == 1                                        # só a seta (nuvem fica fora)


def test_ida_e_volta_mantem_o_item(tmp_path):
    a = _anotacao()
    caminho = tmp_path / "compat.bcfzip"
    exportar_bcf([a], caminho)
    [t] = importar_bcf(caminho)
    assert (t.guid, t.titulo, t.status, t.autor, t.data, t.descricao) == (
        a.id, a.titulo, "Em análise", "Rodrigo", "27/11/2026", "Furo ou desvio")
    assert t.rotulos == ["EST × HID"] and t.tipo == "Correção"
    assert t.camera["posicao"] == (10.0, 0.0, 0.0) and t.camera["foco"] == pytest.approx((0.0, 0.0, 0.0))
    assert t.corte == {"tipo": "plano", "ponto": (0.0, 0.0, 3.0), "normal": (-0.0, -0.0, -1.0), "direcao": "Livre"}
    assert t.linhas == [((0.0, 0.0, 0.0), (1.0, 2.0, 3.0))]
    # reimportar no mesmo projeto não duplica
    lista = [a]
    assert mesclar(lista, [t], "EST × ARQ") == (0, 0) and len(lista) == 1 and len(a.comentarios) == 1


BCF_DE_FORA = {
    "bcf.version": '<?xml version="1.0"?><Version VersionId="2.1"><DetailedVersion>2.1</DetailedVersion></Version>',
    "3f2504e0-4f89-11d3-9a0c-0305e82c3301/markup.bcf": """<?xml version="1.0" encoding="UTF-8"?>
<Markup xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <Topic Guid="3f2504e0-4f89-11d3-9a0c-0305e82c3301" TopicType="Issue" TopicStatus="Closed">
    <Title>Eletroduto no fundo da viga V12</Title>
    <Labels>EST × ELE</Labels>
    <CreationDate>2026-11-26T18:20:00Z</CreationDate>
    <CreationAuthor>eletrica@escritorio</CreationAuthor>
    <Description>Rever passagem</Description>
  </Topic>
  <Comment Guid="7c9e6679-7425-40de-944b-e07fc1f90ae7">
    <Date>2026-11-27T09:00:00Z</Date><Author>eletrica@escritorio</Author><Comment>Desviado na R02</Comment>
  </Comment>
  <Viewpoints Guid="9b2e1a5e-0000-4000-8000-000000000001">
    <Viewpoint>vista1.bcfv</Viewpoint><Snapshot>vista1.png</Snapshot>
  </Viewpoints>
</Markup>""",
    "3f2504e0-4f89-11d3-9a0c-0305e82c3301/vista1.bcfv": """<?xml version="1.0" encoding="UTF-8"?>
<VisualizationInfo Guid="9b2e1a5e-0000-4000-8000-000000000001">
  <OrthogonalCamera>
    <CameraViewPoint><X>5</X><Y>5</Y><Z>20</Z></CameraViewPoint>
    <CameraDirection><X>0</X><Y>0</Y><Z>-1</Z></CameraDirection>
    <CameraUpVector><X>0</X><Y>1</Y><Z>0</Z></CameraUpVector>
    <ViewToWorldScale>12</ViewToWorldScale>
  </OrthogonalCamera>
</VisualizationInfo>""",
}


def test_importa_bcf_de_outro_programa_e_soma_comentario(tmp_path):
    caminho = tmp_path / "eletrica.bcfzip"
    with zipfile.ZipFile(caminho, "w") as z:
        for nome, texto in BCF_DE_FORA.items():
            z.writestr(nome, texto.encode("utf-8"))
        z.writestr("3f2504e0-4f89-11d3-9a0c-0305e82c3301/vista1.png", b"png")
    [t] = importar_bcf(caminho)
    assert t.status == "Cancelada" and t.data == "26/11/2026" and t.captura == b"png"
    assert t.camera == {"foco": (5.0, 5.0, 10.0), "posicao": (5.0, 5.0, 20.0), "cima": (0.0, 1.0, 0.0),
                        "ortogonal": True, "escala": 12.0}
    lista = []
    gravadas = []
    novas, atualizadas = mesclar(lista, [t], "EST × ARQ", lambda a, b: gravadas.append(b) or f"/x/{a.id}.png")
    assert (novas, atualizadas) == (1, 0)
    a = lista[0]
    assert a.disciplina == "EST × ELE" and a.categoria == "Outra" and a.captura.endswith(".png") and gravadas == [b"png"]
    assert [c.texto for c in a.comentarios] == ["Desviado na R02"]
    assert validar_anotacao(a) == []
    # a mesma resposta chega de novo com mais um comentário: soma só o novo
    t.comentarios.append(type(t.comentarios[0])("11111111-1111-4111-8111-111111111111", "Conferido", "Rodrigo",
                                                  "28/11/2026"))
    t.status = "Resolvida"
    assert mesclar(lista, [t], "EST × ARQ") == (0, 1)
    assert [c.texto for c in a.comentarios] == ["Desviado na R02", "Conferido"] and a.status == "Resolvida"


def test_sem_rotulo_vai_para_a_disciplina_escolhida_e_arquivo_ruim(tmp_path):
    from estructo.bim.bcf import TopicoBCF
    lista = []
    mesclar(lista, [TopicoBCF(guid="x", titulo="Sem rótulo")], "EST × SAN")
    assert lista[0].disciplina == "EST × SAN"
    ruim = tmp_path / "ruim.bcfzip"
    ruim.write_text("não é zip")
    with pytest.raises(ErroBCF):
        importar_bcf(ruim)
