"""MET.29c: ajustar sozinho o detalhe da ligação que não atende (pedido do Eng. Rodrigo de 25/12/2026).

O oráculo do ajuste é a própria análise, já conferida em `test_ligacao_mef.py`, refeita aqui do zero sobre o detalhe entregue; as medidas de cada passo são
contas à mão. Perfis Gerdau, em mm: HP 250 × 62,0 (d 246, bf 256) e W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7).
"""
from __future__ import annotations

import copy
import math
from types import SimpleNamespace

import pytest

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_projeto as lgp

A572 = "ASTM A572 Gr. 50"
VIGA, PILAR = gd.barra("Viga", "W 310 × 38,7", A572), gd.barra("Pilar", "HP 250 × 62,0", A572)
R2 = math.sqrt(2)


def detalhe(tipo: str, *caso, **mudar) -> lt.Parametros:
    p = lt.sugerir(tipo, VIGA, PILAR)
    p.casos, p.elemento = {"ELU 1": caso}, 80.0
    for k, v in mudar.items():
        setattr(p, k, v)
    return p


def refeita(p: lt.Parametros) -> lm.Resultado:
    return lm.calcular(gd.montar(gd.guardar(p)))


def mudou(a: lt.Parametros, b: lt.Parametros) -> set[str]:
    um, outro = gd.guardar(a), gd.guardar(b)
    return {k for k in um if um[k] != outro[k]}


# --- do começo ao fim, com a análise de verdade -------------------------------------------------------------------------
def test_so_a_solda_cresce_quando_so_ela_reprova():
    p = detalhe(lt.SOLDADA, 0.0, 0.0, -60.0, 0.0, 145.0, 0.0)
    antes = copy.deepcopy(p)
    assert not refeita(p).ok
    a = aj.ajustar(p, 5.0, 5.0)
    assert a.ok and p == antes                              # a entrada de quem chamou não se mexe
    assert mudou(p, a.parametros) == {"solda_mesa"} and a.parametros.solda_mesa * R2 == pytest.approx(round(a.parametros.solda_mesa * R2))
    assert refeita(a.parametros).ok and a.resultado.casos[0].rigidez
    [m] = a.mudancas
    assert (m.o_que, m.antes) == ("Perna da solda das mesas", "7 mm") and "solda de filete" in m.motivo


def test_base_com_chumbador_maior_leva_junto_as_medidas_da_tabela_18():
    p = detalhe(lt.BASE, -100.0, 0.0, -60.0, 0.0, 90.0, 0.0)
    a = aj.ajustar(p, 5.0, 5.0)
    q, t = a.parametros, bp.TABELA_18[31.8]
    assert a.ok and refeita(q).ok and q.furos.d == 31.8 and q.furos.classe == bp.A36.nome
    x, y = max(x for x, _ in q.furos.posicoes), max(y for _, y in q.furos.posicoes)
    assert x - 123 >= t.a1 and q.placa_x / 2 - x >= t.a1 and q.placa_y / 2 - y >= t.a1 and 2 * y >= t.a2
    assert q.embutimento == t.h1 and q.bloco_x >= t.nb and q.bloco_h >= max(t.h1 + 150, t.nb) and q.bloco_y / 2 - y >= t.a3
    assert {m.o_que for m in a.mudancas} >= {"Chumbadores", "Embutimento", "Altura do bloco"}
    il.parametros(q)                                        # e a macro do 3D a repete


def test_banzo_parafusado_troca_o_parafuso_e_mantem_as_filas():
    """3 parafusos de 5/8" com ±165 kN a ±45°: a resultante é 165·√2 = 233 kN, 78 kN por parafuso mais o momento, acima dos 2 cortes de 5/8" A325.
    O de 3/4" cabe nos mesmos espaçamentos (3·19,05 = 57,2 → 60 mm) e a quantidade fica."""
    aco, barra = lm.Aco("ASTM A36", 250.0, 400.0), se.secao('L 2.1/2" × 5/16"')
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", se.secao('L 3" × 5/16"'), aco), diagonais=[lt.Diagonal(lt.Barra(n, barra, aco), a) for n, a in (("D1", 45), ("D2", -45))])
    p.casos, p.elemento = {"ELU 1": (165.0, -165.0)}, 60.0
    a = aj.ajustar(p, 5.0, 5.0)
    q = a.parametros
    assert a.ok and lm.calcular(lt.montar(q)).ok and (p.furos.d, q.furos.d) == (15.9, 19.05)
    assert (q.n_banzo, q.gabarito_banzo, q.entre_furos) == (p.n_banzo, p.gabarito_banzo, 60.0)


def test_so_o_caso_que_reprova_se_repete_e_todos_fecham():
    """Dois casos, um deles folgado: ele só volta na análise final, com todos."""
    p = detalhe(lt.SOLDADA)
    p.casos = {"leve": (0.0, 0.0, -10.0, 0.0, 5.0, 0.0), "pesado": (0.0, 0.0, -60.0, 0.0, 145.0, 0.0)}
    vistos: dict[int, set] = {}
    a = aj.ajustar(p, 5.0, 5.0, lambda n, caso, parte: vistos.setdefault(n, set()).add(caso))
    assert a.ok and [c.caso for c in a.resultado.casos] == ["leve", "pesado"]
    assert vistos[1] == {"leve", "pesado"} and vistos[2] == {"pesado"} and vistos[a.analises] == {"leve", "pesado"}


def test_o_que_ja_atende_nao_muda():
    p = detalhe(lt.BASE, -300.0, 0.0, -10.0, 0.0, 5.0, 0.0)
    r = refeita(p)
    a = aj.ajustar(p, 5.0, 5.0, resultado=r)
    assert a.ok and not a.mudancas and a.analises == 0 and a.resultado is r


def test_perfil_que_nao_resiste_volta_com_o_motivo():
    """O pilar tem A·fy/γa1 = 79,6 cm² · 34,5/1,1 = 2.500 kN: nenhuma chapa faz passar 2.900 kN."""
    p = detalhe(lt.BASE, -2900.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    a = aj.ajustar(p, 5.0, 5.0)
    assert not a.ok and a.parametros == p and "perfil" in a.motivo and not a.partida.ok


# --- cada passo, à mão --------------------------------------------------------------------------------------------------
def reprovado(p: lt.Parametros, *falhas, fator: float = 1.0) -> lm.Resultado:
    """Um resultado com estas reprovações: (grupo, elemento, conferência)."""
    caso = SimpleNamespace(caso="ELU 1", fator=fator)
    return SimpleNamespace(ligacao=lt.montar(p), casos=[caso], verificacoes=[lm.Verificacao(g, e, "ELU 1", c) for g, e, c in falhas])


def conf(titulo: str, uso: float, unidade: str = "kN", passos=()) -> lig.Conferencia:
    return lig.Conferencia(titulo, "", uso, 1.0, unidade, passos=tuple(passos))


def crescer(p: lt.Parametros, *falhas, **k) -> tuple[lt.Parametros, str]:
    a = aj._Ajustador(copy.deepcopy(p))
    motivo = a.crescer(reprovado(p, *falhas, **k))
    return a.p, motivo


def test_a_perna_vai_ate_o_cordao_que_sozinho_leva_a_mesa():
    """Mesa de 9,7 mm: 9,7 · 345/1,1 = 3.042 N/mm. Cordão transversal E70: 0,6 · 485 · 1,5/1,35 = 323,3 MPa. Garganta 9,41 mm, perna 13,3 → 14 mm."""
    p, falha = detalhe(lt.TOPO, 0.0, 0.0, -60.0, 0.0, 60.0, 0.0), lambda uso: ("Soldas", "mesa inferior, por fora", conf("Solda de filete", uso))
    q, motivo = crescer(p, falha(1.38))                     # 7 mm · 1,38 = 9,66 → 10 mm
    assert not motivo and q.solda_mesa * R2 == pytest.approx(10.0) and q.solda_alma == p.solda_alma
    q, motivo = crescer(p, falha(5.0))
    assert not motivo and q.solda_mesa * R2 == pytest.approx(14.0)
    assert "já resiste mais que a chapa" in crescer(q, falha(1.2))[1]


def test_a_carga_que_para_no_meio_conta_na_perna():
    """Uso de 105 % com a análise parada em 80 % da carga: 7 · 1,05/0,8 = 9,2 → 10 mm."""
    p = detalhe(lt.TOPO, 0.0, 0.0, -60.0, 0.0, 60.0, 0.0)
    assert crescer(p, ("Soldas", "mesa inferior, por fora", conf("Solda de filete", 1.05)), fator=0.8)[0].solda_mesa * R2 == pytest.approx(10.0)


def test_a_solda_do_enrijecedor_na_mesa_e_a_da_alma():
    p = detalhe(lt.TOPO, 0.0, 0.0, -60.0, 0.0, 60.0, 0.0)
    q, _ = crescer(p, ("Soldas", "Enrijecedor superior esquerdo, na mesa da viga, em cima", conf("Solda de filete", 1.1)))
    assert mudou(p, q) == {"solda_alma"}


@pytest.mark.parametrize("tipo, peca, campo, de, para", [
    (lt.TOPO, "Chapa de topo", "t_chapa", 16.0, 19.0), (lt.TOPO, "Enrijecedor inferior direito", "enrijecedores", 8.0, 9.5),
    (lt.EMENDA_TALAS, "Tala superior", "t_tala", 12.5, 16.0)])
def test_a_chapa_sobe_uma_espessura_comercial(tipo, peca, campo, de, para):
    p = detalhe(tipo, 0.0, 0.0, -60.0, 0.0, 60.0, 0.0)
    nome = next(x.nome for x in lt.montar(p).pecas if x.nome.startswith(peca[:12]))
    q, motivo = crescer(p, ("Chapas", nome, conf("Deformação da chapa", 1.3, "%")))
    assert not motivo and getattr(p, campo) == de and getattr(q, campo) == para and mudou(p, q) == {campo}


def test_flambagem_da_chapa_pela_raiz():
    """O fator crítico cresce com t² com a mesma força, e com t³ na flexão: de 1,2 para 3,0, 8 · √(3/1,2) = 12,65 → 16 mm."""
    p = detalhe(lt.CHAPA_SIMPLES, 0.0, 0.0, -60.0, 0.0, 0.0, 0.0, t_chapa=8.0)
    q, _ = crescer(p, ("Chapas", "Chapa simples", lig.Conferencia(lm.FLAMBAGEM, "", 1.2, 3.0, "", False)))
    assert q.t_chapa == 16.0


def test_parafuso_pelo_diametro_e_depois_pela_classe():
    p = detalhe(lt.CHAPA_SIMPLES, 0.0, 0.0, -200.0, 0.0, 0.0, 0.0)
    falha = ("Parafusos", "P1", conf("Cisalhamento no parafuso", 1.1))
    assert (p.furos.d, p.furos.classe) == (19.05, "ASTM A325")
    q, _ = crescer(p, falha)
    assert (q.furos.d, q.furos.classe, q.furos.posicoes) == (22.2, "ASTM A325", p.furos.posicoes)
    q, _ = crescer(q, falha)                                # 1" pede 2,7 · 25,4 = 68,6 mm entre furos, e há 60
    assert (q.furos.d, q.furos.classe) == (22.2, "ASTM A490")
    assert "acrescente parafusos" in crescer(q, falha)[1]


def test_contato_no_furo_da_chapa_ou_do_perfil():
    p = detalhe(lt.CHAPA_SIMPLES, 0.0, 0.0, -200.0, 0.0, 0.0, 0.0)
    q, _ = crescer(p, ("Parafusos", "P1", conf("Pressão de contato no furo", 1.1, passos=[lig.Passo("t", 6.3, "mm")])))
    assert mudou(p, q) == {"t_chapa"} and q.t_chapa == 8.0
    q, _ = crescer(p, ("Parafusos", "P1", conf("Pressão de contato no furo", 1.1, passos=[lig.Passo("t", 5.8, "mm")])))
    assert "t_chapa" not in mudou(p, q) and q.furos.d == 22.2


def test_na_tala_o_furo_se_afasta_da_ponta():
    """A tala acaba a 1,75 d do último furo e a do 3D usa a distância à ponta: 1,75 · 22,2 = 38,9 → 40 mm, com o passo de antes."""
    p = detalhe(lt.EMENDA_TALAS, 0.0, 0.0, -60.0, 0.0, 120.0, 0.0)
    q, _ = crescer(p, ("Parafusos", "M1", conf("Cisalhamento no parafuso", 1.1)))
    assert q.furos.d == q.furos_mesa.d == 22.2 and min(x for x, _ in q.furos.posicoes) == min(x for x, _ in q.furos_mesa.posicoes) == 40.0
    il.parametros(q)


def test_momento_que_traciona_a_mesa_de_baixo_pede_a_fila_de_baixo():
    """A chapa sugerida só tem fila acima da mesa de cima, a 200 mm do eixo: a mesma fila entra 200 mm abaixo."""
    p = detalhe(lt.TOPO, 0.0, 0.0, -60.0, 0.0, -110.0, 0.0)
    falha = lambda n: ("Parafusos", n, conf("Tração no parafuso", 1.05))
    q, _ = crescer(p, falha("P1"), falha("P2"))
    assert len(q.furos.posicoes) == 8 and min(z for _, z in q.furos.posicoes) == -200 and q.sobra_inf == p.sobra_sup and q.furos.d == p.furos.d
    il.parametros(q)
    q, _ = crescer(p, falha("P5"), falha("P6"))             # os de cima reprovam: é diâmetro
    assert len(q.furos.posicoes) == 6 and q.furos.d == 22.2


def test_pilar_sem_enrijecedor_ganha_um():
    p = detalhe(lt.TOPO, 0.0, 0.0, -60.0, 0.0, 60.0, 0.0, enrijecedores=0.0)
    falha = ("Perfis", "Pilar mesa ligada", conf("Deformação da chapa", 1.2, "%"))
    q, _ = crescer(p, falha)
    assert mudou(p, q) == {"enrijecedores"} and q.enrijecedores == 8.0          # 0,8 · 9,7 = 7,8 mm
    assert "é do perfil" in crescer(q, falha)[1]


def test_cortante_da_base_sem_atrito_vai_para_os_chumbadores():
    p = detalhe(lt.BASE, -10.0, 0.0, -60.0, 0.0, 10.0, 0.0)
    q, _ = crescer(p, ("Concreto", "Argamassa", conf("Cortante por atrito", 2.0)))
    assert mudou(p, q) == {"cortante"} and q.cortante == bp.ARRUELAS


def test_ancoragem_funda_e_a_que_depende_do_bloco():
    p = detalhe(lt.BASE, -100.0, 0.0, -30.0, 0.0, 40.0, 0.0)
    lt.ancorar(p, anc.QUIMICO)                              # 1", 12 d = 310 mm
    q, _ = crescer(p, ("Concreto", anc.ELEMENTO, conf("Cone de concreto", 1.3)))
    assert q.embutimento == q.ancoragem.hef == 380.0 and mudou(p, q) <= {"embutimento", "ancoragem", "bloco_h"}
    assert "bloco" in crescer(p, ("Concreto", anc.ELEMENTO, conf("Ruptura da borda do concreto", 1.3)))[1]


def test_parabolt_de_outro_produto_nao_se_adivinha():
    p = detalhe(lt.BASE, -100.0, 0.0, -30.0, 0.0, 40.0, 0.0)
    lt.ancorar(p, anc.PARABOLT)
    falha = ("Chumbadores", "B1", conf("Tração no chumbador", 1.3))
    q, _ = crescer(p, falha)
    assert q.furos.d == 24.0 and q.ancoragem.nrk_p == anc.PARABOLTS[24.0].nrk_p[1]
    p.ancoragem = aj.replace(p.ancoragem, nrk_p=41.7)
    assert "acrescente chumbadores" in crescer(p, falha)[1]


def test_placa_de_cisalhamento_fina_engrossa_pelo_que_pede():
    """6.7.2.4: t = √(2·V·(bv + en)/(bh·fy/γa1)), escrita aqui à parte com V = 60 kN. A espessura mínima é em mm, mas sai do esforço."""
    p = detalhe(lt.BASE, -200.0, 0.0, -60.0, 0.0, 5.0, 0.0, cortante=bp.CHAVE, chave_t=6.3)
    pede = math.sqrt(2 * 60e3 * (p.chave_altura + p.argamassa) / (p.chave_largura * p.aco_chapa.fy / 1.1))
    a = aj.ajustar(p, 5.0, 5.0)
    q = a.parametros
    assert a.ok and lm.calcular(lt.montar(q)).ok and 6.3 < pede <= q.chave_t == min(c for c in lt.CHAPAS_COMERCIAIS if c >= pede)
    assert "Espessura da placa de cisalhamento" in {m.o_que for m in a.mudancas} and q.t_chapa >= q.chave_t


def test_chumbador_recusado_nao_deixa_rastro_e_diz_o_fck():
    """Tabela 18: 7/8" aceita fck 20 e 1" pede 25. Sem diâmetro que sirva, a resposta vem na primeira rodada."""
    p = detalhe(lt.BASE, -20.0, 0.0, -5.0, 0.0, 75.0, 0.0)
    a = aj._Ajustador(copy.deepcopy(p))
    a.p.fck = 20.0
    t = bp.TABELA_18[22.2]
    a.p.furos = aj.replace(a.p.furos, d=22.2)
    assert t.fck <= 20 < bp.TABELA_18[25.4].fck
    antes = copy.deepcopy(a.p)
    motivo = a.crescer(reprovado(a.p, ("Chumbadores", "B1", conf("Tração no chumbador", 1.3))))
    assert a.p == antes and not a.feitos and not a.motivos
    assert "fck de 25 MPa" in motivo and "é de 20 MPa" in motivo


def test_o_bloco_acompanha_a_placa_que_cresce():
    """Pressão no concreto pelo retângulo: a placa cresce 50 mm em cada direção e o bloco, só 20 mm maior que ela, vai junto."""
    p = detalhe(lt.BASE, -100.0, 0.0, -30.0, 0.0, 40.0, 0.0)
    lt.ancorar(p, anc.GANCHO)
    p.bloco_x, p.bloco_y = p.placa_x + 20, p.placa_y + 20
    pressao = conf("Pressão no concreto", 1.2, passos=[lig.Passo("σ ponderada", 1.0, "MPa"), lig.Passo("σ no retângulo", 2.0, "MPa")])
    q, motivo = crescer(p, ("Concreto", "Argamassa", pressao))
    assert not motivo and (q.placa_x, q.placa_y) == (p.placa_x + 50, p.placa_y + 50) and q.bloco_x >= q.placa_x and q.bloco_y >= q.placa_y
    lt.montar(q)


def test_muitas_medidas_minimas_de_uma_vez():
    """Pernas, lados e altura do bloco, argamassa e embutimento abaixo do mínimo ao mesmo tempo: todas sobem."""
    p = detalhe(lt.BASE, -20.0, 0.0, -5.0, 0.0, 5.0, 0.0)
    um = {"solda_mesa": 2.8 / R2, "solda_alma": 2.8 / R2, "bloco_x": 460.0, "bloco_y": 460.0, "bloco_h": 500.0, "argamassa": 20.0, "embutimento": 300.0}
    a = aj._Ajustador(aj.replace(copy.deepcopy(p), **um))
    assert not a.acertar() and all(getattr(a.p, k) > v for k, v in um.items())
    assert all(v.conferencia.ok for v in lm._disposicao(lt.montar(a.p)))


def test_contato_no_perfil_nao_troca_a_classe():
    """A pressão de contato não depende da classe do parafuso: com 7/8", o maior que cabe, não há o que subir."""
    p = detalhe(lt.CHAPA_SIMPLES, 0.0, 0.0, -200.0, 0.0, 0.0, 0.0)
    p.furos = aj.replace(p.furos, d=22.2)
    q, motivo = crescer(p, ("Parafusos", "P1", conf("Pressão de contato no furo", 1.1, passos=[lig.Passo("t", 5.8, "mm")])))
    assert q == p and motivo


def test_perna_abaixo_da_minima_sobe_sozinha():
    """Tabela 10: a mesa de 9,7 mm pede 5 mm."""
    p = detalhe(lt.SOLDADA, 0.0, 0.0, -5.0, 0.0, 3.0, 0.0, solda_mesa=3.0 / R2)
    a = aj._Ajustador(copy.deepcopy(p))
    assert not a.acertar() and a.p.solda_mesa * R2 == pytest.approx(5.0)


# --- no projeto ---------------------------------------------------------------------------------------------------------
def no_projeto(p: lt.Parametros) -> lgp.LigacaoDeProjeto:
    return lgp.LigacaoDeProjeto("LG1", lgp.BASE if p.tipo == lt.BASE else lgp.MESA, [], gd.guardar(p), lgp.DIGITADOS)


def test_a_ligacao_do_projeto_fica_com_o_detalhe_e_o_resultado():
    x = no_projeto(detalhe(lt.SOLDADA, 0.0, 0.0, -60.0, 0.0, 145.0, 0.0))
    y, a = lj.ajustar(x)
    assert a.ok and y.resultado["ok"] and y.resultado["assinatura"] == lgp.assinatura(y.entrada) != lgp.assinatura(x.entrada)
    assert y.entrada["casos"] == x.entrada["casos"] and not x.resultado


def test_sem_solucao_fica_o_detalhe_com_o_resultado_dele():
    x = no_projeto(detalhe(lt.BASE, -2900.0, 0.0, 0.0, 0.0, 0.0, 0.0))
    y, a = lj.ajustar(x)
    assert not a.ok and y.entrada == x.entrada and y.resultado["ok"] is False and y.resultado["assinatura"] == lgp.assinatura(x.entrada)
