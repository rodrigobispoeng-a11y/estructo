"""TK.5b: a ligação feita com um componente do Tekla entra como ligação do Estructo, com os parâmetros.

Oráculos: as medidas dadas à ligação de origem, que o Tekla de mentira devolve só como chapas, parafusos e soldas."""
import copy

import pytest
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import ligacoes as lt
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio
from tekla_de_mentira import leitura

NUMEROS = {lgm.TOPO: (144, "End plate"), lgm.SIMPLES: (146, "Shear plate simple"), lgm.TALAS: (77, "Splice connection"), lgm.BASE: (1042, "Base plate"),
           lgm.VIGA_SOLDADA: (128, "Welded column with stiffeners"), lgm.ENRIJECEDORES: (1003, "Stiffeners")}


@pytest.fixture
def g():
    return galpao()


def do_tekla(e, *ligacoes, nome=None):
    """A leitura do modelo, como se as ligações fossem componentes postos lá."""
    lido = leitura(edificio_para_tekla(e), False)
    de = lambda i: [p["guid"] for p in lido["pecas"] if p["guid"].split(":")[0] == i]  # noqa: E731
    for k, x in enumerate(ligacoes):
        numero, padrao = NUMEROS[x.tipo]
        ordem = x.pecas if x.tipo in (*lgm.DE_EMENDA, *lgm.DE_UMA_PECA) else x.pecas[::-1]
        c = {"guid": f"C{k}", "numero": numero, "nome": padrao if nome is None else nome, "pecas": [g for i in ordem for g in de(i)[:1]]}
        minhas = set(x.criadas.values())
        if x.tipo in lgm.DE_EMENDA:                             # os dois trechos que ela emenda
            meus = {g for i in x.pecas for g in de(i)}
            c["pecas"] = sorted({q for d in lido["parafusos"] if d["guid"].split(":")[0] in minhas for q in d["pecas"]} & meus)
        for lista in ("pecas", "parafusos", "soldas"):
            for d in lido[lista]:
                if d["guid"].split(":")[0] in minhas:
                    d["componente"] = dict(c)
        if x.tipo == lgm.BASE:                                 # lá os chumbadores do componente são um grupo de parafusos
            grupo = next(q for q in e.parafusos_metalicos if q.id in minhas)
            lido["pecas"] = [p for p in lido["pecas"] if p["guid"].split(":")[0] != grupo.id]
            lido["parafusos"].append({"guid": "CB", "id": "", "nome": "", "marca": "", "resumo": "", "diametro": 25.4, "norma": "A307", "folga": 2.0, "obra": True, "so_furo": False,
                                      "pontos": [[1000 * c for c in q] for q in grupo.lugares], "direcao": [0, 0, -1], "pecas": [], "componente": c})
    return lido


def importar(e, *ligacoes, **k):
    novo, avisos = tekla_para_edificio(do_tekla(e, *ligacoes, **k))
    return novo, avisos


def confere(novo, x, **medidas):
    [y] = novo.ligacoes_metalicas
    assert y.tipo == x.tipo
    for chave, valor in medidas.items():
        assert y.parametros[chave] == (pytest.approx(valor, abs=0.1) if isinstance(valor, float) else valor), chave
    return y


@pytest.mark.parametrize("nome", ("End plate", "", "chapa final"))
def test_chapa_de_topo(g, nome):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=19.0, largura=170.0, sobra_cima=80.0, sobra_baixo=20.0, linhas=4, borda=40.0, passos="100; 80; 90", gabarito=95.0,
                diametro='5/8"', perna=8.0)
    novo, avisos = importar(g.e, x, nome=nome)
    y = confere(novo, x, espessura=19.0, largura=170.0, sobra_cima=80.0, sobra_baixo=20.0, linhas=4, borda=40.0, passos="100; 80; 90", gabarito=95.0, diametro='5/8"', perna=8.0,
                lados=ps.CONTORNO, colunas="2")
    # as peças soltas passam a ser da ligação, sem dobrar
    assert len(novo.chapas_metalicas) == len(g.e.chapas_metalicas) and len(novo.parafusos_metalicos) == len(g.e.parafusos_metalicos)
    assert {c.id for c in novo.chapas_metalicas} <= set(y.criadas.values())
    assert all(any(lt.mesma_chapa(a, b) for b in novo.chapas_metalicas) for a in g.e.chapas_metalicas)
    assert any("com os parâmetros" in a for a in avisos), avisos
    assert y.cortes and not y.problema


def test_chapa_simples(g):
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v1, espessura=8.0, folga=15.0, linhas=2, passos="70", borda=35.0, borda_h=40.0, largura=95.0, lado=lgm.OUTRO_LADO, perna=5.0)
    novo, avisos = importar(g.e, x)
    confere(novo, x, espessura=8.0, folga=15.0, linhas=2, passos="70", borda=35.0, borda_h=40.0, largura=95.0, lado=lgm.OUTRO_LADO, perna=5.0)


def test_placa_de_base(g):
    [x] = fazer(g, lgm.BASE, g.p1, espessura=25.0, largura=360.0, comprimento=480.0, borda=55.0, graute=40.0, diametro='1"')
    novo, avisos = importar(g.e, x)
    confere(novo, x, espessura=25.0, largura=360.0, comprimento=480.0, borda=55.0, graute=40.0, diametro='1"', na_largura=2, no_comprimento=2)


def test_talas(g):
    [x] = fazer(g, lgm.TALAS, g.v2, t_mesa=16.0, t_alma=8.0, folga=12.0, na_mesa=3, linhas=2, passo=70.0, borda=40.0, posicao=2000.0)
    novo, avisos = importar(g.e, x)
    y = confere(novo, x, t_mesa=16.0, t_alma=8.0, folga=12.0, na_mesa=3, linhas=2, passo=70.0, borda=40.0, internas=False, talas=lgm.MESAS_E_ALMA)
    assert len(y.criadas) == len(x.criadas) and len(y.pecas) == 2         # na volta, a viga emendada são duas


def test_viga_soldada(g):
    [x] = fazer(g, lgm.VIGA_SOLDADA, g.v1, g.p1, perna=6.0, onde=ps.OBRA)
    novo, avisos = importar(g.e, x)
    confere(novo, x, perna=6.0, onde=ps.OBRA)


def test_enrijecedores(g):
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1, espessura=12.5, posicao=1200.0, quantidade=3, passo=400.0, chanfro=15.0, largura=70.0)
    novo, avisos = importar(g.e, x)
    y = confere(novo, x, espessura=12.5, quantidade=3, passo=400.0, chanfro=15.0, largura=70.0, lado=lgm.DOIS_LADOS)
    assert len(y.criadas) == 7


def test_o_que_o_estructo_nao_faz_fica_solto(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = do_tekla(g.e, x)
    chapa = next(p for p in lido["pecas"] if p.get("componente") and p["classe"] == "ContourPlate")
    chapa["contorno"][1]["p"] = [a + b for a, b in zip(chapa["contorno"][1]["p"], (0.0, 25.0, 0.0))]            # um canto puxado 25 mm
    novo, avisos = tekla_para_edificio(copy.deepcopy(lido))
    assert not novo.ligacoes_metalicas and len(novo.chapas_metalicas) == len(g.e.chapas_metalicas)
    assert any("soltas" in a and "aqui «Chapa de topo»" in a for a in avisos) and any(a.startswith("Por que ficaram soltas") for a in avisos)


def test_atualizar_traz_a_ligacao_uma_vez_so(g):
    """O projeto aberto sem a ligação, com o componente posto depois no Tekla."""
    from estructo.modelo import comandos as cmd
    from estructo.tekla.atualizar import planejar
    from estructo.tekla.casar import casar
    antes = copy.deepcopy(g.e)
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=19.0, enrijecer=False)
    lido = do_tekla(g.e, x)
    r = planejar(antes, lido)
    assert [t for q, t in r.linhas if q == "Cria" and "CT1" in t or q == "Não veio"] == ["ligação CT1: chapa de topo feita com um componente do Tekla, com 3 peça(s)"], r.linhas
    cmd.aplicar(antes, r.diferenca)
    antes.ponte_tekla = r.registro()
    [y] = antes.ligacoes_metalicas
    assert y.parametros["espessura"] == 19.0 and y.pecas == [g.v1.id, g.p1.id] and set(y.criadas) == set(x.criadas)
    assert {c.nome for c in antes.chapas_metalicas} == {"CT1.CH"}
    r = planejar(antes, lido)
    assert r.diferenca.vazia, r.linhas
    # o envio não repete nada do que o componente fez
    envio = edificio_para_tekla(antes)
    pronto = casar(envio, envio, lido, conhecidas=antes.ponte_tekla["pecas"])
    feitas = set(y.criadas.values())
    assert not feitas & {d["id"].split(":")[0] for k in ("pecas", "parafusos", "soldas") for d in pronto[k]}
    # mudada no Tekla: diz o que mudou
    chapa = next(p for p in lido["pecas"] if p.get("componente"))
    for d in [chapa]:
        d["perfil"] = "PL25"
        d["width"] = 25.0
        for q in d["contorno"]:
            q["p"][0] += 3.0
    r = planejar(antes, lido)
    assert any("ligação CT1: no Tekla ela tem espessura 25.0 (aqui 19.0)" in t for _q, t in r.linhas), r.linhas
