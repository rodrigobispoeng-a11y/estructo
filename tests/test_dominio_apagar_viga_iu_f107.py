"""IU.F107 (15/12/2026, metas de desempenho avançadas): cópia da nervura e ajuste das lajes mais baratos, mesmo
resultado. Oráculos: o `deepcopy` genérico dos dataclasses (cópia campo a campo) e as contas de antes, escritas aqui
sem os atalhos (todos os eixos, triagem refeita a cada chamada, todos os painéis)."""
import copy
import dataclasses
import random

from estructo.modelo import contorno_lajes as cl
from estructo.modelo.elementos import NervuraLaje, VazioLaje, VigotasJustapostas


def _nervura(n=40):
    r = random.Random(7)
    vazios = [VazioLaje(centro=(r.uniform(0, 9), r.uniform(0, 9)), medida_x=r.choice([0.0, 0.47, 0.29]),
                        medida_y=0.47) for _ in range(n)]
    return NervuraLaje(capa=0.06, angulo=15.0, vazios=vazios, capiteis=[[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]],
                       justapostas=[VigotasJustapostas((0.0, 1.0), (5.0, 1.0), 3)], distribuicao={"a": [1, 2]},
                       dados_tqs={"numeros": [1.0, 2.0]})


def test_copia_da_nervura_igual_e_independente():
    n = _nervura()
    c = copy.deepcopy(n)
    assert c == n and c is not n
    assert dataclasses.asdict(c) == dataclasses.asdict(n)
    assert all(a is not b for a, b in zip(c.vazios, n.vazios))
    assert c.vazios is not n.vazios and c.capiteis is not n.capiteis and c.forma is not n.forma
    c.vazios[0].medida_x = 9.0
    c.vazios.append(VazioLaje())
    c.distribuicao["a"].append(3)
    assert n.vazios[0].medida_x != 9.0 and len(n.vazios) == 40 and n.distribuicao["a"] == [1, 2]


def test_copia_da_nervura_mantem_o_mesmo_vazio_repetido_e_o_memo():
    v = VazioLaje(centro=(1.0, 2.0), medida_x=0.3)
    n = NervuraLaje(vazios=[v, v])
    par = copy.deepcopy((n, v))                       # o vazio fora da nervura é o mesmo objeto da cópia
    c = par[0]
    assert c.vazios[0] is c.vazios[1] is par[1] and c.vazios[0] is not v and c.vazios[0] == v


def test_copia_da_nervura_vazio_fora_do_comum_vai_pelo_deepcopy():
    v = VazioLaje(centro=[1.0, 2.0], medida_x=0.3)    # centro em lista (lido de JSON antigo): cópia funda dele
    n = NervuraLaje(vazios=[v])
    c = copy.deepcopy(n)
    assert c.vazios[0] == v and c.vazios[0].centro is not v.centro


def _coberto_de_antes(contorno, eixos):
    if len(contorno) < 3:
        return False
    lados = zip(contorno, list(contorno[1:]) + [contorno[0]])
    return all(cl._lado_coberto(a, b, eixos) for a, b in lados)


def test_contorno_coberto_so_com_eixos_perto_da_o_mesmo():
    r = random.Random(11)
    grade = [0.0, 3.0, 6.5, 10.0]
    for _ in range(400):
        eixos = []
        for _ in range(r.randint(2, 12)):
            if r.random() < 0.5:
                y = r.choice(grade) + r.choice([0.0, 0.0, 0.0005, 0.003])
                x0 = r.choice(grade) - r.choice([0.0, 0.5, 0.0005])
                eixos.append([(x0, y), (r.choice(grade) + r.choice([0.0, 1.0]), y)])
            else:
                x = r.choice(grade)
                eixos.append([(x, r.choice(grade)), (x, r.choice(grade) + 2.0), (x + 1.0, 12.0)])
        a, b = sorted(r.sample(grade, 2))
        c, d = sorted(r.sample(grade, 2))
        contorno = [(a, c), (b, c), (b, d), (a, d)]
        assert cl.contorno_coberto(contorno, eixos) == _coberto_de_antes(contorno, eixos)


def test_triagem_guardada_refeita_quando_a_lista_muda():
    faixas = [((float(k), 0.0), (float(k) + 1.0, 0.0), -0.1, 0.1) for k in range(20)]
    contorno = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]
    oraculo = [sum(cl.apoio_por_lado(contorno, faixas))]
    assert cl.comprimento_apoiado(contorno, faixas) == oraculo[0]
    faixas[2] = ((2.0, 3.0), (3.0, 3.0), -0.1, 0.1)       # a mesma lista, com conteúdo novo
    copia = list(faixas)
    esperado = sum(cl.apoio_por_lado(contorno, copia))
    assert esperado != oraculo[0]
    assert cl.comprimento_apoiado(contorno, faixas) == esperado
    cl._TRIAGEM.clear()
    assert cl.comprimento_apoiado(contorno, faixas) == esperado
