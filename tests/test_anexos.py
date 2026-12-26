"""Anexos dos itens da compatibilização (28/11/2026). Oráculo: os bytes da cópia iguais aos do original, nomes
repetidos numerados à mão (planta.pdf, planta-2.pdf, planta-3.pdf), ida e volta pelo arquivo do projeto."""
from __future__ import annotations

import pytest

from estructo.modelo.anotacoes import Anexo, Anotacao, anexar, validar_anotacao


def test_anexar_copia_sem_sobrescrever(tmp_path):
    original = tmp_path / "origem" / "planta.pdf"
    original.parent.mkdir()
    original.write_bytes(b"%PDF-1.4 teste")
    a = Anotacao("Furo na viga V3", disciplina="EST × HID")
    pasta = tmp_path / "projeto-anexos"
    nomes = [anexar(a, original, pasta, "Rodrigo", "28/11/2026") for _ in range(3)]
    assert [x.nome for x in nomes] == ["planta.pdf"] * 3
    assert sorted(p.name for p in pasta.iterdir()) == ["planta-2.pdf", "planta-3.pdf", "planta.pdf"]
    assert all(open(x.caminho, "rb").read() == b"%PDF-1.4 teste" for x in a.anexos)
    assert validar_anotacao(a) == []
    with pytest.raises(FileNotFoundError):
        anexar(a, tmp_path / "nao-existe.dwg", pasta)
    assert len(a.anexos) == 3
    a.anexos.append(Anexo("", ""))
    assert any("anexo sem nome" in e for e in validar_anotacao(a))


def test_anexos_no_arquivo_do_projeto(tmp_path):
    from estructo.modelo import arquivo
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = projeto.edificios[0]
    e.anotacoes.append(Anotacao("Item com anexo", disciplina="EST × ARQ",
                                anexos=[Anexo("corte.dwg", "/x/corte.dwg", "Ana", "28/11/2026")]))
    caminho = tmp_path / ("p" + arquivo.EXTENSAO)
    arquivo.salvar(projeto, caminho)
    [lido] = [a for a in arquivo.abrir(caminho).edificios[0].anotacoes if a.titulo == "Item com anexo"]
    assert [(x.nome, x.caminho, x.autor, x.data) for x in lido.anexos] == [("corte.dwg", "/x/corte.dwg", "Ana",
                                                                             "28/11/2026")]
    assert isinstance(lido.anexos[0], Anexo)


def test_anexos_vao_e_voltam_pelo_bcf(tmp_path):
    import xml.etree.ElementTree as ET
    import zipfile

    from estructo.bim.bcf import exportar_bcf, importar_bcf, mesclar
    a = Anotacao("Furo na viga V3", disciplina="EST × HID", data="28/11/2026",
                 anexos=[Anexo("planta.pdf", "/obra/anexos/planta.pdf", "Ana", "28/11/2026")])
    caminho = tmp_path / "x.bcfzip"
    exportar_bcf([a], caminho)
    with zipfile.ZipFile(caminho) as z:
        topico = ET.fromstring(z.read(f"{a.id}/markup.bcf")).find("Topic")
    # ordem do markup.xsd: ... CreationAuthor, Description?, DocumentReference*
    assert [e.tag for e in topico][-1] == "DocumentReference"
    d = topico.find("DocumentReference")
    assert d.get("isExternal") == "true" and d.findtext("ReferencedDocument") == "/obra/anexos/planta.pdf"
    assert d.findtext("Description") == "planta.pdf"
    [t] = importar_bcf(caminho)
    assert t.documentos == [("planta.pdf", "/obra/anexos/planta.pdf")]
    novo = []
    mesclar(novo, [t], "EST × ARQ")
    assert [(x.nome, x.caminho) for x in novo[0].anexos] == [("planta.pdf", "/obra/anexos/planta.pdf")]
    # o mesmo BCF de novo não duplica; um documento novo soma
    t.documentos.append(("corte.dwg", "C:\\\\obra\\\\corte.dwg"))
    assert mesclar(novo, [t], "EST × ARQ") == (0, 1) and [x.nome for x in novo[0].anexos] == ["planta.pdf", "corte.dwg"]
    assert mesclar(novo, [t], "EST × ARQ") == (0, 0)
