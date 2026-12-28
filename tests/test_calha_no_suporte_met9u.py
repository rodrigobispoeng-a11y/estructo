"""MET.9u: o momento da calha do beiral na chapa do suporte da terça, nos parafusos e na alma dela (D-3778). Oráculos: contas à mão nas docstrings, a barra em torção por
elementos finitos, a torção que o pórtico entrega aos apoios e o colapso da alma com a casca elastoplástica do `mef`."""
import itertools
import math
from dataclasses import dataclass, replace
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import calha_no_suporte as cns
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco import torcao_barras as tb
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G, aco
from estructo.aco.secoes import secao
from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_aco_suporte_terca_met9j import FLAT, PONTA, UE, _passos, _um
from tests.test_carga_da_calha_as9p import _do_beiral, _galpao, _verificador

CF = aco("NBR 6649/6650 CF-26")


# --- a conta do suporte -----------------------------------------------------------------------------------------------
def test_o_momento_dobra_a_chapa_e_puxa_o_parafuso():
    """0,2 kN·m sobre a chapa de 120 × 6,3 da MET.9j: Mrd = 0,27061 kN·m, 0,7391. Nos dois parafusos a 80 mm, 0,2/0,08 = 2,5 kN de tração.
    Na solda, dois cordões de 120 a 6,3 mm: 0,2/(0,12·0,0063) = 264,55 kN/m."""
    v = _um(da_calha=[[0.2]])
    assert v[st.CHAPA].aproveitamento == pytest.approx(0.2 / 0.27061, abs=2e-4)
    assert _passos(v[st.PARAFUSOS])["Tração no parafuso"] == pytest.approx(2.5)
    assert v[st.SOLDA].solicitante == pytest.approx(264.55, abs=0.02)
    # soma-se ao da força ao longo da viga, 0,105 kN·m e 0,875 kN (a de 1 kN dá 1,75); o sinal não alivia
    for sinal in (1, -1):
        v = _um(t=0.5, da_calha=[[sinal * 0.2]])
        assert v[st.CHAPA].aproveitamento == pytest.approx(0.305 / 0.27061, abs=3e-4)
        assert _passos(v[st.PARAFUSOS])["Tração no parafuso"] == pytest.approx(3.375)


def test_um_parafuso_so():
    """O parafuso fica a 110 mm da solda e a chapa vai a 180: a calha empurra o alto da terça contra ela, com 70 mm de braço, menos que os 94,7 de meia alma plana.
    0,05/0,07 = 0,7143 kN; com a chapa a 140, 0,05/0,03 = 1,6667 kN."""
    um = (replace(PONTA, parafusos=1),)
    assert _passos(_um(pontas=um, da_calha=[[0.05]])[st.PARAFUSOS])["Tração no parafuso"] == pytest.approx(0.05 / 0.07)
    assert _passos(_um(replace(FLAT, altura=0.14), um, da_calha=[[0.05]])[st.PARAFUSOS])["Tração no parafuso"] == pytest.approx(0.05 / 0.03)


def test_duas_tercas_somam_na_chapa_e_cada_uma_no_seu_parafuso():
    dupla = tuple(replace(PONTA, x=x, borda=0.03) for x in (-0.035, 0.035))
    v = _um(pontas=dupla, da_calha=[[0.05, 0.10]])
    assert _passos(v[st.CHAPA])["M fora do plano"] == pytest.approx(0.15) and _passos(v[st.PARAFUSOS])["Tração no parafuso"] == pytest.approx(1.25)


def test_na_mesa_de_quem_recebe():
    """Mesa de tubo ou U: o mesmo aproveitamento de 0,2/0,21 = 0,95238 kN ao longo da viga, a 210 mm da solda, que dá os mesmos 0,2 kN·m."""
    from tests.test_mesa_do_suporte_met9o import U75
    calha, forca = (_um(faces=(U75,), gira=False, **k)[st.FACE] for k in ({"da_calha": [[0.2]]}, {"t": 0.2 / 0.21}))
    assert _passos(calha)["M fora do plano"] == pytest.approx(0.2) and calha.aproveitamento == pytest.approx(forca.aproveitamento) and calha.aproveitamento > 0.1


def test_com_nervura():
    """A nervura de 60 mm leva o momento com 2/3 dela: 0,2/0,04 = 5 kN em 180 mm."""
    s = replace(FLAT, nervura=st.Nervura(0.0063, 0.06, 0.18))
    dupla = tuple(replace(PONTA, x=x) for x in (-0.04, 0.04))
    v = st.verificar(s, dupla, np.zeros((1, 2)), np.zeros((1, 2)), np.zeros((1, 2)), ["C1"], da_calha=[[0.1, 0.1]])
    assert v[st.NERVURA].solicitante == pytest.approx(0.2 / 0.04 / 0.18)
    # tração de 0,1/0,08 = 1,25 kN a 40 − 3,15 mm da face da nervura
    assert v[st.ATE_O_PARAFUSO].solicitante == pytest.approx(1.25 * (0.04 - 0.00315))


def test_a_alma_da_terca_a_mao():
    """0,02 kN·m: 0,02/0,19735 = 0,10134 kN em cada mesa, a 100 − 40 = 60 mm do parafuso: 0,0060804 kN·m. Faixa de 60 + 40 = 100 mm (a ponta da terça está a 40 mm);
    Mrd = 100·2,65²/4·260/1,1 = 0,041497 kN·m."""
    ponta = replace(PONTA, aco=CF)
    v = _um(pontas=(ponta,), da_calha=[[0.02]])[st.ALMA_DA_TERCA]
    assert v.solicitante == pytest.approx(0.0060804, rel=1e-4) and v.resistente == pytest.approx(0.1 * 2.65e-3 ** 2 / 4 * CF.fy / 1.1 * 1e3, rel=1e-9)
    # dois perfis no transpasse, com os furos já conferidos, levam metade cada um
    duplo = _um(pontas=(replace(PONTA, perfis=(UE, UE), aco_da_alma=CF),), da_calha=[[0.02]])[st.ALMA_DA_TERCA]
    assert duplo.aproveitamento == pytest.approx(v.aproveitamento / 2)
    assert st.ALMA_DA_TERCA not in _um(pontas=(ponta,), t=0.5)


def test_a_alma_fica_abaixo_do_colapso():
    """Ue 200 × 75 × 25 × 2,65 com dois parafusos (arruela de 25 mm) a 40 mm da ponta e a torção como cortante nas mesas, com a flexão de lado delas nula no apoio, como na
    ponta da terça biapoiada: a conta, sem o γa1, fica abaixo do colapso."""
    t, h, b, d, comp, x0, r = UE.tw, UE.h - UE.tw, UE.b - UE.tw, 0.0237, 0.20, 0.04, 0.0125
    ponta = replace(PONTA, aco=CF)
    v = _um(pontas=(ponta,), da_calha=[[1.0]])[st.ALMA_DA_TERCA]
    torque = 1.1 / v.aproveitamento                                                                         # kN·m, que a conta admite sem o γa1
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.aco()], secoes=[], casos=[mo.Caso("Q")], malha=mo.Malha(0.0125), espessuras=[mo.Espessura("p", "Aço", t)])
    xs, zs = [0.0, x0 - r, x0 + r, comp], [-h / 2, -0.04 - r, -0.04 + r, 0.04 - r, 0.04 + r, h / 2]
    for xa, xb in zip(xs, xs[1:]):
        for za, zb in zip(zs, zs[1:]):
            m.nova_area([(xa, 0, za), (xb, 0, za), (xb, 0, zb), (xa, 0, zb)], "p")
        for z, dentro in ((-h / 2, 1), (h / 2, -1)):
            m.nova_area([(xa, 0, z), (xb, 0, z), (xb, b, z), (xa, b, z)], "p")
            m.nova_area([(xa, b, z), (xb, b, z), (xb, b, z + dentro * d), (xa, b, z + dentro * d)], "p")
    for z in (-0.04, 0.04):
        quina = [(x0 - r, 0, z - r), (x0 + r, 0, z - r), (x0 + r, 0, z + r), (x0 - r, 0, z + r)]
        for p, q in zip(quina, [*quina[1:], quina[0]]):
            m.vinculos_linha.append(mo.VinculoLinha(m.ponto_em(p), m.ponto_em(q), mo.ENGASTE))
    for z, sinal in ((-h / 2, -1), (h / 2, 1)):
        lado, gira = sinal * torque / h, sinal * torque / h * (comp - x0)
        q = [(6 * s * gira / b ** 2, lado / b, 0.0) for s in (-1, 1)]
        m.cargas_linha.append(mo.CargaLinha("Q", m.ponto_em((comp, 0, z)), m.ponto_em((comp, b, z)), *q))
    fator = nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(CF.fy, 200.0)}, ate=8.0, limite=0.05, precisao=0.01).fator
    assert 1.5 < fator < 3.0


# --- o que chega a cada apoio -----------------------------------------------------------------------------------------
def _reacao(L, onde, m, gj, ei, presos, no, n=200):
    """kN·m no nó `no`, com elementos cúbicos no giro e na derivada dele."""
    h, K, F = L / n, np.zeros((2 * n + 2, 2 * n + 2)), np.zeros(2 * n + 2)
    kb = ei / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
    kg = gj / (30 * h) * np.array([[36, 3 * h, -36, 3 * h], [3 * h, 4 * h * h, -3 * h, -h * h], [-36, -3 * h, 36, -3 * h], [3 * h, -h * h, -3 * h, 4 * h * h]])
    for i in range(n):
        K[2 * i:2 * i + 4, 2 * i:2 * i + 4] += kb + kg
    for a, t in zip(onde, m, strict=True):
        F[2 * round(a / h)] += t
    soltos = [i for i in range(2 * n + 2) if i not in presos]
    u = np.zeros(2 * n + 2)
    u[soltos] = np.linalg.solve(K[np.ix_(soltos, soltos)], F[soltos])
    return abs((K @ u - F)[2 * no])


def _vaos(vaos, torques, corrente=None):
    """(da conta, o pior por elementos com cada arranjo) no segundo apoio."""
    apoios = [sum(vaos[:i]) for i in range(len(vaos) + 1)]
    nos = [(a, tb.PRESO) for a in apoios] + ([(corrente, tb.TALVEZ)] if corrente else [])
    L, n = apoios[-1], 120
    q = cns.nos_apoios(UE, L, [(x, (t,)) for x, t in torques], nos)[apoios[1]][0]
    gj, ei, no = 1e3 * G * UE.j, 1e3 * E * UE.cw, [round(a / L * n) for a in apoios]
    talvez = [2 * i + 1 for i in no] + ([2 * round(corrente / L * n)] if corrente else [])
    onde, m = zip(*torques)
    pior = max(_reacao(L, onde, m, gj, ei, (*(2 * i for i in no), *(t for t, usa in zip(talvez, quais) if usa)), no[1], n)
               for quais in itertools.product((0, 1), repeat=len(talvez)))
    return q, pior


@pytest.mark.parametrize(("vaos", "torques", "corrente"), [
    ((4.0,), [(1.0, 1.0), (2.5, 0.6)], None),
    ((4.0, 4.0), [(1.0, 1.0), (3.0, 1.0), (5.0, 1.0), (7.0, 1.0)], None),
    ((4.0, 2.0), [(1.0, 1.0), (3.0, 1.0)], None),
    ((3.0, 5.0), [(1.0, 1.0), (4.0, 0.2), (6.0, 1.0)], None),
    ((4.0, 4.0), [(1.0, 1.0), (3.0, 1.0), (5.0, 1.0), (7.0, 1.0)], 6.0)], ids=["um vão", "dois", "um só carregado", "diferentes", "com corrente"])
def test_o_que_chega_ao_apoio_por_elementos(vaos, torques, corrente):
    """O pior com o empenamento livre ou preso em cada apoio e a corrente segurando ou não. Nunca menos que a divisão da viga biapoiada."""
    q, pior = _vaos(vaos, torques, corrente=corrente)
    assert q == pytest.approx(pior, rel=5e-3)
    a = vaos[0]
    biapoiada = sum(t * (x / a if x < a else (a + vaos[1] - x) / vaos[1]) for x, t in torques)
    assert q >= biapoiada * 0.999


def test_o_torque_do_balanco_vai_inteiro_ao_apoio_dele():
    """1 m de balanço e 4 m de vão, torques de 0,7 na ponta e 0,2 no apoio: 0,9 chegam ao apoio, mais o que o empenamento puxa do vão."""
    q = cns.nos_apoios(UE, 5.0, [(0.0, (0.7,)), (1.0, (0.2,))], [(1.0, tb.PRESO), (5.0, tb.PRESO)])[1.0][0]
    gj, ei = 1e3 * G * UE.j, 1e3 * E * UE.cw
    assert q == pytest.approx(max(_reacao(5.0, (0.0, 1.0), (0.7, 0.2), gj, ei, (80, 400, *p), 40) for p in ((), (81,), (401,), (81, 401))), rel=5e-3) and q >= 0.9 * (1 - 1e-6)


# --- no edifício ------------------------------------------------------------------------------------------------------
VIRADA = dict(aberta=cj.MESMO_LADO)


def _suportes(calha=cj.RETANGULAR, **tercas):
    p, e, _t = _galpao(calha, **{**VIRADA, **tercas})
    v = _verificador(p, e)
    return v, e, sd.suportes(v)


def test_a_torcao_e_a_que_o_portico_entrega(monkeypatch):
    """Com as pontas livres para empenar e o braço até o eixo do perfil, o momento é o T da terça no pórtico: a força da calha não entra duas vezes nem falta."""
    p, e, _t = _galpao(**VIRADA)
    v = _verificador(p, e)
    monkeypatch.setattr(cns, "momento", lambda c, s: (c.permanente * c.braco, c.variavel * c.braco))
    monkeypatch.setattr(cns, "PERTO", 0)                            # nenhum vínculo incerto: tudo livre para empenar
    leitor, vistos = sd._Leitor(v), 0
    for n in leitor.nos():
        if not isinstance(n, sd._NoDeApoio) or not n.da_calha.any():
            continue
        for j, terca in enumerate(n.tercas):
            k = next(k for k, q in enumerate(v.pecas) if q.elemento.id == terca.id)
            quais = [abs(v._esforcos(k)[0, i, 3]) for i in (0, -1)]
            assert min(abs(n.da_calha[0, j] / q - 1) for q in quais) < 2e-3
            vistos += 1
    assert vistos >= 6


def test_o_braco_ate_a_alma():
    """Aberta para a cumeeira, a alma do Ue olha para a calha: do eixo dela o centro de torção tira 70,9 mm e a alma, (75 − 2,65)/2 = 36,2 mm, vezes o cosseno da telha de 10 %.
    Aberta para a calha, somam-se. Vale o maior dos dois."""
    _p, e, _t = _galpao(**VIRADA)
    cos, vistos = 1 / math.hypot(1.0, 0.1), set()
    for c in cc.do_edificio(e)[0]:
        braco = cns.momento(c, UE)[1] / c.variavel
        para = round((braco - c.braco) / cos * 1000, 1)
        vistos.add(para)
    assert sorted(vistos) == pytest.approx([-36.2, 70.9], abs=0.3)


def test_o_empuxo_do_apoio_na_parede():
    """Com a barra do suporte escorada na parede (AS.9q), a terça leva para fora `empuxo` por kN de peso, na altura `altura` do eixo: braço 0,04 + 0,8·0,05."""
    @dataclass(frozen=True)
    class Escorada(cc.CargaDaCalha):
        empuxo: float = 0.8
        altura: float = 0.05

        @property
        def braco(self):
            return 0.04
    c = cc.do_edificio(_galpao()[1])[0][0]
    outra = Escorada(c.macro, c.barra, c.ponto, c.permanente, c.variavel, c.fora)
    # telha de 10 %: a alma fica 36,175 mm para o lado da calha e o centro de torção 70,9 mm, medidos na telha, que desce para lá
    cos, sen = 1 / math.hypot(1.0, 0.1), 0.1 / math.hypot(1.0, 0.1)
    bracos = [0.04 - d * cos + 0.8 * (0.05 + d * sen) for d in (0.036175, 0.0709)]
    assert cns.momento(outra, UE) == pytest.approx([q * max(bracos, key=abs) for q in (c.permanente, c.variavel)], rel=2e-3)


def test_o_beiral_ganha_chapa_propria_e_as_outras_nao_mudam():
    _v, _e, sem = _suportes(cj.SEM_CALHA)
    v, _e, com = _suportes()
    do_beiral = [s for s in com if "terças com calha" in s.nome and s.verificacoes]
    outros = [s for s in com if "terças com calha" not in s.nome and s.verificacoes]
    assert do_beiral and {s.perfil for s in outros} == {s.perfil for s in sem if s.verificacoes}
    assert not any("calha" in a for s in (*sem, *outros) for a in s.avisos) and not any(st.ALMA_DA_TERCA in [q.nome for q in s.verificacoes] for s in (*sem, *outros))
    for s in do_beiral:
        # a alma do Ue não aguenta a calha só na terça; a chapa se acerta com nervura
        reprovadas = [q.nome for q in s.verificacoes if not q.ok]
        assert reprovadas == [st.ALMA_DA_TERCA] and "nervura" in s.perfil and any("Troque o perfil" in a for a in s.avisos)


def test_vaos_alternados_levam_o_momento_da_combinacao_deles():
    """Terça com transpasse: as combinações repetidas com a sobrecarga alternada têm a mesma calha."""
    p, e, _t = _galpao(**VIRADA, apoio=cj.COM_TRANSPASSE)
    v = _verificador(p, e)
    n = next(n for n in sd._Leitor(v).nos() if isinstance(n, sd._NoDeApoio) and n.da_calha.any() and len(n.nomes) > len(v._nomes))
    assert len(n.nomes) == len(n.forcas) == len(n.da_calha)
    for nome, m in zip(n.nomes, n.da_calha):
        assert m == pytest.approx(n.da_calha[n.nomes.index(nome.split(", Q(")[0])])


def test_sem_calha_a_leitura_nao_muda():
    p, e, _t = _galpao(cj.SEM_CALHA)
    assert all(n.da_calha is None for n in sd._Leitor(_verificador(p, e)).nos() if isinstance(n, sd._NoDeApoio))


def test_longarina_avulsa_do_mesmo_perfil_nao_entra_no_grupo_da_terca(monkeypatch):
    """Fora das macros o grupo é o perfil: a terça e a longarina dele não se misturam."""
    from types import SimpleNamespace
    from estructo.modelo import barras_metalicas as bm
    p, e, _t = _galpao(cj.SEM_CALHA)
    v, vistos = _verificador(p, e), []
    a, b = (sd._SemConta([SimpleNamespace(id=x, perfil=UE.nome)], "x") for x in "ab")
    monkeypatch.setattr(sd._Leitor, "nos", lambda self: [a, b])
    monkeypatch.setattr(sd.cj, "da_barra", lambda ed, i: None)
    monkeypatch.setattr(sd, "_do_grupo", lambda g, *_: vistos.append(g) or sd._Conta(g, (0.0, 0.0), [], [], [], 0.0, ""))
    for x, funcao in (("a", "Terça"), ("b", bm.LONGARINA)):
        v._juncoes.elementos[x] = SimpleNamespace(funcao=funcao)
    sd.suportes(v)
    assert [(g.tipo, g.nos) for g in vistos] == [(sd.lgm.SUPORTE, [a]), (sd.lgm.SUPORTE_DA_LONGARINA, [b])]


def test_terca_de_altura_variavel_no_beiral_fica_sem_verificacao():
    """A torção do pórtico sozinha a aprovaria: ele supõe que a corrente e a viga de borda seguram o giro. Um IV 148/149 passava com 0,24, e o W 150 quase igual não passa."""
    p, e, _t = _galpao(perfil="IV 148/149 × 100 × 4,3 × 4,9")
    v = _verificador(p, e)
    r = v.peca(_do_beiral(v, e))
    assert "calha" in r.motivo and not r.verificacoes


def test_as_repeticoes_da_escada_tem_a_mesma_calha():
    """Com a escada na estrutura, as combinações (aqui 2 e uma da sucção local) vêm três vezes, e com duas terças no nó mais duas, misturadas."""
    v = SimpleNamespace(_nomes=["C1", "C2"], _nomes_locais=["C1 local"], _da_escada={0: ()}, ultimas=[])
    leitor = SimpleNamespace(v=v, nomes=["C1", "C2", "C1 local"] * 3, _mudancas=lambda p, b, no: [])
    forcas, nomes, de = sd._Leitor._alternadas(leitor, [(None, None)] * 2, "no", np.zeros((9, 2, 3)))
    assert len(forcas) == len(nomes) == len(de) == 15 and de == [0, 1, 2] * 5


def test_com_a_nervura_no_meio_as_duas_colunas_dividem_a_tracao():
    """A D-4070 repete os parafusos em duas colunas: o binário da calha é o mesmo na altura e cada coluna leva metade dos 2,5 kN."""
    zero, m = np.zeros(1), np.array([0.2])
    assert [float(st._tracao(FLAT, q, zero, m)[0]) for q in (PONTA, replace(PONTA, entre_colunas=0.07))] == pytest.approx([2.5, 1.25])


# --- terça de tubo, entre duas chapas (D-4072) ------------------------------------------------------------------------
def test_no_tubo_o_torque_se_divide_como_na_viga_biapoiada():
    """Vãos de 4 e 2 m com 1 kN·m a 1 m do começo e outro a 1 m do fim, e 0,5 na ponta de um balanço de 1 m: 0,75; 0,25 + 0,5; 0,5 + 0,5. A corrente só aliviaria."""
    nos = [(0.0, tb.PRESO), (3.0, tb.TALVEZ), (4.0, tb.PRESO), (6.0, tb.PRESO)]
    q = cns.nos_apoios(secao("TQ 100 × 3,00"), 7.0, [(1.0, (1.0,)), (5.0, (1.0,)), (7.0, (0.5,))], nos)
    assert {p: m[0] for p, m in q.items()} == pytest.approx({0.0: 0.75, 4.0: 0.75, 6.0: 1.0})


def test_no_tubo_cada_chapa_leva_metade_do_momento():
    """A chapa e o parafuso do tubo com 0,4 kN·m dão o mesmo que a chapa sozinha do U de mesma altura com 0,2; a alma não se dobra, porque as mesas empurram as chapas."""
    tubo = replace(PONTA, perfis=(secao("TR 200 × 100 × 4,75"),), aco=CF)
    assert tubo.tubo and tubo.h == pytest.approx(PONTA.h)
    em_u, no_tubo = _um(da_calha=[[0.2]]), _um(pontas=(tubo,), da_calha=[[0.4]])
    assert no_tubo[st.CHAPA].aproveitamento == pytest.approx(em_u[st.CHAPA].aproveitamento)
    q = _passos(no_tubo[st.PARAFUSOS])["Tração no parafuso"]
    assert q * tubo.passo == pytest.approx(0.2) and st.ALMA_DA_TERCA not in no_tubo


def test_beiral_em_tubo_com_a_viga_prolongada_passa_com_a_calha():
    """O tubo que a D-3900 recomenda ali, com a viga 15 cm além do eixo da terça para apoiar as duas chapas: tem conta de suporte e atende. Sem prolongar, sai o motivo."""
    p, e, _t = _galpao(perfil="TR 200 × 100 × 4,75")
    sem = [s for s in sd.suportes(_verificador(p, e)) if "terças com calha" in s.nome]
    assert sem and all("além da ponta" in s.motivo for s in sem)
    for b in e.barras_metalicas:
        if b.funcao == "Viga de cobertura":
            for ponta, outra in (("inicio", b.fim), ("fim", b.inicio)):
                q = np.array(getattr(b, ponta))
                if min(q[0], 12 - q[0]) < 0.01:
                    setattr(b, ponta, tuple(float(v) for v in q + 0.15 * (q - outra) / np.linalg.norm(q - outra)))
    com = [s for s in sd.suportes(_verificador(p, e)) if "terças com calha" in s.nome]
    assert com and all(s.verificacoes and all(q.ok for q in s.verificacoes) for s in com)
    assert any("momento" in a for s in com for a in s.avisos)


def test_beiral_em_i_com_a_calha_fica_sem_conta():
    """A conta da terça em I sobre a viga (D-4073) não leva o momento da calha: sai o motivo, em vez de aprovar sem ele. Sem a calha, o motivo é outro ou não há."""
    for calha, falta in ((cj.RETANGULAR, True), (cj.SEM_CALHA, False)):
        p, e, _t = _galpao(calha, perfil="W 150 × 13,0")
        em_i = [n for n in sd._Leitor(_verificador(p, e)).nos() if n.tercas[0].perfil == "W 150 × 13,0"]
        assert len(em_i) == 8 and all((isinstance(n, sd._SemConta) and "momento da calha" in n.motivo) == falta for n in em_i)
