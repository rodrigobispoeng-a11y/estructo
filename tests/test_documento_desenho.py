"""P.1a: documento de desenho do editor gráfico (ADR-0007). Oráculos à mão em cada teste."""
import math

import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.modelo.elementos import DesenhoPlanta


def _doc(**kw):
    return dd.DocumentoDesenho(nome="Teste", **kw)


def test_tipo_escolhe_a_tabela_de_camadas():
    assert _doc(tipo="planta_formas").tabela_camadas == "formas"
    assert _doc(tipo="armadura_viga").tabela_camadas == "armaduras"
    assert _doc(tipo="detalhe_tipico").tabela_camadas == "formas"     # hipótese D-134
    assert dd.validar(_doc(tipo="viga_qualquer"))


def test_niveis_visiveis_e_travados():
    linha = dt.Primitiva("Linha", [(0, 0), (1, 0)])
    doc = _doc(niveis=[dd.NivelDesenho(9, "Contorno"), dd.NivelDesenho(1, "Cotas", visivel=False),
                       dd.NivelDesenho(2, "Eixos", travado=True)],
               objetos=[dd.ObjetoDesenho(9, linha), dd.ObjetoDesenho(1, linha), dd.ObjetoDesenho(2, linha)])
    assert dd.validar(doc) == []
    assert [o.nivel for o in doc.visiveis()] == [9, 2]
    assert [o.nivel for o in doc.editaveis()] == [9]


@pytest.mark.parametrize("mexer, trecho", [
    (lambda d: setattr(d, "escala", 0), "escala"),
    (lambda d: setattr(d, "nome", 12), "são texto"),
    (lambda d: d.objetos.append(dd.ObjetoDesenho(1, dt.Primitiva("Linha", [(0, 0), (1, 1)]), id=3)), "deve ser texto"),
    (lambda d: setattr(d, "escala", 20.0), "escala"),
    (lambda d: d.niveis.append(dd.NivelDesenho(1, "De novo")), "repetido"),
    (lambda d: setattr(d, "niveis", []), "ao menos um nível"),
    (lambda d: d.niveis.append(dd.NivelDesenho(0, "Zero")), "de 1 a 255"),      # D-136: o nível vai à pena ACI
    (lambda d: d.niveis.append(dd.NivelDesenho(256, "Fora")), "de 1 a 255"),
    (lambda d: d.objetos.append(dd.ObjetoDesenho(7, dt.Primitiva("Linha", [(0, 0), (1, 1)]))), "não existe"),
    (lambda d: d.objetos.append(dd.ObjetoDesenho(1)), "nem nenhuma"),
    (lambda d: d.objetos.append(dd.ObjetoDesenho(1, dt.Primitiva("Linha", [(0, 0), (1, 1)]),
                                                 DesenhoPlanta(pontos=[(0, 0)], texto="x"))), "não as duas"),
    (lambda d: d.objetos.append(dd.ObjetoDesenho(1, dt.Primitiva("Círculo", [(0, 0)], raio=-1))), "raio"),
])
def test_validacao_aponta_o_problema(mexer, trecho):
    doc = _doc()
    mexer(doc)
    erros = dd.validar(doc)
    assert any(trecho in e for e in erros), erros


def test_ida_e_volta_pelo_dicionario_e_leitura_estrita():
    doc = _doc(tipo="armadura_pilar", escala=25,
               niveis=[dd.NivelDesenho(9, "Contorno"), dd.NivelDesenho(3, "Textos", travado=True)],
               objetos=[dd.ObjetoDesenho(9, dt.Primitiva("Polilinha", [(0, 0), (0.2, 0), (0.2, 0.6)], fechada=False)),
                        dd.ObjetoDesenho(3, anotacao=DesenhoPlanta(pontos=[(0.1, 0.3)], texto="P1 20x60"))])
    dados = dd.para_dict(doc)
    volta = dd.de_dict(dados)
    assert volta == doc
    assert isinstance(volta.objetos[0].primitiva.pontos[1], tuple)
    with pytest.raises(dd.DocumentoInvalido, match="campos desconhecidos"):
        dd.de_dict({**dados, "camada_cad": "X"})
    with pytest.raises(dd.DocumentoInvalido, match="não é um documento"):
        dd.de_dict({**dados, "formato": "outro"})
    ruim = dd.para_dict(doc)
    ruim["objetos"][0]["nivel"] = 8
    with pytest.raises(dd.DocumentoInvalido, match="não existe"):
        dd.de_dict(ruim)


def test_detalhe_tipico_vira_documento_e_volta_sem_perda():
    detalhe = dt.DetalheTipico(nome="Furo em viga", categoria="Vigas", escala=20,
                               primitivas=[dt.Primitiva("Linha", [(0, 0), (0.5, 0)]),
                                           dt.Primitiva("Círculo", [(0.25, 0.1)], raio=0.05)],
                               anotacoes=[DesenhoPlanta(pontos=[(0.25, 0.3)], texto="FURO Ø10")])
    doc = dd.de_detalhe(detalhe)
    assert (doc.tipo, doc.escala, doc.nome, len(doc.objetos)) == ("detalhe_tipico", 20, "Furo em viga", 3)
    assert dd.validar(doc) == []
    volta = dd.para_detalhe(doc, "Vigas")
    assert volta == detalhe
    doc.tipo = "armadura_viga"
    with pytest.raises(dd.DocumentoInvalido, match="não vai para a biblioteca"):
        dd.para_detalhe(doc, "Vigas")


def test_caixa_com_circulo_e_arcos():
    """Oráculo: círculo de centro (2, 0) e raio 0,5 → x de 1,5 a 2,5. Arco de raio 1 em (0, 0) de 3π/4 a 5π/4 passa
    por π: x mínimo −1, x máximo cos 3π/4 = −√2/2, y de −√2/2 a +√2/2. Arco de 0 a π/2: (0, 0) a (1, 1)."""
    r2 = math.sqrt(2) / 2
    doc = _doc(objetos=[dd.ObjetoDesenho(1, dt.Primitiva("Arco", [(0, 0)], raio=1.0, inicio=3 * math.pi / 4,
                                                         varredura=math.pi / 2))])
    assert dd.caixa(doc) == pytest.approx((-1.0, -r2, -r2, r2))
    doc.objetos[0].primitiva.varredura = -math.pi / 2            # sentido horário: de π/4 a 3π/4, passa por π/2
    assert dd.caixa(doc) == pytest.approx((-r2, r2, r2, 1.0))
    doc = _doc(objetos=[dd.ObjetoDesenho(1, dt.Primitiva("Arco", [(0, 0)], raio=1.0, inicio=0.0,
                                                         varredura=math.pi / 2)),
                        dd.ObjetoDesenho(1, dt.Primitiva("Círculo", [(2, 0)], raio=0.5))])
    assert dd.caixa(doc) == pytest.approx((0.0, -0.5, 2.5, 1.0))
    doc.niveis[0].visivel = False
    assert dd.caixa(doc) is None
    assert dd.caixa(doc, so_visiveis=False) == pytest.approx((0.0, -0.5, 2.5, 1.0))


def test_validar_so_os_objetos_pedidos_e_caixa_por_objeto():
    """P.1e3: o histórico confere só os objetos tocados; as regras do documento inteiro valem sempre."""
    doc = _doc(objetos=[dd.ObjetoDesenho(1, dt.Primitiva("Linha", [(0, 0), (1, 1)]), id="bom"),
                        dd.ObjetoDesenho(7, dt.Primitiva("Linha", [(0, 0), (1, 1)]), id="ruim")])
    assert any("ruim" in e for e in dd.validar(doc))
    assert dd.validar(doc, objetos=["bom"]) == []
    assert any("ruim" in e for e in dd.validar(doc, objetos=["ruim"]))
    doc.objetos.append(dd.ObjetoDesenho(1, dt.Primitiva("Linha", [(0, 0), (1, 0)]), id="bom"))
    assert any("repetido" in e for e in dd.validar(doc, objetos=[]))
    # caixa de um objeto: círculo de centro (1, 2) e raio 0,5 → (0,5; 1,5; 1,5; 2,5)
    o = dd.ObjetoDesenho(1, dt.Primitiva("Círculo", [(1, 2)], raio=0.5))
    assert dd.caixa_objeto(o) == pytest.approx((0.5, 1.5, 1.5, 2.5))
    assert dd.caixa_objeto(dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(pontos=[(3, 4)], texto="x"))) == (3, 4, 3, 4)


def test_niveis_do_detalhe_vao_para_a_biblioteca_e_voltam():
    """P.2b (D-137): o detalhe guarda os níveis e o nível de cada objeto (primitivas, depois anotações, na ordem do
    documento); o detalhe só com o nível 1 "Geral" grava listas vazias, como os da biblioteca antiga."""
    doc = _doc(niveis=[dd.NivelDesenho(1, "Geral"), dd.NivelDesenho(7, "Ferros", travado=True)],
               objetos=[dd.ObjetoDesenho(7, dt.Primitiva("Linha", [(0, 0), (1, 0)])),
                        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(pontos=[(0, 1)], texto="N1")),
                        dd.ObjetoDesenho(1, dt.Primitiva("Círculo", [(2, 0)], raio=0.1))])
    detalhe = dd.para_detalhe(doc, "Vigas")
    assert detalhe.niveis == [[1, "Geral"], [7, "Ferros"]] and detalhe.nivel_objetos == [7, 1, 1]
    assert dt.validar_detalhe(detalhe) == []
    volta = dd.de_detalhe(dt.de_dict(dt.para_dict(detalhe)))
    assert [(n.numero, n.nome) for n in volta.niveis] == [(1, "Geral"), (7, "Ferros")]
    assert [(o.nivel, o.primitiva.tipo if o.primitiva else "anotação") for o in volta.objetos] == [
        (7, "Linha"), (1, "Círculo"), (1, "anotação")]
    simples = dd.para_detalhe(_doc(objetos=[dd.ObjetoDesenho(1, dt.Primitiva("Linha", [(0, 0), (1, 0)]))]), "Vigas")
    assert (simples.niveis, simples.nivel_objetos) == ([], [])
    detalhe.nivel_objetos = [7, 1]
    assert any("um nível por objeto" in e for e in dt.validar_detalhe(detalhe))
    detalhe.nivel_objetos = [7, 3, 1]
    assert any("nível 3" in e for e in dt.validar_detalhe(detalhe))
    detalhe.nivel_objetos, detalhe.niveis = [7, 1, 1], [[1, "Geral"], [1, "De novo"]]
    assert any("repetido" in e for e in dt.validar_detalhe(detalhe))
    detalhe.nivel_objetos, detalhe.niveis = [], [[2, "X"]]                # editado à mão: tudo iria ao nível 1
    assert any("nível 1" in e for e in dt.validar_detalhe(detalhe))


def test_substituir_detalhe_na_biblioteca():
    bib = dt.BibliotecaDetalhes()
    a = dt.adicionar(bib, dt.DetalheTipico(nome="A", categoria="Vigas", primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 0)])]))
    dt.adicionar(bib, dt.DetalheTipico(nome="B", categoria="Vigas", primitivas=[dt.Primitiva("Linha", [(0, 0), (1, 0)])]))
    novo = dt.DetalheTipico(nome="A revisado", categoria="Vigas", primitivas=[dt.Primitiva("Linha", [(0, 0), (2, 0)])],
                            id=a.id)
    dt.substituir(bib, novo)
    assert [d.nome for d in bib.detalhes] == ["A revisado", "B"] and bib.detalhes[0] is novo
    with pytest.raises(ValueError, match="já existe B"):
        dt.substituir(bib, dt.DetalheTipico(nome="b", categoria="Vigas", primitivas=novo.primitivas, id=a.id))
    with pytest.raises(ValueError, match="não está na biblioteca"):
        dt.substituir(bib, dt.DetalheTipico(nome="C", categoria="Vigas", primitivas=novo.primitivas))
