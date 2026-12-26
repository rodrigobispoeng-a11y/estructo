"""Fatia 3 de lajes (22/11/2026): negativo de continuidade entre duas lajes maciças vizinhas.

Oráculos (sem o código do Estructo):

1. Duas lajes de 3,00 × 12,00 m lado a lado (eixos em x = 0, 3 e 6 m), sobre vigas muito rígidas (20 × 300) e só o
   peso próprio (2,5 kN/m²). Longe das bordas curtas, a faixa em x é uma viga contínua de dois vãos iguais L = 3 m.
   a) Sem a plastificação da grelha sobre as vigas (`grelha_plastifica_lajes_vigas` = 0): momento no apoio central
      q·L²/8 = 2,5·9/8 = 2,8125 kN·m/m (Timoshenko, Resistência dos Materiais, viga contínua de dois vãos iguais;
      método das forças). Tolerância 2 %.
   b) Com a plastificação padrão (G12 do TQS: o trecho de cada barra da laje entre a face e o eixo da viga com
      EI/40): a mesma viga contínua com trechos de EI/40 de comprimento b/2 = 0,10 m junto de cada apoio. Método das
      forças no próprio teste, X = −δ10/δ11, com δ = ∫ M0·m1/EI dx integrado numericamente (M0 = q·x·(L − x)/2 no vão
      biapoiado, m1 = x/L): X ≈ −0,739 kN·m/m no eixo. Tolerância 3 %.
2. Armadura (NBR 6118:2023): mínima negativa ρs ≥ ρmín (Tabela 19.1; ρmín = 0,150 % para C30, Tabela 17.3):
   0,0015·10·100 = 1,50 cm²/m; s ≤ mín(2h; 20 cm) (20.1).
3. Barra: reta da face da viga até 0,25·lx além de cada face (Carvalho e Figueiredo Filho, 4ª ed., 2014, item 3.11;
   hipótese da D-443): 0,20 + 2·0,25·3,00 = 1,70 m; dobras h − 2c = 5 cm; C = 5 + 170 + 5 = 180 cm sobe ao submúltiplo
   de 1200 cm (D-441): 200 cm, reta 190.
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as vp

from test_grelha_pavimento import _pilar

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")      # D-377: oráculos da regra anterior


def caso_duas(l=3.0, ly=12.0, hv=3.0, h=0.10, peso_vigas=False, carga=None, tqs=True):
    from test_fatia_laje import padrao_tqs
    ed = Edificio("Duas lajes", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                           Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    if tqs:
        padrao_tqs(proj, ed)
    fund, ter = ed.pavimentos
    xs = [0.0, l, 2 * l]
    for i, (x, y) in enumerate(((x, y) for x in xs for y in (0.0, ly)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    sem_pp = not peso_vigas
    ter.vigas.append(el.Viga("V1", b=0.20, h=hv, pontos=[(0.0, 0.0), (l, 0.0), (2 * l, 0.0)], sem_peso_proprio=sem_pp))
    ter.vigas.append(el.Viga("V2", b=0.20, h=hv, pontos=[(0.0, ly), (l, ly), (2 * l, ly)], sem_peso_proprio=sem_pp))
    for k, x in enumerate(xs):
        ter.vigas.append(el.Viga(f"V{3 + k}", b=0.20, h=hv, pontos=[(x, 0.0), (x, ly)], sem_peso_proprio=sem_pp))
    for k in range(2):
        x0, x1 = xs[k], xs[k + 1]
        laje = el.Laje(f"L{k + 1}", contorno=[(x0, 0.0), (x1, 0.0), (x1, ly), (x0, ly)], espessura=h)
        if carga:
            laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
        ter.lajes.append(laje)
    return proj, ed, ter


def _m_na_faixa_do_meio(proj, ed, ter, x, y=6.0):
    """m (kN·m/m, + embaixo) das barras em x da linha da malha mais perto de y, no ponto x, só com o PP."""
    proc = vp.resolver_grelha(proj, ed, ter.id)
    snap, res = proc.snapshot, proc.resultados["PP"]
    melhor = None
    for b in snap.barras:
        if b.tipo != "grelha_laje" or not b.origem[0].motivo.startswith("malha_x"):
            continue
        for e in cm.estacoes(snap, b.id):
            p = cm.ponto_da_estacao(snap, e)
            chave = (abs(p[1] - y), abs(p[0] - x))
            if melhor is None or chave < melhor[0]:
                melhor = (chave, -float(cm.esforcos_na_estacao(snap, res, e)[4]) / b.largura_tributaria)
    return melhor[1]


def _forcas(L=3.0, q=2.5, toco=0.10, divisor=40.0, n=200001):
    """Momento no apoio central da viga contínua de dois vãos iguais com trechos de EI/divisor junto dos apoios:
    método das forças, X = −δ10/δ11 (integração pelos trapézios)."""
    h = L / (n - 1)
    d10 = d11 = 0.0
    for i in range(n):
        x = i * h
        w = (0.5 if i in (0, n - 1) else 1.0) * h * (divisor if (x < toco or x > L - toco) else 1.0)
        m0, m1 = q * x * (L - x) / 2, x / L
        d10 += m0 * m1 * w
        d11 += m1 * m1 * w
    return -d10 / d11            # os dois vãos são iguais: δ10 e δ11 dobram juntos


def test_metodo_das_forcas_sem_trecho_flexivel_da_qL2_sobre_8():
    assert _forcas(divisor=1.0) == pytest.approx(-2.5 * 9 / 8, rel=1e-6)


def test_apoio_comum_sem_plastificacao_contra_viga_continua():
    proj, ed, ter = caso_duas()
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    assert _m_na_faixa_do_meio(proj, ed, ter, 3.0) == pytest.approx(-2.5 * 9 / 8, rel=0.02)


@pytest.mark.usefixtures("carga_laje_tributaria_no_teste_d2324")   # D-2324: oráculo com a carga da D-59
def test_apoio_comum_com_plastificacao_contra_metodo_das_forcas():
    proj, ed, ter = caso_duas()
    oraculo = _forcas()
    assert oraculo == pytest.approx(-0.739, abs=0.002)
    assert _m_na_faixa_do_meio(proj, ed, ter, 3.0) == pytest.approx(oraculo, rel=0.03)


def test_continuidade_ate_a_barra():
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    # oráculo da regra anterior à D-1032 (só a fração do vão, sem ℓb nas pontas)
    proj.criterios.append(Criterio("lajes_negativo_continuidade_ancoragem", False, "edifício", ed.id))
    res = lp.processar_pavimento(proj, ed, ter.id)
    l1, l2 = (res.lajes[laje.id] for laje in ter.lajes)
    assert l1.erro is None and l2.erro is None
    assert l1.painel.apoios["x1"].vizinha == "L2" and l2.painel.apoios["x0"].vizinha == "L1"
    # sem negativo de borda no lado comum, nas duas lajes
    assert l1.dimensionamento.camada(dm.NEGATIVA_BORDA, "x1") is None
    assert l2.dimensionamento.camada(dm.NEGATIVA_BORDA, "x0") is None
    cam = l1.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")
    assert cam is not None and cam.direcao == "x" and cam.face == dm.SUPERIOR
    assert cam.md == pytest.approx(max(l1.momentos.negativo["x1"], l2.momentos.negativo["x0"]))
    assert cam.as_min == pytest.approx(1.50, abs=1e-6)
    assert cam.espacamento <= 0.20 + 1e-9 and cam.ok
    conts = [p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]
    assert len(conts) == 1 and conts[0].trechos == [5, 190, 5] and conts[0].comprimento_cm == 200
    (a, _), (b, _) = conts[0].faixas[0].eixo
    assert (a + b) / 2 == pytest.approx(3.0, abs=0.006)        # centrada na viga comum (±meio cm do arredondamento)
    assert not [p for p in l2.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]
    # positivo em x: dobra só sobre o apoio extremo; na viga comum acaba reto (L1 dobra à esquerda, L2 à direita)
    px1 = next(p for p in l1.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x")
    px2 = next(p for p in l2.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x")
    assert px1.trechos[0] > 0 and px1.trechos[2] == 0 and px2.trechos[0] == 0 and px2.trechos[2] > 0


def test_aviso_de_corte_e_dobra_comum():
    p = am.PosicaoLaje(7, dm.PRINCIPAL, dm.INFERIOR, "x", 10.0, 0.15, [5, 1290, 5])
    assert any("N7" in a and "1200" in a for a in am.avisos_corte_dobra([p]))
