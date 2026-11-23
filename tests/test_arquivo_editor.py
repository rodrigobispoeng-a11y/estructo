"""Menu Arquivo do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): Novo com formato (o tipo do documento e as
ferramentas), salvar com pavimento e pasta, salvar como (cópia) e o PDF do documento na escala dele."""
from __future__ import annotations

import pytest

from estructo.desenho import arquivo_editor as ae
from estructo.desenho import documento as dd
from estructo.desenho import saida_folha as sf
from estructo.desenho.arvore_detalhes import pasta_do_documento
from estructo.desenho.ferro_desenho import Ferro


@pytest.mark.parametrize("formato, tipo", [("Viga", "armadura_viga"), ("Pilar", "armadura_pilar"),
                                           ("Laje", "armadura_laje"), ("Contenção", "armadura_muro"),
                                           ("Fundação", "armadura_fundacao")])
def test_novo_desenho_limpo_do_formato(formato, tipo):
    doc = ae.novo_documento(formato)
    assert doc.tipo == tipo and doc.objetos == [] and doc.pavimento_id == ""
    assert 220 in {n.numero for n in doc.niveis}                   # o nível das armaduras, como no detalhe gerado
    assert ae.formato_do_tipo(tipo) == formato


def test_formato_desconhecido_recusado():
    with pytest.raises(ValueError):
        ae.novo_documento("Escada rolante")


def test_salvar_com_pavimento_e_pasta():
    doc = ae.novo_documento("Viga", "V99")
    salvo = ae.para_salvar(doc, "V99", "pav1", "vigas")
    assert (salvo.id, salvo.pavimento_id, salvo.pasta) == (doc.id, "pav1", "")     # pasta do tipo: campo vazio
    assert pasta_do_documento(salvo, {"pav1"}) == ("vigas", "pav1")
    outra = ae.para_salvar(doc, "V99", "pav1", "desenhos")
    assert outra.pasta == "desenhos" and pasta_do_documento(outra, {"pav1"}) == ("desenhos", "pav1")
    # pasta do edifício (pilares, fundações, contenções): sem pavimento
    assert ae.para_salvar(doc, "V99", "pav1", "fundacoes").pavimento_id == ""
    with pytest.raises(ValueError):
        ae.para_salvar(doc, "  ", "pav1", "vigas")


def test_salvar_como_e_copia_com_outro_id():
    doc = ae.novo_documento("Pilar", "P1")
    doc.verificacao = "Verificada"
    copia = ae.para_salvar(doc, "P1 cópia", "", "pilares", copia=True)
    assert copia.id != doc.id and copia.nome == "P1 cópia" and copia.verificacao == "Gerada"
    assert doc.nome == "P1"                                      # o original não muda


def test_pdf_do_documento_na_escala(tmp_path):
    # ferro reto de 2 m em 1:50: 2000 mm / 50 = 40 mm de papel; margem de 10 mm dos dois lados → 60 mm de largura;
    # altura: a chamada automática do ferro («1 N1 …») fica acima da barra, com o topo a 150 mm do modelo (texto
    # 3 mm de papel × 50) → 150/50 = 3 mm + 2·10 de margem = 23 mm
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, niveis=[dd.NivelDesenho(220, "Armaduras")],
                              objetos=[dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1))])
    caminho = tmp_path / "v1.pdf"
    largura, altura = sf.exportar_pdf_documento(doc, caminho)
    assert largura == pytest.approx(60.0, abs=0.5)
    assert altura == pytest.approx(23.0, abs=0.5)
    assert caminho.read_bytes().startswith(b"%PDF")
