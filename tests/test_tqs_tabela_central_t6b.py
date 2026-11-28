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
    assert [a.mensagem.split(":")[1].strip().split()[0] for a in lista] == ["N1", "N2", "N3"]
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
