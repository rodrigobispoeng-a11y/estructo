"""MET.29b: as vigas dos dois lados do pilar na mesma conta, nas ligações do projeto (D-3262).

Oráculos à mão: a envoltória de combinações escritas aqui, em que se vê qual delas soma os momentos no painel da alma do pilar; o equilíbrio do nó do
pórtico; e o deslocamento de 3 cm que tira as duas vigas do mesmo nível.
"""
from __future__ import annotations

import copy
from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import A572, RD, carregar, dimensionada, do_projeto, entrada, galpao, importar, leitura, na_mesa
from test_ligacoes_verificadas_met22c import verificadas

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_projeto as lgp


@pytest.fixture
def g():
    return galpao()


def do_meio(g, lida):
    """A viga contínua que passa pelo pilar do meio: o mesmo lugar tem as duas pontas."""
    return next(q for q in lida.lugares if q.pecas == (g.e.pavimentos[1].vigas[0].id, g.e.pilares[1].id))


def com_a_outra(p: lt.Parametros, *my) -> lt.Parametros:
    return replace(p, outra=replace(p, casos={c: (0.0, 0.0, -60.0, 0.0, m, 0.0) for c, m in zip(p.casos, my)}))


# --- os casos -----------------------------------------------------------------------------------------------------------
def test_o_caso_que_soma_no_painel_entra_mesmo_sem_ser_o_maior_de_cada_lado():
    """RD de momento 100. «G»: 80 e 80, que se equilibram. «V»: 50 e −50, menores que os de «G» em cada viga, mas somam 100 no painel."""
    v = lambda my: (0.0, 0.0, 0.0, 0.0, my, 0.0)  # noqa: E731
    d = {"N": lp.Demanda(["G", "V", "G", "V"], np.array([v(80), v(50), v(80), v(-50)]), ponta=np.array([0, 0, 1, 1]))}
    casos, outro = lp.casos_dos_dois_lados(d, [(("N", 0), ("N", 1))], RD)
    assert {k: (casos[k][4], outro[k][4]) for k in casos} == {"G": (80.0, 80.0), "V": (50.0, -50.0)}
    # cada lado sozinho só veria o maior, e o painel ficaria sem conta
    assert [x[4] for x in lp.casos_de_calculo(d, RD).values()] == [80.0, -50.0]


def test_a_ponta_sem_par_vai_com_a_outra_descarregada():
    v = lambda my: (0.0, 0.0, 0.0, 0.0, my, 0.0)  # noqa: E731
    d = {"N": lp.Demanda(["G", "G"], np.array([v(40), v(40)]), ponta=np.array([0, 1])), "Ponta": lp.Demanda(["G"], np.array([v(90)]), ponta=np.array([0]))}
    casos, outro = lp.casos_dos_dois_lados(d, [(("N", 0), ("N", 1))], RD)
    assert (casos["G, Ponta"][4], outro["G, Ponta"][4]) == (90.0, 0.0) and set(outro) == set(casos)


def test_os_esforcos_das_duas_sao_da_mesma_combinacao(g):
    """No nó do meio, com as vigas simétricas e carregadas por igual, os momentos dos dois lados são iguais em cada combinação vertical."""
    lida = leitura(g)
    x = lj.nova(lida, [do_meio(g, lida)])
    d = lida.demanda(do_meio(g, lida))
    um, outro = (d.valores[d.ponta == k] for k in (0, 1))
    pares = {tuple(np.round([*a, *b], 3) + 0.0) for a, b in zip(um, outro)} | {tuple(np.round([*b, *a], 3) + 0.0) for a, b in zip(um, outro)}
    dela = gd.casos_da_outra(x.entrada)
    assert dela and all(tuple(np.round([*v, *dela[c]], 3) + 0.0) in pares for c, v in x.entrada["casos"].items())
    assert lt.montar(gd.ler(x.entrada)).extremos[-1].barra == f"Viga{lt.OUTRO}"


# --- os grupos ----------------------------------------------------------------------------------------------------------
def test_so_faz_par_quem_esta_no_mesmo_nivel(g):
    carregar(g)                                              # barras B0 e B5 contínuas no nível do primeiro pavimento
    lida = leitura(g)
    assert len(lp.opostas(lida.lugares)) == 2                # sobram as vigas da cobertura, nos dois pilares do meio
    b, meio = lida.lugares, next(x for x in lida.lugares if len(x.pontas) == 2)
    um, outro = (replace(meio, pecas=(f"v{k}", meio.pecas[1]), pontas=(p,)) for k, p in enumerate(meio.pontas))
    baixo = replace(outro, pontas=(replace(outro.pontas[0], o=(*outro.pontas[0].o[:2], outro.pontas[0].o[2] - 0.03)),))
    assert b and len(lp.opostas([um, outro])) == 1 and not lp.opostas([um, baixo]) and len(lp.opostas([um, baixo], lp.MESMO_PAINEL)) == 1


def test_as_opostas_ficam_no_mesmo_grupo(g):
    """Duas vigas de esforços muito diferentes no mesmo pilar: sozinhas dariam dois grupos."""
    lida = leitura(g)
    meio = do_meio(g, lida)
    um, outro = (replace(meio, pecas=(f"v{k}", meio.pecas[1]), pontas=(p,)) for k, p in enumerate(meio.pontas))
    d = lida.demanda(meio)

    class Esforcos:
        def no_lugar(self, x):
            k = 20.0 if x is um else 2.0
            return lp.Demanda([n for n, q in zip(d.nomes, d.ponta) if q == 0], k * d.valores[d.ponta == 0], ponta=np.zeros(int((d.ponta == 0).sum())))
    grupos = lp.agrupar(g.e, g.projeto, [um, outro], Esforcos())
    assert [len(q.lugares) for q in grupos] == [2]
    longe = replace(outro, pecas=("v1", "outro pilar"))
    assert [len(q.lugares) for q in lp.agrupar(g.e, g.projeto, [um, longe], Esforcos())] == [1, 1]


def test_separar_e_juntar_acertam_o_outro_lado(g):
    lida = leitura(g)
    meio, ponta = do_meio(g, lida), next(q for q in lida.lugares if q.pecas == (g.e.pavimentos[1].vigas[0].id, g.e.pilares[0].id))
    g.h.executar(lgp.guardar(g.e, lj.nova(lida, [meio, ponta])))
    x = g.e.ligacoes_projeto[0]
    fica, sai = lj.separar(lida, x, [ponta.pecas])
    assert "outra" in x.entrada and "outra" in fica.entrada and "outra" not in sai.entrada
    # os digitados: o par sai junto com o nó que o tinha
    digitada = replace(copy.deepcopy(x), origem=lgp.DIGITADOS)
    fica, sai = lj.separar(lida, digitada, [ponta.pecas])
    assert gd.casos_da_outra(fica.entrada) == gd.casos_da_outra(x.entrada) and "outra" not in sai.entrada
    junta = lj.juntar(lida, [sai, fica])
    assert set(gd.casos_da_outra(junta.entrada)) == set(junta.entrada["casos"])


# --- nenhum esforço da segunda viga some -----------------------------------------------------------------------------------
def separadas(g, *momentos) -> tuple[lj.Leitura, list]:
    """Vigas soltas a0, a1 (opostas no pilar do meio), b0, b1 (no outro), com os momentos dados em cada combinação e mais nada."""
    lida = leitura(g)
    lugares = [replace(q, pecas=(f"{n}{k}", q.pecas[1]), pontas=(p,)) for n, q in zip("ab", [q for q in lida.lugares if len(q.pontas) == 2]) for k, p in enumerate(q.pontas)]
    d = {q.pecas: lp.Demanda([f"V{i}" for i in range(len(m))], np.array([(0.0, 0.0, 0.0, 0.0, x, 0.0) for x in m]), ponta=np.zeros(len(m)))
         for q, m in zip(lugares, momentos)}
    lugares = lugares[:len(momentos)]
    return lj.Leitura(g.projeto, g.e, lugares, object(), "m", d), lugares


def painel(x) -> float:
    dela = gd.casos_da_outra(x.entrada)
    return max(abs(v[4] - dela.get(c, (0.0,) * 6)[4]) for c, v in x.entrada["casos"].items())


@pytest.fixture
def curtos(monkeypatch):
    monkeypatch.setattr(lj, "nomes_dos_lugares", lambda _e, listas: [q[0] for q in listas])


def test_a_peca_sem_succao_local_entra_com_a_combinacao_de_base():
    """A longarina tem «V com sucção local» (90); a viga do outro lado não, e nela vale o «V» (−20): 90 + 20 = 110 no painel."""
    v = lambda my: (0.0, 0.0, 0.0, 0.0, my, 0.0)  # noqa: E731
    d = {"L": lp.Demanda(["V", "V com sucção local"], np.array([v(60), v(90)])), "C": lp.Demanda(["V"], np.array([v(-20)]))}
    for pares in ([(("L", 0), ("C", 0))], [(("C", 0), ("L", 0))]):
        casos, outro = lp.casos_dos_dois_lados(d, pares, RD)
        assert [sorted((casos[c][4], outro[c][4])) for c in casos] == [[-20.0, 90.0]] and "sucção local" in next(iter(casos))


def test_combinacoes_repetidas_na_mesma_ponta_ficam_todas():
    """A peça de pilar treliçado tem cada combinação duas vezes: 90 e −50 contra 10 e 10."""
    v = lambda my: (0.0, 0.0, 0.0, 0.0, my, 0.0)  # noqa: E731
    d = {"N": lp.Demanda(["G", "G"] * 2, np.array([v(90), v(-50), v(10), v(10)]), ponta=np.array([0, 0, 1, 1]))}
    casos, outro = lp.casos_dos_dois_lados(d, [(("N", 0), ("N", 1))], RD)
    assert {(casos[c][4], outro[c][4]) for c in casos} == {(90.0, 10.0), (-50.0, 10.0)}


def test_opostas_de_mesmo_nome_nao_se_confundem(g, monkeypatch):
    lida, lugares = separadas(g, (60, 60), (-60, -60))
    monkeypatch.setattr(lj, "nomes_dos_lugares", lambda _e, listas: ["V1 com P2"] * len(listas))
    x = lj.nova(lida, lugares)
    assert painel(x) == 120.0 and not lj.falta_o_outro_lado(lida, x)


def test_a_oposta_que_entra_na_digitada_traz_a_que_ja_estava(g, curtos):
    """a: 30 e 30. b: 60 e −60, que somam 120. Na ligação digitada já estão a0, a1 e b0; com b1 entra o par b inteiro."""
    lida, (a0, a1, b0, b1) = separadas(g, (30, 30), (30, 30), (60, -60), (-60, 60))
    x = replace(lj.nova(lida, [a0, a1, b0]), origem=lgp.DIGITADOS, modelo="")
    assert lj.falta_o_outro_lado(lida, x)
    y = lj.com_lugares(lida, x, [*(q.pecas for q in x.lugares), b1.pecas])
    assert painel(y) == 120.0 and not lj.falta_o_outro_lado(lida, y)
    assert painel(lj.juntar(lida, [x, lj.nova(lida, [b1])])) == 120.0


def test_o_no_separado_leva_os_esforcos_da_oposta(g, curtos):
    """Digitados 20 e 150: separadas as duas, qualquer uma pode ser a de 150."""
    lida, (a0, a1) = separadas(g, (20,), (-150,))
    x = replace(lj.nova(lida, [a0, a1]), origem=lgp.DIGITADOS, modelo="")
    for y in lj.separar(lida, x, [a1.pecas]):
        assert "outra" not in y.entrada and sorted(v[4] for v in y.entrada["casos"].values()) == [-150.0, 20.0]
        assert lj.falta_o_outro_lado(lida, y)


def test_religar_a_oposta_traz_os_esforcos_dela(g, curtos):
    lida, (a0, a1) = separadas(g, (60, 10), (-60, 10))
    x = lj.nova(lida, [a0, a1])
    casos, dela = lj.com_a_oposta(lida, x, x.entrada["casos"])
    assert (casos, dela) == (x.entrada["casos"], gd.casos_da_outra(x.entrada))
    # um caso digitado agora: a oposta dele vai sem carga, e os do pórtico entram com ele
    casos, dela = lj.com_a_oposta(lida, x, {"meu": [0.0, 0.0, 0.0, 0.0, 33.0, 0.0]})
    assert casos["meu"][4] == 33.0 and not any(dela["meu"]) and max(abs(v[4] - dela[c][4]) for c, v in casos.items()) == 120.0


def test_a_oposta_de_exemplo_vai_sem_carga_e_o_aviso_fica(g):
    lida = replace(leitura(g), esforcos=None)
    x = lj.nova(lida, [do_meio(g, lida)])
    assert x.origem == lgp.DE_EXEMPLO and "outra" in x.entrada and not any(map(any, gd.casos_da_outra(x.entrada).values()))
    assert lj.falta_o_outro_lado(lida, replace(x, origem=lgp.DIGITADOS))


def test_a_terceira_viga_no_painel_pede_o_aviso_em_qualquer_ordem(g):
    lida = leitura(g)
    meio = do_meio(g, lida)
    um, outro = (replace(meio, pecas=(f"v{k}", meio.pecas[1]), pontas=(p,)) for k, p in enumerate(meio.pontas))
    o = outro.pontas[0].o
    alta = replace(outro, pecas=("v2", meio.pecas[1]), pontas=(replace(outro.pontas[0], o=(*o[:2], o[2] + 0.5)),))
    x = lj.nova(lida, [meio])
    x.lugares = [lgp.LugarDaLigacao(list(q.pecas)) for q in (um, outro)]
    for ordem in ([um, outro, alta], [alta, um, outro], [outro, alta, um]):
        assert lj.falta_o_outro_lado(replace(lida, lugares=ordem), x)
    assert not lj.falta_o_outro_lado(replace(lida, lugares=[um, outro]), x)


def test_perfil_novo_vai_aos_dois_lados(g):
    lida = leitura(g)
    x = replace(lj.nova(lida, [do_meio(g, lida)]), origem=lgp.DIGITADOS)
    x.entrada["viga"]["perfil"] = x.entrada["outra"]["viga"]["perfil"] = "W 250 × 32,7"        # como se o modelo fosse outro no cálculo
    y = lj.reler(lida, x)
    assert y.entrada["viga"] == y.entrada["outra"]["viga"] and y.entrada["viga"]["perfil"] == do_meio(g, lida).perfis[0]


# --- o arquivo, o 3D e a prancha ----------------------------------------------------------------------------------------
def test_vai_e_volta_do_arquivo_com_as_duas():
    p = com_a_outra(entrada(lt.TOPO), -20.0)
    d = gd.guardar(p, 5.0, 6.0)
    q = gd.ler(d)
    assert replace(q, outra=None) == replace(p, outra=None) and q.outra == replace(p.outra, vao=6.0)
    e = gd.guardar(replace(p, outra=None), 5.0, 6.0)
    gd.por_a_outra(e, p.outra.casos)
    assert e == d


def test_importa_as_duas_e_a_prancha_conta_como_verificada(g):
    x = dimensionada(g, com_a_outra(entrada(lt.TOPO), 40.0), na_mesa(g))
    assert not lj.falta_o_outro_lado(leitura(g), x)
    importar(g)
    assert il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D
    dets = [v for k, v in verificadas(g).items() if k.startswith("DET")]
    assert {v.no_quadro for v in dets} == {"LG1, 80 %", "LG1, 80 %, parafuso solto"} and any(v.ok for v in dets)


def test_o_que_a_macro_nao_faz_nao_vai_ao_3d():
    p = com_a_outra(entrada(lt.TOPO), 40.0)
    assert il.parametros(p) == il.parametros(replace(p, outra=None))
    p.outra.t_chapa = 25.0
    with pytest.raises(il.NaoVaiAo3D, match="dois lados"):
        il.parametros(p)
    with pytest.raises(il.NaoVaiAo3D, match="alma do pilar"):
        il.parametros(entrada(lt.TOPO, apoio=lt.ALMA))


def test_chapa_simples_fora_do_meio_da_viga():
    """Viga de 310 mm e chapa de 180: no meio ela começa a 155 − 90 = 65 mm do topo; 20 mm mais alta, a 45, com os furos à mesma distância da borda."""
    p = entrada(lt.CHAPA_SIMPLES, altura_chapa=180.0)
    p.furos.posicoes = [(45.0, z) for z in (-60.0, 0.0, 60.0)]
    v = il.parametros(p)
    alta = il.parametros(replace(p, chapa_z=20.0, furos=replace(p.furos, posicoes=[(x, z + 20) for x, z in p.furos.posicoes])))
    assert (v["do_topo"], v["borda"]) == (65.0, 30.0) and (alta["do_topo"], alta["borda"]) == (45.0, 30.0)


# --- ajustar até passar -------------------------------------------------------------------------------------------------
def refeita(p):
    g = lt.montar(p)
    g.limite, g.vao = 0.05, 5.0
    return lm.calcular(g)


def test_detalhe_igual_cresce_igual_nos_dois_lados():
    """Só a solda da outra viga reprova: 60 kN·m passam e 150 não. O detalhe do projeto é um só, e cresce nos dois."""
    p = com_a_outra(entrada(lt.SOLDADA, elemento=80.0, enrijecedores=9.5), 150.0)
    a = aj.ajustar(p, 5.0, 5.0)
    q = a.parametros
    assert a.ok, a.motivo
    assert q.solda_mesa > p.solda_mesa and replace(q.outra, casos=q.casos) == replace(q, outra=None) and q.outra.casos == p.outra.casos
    assert refeita(q).ok and [m.o_que for m in a.mudancas] == ["Perna da solda das mesas"]


def test_detalhes_diferentes_cada_um_cresce_no_seu_lado():
    p = com_a_outra(entrada(lt.SOLDADA, elemento=80.0, enrijecedores=9.5), 150.0)
    p.outra.solda_alma *= 1.2
    a = aj.ajustar(p, 5.0, 5.0)
    assert a.ok, a.motivo
    assert a.parametros.solda_mesa == p.solda_mesa and a.parametros.outra.solda_mesa > p.outra.solda_mesa and refeita(a.parametros).ok
    assert [m.o_que for m in a.mudancas] == [f"Perna da solda das mesas{lt.OUTRO}"]


def test_quem_manda_em_cada_peca():
    p = com_a_outra(entrada(lt.TOPO, enrijecedores=9.5), 40.0)
    iguais, _ = aj._Ajustador(copy.deepcopy(p))._donos()
    assert iguais["Chapa de topo"] == iguais[f"Chapa de topo{lt.OUTRO}"] == (0, "t_chapa")
    p.outra = replace(p.outra, t_chapa=25.0, enrijecedores=12.5)
    pecas, soldas = aj._Ajustador(p)._donos()
    assert (pecas["Chapa de topo"], pecas[f"Chapa de topo{lt.OUTRO}"]) == ((0, "t_chapa"), (1, "t_chapa"))
    # o enrijecedor é um só, com a maior das duas espessuras: quem o engrossa é o lado que a tem
    assert {v for k, v in pecas.items() if k.startswith("Enrijecedor")} == {(1, "enrijecedores")}
    assert soldas["Outro lado: alma, direita"] == (1, "solda_alma") and soldas["alma, direita"] == (0, "solda_alma")


def test_o_parafuso_que_atravessa_a_alma_cresce_dos_dois_lados():
    p = lt.sugerir(lt.CANTONEIRAS, gd.barra("Viga", "W 310 × 38,7", A572), gd.barra("Pilar", "W 310 × 97,0", A572), d_max=15.9, apoio=lt.ALMA)
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    p = lt.sugerir_outra(p)
    p.outra.t_chapa += 3.0                                   # detalhes diferentes: dois lados no ajuste
    a = aj._Ajustador(p)
    assert len(a.lados) == 2 and a._parafuso("cortante")
    f, o = a.lados[0].furos_mesa, a.lados[1].furos_mesa
    assert (f.d, f.classe) == (o.d, o.classe) != (p.furos.d, p.furos.classe)
    assert lt.montar(a.inteira())


def test_a_fila_de_baixo_conta_do_meio_da_propria_viga():
    """A outra viga, 52 mm mais baixa que esta e com o topo no mesmo nível: os parafusos dela abaixo do meio dela ganham a fila; os desta não mudam."""
    p = entrada(lt.TOPO, enrijecedores=0.0)                  # os desta viga ficariam no caminho da fila da outra
    p.outra = replace(lt.sugerir(lt.TOPO, gd.barra("Viga", "W 250 × 32,7", A572), p.pilar), casos=p.casos, enrijecedores=0.0)
    a = aj._Ajustador(p)
    g = lt.montar(a.inteira())
    dela = [b for b in g.parafusos if lt.OUTRO in b.pecas[0]]
    baixo = min(dela, key=lambda b: b.centro[2])
    v = lm.Verificacao("Parafusos", baixo.nome, "ELU 1", lig.tracao(999.0, 19.05, lig.classe("ASTM A325")))
    a.k = 1
    assert a._fila_de_baixo([v], g, "tração")
    assert len(a.lados[1].furos.posicoes) == len(p.outra.furos.posicoes) + 2 and a.lados[0] == replace(p, outra=None)
