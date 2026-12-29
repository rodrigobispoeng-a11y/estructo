"""MET.22c: a prancha metálica diz quais ligações e bases já foram dimensionadas nas «Ligações do projeto» (D-3160).

Oráculo: a contagem à mão no galpão da MET.20c, com os pilares girados. São 6 bases iguais; em cada um dos 2 pavimentos há 4 nós de ponta (uma viga) e
2 nós do meio (viga dos dois lados do pilar).
"""
from __future__ import annotations

import copy
from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import dimensionada, entrada, galpao, importar, na_mesa

from estructo.aco import ancoragem as anc
from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_verificadas as lv
from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps


@pytest.fixture
def g():
    return galpao()


def com_base_e_mezanino():
    """As bases e as pontas das vigas do mezanino dimensionadas; o nó do meio e a cobertura, não. É também o das capturas."""
    g = galpao()
    dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    do_mezanino = {v.id for v in g.e.pavimentos[1].vigas}
    dimensionada(g, entrada(lt.TOPO), [q for q in na_mesa(g) if q[0] in do_mezanino and _um_lado(g, q[1])])
    importar(g)
    return g


def verificadas(g):
    return md.montar(g.e, g.projeto.criterios).verificadas


def pes(g):
    return [(q.id,) for q in g.e.pilares]


def textos(doc) -> str:
    return "\n".join(t for o in doc.objetos for y in (o.primitiva, o.anotacao) if (t := getattr(y, "texto", "")))


def nota_da_lista(g) -> str:
    docs, _ = md.documentos(g.e, g.projeto.criterios, md.Escolha(desenhos=frozenset({md.LISTA})))
    return " ".join(textos(d) for d in docs).replace("\n", " ")


def test_sem_ligacoes_do_projeto_a_prancha_sai_como_antes(g):
    assert verificadas(g) == {}
    docs, avisos = md.documentos(g.e, g.projeto.criterios, md.Escolha(desenhos=frozenset({md.QUADRO})))
    assert fb.SEM_RESISTENCIA in avisos and "VERIFICADA" not in textos(docs[0])


def test_so_conta_a_que_foi_para_o_3d(g):
    x = dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    assert not any(v.feitos for v in verificadas(g).values())              # calculada, mas a prancha ainda desenha a típica
    importar(g)
    [b] = [v for k, v in verificadas(g).items() if k.startswith("Base")]
    assert (b.nos, b.feitos, b.ligacoes, b.ok) == (6, 6, (x.nome,), True)
    assert b.no_quadro == "LG1, 80 %" and b.no_titulo == "RESISTÊNCIA VERIFICADA: LG1"
    docs, avisos = md.documentos(g.e, g.projeto.criterios, md.Escolha(desenhos=frozenset({b.detalhe, md.QUADRO})))
    por = {d.nome: textos(d) for d in docs}
    assert b.no_titulo in por[b.detalhe] and "LG1, 80 %" in por[md.QUADRO] and lv.A_CONFERIR in por[md.QUADRO]
    assert fb.SEM_RESISTENCIA not in avisos
    [a] = [a for a in avisos if "Ligações do projeto" in a]
    assert "DET." in a and "Base" not in a


def test_viga_dos_dois_lados_nao_conta_como_verificada(g):
    """D-3262: o painel da alma do pilar com as duas vigas ainda não foi conferido."""
    dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0), na_mesa(g))
    importar(g)
    dets = [v for k, v in verificadas(g).items() if k.startswith("DET")]
    assert sum(v.nos for v in dets) == 12 and all(v.feitos == v.nos for v in dets)
    assert not any(v.ok or v.no_titulo for v in dets)
    assert {v.no_quadro for v in dets} == {"LG1, 80 %, falta o painel", "LG1, 80 %, parafuso solto"}


def test_o_no_do_meio_pede_as_duas_vigas(g):
    """Só as pontas dimensionadas: o nó do meio fica a conferir, e as pontas contam."""
    um_lado = [q for q in na_mesa(g) if _um_lado(g, q[1])]
    assert len(um_lado) == 8
    dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0), um_lado)
    importar(g)
    dets = [v for k, v in verificadas(g).items() if k.startswith("DET")]
    # D-3265: na Cobertura a chapa passa do topo do pilar, e a fila de cima não tem mesa atrás. A calculadora recusa este detalhe; a prancha o acusa se já está no 3D
    assert sorted((v.no_quadro, v.nos) for v in dets) == [("A CONFERIR", 4), ("LG1, 80 %", 4), ("LG1, 80 %, parafuso solto", 4)]
    assert [v.ok for v in dets if v.no_quadro == "LG1, 80 %"] == [True]


def test_a_ponta_tipica_da_viga_com_macro_na_outra_sai_na_prancha(g):
    """O parafuso da chapa simples, entre o pilar dos critérios e a viga que a macro da outra ponta tornou exata, sumia do desenho."""
    tipica = md.montar(g.e, g.projeto.criterios)

    def do_meio(o):
        return sorted(tuple(b.p.round(0)) for b in o.o.cena.parafusos if 5000 < b.p[0] < 7000)
    dimensionada(g, entrada(lt.TOPO), [q for q in na_mesa(g) if _um_lado(g, q[1])])
    importar(g)
    com = md.montar(g.e, g.projeto.criterios)
    assert do_meio(tipica) and len(do_meio(com)) == len(do_meio(tipica))
    assert len(mc.nos(com.o.cena)) == 12


def test_a_base_importada_sai_na_prancha_com_os_chumbadores_dela(g):
    """À mão, da entrada: 4 chumbadores de 1" por base, embutimento e graute dela. Com eles a geração da prancha falhava."""
    x = dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    importar(g)
    v = g.e.ligacoes_metalicas[0].parametros
    assert x.nome == "LG1" and (v["chumbador"], v["diametro"]) == ("Reto com porca embutida", '1"')
    o = md.montar(g.e, g.projeto.criterios)
    assert not any("mm" in b.comprimento for b in o.o.cena.parafusos)
    bases = mb.bases(o.o.cena)
    assert len(bases) == 6
    for b in bases:
        assert (len(b.chumbadores), len(b.arruelas), len(b.porcas), len(b.grouts)) == (4, 4, 8, 1)
        assert len(b.ancoras) == 8                                                         # a porca e a placa de cada um
        assert (b.do_modelo.perna, b.do_modelo.de_obra, b.do_modelo.contorno) == (v["perna"], False, True)                                       # de fábrica, a da conta, e não a mínima dos critérios
        _c, baixo, alto = b.chapas[0]
        assert (round(baixo, 1), round(alto, 1)) == (v["graute"], v["graute"] + v["espessura"])
        assert {round(-p[:, 2].min(), 1) for p, _d, _n in b.chumbadores} == {float(v["embutimento"])}
        assert b.altura == pytest.approx(v["embutimento"] + 100.0)                         # o bloco nominal cobre a ponta
        assert mb._fundo(b) == pytest.approx(-v["embutimento"])                            # a cota vai à ponta da barra reta
        xs, ys = ({round(float(p[0][k])) for p, _d, _n in b.chumbadores} for k in (0, 1))
        assert sorted((max(xs) - min(xs), max(ys) - min(ys))) == sorted((v["passo_x"], v["passo_y"]))


def _um_lado(g, pilar: str) -> bool:
    return all(len(x.pontas) == 1 for x in lp.lugares(g.e) if len(x.pecas) == 2 and x.pecas[1] == pilar)


def test_a_nota_da_lista_separa_as_verificadas():
    texto = " ".join(nota_da_lista(com_base_e_mezanino()).split())
    assert "verificada por elementos finitos" in texto and "A conferir antes de fabricar" in texto


def test_o_que_mudou_depois_volta_a_conferir(g):
    x = dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    importar(g)
    m = next(m for m in g.e.ligacoes_metalicas if m.id == next(y for y in g.e.ligacoes_projeto if y.id == x.id).lugares[0].macro)
    m.parametros = {**m.parametros, next(k for k, v in m.parametros.items() if isinstance(v, float)): 1.0}          # mexida à mão no 3D
    b = [v for k, v in verificadas(g).items() if k.startswith("Base")]
    assert sum(v.feitos for v in b) == 5 and not all(v.ok for v in b)


def test_as_notas():
    boa, falta = lv.Verificacao("Base 01", 6, 6, ("LG1",), 0.4), lv.Verificacao("DET. 01", 4, 1, ("LG2",), 0.9)
    assert lv.nota({}) == lv.TIPICAS and lv.aviso({"a": boa}) == ""
    assert lv.nota({"a": boa}).endswith("verificada por elementos finitos.")
    assert "Base 01. A conferir antes de fabricar: DET. 01." in lv.nota({"a": boa, "b": falta}) and falta.no_quadro == "LG2 em 1 de 4 nós"
    assert "DET. 01" in lv.aviso({"a": boa, "b": falta}) and lv.aviso({"b": falta}) == fb.SEM_RESISTENCIA


# --- o que a prancha não pode dar como verificado -----------------------------------------------------------------------
def mexer(g, objeto, **mudar):
    novo = copy.deepcopy(objeto)
    for k, v in mudar.items():
        setattr(novo, k, v)
    g.h.executar(cm.Diferenca("mexer", g.e.id, alterados=(cm.Entrada(novo.id, type(novo).__name__, "", antes=copy.deepcopy(objeto), depois=novo),)))


@pytest.mark.parametrize("lista, mudar", [("parafusos_metalicos", {"classe": "ASTM A307"}), ("parafusos_metalicos", {"embutimento": 150.0}),
                                          ("chapas_metalicas", {"aco": "ASTM A36"}), ("soldas_metalicas", {"perna": 3.0})])
def test_a_peca_trocada_no_3d_derruba_a_verificacao(g, lista, mudar):
    """A macro segue com os parâmetros da conta, mas a peça que a prancha desenha é outra."""
    x = dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    importar(g)
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    assert lgm.mexidas(g.e, {q.macro for q in x.lugares}) == set()
    macro = next(m for m in g.e.ligacoes_metalicas if m.id == x.lugares[0].macro)
    mexer(g, next(o for o in getattr(g.e, lista) if o.id in macro.criadas.values()), **mudar)
    assert lgm.mexidas(g.e, {q.macro for q in x.lugares}) == {macro.id}
    assert il.situacao(g.e, x).no_3d == 5 and not all(v.ok for k, v in verificadas(g).items() if k.startswith("Base"))
    importar(g)                                                                            # importar de novo a refaz como a conta
    assert il.situacao(g.e, next(y for y in g.e.ligacoes_projeto if y.id == x.id)).nome == il.NO_3D


def ancorada(tipo: str, aco: str) -> lt.Parametros:
    p = entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)})
    lt.ancorar(p, tipo)
    p.ancoragem = replace(p.ancoragem, aco=next(a for a in anc.ACOS[tipo] if a.nome == aco))
    p.furos.classe = aco
    return p


def test_bases_com_chumbador_de_aco_ou_tipo_diferente_sao_detalhes_diferentes(g):
    """À mão: três bases com cada aço de haste, no mesmo desenho de linhas, dão dois detalhes com o aço escrito em cada um."""
    a = dimensionada(g, ancorada(anc.QUIMICO, "ASTM A36"), pes(g)[:3])
    b = dimensionada(g, ancorada(anc.QUIMICO, "ASTM A193 B7"), pes(g)[3:])
    importar(g)
    v = {k: x for k, x in verificadas(g).items() if k.startswith("Base")}
    assert sorted((x.nos, x.ligacoes) for x in v.values()) == [(3, (a.nome,)), (3, (b.nome,))]
    docs, _ = md.documentos(g.e, g.projeto.criterios, md.Escolha(desenhos=frozenset({*v, md.LISTA})))
    por = {d.nome: textos(d) for d in docs}
    for k, x in v.items():
        aco = "ASTM A36" if x.ligacoes == (a.nome,) else "ASTM A193 B7"
        assert f"CHUMBADOR QUÍMICO, {aco}" in por[k] and "CHAPA ASTM A572 Gr. 50" in por[k] and "PARA BLOCO DE" in por[k]
    assert "chumbadores no aço de cada quadro" in " ".join(" ".join(por.values()).split())


def test_o_gancho_sai_com_a_dobra_da_conta(g):
    """NBR 6118, 9.4.2.3: 25,4 mm em aço liso pede pino de 5 ø, 127 mm; o eixo da barra faz a volta com (127 + 25,4)/2 = 76,2 mm de raio."""
    dimensionada(g, ancorada(anc.GANCHO, "ASTM A36"), pes(g))
    importar(g)
    o = md.montar(g.e, g.projeto.criterios)
    eixo = o.o.cena.chumbadores[0].eixo
    assert o.o.cena.chumbadores[0].d == 25.4
    assert float(np.linalg.norm((eixo[-1] - eixo[0])[:2])) == pytest.approx(2 * 76.2, abs=0.1)


def test_viga_soldada_no_mesmo_no_e_nos_sem_detalhe(g):
    """São 4 vigas em 3 pilares cada, 12 encontros. A prancha só faz detalhe do parafusado: a soldada sem conta impede a verificação do nó e entra na lista do que falta."""
    dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    importar(g)
    novas = [lgm.LigacaoMetalica(f"SV{i}", lgm.VIGA_SOLDADA, list(q), lgm.padroes(lgm.VIGA_SOLDADA)) for i, q in enumerate(na_mesa(g))]
    g.h.executar(lgm.lancar(g.e, novas))
    v = verificadas(g)
    assert list(v) == ["Base 01"] and v["Base 01"].ok and len(v.sem_detalhe) == len(na_mesa(g))
    docs, avisos = md.documentos(g.e, g.projeto.criterios, md.Escolha(desenhos=frozenset({md.QUADRO})))
    assert "QUADRO DE BASES" in textos(docs[0]) and any("12 ligações sem detalhe" in a for a in avisos)


def test_viga_soldada_que_chega_ao_no_verificado(g):
    dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0), [q for q in na_mesa(g) if _um_lado(g, q[1])])
    importar(g)
    pav = g.e.pavimentos[1]
    nova = copy.deepcopy(pav.vigas[0])
    nova.id, nova.nome, nova.pontos = "transversal", "V9", [(0.0, 0.0), (0.0, 5.0)]
    pav.vigas.append(nova)
    antes = verificadas(g)
    apoios = [x.pecas for x in lp.lugares(g.e) if x.pecas[0] == "transversal"]
    assert len(apoios) == 2
    g.h.executar(lgm.lancar(g.e, [lgm.LigacaoMetalica(f"SV{i}", lgm.VIGA_SOLDADA, list(q), lgm.padroes(lgm.VIGA_SOLDADA)) for i, q in enumerate(apoios)]))
    v = verificadas(g)
    assert antes is not v and sum(x.feitos for x in v.values()) == 6                       # 8 pontas menos os 2 nós com a soldada
    assert all(x.no_quadro != "LG1, 80 %" or x.nos == 2 for x in v.values())


def test_soldas_diferentes_no_mesmo_detalhe(g):
    pontas = [q for q in na_mesa(g) if _um_lado(g, q[1])]
    p = entrada(lt.TOPO, fim_do_pilar=0.0)
    dimensionada(g, p, pontas[::2])
    dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0, solda_mesa=p.solda_mesa + 3.0, solda_alma=p.solda_mesa + 3.0), pontas[1::2])
    importar(g)
    dets = [v for k, v in verificadas(g).items() if len(v.ligacoes) == 2]
    assert dets and all(not v.ok and "detalhes diferentes" in v.no_quadro for v in dets)


def test_chumbador_deitado_perto_da_base_nao_derruba_a_prancha(g):
    dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    importar(g)
    q = next(x for x in g.e.parafusos_metalicos if x.chumbador)
    novo = copy.deepcopy(q)
    novo.id, novo.nome, novo.direcao = "deitado", "CB9", (0.6, 0.0, -0.8)
    g.e.parafusos_metalicos.append(novo)
    assert md.documentos(g.e, g.projeto.criterios)[0]


def test_a_troca_de_escala_mantem_o_que_a_prancha_diz(g):
    """MET.28b: o desenho refeito noutra escala. Sem a chave do pórtico, a ligação com esforços lidos dele não conta como em dia."""
    from estructo.aplicacoes import metalica_escala as ms
    x = dimensionada(g, entrada(lt.BASE, casos={"ELU 1": (-100.0, 0.0, -10.0, 0.0, 5.0, 0.0)}), pes(g))
    importar(g)
    [doc] = md.documentos(g.e, g.projeto.criterios, md.Escolha(desenhos=frozenset({"Base 01"})))[0]
    g.e.documentos.append(doc)
    assert "VERIFICADA: LG1" in textos(ms.na_escala(g.e, g.projeto.criterios, doc, 25))
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    x.origem, x.modelo = lgp.DO_PORTICO, "m1"
    assert "VERIFICADA" in textos(ms.na_escala(g.e, g.projeto.criterios, doc, 25, "m1"))
    assert "VERIFICADA" not in textos(ms.na_escala(g.e, g.projeto.criterios, doc, 25, "m2"))
    assert "VERIFICADA" not in textos(ms.na_escala(g.e, g.projeto.criterios, doc, 25))


def test_projeto_de_antes_dos_parametros_novos_continua_no_3d():
    """TK.5h: a macro guardada sem o tipo da solda é de filete, e a ligação verificada continua na prancha."""
    g = com_base_e_mezanino()
    antes = {k: v.no_quadro for k, v in verificadas(g).items()}
    for m in g.e.ligacoes_metalicas:
        assert m.parametros.pop("solda") == ps.FILETE
        m.parametros.pop("inclinada", None)
    assert {k: v.no_quadro for k, v in verificadas(g).items()} == antes and any("%" in v for v in antes.values())
    assert il.importar(g.e).diferenca is None
    cm.aplicar(g.e, lgm.lancar(g.e, copy.deepcopy(g.e.ligacoes_metalicas[0])))      # uma refeita, com todos os parâmetros, entre as antigas
    assert "solda" in g.e.ligacoes_metalicas[0].parametros and "solda" not in g.e.ligacoes_metalicas[1].parametros
    assert {k: v.no_quadro for k, v in verificadas(g).items()} == antes


@pytest.mark.parametrize("tipo", (ps.FILETE, ps.TOTAL))
def test_solda_da_base_no_detalhe(tipo):
    """TK.5h: a de penetração sai com o tipo na cauda, e sem a perna de um filete."""
    g = com_base_e_mezanino()
    for s in g.e.soldas_metalicas:
        s.tipo, s.perna = tipo, 13.0 if tipo == ps.FILETE else 0.0
    # MET.30h: a solda é um símbolo só; o que se lê são os textos que ele desenha
    from estructo.desenho import simbolos_metalica as sm
    bases = {d.nome: [t[0] for o in d.objetos if o.anotacao is not None and o.anotacao.tipo == "Solda" for t in sm.partes(o.anotacao, d.escala / 1000).textos]
             for d in md.documentos(g.e, g.projeto.criterios)[0] if "CHUMBADOR" in textos(d)}
    linhas = next(x for x in bases.values() if "TÍP." in x)
    assert ("PENETRAÇÃO" in linhas) == (tipo == ps.TOTAL) and ("13" in linhas) == (tipo == ps.FILETE)
