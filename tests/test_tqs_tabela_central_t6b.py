"""T.6b: a divergência da armadura importada do TQS com a tabela de ferros do próprio TQS vai para a Central de avisos
(um erro TQS-TAB por posição, com o link do elemento), e a posição divergente fica marcada para não virar ferro do
editor (T.7).

Oráculo: a S1 importada (`test_tqs_sapatas.DADOS_S1`: N1 9 ø10 C = 138, N2 9 ø10 C = 147) contra uma tabela escrita à
mão com N1 de 10 barras, N2 ø12,5 C = 150 e um N3 que o desenho não tem: três erros, N1, N2 e N3; nenhum com a
tabela igual ao desenho.
"""
from test_tqs_tabela_ferros import LST, _sapata_s1

from estructo import avisos as av
from estructo.modelo import Obra, Projeto
from estructo.tqs import conferencia as cf
from estructo.tqs import tabela_ferros as tf

DIVERGENTE = [["50A", 1, 10.0, 10, 138, 1380], ["50A", 2, 12.5, 9, 150, 1350], ["50A", 3, 8.0, 4, 100, 400]]


def _com_detalhes(tabela):
    from estructo.aplicacoes import detalhar as dtl
    e = _sapata_s1(tabela)
    proj = Projeto(obra=Obra("x"), edificios=[e])
    e.documentos, _ = dtl.gerar(proj, e, ("sapatas",), None, None, None, {}, {})
    return proj, e


def test_divergencias_vao_para_a_central():
    proj, e = _com_detalhes(DIVERGENTE)
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    lista = cf.avisos_da_tabela(proj, e)
    assert [a.codigo for a in lista] == ["TQS-TAB"] * 3
    assert all(a.gravidade == av.ERRO and a.elemento_id == s1.id and a.origem == av.TQS for a in lista)
    assert [d.pos for _n, d in cf.divergencias(e)] == [1, 2, 3]
    central = av.montar_central(proj, e)
    assert sum(1 for a in central.avisos() if a.codigo == "TQS-TAB") == 3


def test_tabela_igual_nao_avisa():
    tabela = [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] for t in tf.ler_tabela(LST)["S1"]]
    proj, e = _com_detalhes(tabela)
    assert cf.avisos_da_tabela(proj, e) == []


def test_posicao_divergente_marcada_para_nao_virar_ferro():
    proj, e = _com_detalhes(DIVERGENTE)
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    assert cf.posicoes_divergentes(e, s1) == {1, 2, 3}
    proj2, e2 = _com_detalhes([[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total]
                               for t in tf.ler_tabela(LST)["S1"]])
    assert cf.posicoes_divergentes(e2, next(s for s in e2.pavimentos[0].sapatas if s.nome == "S1")) == set()


def test_tabela_malformada_nao_derruba_a_central():
    proj, e = _com_detalhes([["50A", 1]])
    assert cf.avisos_da_tabela(proj, e) == []
    av.montar_central(proj, e)


def test_laje_com_tabela_divergente_e_central_sem_gerar_detalhe():
    """Laje: o elemento é o pavimento (face inferior); a tabela do TQS tem N1 5 ø10 C = 100 e o detalhe (vazio) não
    tem N1: um erro sem elemento, com o pavimento; a face superior fica sem divergência. A Central não gera detalhe."""
    from unittest import mock

    from test_tqs_blocos_ldf import _edificio

    import estructo.aplicacoes.detalhar as dtl
    from estructo.desenho import documento as dd
    e, _ = _edificio()
    pav = e.pavimentos[0]
    pav.armadura_lajes_tqs = {"inferior": {"origem": "TQS", "ferros": [], "avisos": [],
                                           "tabela": [["50A", 1, 10.0, 5, 100, 500]]}}
    d = dd.DocumentoDesenho(tipo="armadura_laje", nome="Fundação - Armadura positiva", escala=50.0, niveis=[],
                            objetos=[])
    d.pavimento_id, d.aplicacao = pav.id, {"face": "inferior"}
    e.documentos = [d]
    proj = Projeto(obra=Obra("x"), edificios=[e])
    (a,) = cf.avisos_da_tabela(proj, e)
    assert a.elemento_id is None and a.pavimento_id == pav.id
    assert cf.posicoes_divergentes(e, pav, "inferior") == {1}
    assert cf.posicoes_divergentes(e, pav, "superior") == set()
    with mock.patch.object(dtl, "gerar", side_effect=AssertionError("gerou detalhe")):
        av.montar_central(proj, e)
