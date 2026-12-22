"""IU.F (pedido do Eng. Rodrigo, 13/12/2026; rodada no TQS V26 de 12/12): o trecho de viga escolhido pela face e o
comando de domínio `alterar_trecho_viga`, que muda só ele.

Oráculo (conta à mão): viga V1 14/50 com eixo (0;0) → (3;0) → (6;0) → (6;4). O ponto (4,5; 0,3) fica a 0,3 m do
trecho 2 (y = 0) e a 1,5 m do trecho 3 (x = 6): trecho de índice 1. O ponto (5,8; 2,0) fica a 0,2 m do trecho de índice
2 e a 2,0 m do de índice 1: índice 2. O vértice (3;0) é comum aos índices 0 e 1: vale o primeiro (0).
"""
import pytest

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo import trechos_viga as tv
from estructo.modelo.elementos import Viga


def _obra():
    v = Viga("V1", b=0.14, h=0.50, pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (6.0, 4.0)])
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(projeto, Edificio("T", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo", vigas=[v])]))
    return projeto, e, v


def test_trecho_no_ponto():
    _, _, v = _obra()
    assert tv.numero_de_trechos(v) == 3
    assert tv.trecho_no_ponto(v, (4.5, 0.3)) == 1
    assert tv.trecho_no_ponto(v, (5.8, 2.0)) == 2
    assert tv.trecho_no_ponto(v, (3.0, 0.0)) == 0
    assert tv.trecho_no_ponto(Viga("V9", pontos=[(0.0, 0.0)]), (0.0, 0.0)) == -1


def test_alterar_so_o_trecho_e_desfazer():
    projeto, e, v = _obra()
    hist = cm.Historico(projeto)
    hist.executar(tv.alterar_trecho_viga(e, v.id, 1, h=0.40))
    assert v.secoes_trecho == [{"trecho": 1, "b": 0.14, "h": 0.40}]
    assert (v.b, v.h) == (0.14, 0.50)                   # a viga (e os outros trechos) não muda
    assert tv.secao_do_trecho(v, 0) == {"b": 0.14, "h": 0.50, "dfs": 0.0, "exc": 0.0}
    assert tv.secao_do_trecho(v, 1)["h"] == pytest.approx(0.40)
    hist.executar(tv.alterar_trecho_viga(e, v.id, 1, dfs=0.10))
    assert v.secoes_trecho == [{"trecho": 1, "b": 0.14, "h": 0.40, "dfs": 0.10}]
    hist.desfazer()
    hist.desfazer()
    assert v.secoes_trecho == []


def test_trecho_igual_a_viga_sai_da_lista():
    projeto, e, v = _obra()
    v.secoes_trecho = [{"trecho": 0, "b": 0.20, "h": 0.50}, {"trecho": 2, "b": 0.14, "h": 0.60}]
    cm.Historico(projeto).executar(tv.alterar_trecho_viga(e, v.id, 2, h=0.50))
    assert v.secoes_trecho == [{"trecho": 0, "b": 0.20, "h": 0.50}]


@pytest.mark.parametrize("args", [dict(indice=3, h=0.4), dict(indice=-1, h=0.4), dict(indice=0, b=0.0),
                                  dict(indice=0, h=float("nan"))])
def test_recusas(args):
    _, e, v = _obra()
    indice = args.pop("indice")
    with pytest.raises(cm.ComandoRecusado):
        tv.alterar_trecho_viga(e, v.id, indice, **args)


def test_rampa_sem_desnivel_por_trecho():
    _, e, v = _obra()
    v.dfs_fim = 0.30
    with pytest.raises(cm.ComandoRecusado):
        tv.alterar_trecho_viga(e, v.id, 0, dfs=0.10)


# --- vãos entre apoios (correção do Eng. Rodrigo, 13/12/2026: o clique no vão pegava mais de um vão) ------------------
# Oráculo à mão, edifício de exemplo (Tipo): V2 de (0; 5) a (14; 5), reta, passa pelos pilares P5 (0), P6 (4,5),
# P7 (9,5) e P8 (14) → vãos [0; 4,5], [4,5; 9,5], [9,5; 14] (o P5 e o P8 são os apoios das pontas). (7; 5,1) fica no
# 2º vão. V8 (4,5; 10,5) → (4,5; 12) → (9,5; 12) → (9,5; 10,5), sem pilar no meio: um vão por trecho, 1,5 / 5 / 1,5.

def _exemplo():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    return ed, {v.nome: v for v in tipo.vigas}


def test_vaos_param_nos_pilares_do_meio():
    ed, vigas = _exemplo()
    plano = lambda v: [s for vao in tv.vaos_da_viga(ed, vigas[v]) for s in vao]   # noqa: E731
    assert plano("V2") == pytest.approx([0.0, 4.5, 4.5, 9.5, 9.5, 14.0])
    assert plano("V8") == pytest.approx([0.0, 1.5, 1.5, 6.5, 6.5, 8.0])
    assert tv.vao_no_ponto(ed, vigas["V2"], (7.0, 5.1)) == 1
    assert tv.vao_no_ponto(ed, vigas["V2"], (12.0, 4.9)) == 2


def test_alterar_um_vao_so_muda_aquele_vao_e_desfaz():
    ed, vigas = _exemplo()
    v2 = vigas["V2"]
    h = cm.Historico(Projeto(obra=Obra("Obra", autores=["A"]), edificios=[ed]))
    h.executar(tv.alterar_vao_viga(ed, v2.id, 1, h=0.70))
    # vértices alinhados nas pontas do vão (4,5 e 9,5): a geometria é a mesma, o trecho 1 é o vão
    assert [tuple(p) for p in v2.pontos] == [(0.0, 5.0), (4.5, 5.0), (9.5, 5.0), (14.0, 5.0)]
    assert v2.secoes_trecho == [{"trecho": 1, "b": v2.b, "h": 0.70}]
    assert [tv.secao_do_vao(ed, v2, k)["h"] for k in range(3)] == [v2.h, 0.70, v2.h]
    # o vão vizinho depois: o trecho já existe, só a seção dele muda; o 1º continua
    h.executar(tv.alterar_vao_viga(ed, v2.id, 2, b=0.20))
    assert len(v2.pontos) == 4 and [tv.secao_do_vao(ed, v2, k)["b"] for k in range(3)] == [v2.b, v2.b, 0.20]
    h.desfazer()
    h.desfazer()
    assert [tuple(p) for p in v2.pontos] == [(0.0, 5.0), (14.0, 5.0)] and v2.secoes_trecho == []


def test_dividir_no_vao_passa_a_secao_do_trecho_as_duas_partes():
    from types import SimpleNamespace
    v = SimpleNamespace(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 5.0)],
                        secoes_trecho=[{"trecho": 0, "b": 0.2, "h": 0.6}, {"trecho": 1, "b": 0.12, "h": 0.4}])
    pontos, secoes, k = tv.dividir_no_vao(v, 4.0, 10.0)
    assert pontos == [[0.0, 0.0], [4.0, 0.0], [10.0, 0.0], [10.0, 5.0]] and k == 1
    assert secoes == [{"trecho": 0, "b": 0.2, "h": 0.6}, {"trecho": 1, "b": 0.2, "h": 0.6},
                      {"trecho": 2, "b": 0.12, "h": 0.4}]
