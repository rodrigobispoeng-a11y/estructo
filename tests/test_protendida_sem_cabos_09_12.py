"""Viga protendida cujos cabos não cabem na face (VP102 da OBRA-3, decisão do Eng. Rodrigo 09/12/2026: «Manter sem
cabo, com aviso»): o motivo sai escrito na folha, abaixo da passiva."""
from estructo.desenho import documento as dd
from estructo.modelo.elementos import DesenhoPlanta
from estructo.protensao import desenho as pd


def test_nota_dos_cabos_nao_detalhados_abaixo_da_passiva():
    doc = dd.DocumentoDesenho()
    doc.objetos.append(dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Linha", pontos=[(0.0, 0.0), (5.0, 0.0)])))
    erro = ("4 placas não cabem na face 26 x 30 cm com 8 × 15 cm entre eixos: cabem no máximo 3. "
            "Ajuste os espaçamentos admissíveis em Arquivos do TQS › Placas.")
    pd._nota_sem_cabos(doc, 1.0, erro)
    textos = [o.anotacao for o in doc.objetos if o.anotacao.tipo == "Texto"]
    assert [t.texto for t in textos] == [
        "CABOS NÃO DETALHADOS:", "4 placas não cabem na face 26 x 30 cm com 8 × 15 cm entre eixos: cabem no máximo 3."]
    # abaixo da passiva (y < 0), a primeira linha em cima, 2 mm de papel
    assert textos[0].pontos[0][1] < 0 and textos[1].pontos[0][1] < textos[0].pontos[0][1]
    assert all(t.altura_texto == 2.0 and t.pontos[0][0] == 1.0 for t in textos)
