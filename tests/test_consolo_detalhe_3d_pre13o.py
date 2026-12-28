"""PRE.13o: «Ferros em 3D» a partir do detalhe do consolo do edifício.

Oráculo: as quantidades de cada posição na prancha e a simetria do par de consolos opostos."""
import copy
import json
from collections import Counter

import pytest

from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.bim.exportar_ifc import barras_do_edificio
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo

DOIS_VAOS = ((0, 0), (1, 180), (1, 0), (2, 180))


@pytest.fixture(scope="module")
def docs():
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, DOIS_VAOS)
    return e, {d.nome: d for d in cm.documentos(p, e, {})[0]}


@pytest.mark.parametrize("nome", ("C1=C4", "C2=C3"))
def test_as_barras_da_prancha(docs, nome):
    doc = docs[1][nome]
    d = doc.aplicacao["modelo_3d"]
    assert json.loads(json.dumps(d)) == d
    c = co.do_documento(doc)
    assert c.origem == "consolo" and not c.editavel
    assert [Counter(b.marca for b in c.barras)[k] for k in range(1, len(doc.aplicacao["aco"]) + 1)] == [n for _aco, _phi, n, _c in doc.aplicacao["aco"]]
    assert len({b.id for b in c.barras}) == len(c.barras)
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.classe in ("C1", "C5")]


def test_o_par_oposto_sai_inteiro_e_simetrico(docs):
    """Pilar de 40: as peças de um lado espelhadas em x = −20 cm são as do outro."""
    c = co.do_documento(docs[1]["C2=C3"])
    def forma(b, espelho):
        return b.marca, tuple(sorted((round(-0.40 - x if espelho else x, 5), round(y, 5), round(z, 5)) for x, y, z in b.pontos))
    assert Counter(forma(b, False) for b in c.barras) == Counter(forma(b, True) for b in c.barras)
    assert len(c.hospedeiros) == 3


@pytest.mark.parametrize("nome", ("C1=C4", "C2=C3"))
def test_estribos_com_ganchos_como_na_calculadora(docs, nome):
    """Só o estribo sem canto livre para o gancho fica fechado (o do meio dos opostos); abrir não cria cruzamento nem falta de cobrimento."""
    doc = docs[1][nome]
    antes, c = co.do_documento(doc, realista=False), co.do_documento(doc)
    fechados = [b for b in antes.barras if b.fechada]
    assert fechados and len([b for b in c.barras if b.fechada]) <= (0 if nome == "C1=C4" else len(fechados) // 3)
    assert [b.marca for b in c.barras] == [b.marca for b in antes.barras]
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.severidade != "leve"]


def test_o_ifc_segue_com_as_barras_do_pilar(docs):
    """A armadura do consolo vai com a do pilar (PRE.13f): o detalhe dele não a repete, também quando é de um consolo só."""
    e, por_nome = copy.deepcopy(docs[0]), copy.deepcopy(docs[1])
    consolo = e.pavimentos[1].consolos[0]
    por_nome["C1=C4"].nome = consolo.nome
    e.documentos = list(por_nome.values())
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    assert barras_do_edificio(e, [x for lista in solidos_do_edificio(e).values() for x in lista], {consolo.id: consolo.nome}) == ([], [])


def test_desenho_antigo_pede_para_refazer(docs):
    doc = copy.deepcopy(docs[1]["C1=C4"])
    del doc.aplicacao["modelo_3d"]
    with pytest.raises(ValueError, match="refaça o detalhe"):
        co.do_documento(doc)


def test_aviso_do_consolo_de_pilar_moldado_no_local(docs):
    """PRE.13q: C1 é do P1, C2 e C3 do P2, C4 do P3. Só com o P1 moldado no local, só o C1 fica sem as barras no modelo."""
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    e = copy.deepcopy(docs[0])
    e.documentos = list(docs[1].values())
    e.pilares[0].moldada_no_local = True
    barras, avisos = barras_do_edificio(e, [x for lista in solidos_do_edificio(e).values() for x in lista], {})
    assert barras == [] and avisos == ["Cobertura C1: armadura do consolo fora do modelo (P1: moldado no local; ela está só no detalhe)"]
