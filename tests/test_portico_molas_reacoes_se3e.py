"""SE.3e: as molas da fundação discretizada refeitas com as reações do pórtico, e os dois modelos de molas mínimas e máximas.

Os blocos da SE.3d: areia N = 10, estaca ø40 de 8,5 m, blocos de 2,8 × 2,0 × 0,60 m (84 kN). Cargas só nos topos dos pilares, isostáticos:
a reação é a carga, sem depender das molas."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import portico
from estructo.fundacoes.interacao import profundas
from estructo.modelo import Criterio
from tests.test_portico_blocos_vizinhos_se3d import TIPO, carga, edificio, furo, perfil
from tests.test_portico_molas_dos_blocos_p12e6 import QUATRO, _avisos, _edificio

PESO = 25.0 * 2.8 * 2.0 * 0.60


def criterio(projeto, ed, chave, valor):
    projeto.criterios.append(Criterio(chave, float(valor), "edifício", ed.id))


def carregado(projeto, ed, forcas):
    """O pórtico só com `forcas` {caso: [(fx, fz) do topo de cada pilar, por x]}, nos casos PP e Variável."""
    s = portico.gerar(projeto, ed)
    topos = sorted((n for n in s.nos if abs(n.z - 3.0) < 1e-9), key=lambda n: n.x)
    nodais = tuple(ct.CargaNodal(f"{c}{i}", c, n.id, (fx, 0.0, -fz), (0.0, 0.0, 0.0), ()) for c, fs in forcas.items()
                   for i, (n, (fx, fz)) in enumerate(zip(topos, fs)))
    return ct.com_hash(replace(s, cargas_nodais=nodais, casos=tuple(ct.CasoAnalise(c, "ELS") for c in forcas)))


def uz(s):
    return [dict(v.molas)["UZ"] for v in sorted(s.vinculos, key=lambda v: s.no(v.no).x)]


def test_carga_da_reacao_com_o_peso_do_bloco():
    """PP 200 e variável 100 kN no B1 e 150 no B2: 384 e 234 kN por estaca, e a mola é a do cálculo direto com essas cargas."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 3.0)
    s = mbl.com_reacoes(projeto, ed, carregado(projeto, ed, {"PP": [(0.0, 200.0), (0.0, 150.0)], "Variável": [(0.0, 100.0), (0.0, 0.0)]}))
    b1, b2 = ed.pavimentos[0].blocos
    q1, q2 = 300.0 + PESO, 150.0 + PESO
    assert mbl.cargas_usadas(s) == pytest.approx({b1.id: q1, b2.id: q2}, abs=1e-3)
    esperado = [profundas.rigidez_axial(profundas.estacas_do_grupo(perfil(10), TIPO, 0.40, 1.5, 8.5, [(0.0, 0.0)], a,
                                                                   vizinhas=[(3.0, 0.0, b)])[0].fuste) for a, b in ((q1, q2), (q2, q1))]
    assert uz(s) == pytest.approx(esperado, rel=1e-5)
    assert uz(s)[0] > uz(s)[1]                                       # a mais carregada sente menos a vizinha
    assert any("da reação do pórtico" in a and "384" in a for a in _avisos(s))


def test_carga_acima_da_lateral_amolece():
    """Com a carga acima da resistência lateral a ponta entra: a mola fica menor que a da carga admissível."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    antes = carregado(projeto, ed, {"PP": [(0.0, 1.5 * carga(10))]})
    assert uz(mbl.com_reacoes(projeto, ed, antes))[0] < 0.999 * uz(antes)[0]


def test_zero_voltas_e_tracao():
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 3.0)
    s = carregado(projeto, ed, {"PP": [(0.0, -500.0), (0.0, 150.0)]})
    novo = mbl.com_reacoes(projeto, ed, s)
    assert list(mbl.cargas_usadas(novo)) == [ed.pavimentos[0].blocos[1].id]
    assert any("reação de tração" in a for a in _avisos(novo))
    pouca = carregado(projeto, ed, {"PP": [(0.0, -10.0), (0.0, 150.0)]})        # menos que o peso do bloco: também é tração do pórtico
    assert list(mbl.cargas_usadas(mbl.com_reacoes(projeto, ed, pouca))) == [ed.pavimentos[0].blocos[1].id]
    criterio(projeto, ed, "portico_molas_iteracoes", 0)
    assert mbl.com_reacoes(projeto, ed, s) is s
    ed, _p, projeto = _edificio(QUATRO, modelo=0)
    s = carregado(projeto, ed, {"PP": [(0.0, 100.0)]})
    assert mbl.com_reacoes(projeto, ed, s) is s


def test_hiperestatico_repete_ate_fechar():
    """Dois pilares ligados por uma viga rígida: a reação depende das molas. No fim, a carga usada é a reação do próprio pórtico, dentro da
    tolerância, e com uma volta só não é."""
    from estructo.modelo import elementos as el
    from estructo.analitico.solver import snapshot as ss
    erros = {}
    for voltas in (1, 10):
        ed, projeto = edificio([furo("SP-01", 0.0, 6), furo("SP-02", 1.0, 30)], 1.0)
        ed.pavimentos[1].vigas.append(el.Viga("V1", b=0.40, h=1.20, pontos=[(0.0, 0.0), (1.0, 0.0)]))
        criterio(projeto, ed, "portico_molas_iteracoes", voltas)
        s = mbl.com_reacoes(projeto, ed, carregado(projeto, ed, {"PP": [(0.0, 900.0), (0.0, 900.0)]}))
        r = ss.resolver_snapshot(s, "PP")
        usadas = mbl.cargas_usadas(s)
        erros[voltas] = max(abs((r.reacoes[s.vinculos[i].no][2] + PESO) / usadas[b.id] - 1.0) for (i,), _p, b in
                            mbl.apoios_discretizados(ed, s))
        assert not any("não se repetiram" in a for a in _avisos(s))
    assert erros[10] <= mbl.TOLERANCIA < erros[1]


def test_fator_do_portico():
    """O fator sobre o CRV e o CRH do pórtico multiplica as molas do solo, não o concreto da estaca."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    fund = ed.pavimentos[0]
    um = mbl.discretizada(projeto, ed, fund, fund.blocos[0], (0.0, 0.0, 0.0)).subestrutura.estacas[0].fuste
    criterio(projeto, ed, "portico_molas_vertical_portico", 0.5)
    criterio(projeto, ed, "portico_molas_horizontal_portico", 2.0)
    outro = mbl.discretizada(projeto, ed, fund, fund.blocos[0], (0.0, 0.0, 0.0)).subestrutura.estacas[0].fuste
    assert outro == um.com_fatores(0.5, 2.0) and outro.ea == um.ea
    assert uz(portico.gerar(projeto, ed)) == pytest.approx([profundas.rigidez_axial(outro)], rel=1e-9)


def _com_vento(fatores=()):
    ed, _p, projeto = _edificio(QUATRO, modelo=3)
    for chave, valor in fatores:
        criterio(projeto, ed, chave, valor)
    s = mbl.com_reacoes(projeto, ed, carregado(projeto, ed, {"PP": [(0.0, 1000.0)], "Variável": [(30.0, 200.0)]}))
    combs = [cm.CombinacaoAnalise("C1", "ELU", (("PP", 1.4), ("Variável", 1.4))), cm.CombinacaoAnalise("C2", "ELU", (("PP", 1.0),))]
    return ed, projeto, (s, cm.resolver_casos(s), combs, [])


def test_envoltoria_equilibra_a_carga():
    """Normal na cabeça das quatro estacas: na C2, a mínima, 1000/4 em cada uma; na C1, a soma é 1,4 × 1200 kN. O peso do bloco só escolhe a
    mola, não é carga do pórtico."""
    ed, projeto, p = _com_vento()
    [estacas] = mbl.envoltoria_das_estacas(projeto, ed, p).values()
    assert len(estacas) == 4
    so_c2 = mbl.envoltoria_das_estacas(projeto, ed, p, p[2][1:])
    s, res, _c, _a = p
    [casos] = mbl.esforcos_das_estacas(projeto, ed, s, res).values()
    for i, e in enumerate(estacas):
        a, b = casos["PP"][i], casos["Variável"][i]
        n = np.stack((1.4 * (a.n + b.n), a.n))
        assert e["n"][0] == pytest.approx(n.min(axis=0)) and e["n"][1] == pytest.approx(n.max(axis=0))
    [quatro] = so_c2.values()
    kz0 = mbl.fundacoes_do_snapshot(projeto, ed, s)[ed.pavimentos[0].blocos[0].id][1].subestrutura.estacas[0].fuste.nos[0].kz
    assert kz0 == 0.0                                                # sem mola na cabeça, o 1º trecho leva a carga toda
    assert sum(e["n"][0][0] for e in quatro) == pytest.approx(1000.0, abs=1e-2)


def test_molas_minimas_e_maximas():
    """Com o CRV × 0,5 e × 2 e o CRH × 0,25 e × 4, a envoltória cobre a dos fatores iguais, e o momento máximo do fuste vem das molas
    horizontais fracas: na estaca longa de cabeça engastada ele cresce com T = (EI/n_h)^(1/5) (Reese e Matlock), 4^(1/5) = 1,32."""
    ed, projeto, p = _com_vento()
    [um] = mbl.envoltoria_das_estacas(projeto, ed, p, p[2][:1]).values()
    ed, projeto, p = _com_vento([("portico_molas_vertical_minimo", 0.5), ("portico_molas_vertical_maximo", 2.0),
                                 ("portico_molas_horizontal_minimo", 0.25), ("portico_molas_horizontal_maximo", 4.0)])
    antes = p[0]
    [dois] = mbl.envoltoria_das_estacas(projeto, ed, p, p[2][:1]).values()
    assert p[0] is antes
    for a, b in zip(um, dois):
        assert b["recalque"][1].max() > 1.5 * a["recalque"][1].max() and b["recalque"][0].max() < 0.8 * a["recalque"][1].max()
        assert b["ux"][0][0] < a["ux"][0][0] < b["ux"][1][0]             # na cabeça; no fundo a deformada troca de sinal
    m = [max(max(abs(e["mx"][0]).max(), abs(e["mx"][1]).max()) for e in x) for x in (um, dois)]
    assert m[1] / m[0] == pytest.approx(4.0 ** 0.2, rel=0.12)
    assert not math.isnan(m[0])


def test_estaca_unica_excentrica_com_fatores():
    """A mola de torção do critério não muda com o fator: a matriz do apoio menos ela é a da estaca, com um giro livre (em torno do eixo dela)
    e nenhum autovalor negativo."""
    ed, _p, projeto = _edificio([(0.10, 0.10)], modelo=3)
    criterio(projeto, ed, "portico_mola_base_torcao", 10.0)
    criterio(projeto, ed, "portico_molas_horizontal_maximo", 4.0)
    s, _f, _s = mbl.modelo_com_fatores(projeto, ed, portico.gerar(projeto, ed), mbl.MAXIMO)
    [v] = s.vinculos
    k = np.diag([dict(v.molas)[gl] for gl in ct.GLS])
    for a, b, x in v.acopladas:
        i, j = ct.GLS.index(a), ct.GLS.index(b)
        k[i, j] = k[j, i] = x
    assert not any(v.restricoes)
    k[5, 5] -= 10.0
    valores = np.linalg.eigvalsh(k)
    assert abs(valores[0]) < 1e-6 * valores[-1] and valores[1] > 1.0


def test_portico_resolvido_leva_as_reacoes():
    """No caminho do processamento: as molas saem refeitas e a estabilidade recebe o mesmo pórtico."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, _p, projeto = _edificio(QUATRO, modelo=3)
    p = pm.portico_resolvido(projeto, ed, extras=False)
    [q] = mbl.cargas_usadas(p[0]).values()
    n = sum(p[1][c].reacoes[p[0].vinculos[0].no][2] for c in p[1] if c in ("PP", "Permanente", "Variável"))
    assert q == pytest.approx((n + PESO) / 4.0, rel=1e-6)
    assert mbl.cargas_usadas(p.transferido[0]) == mbl.cargas_usadas(p[0])
    assert p.transferido[0].vinculos == p[0].vinculos
