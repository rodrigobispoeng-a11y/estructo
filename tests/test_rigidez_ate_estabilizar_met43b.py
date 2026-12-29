"""MET.43b (D-4491): repetir esforços e ligação até a rigidez parar de mudar.

Oráculo à mão. O pórtico é o da MET.43 (um vão, simétrico, engastado na base, carga uniforme w; Hibbeler, *Structural Analysis*, 8.ª ed., cap. 11):
    M = (w·L²/12) / (1 + b·(c + 1/K)),  b = 2·E·Ib/L,  c = h/(4·E·Ic)
A ligação do teste perde rigidez secante com o momento dela, em linha reta, a partir da inicial K0: K = K0·(1 − Mf/Mu). O momento que ela vê é o da face do pilar:
    Mf = M − V·x + w·x²/2,  V = w·L/2,  x = meia espessura da alma do pilar, onde a viga chega
Com M = Mf + D, o ponto em que as duas batem sai de uma equação do 2.º grau em Mf:
    (Mf + D)·((1 + b·c)·K0·(1 − Mf/Mu) + b) = (w·L²/12)·K0·(1 − Mf/Mu)
O programa não conhece a equação: só repete pórtico e ligação.
"""
from __future__ import annotations

import copy
import math

import pytest
from test_rigidez_no_portico_met43 import E_ACO, EI, H, L, ic, portico_de_barras

from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.analitico import articulacao as art
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_ate_estabilizar as re_
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.execucao_global import chave_do_portico
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_projeto as lgp

X = 0.0105 / 2                                               # m, do eixo à face da alma do pilar HP 250 × 62,0, onde a viga chega
LIVRE = L - 2 * X


def montado(**viga):
    """O pórtico com uma ligação só para as duas pontas da viga, com os esforços dele."""
    g, b = portico_de_barras(**viga)
    lida = leitura(g)
    x = lj.nova(lida, [q for q in lida.lugares if q.pecas[0] == b.id and q.no in lgp.COM_OPOSTA])
    assert len(x.lugares) == 2 and x.origem == lgp.DO_PORTICO
    g.h.executar(lgp.guardar(g.e, x))
    return g


def leitura(g):
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e), re_.esforcos_do_portico(g.projeto, g.e), chave_do_portico(g.projeto, g.e))


def momento(x) -> float:
    return max(abs(v[4]) for v in x.entrada["casos"].values())


def com_lei(k_de_m, ok=lambda m: True, contas=None, ini=None, piso=0.01):
    """O cálculo da ligação trocado por uma lei Sj(M) conhecida. `ini`: a rigidez inicial, quando não é a mesma."""
    def calcular(x, avanco=None):
        y, m = copy.deepcopy(x), momento(x)
        k = k_de_m(m)
        if contas is not None:
            contas.append(m)
        y.resultado = {"ok": ok(m), "aproveitamento": 0.5, "governa": "Chapas", "caso": "ELU 1", "assinatura": lgp.assinatura(x.entrada),
                       "rigidez": {"viga": {"sj": k, "sj_ini": ini or k, "ei": EI, "momento": m, "caso": "ELU 1", "medida": True}} if m > piso else {}}
        return y
    return calcular


def repetir(g, lei, **k):
    return re_.repetir(g.projeto, g.e, calcular=lei, **k)


def carga(g) -> float:
    """kN/m, a do caso que dá o maior momento: o cortante da face é w·(L/2 − x)."""
    x, = g.e.ligacoes_projeto
    v = max(x.entrada["casos"].values(), key=lambda v: abs(v[4]))
    return abs(v[2]) / (L / 2 - X)


def a_mao(w: float, ic_: float, k0: float, mu: float) -> float:
    """kN·m, o momento na face em que o pórtico e a ligação batem."""
    b, c = 2 * EI / L, H / (4 * E_ACO * ic_)
    p, mo, d = 1 + b * c, w * L**2 / 12, w * L / 2 * X - w * X**2 / 2
    # (Mf + D)·(p·K0·(1 − Mf/Mu) + b) − Mo·K0·(1 − Mf/Mu) = 0  →  A·Mf² + B·Mf + C = 0
    A = -p * k0 / mu
    B = p * k0 + b - d * p * k0 / mu + mo * k0 / mu
    C = d * (p * k0 + b) - mo * k0
    return next(m for s in (1, -1) if 0 < (m := (-B + s * math.sqrt(B * B - 4 * A * C)) / (2 * A)) < mu)


# --- contra a conta à mão -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("k0, folga", [(4.0, 1.5), (9.0, 1.2), (20.0, 1.05), (24.0, 1.02)])
def test_para_no_ponto_da_conta_a_mao(k0, folga):
    """`k0` em E·I/L; `folga`: Mu sobre o momento com a viga engastada. As duas últimas vão e voltam sem a corda."""
    g = montado()
    w, k0, mu = carga(g), k0 * EI / LIVRE, folga * momento(g.e.ligacoes_projeto[0])
    esperado = a_mao(w, ic(g, g.e.barras_metalicas[0]), k0, mu)
    r = repetir(g, com_lei(lambda m: k0 * max(0.01, 1 - m / mu), ini=k0))
    assert r.situacao == re_.ESTAVEL and r.vezes <= re_.LIMITE and not r.abertas
    final = r.passos[-1]
    # a repetição para quando os fatores batem em 0,02; daí o momento bate bem melhor que isso
    f = lambda k: art.fator_da_mola(k, 1.0, EI, LIVRE)  # noqa: E731
    assert abs(final.fator - f(k0 * (1 - esperado / mu))) <= 0.02 and abs(final.fator - final.usado) <= 0.02
    assert final.momento == pytest.approx(esperado, rel=0.02)


def test_o_primeiro_passo_e_o_portico_do_modelo():
    g = montado()
    m = momento(g.e.ligacoes_projeto[0])
    r = repetir(g, com_lei(lambda _m: 6 * EI / L))
    assert r.passos[0].usado == 1.0 and r.passos[0].momento == pytest.approx(m)
    assert [p.vez for p in r.passos] == [1, 2] and r.passos[1].usado == pytest.approx(r.passos[1].fator)     # rigidez que não depende do momento: duas bastam


# --- o que vai ao modelo ------------------------------------------------------------------------------------------------
def test_nada_muda_ate_executar_e_um_desfazer_volta_tudo():
    g = montado()
    antes = copy.deepcopy((g.e.barras_metalicas, g.e.ligacoes_projeto))
    r = repetir(g, com_lei(lambda _m: 6 * EI / L))
    assert (g.e.barras_metalicas, g.e.ligacoes_projeto) == antes
    g.h.executar(r.diferenca)
    assert [m["sj"] for m in g.e.barras_metalicas[-1].semirrigidas.values()] == [pytest.approx(6 * EI / L)] * 2
    x, = g.e.ligacoes_projeto
    assert il.situacao(g.e, x, chave_do_portico(g.projeto, g.e), g.projeto).nome == il.PRONTA           # esforços e resultado do modelo de agora
    assert rp.avisos_da_central(g.projeto, g.e) == []
    assert repetir(g, com_lei(lambda _m: 6 * EI / L)).diferenca is None                              # já estável
    g.h.desfazer()
    assert not g.e.barras_metalicas[-1].semirrigidas and not g.e.ligacoes_projeto[0].resultado


def test_a_que_ja_tem_resultado_em_dia_nao_se_calcula_de_novo():
    g, contas = montado(), []
    lei = com_lei(lambda _m: 40 * EI / L, contas=contas)
    g.h.executar(repetir(g, lei).diferenca)
    assert len(contas) == 1
    r = repetir(g, lei)
    assert len(contas) == 1 and r.estavel and r.vezes == 1 and r.diferenca is None


def test_a_rotulada_solta_a_ponta_e_para():
    g = montado()
    r = repetir(g, com_lei(lambda _m: 0.2 * EI / L))
    assert r.estavel and not r.sem_momento and r.vezes == 2 and r.passos[-1].usado == 0.0 and r.passos[-1].momento < lj.SEM_ESFORCO
    g.h.executar(r.diferenca)
    b = g.e.barras_metalicas[-1]
    assert b.articulada_inicio and b.articulada_fim


# --- quando não converge ------------------------------------------------------------------------------------------------
def test_a_que_salta_entre_duas_classes_para_e_avisa():
    """Quase rotulada acima de um momento e rígida abaixo dele: a rigidez salta, e não há ponto em que as duas batam."""
    g = montado()
    m = momento(g.e.ligacoes_projeto[0])
    r = repetir(g, com_lei(lambda q: 0.6 * EI / L if q > 0.7 * m else 200 * EI / L))
    assert not r.estavel and r.vezes <= re_.LIMITE and r.situacao in (re_.ALTERNA, re_.NO_LIMITE)
    assert r.abertas and all(" com P" in q and "no cálculo" in q for q in r.abertas)


def test_o_limite_para_com_esforcos_e_resultado_do_mesmo_modelo():
    g = montado()
    r = repetir(g, com_lei(lambda _m: 6 * EI / L), limite=1)
    assert r.situacao == re_.NO_LIMITE and r.vezes == 1 and r.abertas
    g.h.executar(r.diferenca)
    x, = g.e.ligacoes_projeto
    assert not g.e.barras_metalicas[-1].semirrigidas and il.situacao(g.e, x, chave_do_portico(g.projeto, g.e), g.projeto).nome == il.PRONTA
    assert rp.avisos_da_central(g.projeto, g.e)


# --- a ligação que não atende -------------------------------------------------------------------------------------------
def test_reprovada_com_o_engaste_e_aprovada_com_a_mola():
    """O engaste puxa mais momento do que a ligação aguenta; com a rigidez dela, o momento cai e ela passa."""
    g = montado()
    m = momento(g.e.ligacoes_projeto[0])
    r = repetir(g, com_lei(lambda _m: 3 * EI / L, ok=lambda q: q < 0.8 * m))
    assert not r.passos[0].ok and r.passos[-1].ok and r.estavel


def test_estavel_que_nao_atende_nao_e_sucesso():
    g = montado()
    r = repetir(g, com_lei(lambda _m: 3 * EI / L, ok=lambda _q: False))
    assert r.situacao == re_.NAO_ATENDE and not r.estavel and r.reprovadas == [g.e.ligacoes_projeto[0].nome]


def test_a_que_nao_se_calcula_fica_fora_com_o_motivo():
    g = montado()

    def falha(x, avanco=None):
        raise LigacaoInvalida("a chapa não cabe")
    r = repetir(g, falha)
    assert r.situacao == re_.SEM_MEDIDA and r.abertas == [f"{g.e.ligacoes_projeto[0].nome}: a chapa não cabe"] and not r.passos and "estabilizou" not in re_.titulo(r)


def separadas():
    """Uma ligação para cada ponta da viga."""
    g = montado()
    x, = g.e.ligacoes_projeto
    g.h.executar(lgp.guardar(g.e, lj.separar(leitura(g), x, [x.lugares[1].pecas])))
    assert len(g.e.ligacoes_projeto) == 2
    return g


def test_uma_que_falha_com_a_mola_velha_no_portico_nao_e_estavel():
    g = separadas()
    lei = com_lei(lambda _m: 6 * EI / L)
    g.h.executar(repetir(g, lei).diferenca)
    xs = copy.deepcopy(g.e.ligacoes_projeto)
    for x in xs:
        x.resultado = {}
    g.h.executar(lgp.guardar(g.e, xs))

    def so_a_segunda(x, avanco=None):
        if x.id == xs[0].id:
            raise LigacaoInvalida("a chapa não cabe")
        return lei(x)
    r = repetir(g, so_a_segunda)
    assert r.situacao == re_.SEM_MEDIDA and len(r.passos) == 1 and "a chapa não cabe" in r.abertas[0]


@pytest.mark.parametrize("mola", [False, True])
def test_giro_que_nao_se_mede_nao_e_estavel(mola):
    g = montado(**({"semirrigidas": {p: {"sj": 6 * EI / L} for p in ("inicio", "fim")}} if mola else {}))
    lei = com_lei(lambda _m: 6 * EI / L)

    def sem_medida(x, avanco=None):
        y = lei(x)
        y.resultado["rigidez"]["viga"]["medida"] = False
        return y
    r = repetir(g, sem_medida)
    assert r.situacao == re_.SEM_MEDIDA and "não se mede" in r.abertas[0] and r.passos[0].usado == (None if mola else 1.0)


def test_engastada_com_momento_abaixo_do_piso_nao_segura_as_outras():
    """A calculadora só mede o giro a partir de 1 % do momento de escoamento da viga."""
    g = montado()
    m = momento(g.e.ligacoes_projeto[0])
    r = repetir(g, com_lei(lambda _m: 6 * EI / L, piso=1.1 * m))
    assert r.estavel and not r.abertas and len(r.sem_momento) == 2 and r.passos[0].momento > lj.SEM_ESFORCO


def test_viga_ja_rotulada_no_modelo_diz_que_nao_conferiu():
    g = montado()
    b = g.e.barras_metalicas[-1]
    g.h.executar(cm.alterar(g.e, b.id, articulada_inicio=True, articulada_fim=True))
    r = repetir(g, com_lei(lambda _m: 40 * EI / L))
    assert r.estavel and len(r.sem_momento) == 2 and any("não foi conferida" in q for q in re_.explicacao(r))


# --- quem entra ---------------------------------------------------------------------------------------------------------
def test_a_viga_agrupada_e_a_terca_ficam_fora():
    g = montado()
    b, contas = g.e.barras_metalicas[-1], []
    g.h.executar(cm.alterar(g.e, b.id, grupo_perfil="G1"))
    r = repetir(g, com_lei(lambda _m: 6 * EI / L, contas=contas))
    assert r.situacao == re_.SEM_LIGACAO and "G1" in r.fora[0][1] and not contas
    g.h.executar(cm.alterar(g.e, b.id, grupo_perfil="", funcao="Terça"))
    assert repetir(g, com_lei(lambda _m: 6 * EI / L, contas=contas)).situacao == re_.SEM_LIGACAO and not contas


def test_a_base_fora_da_escolha_recebe_os_esforcos_novos_e_pede_calculo():
    g = montado()
    lida = leitura(g)
    base = lj.nova(lida, [next(q for q in lida.lugares if q.no == lgp.BASE)], nomes=[x.nome for x in g.e.ligacoes_projeto])
    base.resultado = {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(base.entrada)}
    g.h.executar(lgp.guardar(g.e, base))
    r = repetir(g, com_lei(lambda _m: 3 * EI / L), ids=[x.id for x in g.e.ligacoes_projeto if x.no != lgp.BASE])
    assert r.estavel and len(r.a_calcular) == 1
    g.h.executar(r.diferenca)
    x = next(x for x in g.e.ligacoes_projeto if x.no == lgp.BASE)
    assert x.modelo == chave_do_portico(g.projeto, g.e) and x.entrada["casos"] != base.entrada["casos"]


def test_esforcos_digitados_sao_ditos():
    g = montado()
    x = copy.deepcopy(g.e.ligacoes_projeto[0])
    x.origem = lgp.DIGITADOS
    g.h.executar(lgp.guardar(g.e, x))
    r = repetir(g, com_lei(lambda _m: 6 * EI / L))
    assert r.estavel and r.digitadas == [x.nome]


def test_parar_no_meio_nao_muda_o_modelo():
    g, vezes = montado(), []
    antes = copy.deepcopy(g.e.ligacoes_projeto)

    class Parar(Exception):
        pass

    def checar():
        vezes.append(1)
        if len(vezes) > 3:
            raise Parar
    with pytest.raises(Parar):
        repetir(g, com_lei(lambda _m: 6 * EI / L), checar=checar)
    assert g.e.ligacoes_projeto == antes
