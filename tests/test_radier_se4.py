"""SE.4: radier apoiado só no solo, dimensionado (`fundacoes.radier`).

Oráculos: equilíbrio (Σ reação do solo = cargas); viga infinita sobre base elástica com carga concentrada (Hetényi, *Beams on Elastic
Foundation*, Univ. of Michigan Press, 1946, cap. II): w0 = Pλ/(2k) e M(x) = P/(4λ)·e^(−λx)·(cos λx − sen λx), λ = (k/4EI)^¼; contas de
armadura à mão nos próprios testes."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.fundacoes import radier as ra
from estructo.fundacoes.interacao import perfis as pf
from estructo.fundacoes.interacao.fonte import leitura_por_metro
from estructo.lajes.dimensionamento import ParametrosLaje
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

B, L, H, KV = 1.40, 12.0, 0.30, 50000.0


def _edificio(modelo: str, contorno, pilares, vigas, h: float, kv: float) -> tuple:
    ed = Edificio("Radier", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    ed.fck, ed.modelo_estrutural = 30.0, modelo
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(pilares):
        p = el.Pilar(f"P{i + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id, nasce_em="Laje")
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lance in p.lances:
            lance.b = lance.h = 0.40
        ed.pilares.append(p)
    for i, pts in enumerate(vigas):
        cob.vigas.append(el.Viga(f"V{i + 1}", b=0.20, h=0.50, pontos=pts))
    fund.lajes.append(el.Laje("R1", contorno=contorno, espessura=h, base_elastica_kv=kv))
    return Projeto(edificios=[ed]), ed


@pytest.fixture(scope="module", params=["IV", "VI"])
def quadrado(request):
    # centrado na origem da malha: as linhas também ficam simétricas
    proj, ed = _edificio(request.param, [(-3.0, -2.5), (3.0, -2.5), (3.0, 2.5), (-3.0, 2.5)], [(-2.0, -1.5), (2.0, -1.5), (-2.0, 1.5), (2.0, 1.5)],
                         [[(-2.0, -1.5), (2.0, -1.5)], [(-2.0, 1.5), (2.0, 1.5)], [(-2.0, -1.5), (-2.0, 1.5)], [(2.0, -1.5), (2.0, 1.5)]], 0.40, 20000.0)
    ed.pavimentos[0].lajes[0].base_elastica_tensao_admissivel = 0.0
    return ra.do_edificio(proj, ed)[0]


def test_equilibrio_do_radier_nos_dois_modelos(quadrado):
    """O edifício só apoiado no radier resolve, e o solo devolve o peso: radier 6 × 5 × 0,40, 4 pilares de 0,16 m² × 3 m e as vigas 20 × 50, entre o
    comprimento de face a face (12,4 m) e o de eixo a eixo (14 m)."""
    r = quadrado
    sem_vigas = 6 * 5 * 0.40 + 4 * 0.16 * 3.0
    total = r.solo.media["CAR1"] * r.solo.area
    assert 25.0 * (sem_vigas + 0.10 * 12.4) <= total <= 25.0 * (sem_vigas + 0.10 * 14.0)
    assert r.volume == pytest.approx(12.0)
    # D-2810: a faixa de borda conta
    assert 0.98 * 30.0 <= r.solo.area <= 30.0 + 1e-6
    # duas simetrias: sem distorção
    assert r.solo.distorcao < 1e-5
    assert r.solo.recalque_max == pytest.approx(r.solo.maxima / 20000.0)
    assert r.solo.taxa is None and not r.ok and any("não foi verificada" in a for a in r.avisos)


def test_puncao_leva_a_normal_do_pilar(quadrado):
    assert [p.nome for p in quadrado.puncao] == ["P1", "P2", "P3", "P4"]
    maior = max(e.f for e in quadrado.puncao[0].esforcos)
    # 1,4 × (pilar + um quarto das vigas, de face a face ou de eixo a eixo)
    assert 1.4 * 25.0 * (0.16 * 3.0 + 0.10 * 12.4 / 4.0) <= maior <= 1.4 * 25.0 * (0.16 * 3.0 + 0.10 * 14.0 / 4.0)
    assert all(p.ok for p in quadrado.puncao)


@pytest.fixture(scope="module")
def faixa():
    """Faixa de radier de 12 × 1,40 m com um pilar no meio: o peso próprio só recalca, o momento vem da carga do pilar. Os bordos ficam a meia
    malha das linhas: quatro linhas de 35 cm somam a largura toda (sobre a linha, o bordo não tem barra, D-2817)."""
    y0 = -0.175
    y = y0 + B / 2
    proj, ed = _edificio("IV", [(0.0, y0), (L, y0), (L, y0 + B), (0.0, y0 + B)], [(L / 2, y)], [[(L / 2 - 2.0, y), (L / 2 + 2.0, y)]], H, KV)
    return ra.do_edificio(proj, ed)[0]


def test_viga_infinita_sobre_base_elastica(faixa):
    r = faixa
    ei = 0.85 * 5600.0 * math.sqrt(30.0) * 1000.0 * B * H ** 3 / 12.0          # Ecs de 8.2.8 com α_i = 0,875 abaixo
    ei *= (0.8 + 0.2 * 30.0 / 80.0) / 0.85
    k = KV * B
    lam = (k / (4.0 * ei)) ** 0.25
    assert lam * L / 2 > math.pi                                               # vale como infinita
    p = 25.0 * (0.16 * 3.0 + 0.10 * 3.8)                                       # pilar e viga em balanço (média de face e eixo)
    peso = 25.0 * H / KV
    perto = min(abs(n.x - L / 2) for n in r.solo.nos)
    linha = [n for n in r.solo.nos if abs(abs(n.x - L / 2) - perto) < 1e-6]    # a média na largura, como a viga
    w = sum(n.recalque["CAR1"] * n.area for n in linha) / sum(n.area for n in linha) - peso
    teorico = p * lam / (2.0 * k) * math.exp(-lam * perto) * (math.cos(lam * perto) + math.sin(lam * perto))
    # 10 %: a malha tem cortante e flexão transversal, que a viga não tem
    assert w == pytest.approx(teorico, rel=0.10)
    # momento da largura toda na linha de nós antes do pilar; o |mxy| de Wood e Armer só soma: até 15 % acima
    no = max(z.s1 for z in r.trechos if z.direcao == "x" and z.s1 < L / 2 - 0.2 - 1e-6)
    x = L / 2 - no
    lido = sum(z.m["inferior"] * z.largura for z in r.trechos if z.direcao == "x" and abs(z.s1 - no) < 1e-6)
    m_x = 1.4 * p / (4.0 * lam) * math.exp(-lam * x) * (math.cos(lam * x) - math.sin(lam * x))
    assert m_x <= lido <= 1.15 * m_x
    # em cima o momento inverte em λx > π/4 e o maior vale P/(4λ)·e^(−π/2) em λx = π/2
    m_cima = 1.4 * p / (4.0 * lam) * math.exp(-math.pi / 2.0)
    secoes = {round(z.s0, 3) for z in r.trechos if z.direcao == "x" and z.s0 > L / 2 + 0.3}
    maior = max(sum(z.m["superior"] * z.largura for z in r.trechos if z.direcao == "x" and abs(z.s0 - q) < 1e-3) for q in secoes)
    assert m_cima <= maior <= 1.15 * m_cima


def test_ancoragem_reta():
    """C30: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa; fbd = 2,25·1,448 = 3,259; lb = φ/4·434,8/3,259 = 33,4φ; em cima, ÷ 0,7."""
    par = ParametrosLaje(fck=30.0, cobrimento=0.03)
    assert ra.ancoragem(16.0, par, "inferior", 0.60) == pytest.approx(33.36 * 0.016, rel=1e-3)
    assert ra.ancoragem(16.0, par, "superior", 0.60) == pytest.approx(33.36 / 0.7 * 0.016, rel=1e-3)


def test_malha_minima_e_reforco_intercalado():
    """h = 0,50 e C30: ρmín = 0,15 % → 7,5 cm²/m, ø12,5 c/16 (7,67). Um pico de 300 kN·m/m em 1 m pede reforço entre as barras da malha:
    d = 0,46375, As = Md/(z·fyd) com z = d − 0,4x."""
    par = ParametrosLaje(fck=30.0, cobrimento=0.03, bitolas=ra.BITOLAS)
    laje = SimpleNamespace(espessura=0.50, contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)])
    linhas = [ra.Trecho(d, 0.25 + 0.5 * i, 4.5 + 0.5 * j, 5.0 + 0.5 * j, 0.5, {"inferior": 300.0 if d == "x" and i in (9, 10) else 20.0, "superior": 0.0})
              for d in ("x", "y") for i in range(20) for j in range(2)]
    malhas, reforcos = ra.armar(linhas, laje, par)
    assert [(m.bitola, m.espacamento) for m in malhas[:1]] == [(12.5, 0.16)]
    assert malhas[0].as_min == pytest.approx(7.5)
    assert len(reforcos) == 1
    r = reforcos[0]
    assert (r.face, r.direcao) == ("inferior", "x") and r.t == pytest.approx((4.5, 5.5))
    fyd, fcd = 434.783e3, 30.0e3 / 1.4
    d = 0.50 - 0.03 - r.bitola / 2000.0
    x = (d - math.sqrt(d * d - 4.0 * 0.4 * 300.0 / (0.68 * fcd))) / 0.8
    assert r.as_total == pytest.approx(300.0 / ((d - 0.4 * x) * fyd) * 1e4, rel=0.005)
    assert malhas[0].as_efetiva + r.as_efetiva >= r.as_total
    # do pico, d + lb de cada lado
    extra = malhas[0].d + ra.ancoragem(r.bitola, par, "inferior", 0.50)
    assert r.s == pytest.approx((4.5 - extra, 5.5 + extra))
    assert not r.avisos


def _solo_falso(uz: dict, tipo: str = ""):
    """Quatro nós de 1 m² com k = kv·A = 10.000 kN/m."""
    from estructo.analitico import contrato as ct
    from estructo.analitico.grelha import MOTIVO_BASE_ELASTICA
    nos = {"A": (0.0, 0.0), "B": (5.0, 0.0), "C": (0.0, 5.0), "D": (5.0, 5.0)}
    origem = (ct.OrigemAnalitica("R", 1, "apoio", None, 1, 1, MOTIVO_BASE_ELASTICA),)
    snap = SimpleNamespace(nos=[SimpleNamespace(id=n, x=x, y=y) for n, (x, y) in nos.items()], casos=[SimpleNamespace(id="C1", tipo=tipo)],
                           vinculos=[SimpleNamespace(no=n, molas=(("UZ", 10000.0),), origem=origem) for n in nos])
    res = SimpleNamespace(deslocamentos={n: (0.0, 0.0, uz[n], 0.0, 0.0, 0.0) for n in nos})
    return SimpleNamespace(snapshot=snap, resultados={"C1": res},
                           combinacoes=[SimpleNamespace(nome="CAR1", finalidade="característica", parcelas=(("C1", 1.0),))])


def test_tensao_distorcao_e_tracao(monkeypatch):
    """Recalques de 10, 20 e 10 mm e um nó que sobe 1 mm: 200 kPa no pior; distorção 10 mm em 5 m = 1/500; 1/4 da área tracionada."""
    from estructo.analitico import combinacoes as cm
    monkeypatch.setattr(cm, "conferir", lambda *_a: None)
    uz = {"A": -0.010, "B": -0.020, "C": -0.010, "D": 0.001}
    s = ra.ler_solo(_solo_falso(uz), SimpleNamespace(id="R", nome="R1"), 10000.0, 160.0, "", [("P1", (0.0, 0.0)), ("P2", (5.0, 0.0))])
    assert (s.maxima, s.minima, s.taxa) == pytest.approx((200.0, -10.0, 1.25))
    assert s.distorcao == pytest.approx(1.0 / 500.0) and s.par_distorcao == ("P1", "P2")
    assert s.descolada == pytest.approx(0.25) and s.media["CAR1"] == pytest.approx(97.5)
    # com vento a admissível sobe 15 % (o fator das bases do SE.2)
    v = ra.ler_solo(_solo_falso(uz, "vento"), SimpleNamespace(id="R", nome="R1"), 10000.0, 160.0)
    assert v.taxa == pytest.approx(200.0 / (1.15 * 160.0))


def test_uma_leitura_de_nspt_por_metro():
    """D-2796: contado da cabeça, vale a leitura no fim de cada metro (ou a primeira abaixo), como o TQS."""
    perfil = pf.Perfil("SP1", (), tuple((z, float(n)) for z, n in ((1.45, 2), (2.45, 4), (3.45, 6), (4.45, 8))))
    lidas = dict(leitura_por_metro(perfil, 1.5).spt)
    assert [lidas[z] for z in (1.5, 2.5, 3.5)] == [4.0, 6.0, 8.0]
    # com a cabeça num metro da sondagem: o próprio furo
    inteiro = pf.Perfil("SP2", (), ((1.0, 2.0), (2.0, 4.0), (3.0, 6.0)))
    assert dict(leitura_por_metro(inteiro, 1.0).spt).items() >= {1.0: 2.0, 2.0: 4.0, 3.0: 6.0}.items()


def test_laje_avisa_o_que_falta_no_radier():
    from estructo.lajes.processamento import _e_radier
    _proj, ed = _edificio("VI", [(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)], [(3.0, 2.5)], [], 0.40, 20000.0)
    fund = ed.pavimentos[0]
    assert _e_radier(ed, fund, fund.lajes[0], 1)
    fund.lajes[0].base_elastica_kv = 0.0
    assert not _e_radier(ed, fund, fund.lajes[0], 1)


def test_pilar_tracionado_em_uma_combinacao_fica_registrado(quadrado):
    """Comprimido numa combinação e tracionado noutra (vento): a punção sai pela primeira, e o arrancamento fica entre o que não foi verificado.
    Antes a combinação de tração sumia sem aviso."""
    from dataclasses import replace

    from estructo.lajes import processamento as lp
    proj, ed = _edificio("IV", [(-3.0, -2.5), (3.0, -2.5), (3.0, 2.5), (-3.0, 2.5)], [(0.0, 0.0)], [], 0.40, 20000.0)
    pav, pilar = ed.pavimentos[0], ed.pilares[0]
    par = replace(lp.parametros(proj, ed, pav), bitolas=ra.BITOLAS, cobrimento=quadrado.cobrimento)
    pilares = [(pilar, pilar.lances[0], [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])]

    def puncao(*normais):
        elu = {pilar.id: [(f"ELU{i}", n, 0.0, 0.0) for i, n in enumerate(normais)]}
        return ra.verificar_puncao(proj, ed, pav, pav.lajes[0], pilares, elu, quadrado.malhas, quadrado.reforcos, par)

    feitas, faltam = puncao(400.0, -60.0)
    assert [e.f for e in feitas[0].esforcos] == [400.0]
    assert faltam == ["P1: pilar tracionado em combinação de ELU: arrancamento não verificado"]
    assert puncao(400.0)[1] == []
    assert puncao(-60.0) == ([], ["P1: sem compressão nas combinações de ELU: arrancamento não verificado"])


def test_puncao_sem_verificacao_nao_aprova(faixa):
    assert not faixa.puncao and faixa.nao_verificado and not faixa.ok


@pytest.mark.parametrize("modelo", ["IV", "VI"])
def test_radier_girado_resolve(modelo):
    """30°: a malha deixa pontas soltas no contorno, que se ligam pelas bordas. O solo devolve o mesmo peso do radier direito."""
    c, s = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
    def g(q):
        return q[0] * c - q[1] * s, q[0] * s + q[1] * c
    proj, ed = _edificio(modelo, [g(q) for q in ((0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0))], [g(q) for q in ((1.0, 1.0), (5.0, 1.0), (1.0, 4.0), (5.0, 4.0))],
                         [[g(q) for q in v] for v in ([(1.0, 1.0), (5.0, 1.0)], [(1.0, 4.0), (5.0, 4.0)], [(1.0, 1.0), (1.0, 4.0)], [(5.0, 1.0), (5.0, 4.0)])], 0.40, 20000.0)
    r = ra.do_edificio(proj, ed)[0]
    sem_vigas = 6 * 5 * 0.40 + 4 * 0.16 * 3.0
    assert 24.75 * (sem_vigas + 1.24) <= r.solo.media["CAR1"] * r.solo.area <= 25.25 * (sem_vigas + 1.40)


def test_reforco_para_na_borda_do_l_e_no_furo():
    l = [(0.0, 0.0), (6.0, 0.0), (6.0, 2.0), (3.0, 2.0), (3.0, 6.0), (0.0, 6.0)]
    assert ra._no_concreto([l], "x", 1.0, (3.0, 4.0)) == pytest.approx((0.0, 3.0))
    assert ra._no_concreto([l], "x", 1.0, (0.5, 1.5)) == pytest.approx((0.0, 6.0))
    furo = [(4.0, 0.0 + 0.8), (4.5, 0.8), (4.5, 1.2), (4.0, 1.2)]
    assert ra._no_concreto([l, furo], "x", 1.0, (0.5, 1.5)) == pytest.approx((0.0, 4.0))
    assert ra._no_concreto([l], "x", 4.0, (1.5, 2.5)) is None


def test_radier_muito_espesso_avisa():
    """h = 2,40 m: a malha mínima fica cerrada e o reforço não cabe entre as barras; sai aviso, não erro."""
    par = ParametrosLaje(fck=30.0, cobrimento=0.03, bitolas=ra.BITOLAS)
    laje = SimpleNamespace(espessura=2.40, contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)])
    linhas = [ra.Trecho(d, 0.25 + 0.5 * i, 4.5, 5.0, 0.5, {"inferior": 9000.0, "superior": 0.0}) for d in ("x", "y") for i in range(20)]
    _malhas, reforcos = ra.armar(linhas, laje, par)
    assert reforcos and all(r.avisos for r in reforcos)


def test_cobrimento_em_contato_com_o_solo():
    """Tabela 7.2, CAA III: laje 35 mm, em contato com o solo 40 mm."""
    ed = Edificio("Radier", "Residencial")
    ed.caa = "III"
    assert ra.cobrimento(ed) == pytest.approx(0.040)


def test_momento_da_faixa_entre_o_pico_e_a_media():
    """D-2464 no radier: linhas de 1 m com picos 100, 500 e 100 e piso 150: média (150 + 500 + 150)/3 = 266,7; vale 0,8 × 500 = 400. Com todas
    em 500 a média é o pico."""
    par = ParametrosLaje(fck=30.0, cobrimento=0.03, bitolas=ra.BITOLAS)
    laje = SimpleNamespace(espessura=0.50, contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 3.0), (0.0, 3.0)])
    def faixa(picos):
        linhas = [ra.Trecho("x", 0.5 + i, 4.5, 5.0, 1.0, {"inferior": m, "superior": 0.0}) for i, m in enumerate(picos)]
        assert ra._media_das_linhas(linhas, "inferior", 150.0) == pytest.approx(sum(max(m, 150.0) for m in picos) / 3.0)
        return [r.md for r in ra.armar(linhas, laje, par, 0.80)[1]]
    assert faixa((100.0, 500.0, 100.0)) == pytest.approx([400.0])
    assert faixa((500.0, 500.0, 500.0)) == pytest.approx([500.0])
