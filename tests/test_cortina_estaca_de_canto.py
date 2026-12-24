"""A estaca de canto da cortina conta uma vez na prancha, nos detalhes típicos e no relatório (D-456)."""
import math

import pytest

from estructo.aplicacoes import cortina_desenho as cd
from estructo.aplicacoes import cortina_tipicos as tipicos
from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import cortinas as ct

ANEL = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0), (0.0, 0.0)]


def _calculada(pontos, **k):
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação")])
    d = dict(nome="CE1", id="CE1", pontos=pontos, tipologia="Justaposta", diametro=0.60, espacamento=0.62,
             altura_escavacao=3.0, gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0,
             metodo="Rankine", integrado=False)
    d.update(k)
    c = ct.CortinaEstacas(**d)
    ed.pavimentos[0].cortinas.append(c)
    r = dc.dimensionar_cortina(ed, c)
    assert r.erro is None, r.erro
    return ed, c, r


def _textos(doc):
    return [t for o in doc.objetos if o.anotacao is not None for t in [getattr(o.anotacao, "texto", None)] if t]


@pytest.mark.parametrize("pontos, total", [(ANEL[:2], 11), (ANEL[:4], 28), (ANEL, 34)])
def test_soma_dos_trechos_igual_a_planta(pontos, total):
    # vãos à mão: 6,00/0,62 → 10 e 4,00/0,62 → 7; aberta: Σ vãos + 1; fechada: Σ vãos
    ed, c, r = _calculada(pontos)
    assert len(ct.estacas_em_planta(c)) == total
    assert sum(t.n_proprias for t in r.trechos) == total
    campos, tabelas = tipicos.valores(ed, c, r, 0.0)
    assert campos["ESTACAS"] == f"E1 ATÉ E{total}"
    assert tabelas["trechos"][-1][1].endswith(f"E{total}")


def test_prancha_com_a_quantidade_e_o_aco_das_estacas_proprias():
    _ed, c, r = _calculada(ANEL[:4])
    docs = [d for d in cd.documentos_da_cortina(c, r, 0.0) if d.nome.endswith("ESTACAS")]
    vezes = [next(int(t[1:]) for t in _textos(d) if t[0] == "x" and t[1:].isdigit()) for d in docs]
    assert vezes == [t.n_proprias for t in r.trechos] and sum(vezes) == 28
    com_nota = [d for d, t in zip(docs, r.trechos) if t.cantos_em]
    assert com_nota and all(any("DE CANTO EM T" in x for x in _textos(d)) for d in com_nota)


def test_secante_o_canto_sai_das_secundarias():
    # 4,20/(2·0,45) → 5 pares, 10 vãos: 11 estacas, 6 secundárias e 5 primárias por lado; o canto é uma secundária
    _ed, _c, r = _calculada([(0.0, 0.0), (4.2, 0.0), (4.2, 4.2)], tipologia="Secante", espacamento=0.45)
    d = [cd.dados_do_trecho(_c, t, s, 0.0) for t, s in zip(r.trechos, r.projeto_app["segments"])]
    assert [cd._armadas(x) for x in d] == [6, 6]
    assert sum(cd._proprias(x, armadas=True) for x in d) == 11
    assert all("+ 5 PRIMÁRIAS" in cd.texto_tipologia(x) for x in d)


def _t(nome, n, pe, md):
    return dc.TrechoDimensionado(nome, 6.0, 0.6, n, 4.0, 7.0, pe, {}, md, 1.0, dc.ATENDE)


def test_canto_fica_no_trecho_mais_exigente():
    a, b, c = dc._cantos([_t("T1", 11, -7.0, 90.0), _t("T2", 8, -7.2, 80.0), _t("T3", 11, -7.2, 80.0)], False)
    assert (a.cantos_em, b.cantos_em, c.cantos_em) == (("T2",), (), ("T2",))        # pé mais fundo; empate: o anterior
    a, b, c = dc._cantos([_t("T1", 11, -7.0, 90.0), _t("T2", 2, -6.0, 80.0), _t("T3", 11, -7.0, 90.0)], False)
    assert b.n_proprias == 1 and sum(t.n_proprias for t in (a, b, c)) == 22       # 10 + 1 + 10 vãos + 1
