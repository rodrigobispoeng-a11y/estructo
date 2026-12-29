"""MET.29v (D-4423): a viga que chega ao topo do pilar, na cobertura. A chapa de topo não passa dele, e a conta sabe que o pilar acaba ali (D-3265).

Oráculo: geometria e equilíbrio à mão. W 310 × 38,7: d 310, tf 9,7. HP 250 × 62,0: d 246. Parafuso de 3/4" (19,05 mm).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import dimensionada, entrada, galpao, importar, na_mesa
from test_ligacoes_do_projeto_met29d import aprovada, leitura
from test_ligacoes_verificadas_met22c import verificadas
from test_viga_u_e_tubo_de_topo_met28m import TC, TR
from test_viga_u_e_tubo_de_topo_met28m import _p as de_topo
from test_viga_u_met29i import calc  # noqa: F401

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.ajustar_ligacao import _Ajustador
from estructo.geometria.pecas_de_aco import prismas
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp

MEIA = 0.155                                                 # m, meia altura da viga
CASO = (0.0, 0.0, -60.0, 0.0, 40.0, 0.0)


def rente(tipo: str = lt.TOPO, fim: float = 0.0, **mudar) -> lt.Parametros:
    return replace(lt.ate_o_topo(entrada(tipo), fim), **mudar)


def cobertura(g) -> list[tuple]:
    return [x.pecas for x in lp.lugares(g.e) if x.fim_do_pilar is not None]


# --- a conta ------------------------------------------------------------------------------------------------------------
def test_as_filas_ficam_entre_as_mesas():
    """A estendida tem filas em ±100 e 200 mm. Sem a de fora, a segunda fila da mesa de cima desce 60 mm (3 d, de 5 em 5): 40. A sobra só leva a perna da solda da mesa e 5 mm."""
    antes, p = entrada(lt.TOPO), rente()
    assert sorted({z for _y, z in antes.furos.posicoes}) == [-100, 100, 200]
    assert sorted({z for _y, z in p.furos.posicoes}) == [-100, 40, 100] and len(p.furos.posicoes) == 6
    assert p.solda_mesa * 2 ** 0.5 + 5 <= p.sobra_sup < p.solda_mesa * 2 ** 0.5 + 10
    assert (p.t_chapa, p.sobra_inf, p.enrijecedores) == (antes.t_chapa, antes.sobra_inf, antes.enrijecedores)


def test_com_pilar_bastante_a_chapa_continua_estendida():
    """A fila de cima está 200 − 155 = 45 mm acima da viga, e a borda mínima do parafuso de 3/4" é 25 mm (NBR 8800, Tabela 16): 70 mm de pilar bastam."""
    antes = entrada(lt.TOPO)
    assert rente(fim=70.0).furos == antes.furos and rente(fim=69.0).furos != antes.furos
    with pytest.raises(lm.LigacaoInvalida, match="suba o pilar mais 70 mm"):
        lt.montar(replace(antes, fim_do_pilar=0.0))
    lt.montar(replace(antes, fim_do_pilar=70.0))


@pytest.mark.parametrize("tipo", (lt.TOPO, lt.CHAPA_SIMPLES))
def test_o_pilar_acaba_no_topo_da_viga_e_a_carga_desce_toda(tipo):
    """A malha do pilar vai até 155 mm, o topo da viga. Preso só embaixo, a 2 d + 1,25 · d_pilar, ele leva os 60 kN inteiros e o momento 40 + 60 · 0,123 = 47,4 kN·m."""
    caso = CASO if tipo == lt.TOPO else (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)
    g = lt.montar(rente(tipo, casos={"A": caso}))
    alto = max(float(np.concatenate(q.poligonos)[:, 2].max()) for q in g.pecas if q.barra == "Pilar")
    assert alto == pytest.approx(MEIA)
    assert [x.origem[2] < 0 for x in g.extremos if x.barra == "Pilar"] == [True]
    r = lm.calcular(g, rigidez=False)
    v = r.casos[0].reacoes.reshape(-1, 6)
    preso = np.abs(v).max(axis=1) > 1e-9
    assert (r.nos[preso][:, 2] < -MEIA).all()
    m = (np.cross(r.nos, v[:, :3]) + v[:, 3:]).sum(axis=0)
    assert v[:, :3].sum(axis=0) == pytest.approx([0, 0, 60.0], abs=0.01) and abs(m[1]) == pytest.approx(caso[4] + 60 * 0.123, abs=0.05)


def test_sem_pilar_acima_os_parafusos_e_a_mesa_dele_trabalham_mais():
    """O mesmo detalhe com o pilar que segue: a mesa presa também por cima se deforma menos, e o parafuso mais tracionado leva menos."""
    corre = replace(rente(), fim_do_pilar=None)
    usos = []
    for p in (corre, rente()):
        r = lm.calcular(lt.montar(replace(p, casos={"A": CASO})), rigidez=False)
        usos.append(max(q.tracao for q in r.casos[0].parafusos.values()))
    assert usos[1] > usos[0]


def test_a_solda_de_cima_precisa_de_pilar():
    """Na viga soldada o filete fica por fora da mesa: a perna dele tem de caber no pilar. O enrijecedor rente ao topo só se solda por baixo."""
    p = entrada(lt.SOLDADA)
    perna = p.solda_mesa * 2 ** 0.5
    with pytest.raises(lm.LigacaoInvalida, match="a solda de cima não tem o pilar"):
        lt.montar(rente(lt.SOLDADA, 0.0))
    g = lt.montar(rente(lt.SOLDADA, np.ceil(perna)))
    assert any("por fora" in q.nome for q in g.soldas)
    do_topo = [q for q in lt.montar(rente()).soldas if q.de.startswith("Enrijecedor superior")]
    assert do_topo and all(q.lado[2] < 0 for q in do_topo)
    with pytest.raises(lm.LigacaoInvalida, match="passa do topo do pilar"):
        lt.montar(rente(lt.CHAPA_SIMPLES, -20.0))


def test_a_viga_do_outro_lado_conta_do_mesmo_topo():
    """A segunda viga, 80 mm mais baixa, tem 80 mm de pilar acima dela: a chapa estendida cabe. No mesmo nível, não."""
    p = rente(casos={"A": CASO})
    baixa, igual = (lt.sugerir_outra(p, replace(p.viga, secao=gd.barra("Viga", "W 250 × 32,7", p.viga.aco.nome).secao), d) for d in (80.0, 0.0))
    topo = 1000 * baixa.outra.viga.secao.h / 2
    assert max(z for _y, z in baixa.outra.furos.posicoes) > topo > max(z for _y, z in igual.outra.furos.posicoes)
    for q in (baixa, igual):
        lt.montar(q)
        assert q.outra.fim_do_pilar is None
    with pytest.raises(lm.LigacaoInvalida, match="do outro lado"):
        lt.montar(replace(baixa, outra=replace(baixa.outra, desnivel=-30.0)))
    duas = lt.sugerir_outra(p)
    assert _Ajustador(replace(duas, outra=replace(duas.outra, fim_do_pilar=None))).iguais


def test_guardar_ler_e_a_entrada_antiga():
    d = gd.guardar(rente())
    assert d["fim_do_pilar"] == 0.0 and gd.ler(d).fim_do_pilar == 0.0 and gd.guardar(gd.ler(d)) == d
    assert "fim_do_pilar" not in gd.guardar(entrada(lt.TOPO))                               # a assinatura das já guardadas não muda


# --- o modelo -----------------------------------------------------------------------------------------------------------
def test_o_modelo_diz_onde_o_pilar_acaba():
    """No galpão os pilares acabam no nível da Cobertura, o do topo das vigas dela; nas do mezanino eles seguem. Com as vigas 100 mm rebaixadas sobram 100 mm de pilar; com
    103, contam-se 100, para baixo. A mais de 2 m o pilar vai a outro nível."""
    g = galpao()
    da_cobertura = {v.id for v in g.e.pavimentos[2].vigas}
    for rebaixo, fim in ((0.0, 0.0), (0.1, 100.0), (0.103, 100.0), (0.4, 400.0), (2.1, None)):
        for v in g.e.pavimentos[2].vigas:
            v.dfs = rebaixo
        por = {x.pecas: x.fim_do_pilar for x in lp.lugares(g.e) if x.no == lgp.MESA}
        assert len(por) == 12 and all(f == (fim if q[0] in da_cobertura else None) for q, f in por.items())


@pytest.mark.parametrize("em_cima, girada, fim", (("HP 250 × 62,0", True, None), ("HP 250 × 62,0", False, 0.0), ("W 150 × 13,0", True, 0.0)))
def test_so_o_mesmo_perfil_em_cima_continua_o_pilar(em_cima, girada, fim):
    """A barra de mesmo perfil e giro que começa no topo do pilar é a continuação dele. Um W 150 (d 148) no mesmo eixo tem as mesas a 49 mm das do HP 250, e o HP girado tem
    a alma onde estariam as mesas: atrás dos parafusos não há nada."""
    g = galpao()
    x = next(x for x in lp.lugares(g.e) if x.fim_do_pilar is not None)
    topo = np.array(x.pontas[0].o) - 0.123 * np.array(x.pontas[0].X) + [0, 0, MEIA]
    # sem giro, a alma da barra em pé fica no plano de um dos eixos; o giro que serve é o que a põe na direção da viga
    for angulo in (0.0, math.pi / 2):
        b = bm.BarraMetalica("B1", "em_cima", tuple(topo), tuple(topo + [0, 0, 3.0]), em_cima, angulo=angulo)
        g.e.barras_metalicas = [b]
        alma = next(q for q in prismas(g.e, ids={"em_cima"})).R[:, 2]
        if (abs(float(alma @ np.array(x.pontas[0].X))) > 0.99) is girada:
            break
    assert next(y for y in lp.lugares(g.e) if y.pecas == x.pecas).fim_do_pilar == fim


@pytest.mark.parametrize("em_cima, fim", (("HP 250 × 62,0", None), ("HP 200 × 53,0", 0.0)))
def test_o_pilar_que_muda_de_perfil_no_piso_acaba_ali(em_cima, fim):
    """Um pilar só, com dois lances. O HP 200 (d 204) tem as mesas a 21 mm das do HP 250: no mezanino, atrás da fila de cima, não há mesa."""
    g = galpao()
    for q in g.e.pilares:
        q.lances[1].perfil = em_cima
    do_mezanino = {v.id for v in g.e.pavimentos[1].vigas}
    por = {x.pecas: x.fim_do_pilar for x in lp.lugares(g.e) if x.no == lgp.MESA}
    assert {f for q, f in por.items() if q[0] in do_mezanino} == {fim} and {f for q, f in por.items() if q[0] not in do_mezanino} == {0.0}


@pytest.mark.parametrize("pes, fim", (((0.0,), 30.0), ((0.0, 0.0), 30.0), ((0.0, 0.03), 60.0)))
def test_um_toco_do_mesmo_perfil_so_acrescenta_a_altura_dele(pes, fim):
    """De 30 mm: um, o mesmo lançado duas vezes e dois empilhados."""
    g = galpao()
    x = next(x for x in lp.lugares(g.e) if x.fim_do_pilar is not None)
    topo = np.array(x.pontas[0].o) - 0.123 * np.array(x.pontas[0].X) + [0, 0, MEIA]
    achados = set()
    for angulo in (0.0, math.pi / 2):
        g.e.barras_metalicas = [bm.BarraMetalica(f"B{k}", f"toco{k}", tuple(topo + [0, 0, z]), tuple(topo + [0, 0, z + 0.03]), "HP 250 × 62,0", angulo=angulo) for k, z in enumerate(pes)]
        achados.add(next(y for y in lp.lugares(g.e) if y.pecas == x.pecas).fim_do_pilar)
    assert achados == {0.0, fim}                                                            # girado, ele não é o pilar


@pytest.mark.parametrize("rebaixo", (0.33, 0.1))
def test_a_oposta_mais_alta_diz_onde_o_pilar_acaba(rebaixo):
    """A primeira da conta é a W 310, de perfil mais alto, rebaixada; a W 250 chega rente ao topo do pilar. Do topo da primeira ao fim do pilar há o rebaixo, e a segunda
    está o mesmo tanto acima dela: a chapa da W 250 não pode ter fila acima do topo dela, a 258 / 2 = 129 mm."""
    g = galpao()
    v = g.e.pavimentos[2].vigas[0]
    a, meio, c = v.pontos
    v.pontos, v.dfs = [a, meio], rebaixo
    g.e.pavimentos[2].vigas.append(el.Viga(nome="V9", id="v9", pontos=[meio, c], perfil="W 250 × 32,7"))
    todos = [x for x in lp.lugares(g.e) if x.no == lgp.MESA]
    pilar = next(x.pecas[1] for x in todos if x.pecas[0] == "v9" and (v.id, x.pecas[1]) in {y.pecas for y in todos})
    par = [x for x in todos if x.pecas in ((v.id, pilar), ("v9", pilar))]
    assert sorted(x.fim_do_pilar for x in par) == pytest.approx([0.0, 1000 * rebaixo])
    x = lj.nova(leitura(g), par, lt.TOPO)
    assert x.entrada["fim_do_pilar"] == pytest.approx(1000 * rebaixo) and x.entrada["outra"]["desnivel"] == pytest.approx(-1000 * rebaixo)
    assert x.entrada["viga"]["perfil"].startswith("W 310") and max(z for _y, z in x.entrada["outra"]["furos"]["posicoes"]) < 129
    gd.montar(x.entrada)
    x = aprovada(g, x)
    lidos = lp.lugares(g.e)
    assert not any(il.mudou_no_lugar(x, next(y for y in lidos if y.pecas == tuple(q.pecas))) for q in x.lugares)
    assert lj.reler(leitura(g), x).entrada["fim_do_pilar"] == x.entrada["fim_do_pilar"]
    x.entrada.pop("fim_do_pilar")                                                            # a guardada antes
    assert any("o pilar acaba" in il.mudou_no_lugar(x, y) for y in lidos if y.pecas in {q.pecas for q in par})


def test_a_cobertura_tem_detalhe_proprio_que_vai_ao_3d_e_a_prancha_verifica():
    g = galpao()
    grupos = [q for q in lp.agrupar(g.e, g.projeto, lp.lugares(g.e), None) if q.no == lgp.MESA]
    assert sorted((len(q.lugares), q.lugares[0].fim_do_pilar is None) for q in grupos) == [(6, False), (6, True)]
    for q in grupos:
        x = lj.nova(leitura(g), q.lugares, lt.TOPO)
        assert ("fim_do_pilar" in x.entrada) is (q.lugares[0].fim_do_pilar is not None)
        assert (max(z for _y, z in x.entrada["furos"]["posicoes"]) > 155) is ("fim_do_pilar" not in x.entrada)
        aprovada(g, x)
    importar(g)
    assert [il.situacao(g.e, x).nome for x in g.e.ligacoes_projeto] == [il.NO_3D] * 2
    assert not any("solto" in v.no_quadro for v in verificadas(g).values())


def test_a_ligacao_antiga_na_cobertura_fica_desatualizada_e_reler_traz_o_topo():
    g = galpao()
    x = dimensionada(g, entrada(lt.TOPO), na_mesa(g))
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "o pilar acaba 0 mm acima do topo da viga" in s.motivo
    y = lj.reler(leitura(g), x)
    assert y.entrada["fim_do_pilar"] == 0.0                                                  # vale o do nó mais baixo
    with pytest.raises(lm.LigacaoInvalida, match="tire a fila ou suba o pilar"):
        gd.montar(y.entrada)
    do_mezanino = [q for q in na_mesa(g) if q not in cobertura(g)]
    z = replace(x, lugares=[q for q in x.lugares if tuple(q.pecas) in do_mezanino])
    assert "fim_do_pilar" not in lj.reler(leitura(g), z).entrada


def test_os_nos_da_cobertura_ficam_num_grupo_so_deles():
    g = galpao()
    [alto] = [q for q in lp.agrupar(g.e, g.projeto, lp.lugares(g.e), None) if q.no == lgp.MESA and q.lugares[0].fim_do_pilar is not None]
    assert {q.pecas for q in alto.lugares} == set(cobertura(g))


# --- a calculadora ------------------------------------------------------------------------------------------------------
def test_na_calculadora(calc):  # noqa: F811
    p = replace(entrada(lt.TOPO), casos={"A": CASO})
    calc.abrir_dados(p, 5.0, 5.0)
    assert calc.fim_do_pilar.text() == "segue" and calc.dados().fim_do_pilar is None
    calc.fim_do_pilar.setValue(0.0)                                                          # as medidas sugeridas mudam com ele
    lida = calc.dados()
    assert lida.fim_do_pilar == 0.0 and sorted({z for _y, z in lida.furos.posicoes}) == [-100, 40, 100]
    calc.dois_lados.setChecked(True)
    duas = calc.dados()
    assert duas.fim_do_pilar == 0.0 and duas.outra.fim_do_pilar is None
    calc.trocar_lado(True)
    assert calc.dados() == duas
    calc.abrir_dados(rente(casos={"A": CASO}), 5.0, 5.0)
    assert calc.fim_do_pilar.value() == 0.0
    calc.apoio.setCurrentIndex(calc.apoio.findData(lt.VIGA))
    assert calc.fim_do_pilar.isHidden() and calc.dados().fim_do_pilar is None


# --- a viga em tubo (D-4370) ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("apoio", (lt.MESA, lt.ALMA))
def test_no_tubo_os_furos_vao_para_os_lados(apoio):
    """TR 150 × 100: as filas de partida, a ±100 mm, ficam fora do tubo, e a de cima pede 100 + 22 − 75 = 47 mm de pilar. Rente ao topo, entre as mesas não há acesso: a chapa ganha
    uma coluna de cada lado, com a fila de cima a 75 − 22 = 53 mm no máximo, de 5 em 5: 50. A de baixo para antes do enrijecedor de 6,3 mm, com a face a 68,7 mm, e da porca de
    0,9 · 15,9 = 14,3 mm: 54, ou 50."""
    antes = de_topo(TR, apoio=apoio)
    assert lt.ate_o_topo(antes, 47.0).furos == antes.furos
    p = lt.ate_o_topo(antes, 0.0)
    assert {z for _y, z in p.furos.posicoes} == {-50, 50} and min(abs(y) for y, _z in p.furos.posicoes) > 50
    g = lt.montar(replace(p, elemento=40.0))
    assert all(v.conferencia.ok for v in lm._disposicao(g))  # noqa: SLF001
    for b in g.parafusos:
        lm.pontas_do_parafuso(g, b)
    r = lm.calcular(g, rigidez=False)
    v = r.casos[0].reacoes.reshape(-1, 6)
    assert v[:, :3].sum(axis=0) == pytest.approx([0, 0, 20.0], abs=0.01)


def test_o_tubo_que_nao_cabe_diz_o_que_fazer(calc):  # noqa: F811
    """TC 168,3 num pilar de mesa de 254 mm: as colunas dos lados pediriam mais de 168 + 4 · 22 = 256 mm."""
    antes = de_topo(TC)
    with pytest.raises(lm.LigacaoInvalida, match="solde a viga nele"):
        lt.ate_o_topo(antes, 0.0)
    calc.abrir_dados(antes, 5.0, 5.0)
    calc.fim_do_pilar.setValue(0.0)
    assert calc.fim_do_pilar.value() == 0.0 and calc.dados().fim_do_pilar == 0.0
    calc.calcular()
    assert calc.resultado is None or not calc.resultado.ok


def test_no_projeto_o_tubo_que_nao_cabe_entra_na_lista_e_a_conta_recusa():
    g = galpao()
    for v in g.e.pavimentos[-1].vigas:
        v.perfil, v.dfs = TC, -0.07                          # o topo do tubo no topo do pilar
    x = next(x for x in lj.sugerir_grupos(leitura(g))[0] if "fim_do_pilar" in x.entrada)
    assert x.entrada["fim_do_pilar"] == pytest.approx(0.0, abs=1.0) and x.entrada["tipo"] == lt.TOPO
    with pytest.raises(lm.LigacaoInvalida, match="suba o pilar mais"):
        lt.montar(gd.ler(x.entrada))


@pytest.mark.parametrize("perfis, desce", ((("W 310 × 38,7", TC), 0.0), ((TC, "W 310 × 38,7"), 0.0), ((TC, TC), -0.05)))
def test_com_o_tubo_que_nao_cabe_de_um_lado_so_a_lista_tambem_sai(perfis, desce):
    """No terceiro caso o topo da segunda viga ainda passa 50 mm do pilar."""
    g = galpao()
    pav = g.e.pavimentos[-1]
    pav.vigas = [el.Viga(nome=f"V{10 * i + k}", pontos=[(6.0 * k, v.pontos[0][1]), (6.0 * k + 6.0, v.pontos[0][1])], perfil=perfis[k], dfs=desce * k)
                 for i, v in enumerate(pav.vigas) for k in (0, 1)]
    dois = [x for x in lj.sugerir_grupos(leitura(g))[0] if x.dois_detalhes]
    assert dois and all("fim_do_pilar" in x.entrada for x in dois)
    for x in dois:
        with pytest.raises(lm.LigacaoInvalida, match="suba o pilar até ele" if desce else "suba o pilar mais"):
            lt.montar(gd.ler(x.entrada))


# --- os tipos que entraram depois -----------------------------------------------------------------------------------------
def test_o_assento_tambem_aceita_o_pilar_que_acaba():
    """O assento fica embaixo da viga, e a trava, em cima dela, no pilar: rente ao topo a trava é recusada, e tirá-la é escolha de quem projeta, porque ela segura a viga contra
    o tombamento. Sem ela só a ponta do pilar muda, que fica solta, e a carga desce toda."""
    p = lt.ate_o_topo(entrada(lt.ASSENTO), 0.0)
    with pytest.raises(lm.LigacaoInvalida, match="suba o pilar mais"):
        lt.montar(p)
    p = replace(p, assento=replace(p.assento, trava="sem"))
    g = lt.montar(replace(p, casos={"A": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}))
    assert max(float(np.concatenate(q.poligonos)[:, 2].max()) for q in g.pecas if q.barra == "Pilar") == pytest.approx(MEIA)
    assert [x.origem[2] < 0 for x in g.extremos if x.barra == "Pilar"] == [True]
    r = lm.calcular(g, rigidez=False)
    assert r.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx([0, 0, 60.0], abs=0.01)


def test_as_chapas_de_mesa_pedem_pilar_e_com_tampa_quem_manda_e_ela():
    p = replace(entrada(lt.CHAPAS_DE_MESA), fim_do_pilar=0.0)
    with pytest.raises(lm.LigacaoInvalida, match="suba o pilar mais"):
        lt.montar(p)                                         # a chapa de cima e o cordão dela ficam acima da viga
    alto = lambda g: max(float(np.concatenate(q.poligonos)[:, 2].max()) for q in g.pecas if q.barra == "Pilar")  # noqa: E731
    assert alto(lt.montar(replace(p, fim_do_pilar=60.0))) == pytest.approx(MEIA + 0.060)
    com = lt.ligacao_mesas().sugerir(p.viga, p.pilar, tampa=True)
    com.casos = p.casos
    assert alto(lt.montar(com)) == alto(lt.montar(replace(com, fim_do_pilar=200.0))) == pytest.approx(MEIA - com.mesas.tampa / 1000)


def test_a_calculadora_tem_o_campo_no_assento_e_nao_com_a_tampa(calc):  # noqa: F811
    tipo = lambda t: calc.tipo.setCurrentIndex(calc.tipo.findData(t))  # noqa: E731
    tipo(lt.ASSENTO)
    calc.fim_do_pilar.setValue(0.0)
    assert not calc.fim_do_pilar.isHidden() and calc.dados().fim_do_pilar == 0.0
    tipo(lt.CHAPAS_DE_MESA)
    calc.chapas_de_mesa.com_tampa.setChecked(True)
    assert calc.fim_do_pilar.isHidden() and calc.dados().fim_do_pilar is None


def test_com_o_contraventamento_a_chapa_de_topo_continua_rente(calc):  # noqa: F811
    """A diagonal que desce põe a chapa de nó embaixo da viga. A de topo segue sem a fila de fora, e o detalhe se monta."""
    calc.abrir_dados(entrada(lt.TOPO), 5.0, 5.0)
    calc.fim_do_pilar.setValue(1.0)
    antes = max(z for _y, z in calc.dados().furos.posicoes)
    calc.contra.com.setChecked(True)
    calc.barras.item(0, 2).setText("-45")
    p = calc.dados()
    assert p.contra is not None and p.diagonais[0].angulo == -45 and max(z for _y, z in p.furos.posicoes) == antes == 100
    lt.montar(p)
