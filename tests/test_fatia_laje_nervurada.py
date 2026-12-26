"""Fatia 6 de lajes (22/11/2026): laje nervurada bidirecional com cubetas, do modelador à emissão (D-500). Oráculos à mão,
sem o código do Estructo:

1. Seção T da nervura (fôrma «ATEX 61/21» do caso: intereixo 61 cm, vazio de 52 cm embaixo e 45 em cima → nervura de
   9 cm embaixo e 16 em cima, altura 21 cm, capa 5 cm, h = 26 cm). Largura colaborante (NBR 6118:2023 14.6.2.2):
   bf = bw + 2·b1, b1 ≤ 0,5·b2 = 0,5·(0,61 − 0,09) = 0,26 e b1 ≤ 0,10·a; vão de 5,0 m biapoiado: a = 5,0 → 0,50;
   bf = 0,09 + 0,52 = 0,61 (o intereixo).
2. Flexão da T com a linha neutra na capa (17.2.2: retângulo λ = 0,8, αc = 0,85, γc = 1,4, γs = 1,15), largura bf:
   x = (d/0,8)·(1 − √(1 − 2·Md/(αc·fcd·bf·d²))), z = d − 0,4·x, As = Md/(z·fyd).
3. Barras lado a lado na nervura (18.3.2.2): ah ≥ máx(2 cm; φ; 1,2·dmáx), brita 1 (dmáx = 19 mm → 2,28 cm);
   2 φ8 em 9 cm com c = 2,5: 1,6 + 2,28 = 3,88 ≤ 9 − 5 = 4,0 → cabem; 2 φ10: 2,0 + 2,28 = 4,28 > 4,0 → uma sobre a
   outra (av ≥ máx(2 cm; φ; 0,5·dmáx) = 2 cm): d' = c + φ + av/2 = 2,5 + 1,0 + 1,0 = 4,5 cm.
4. Cortante (19.4.1): VRd1 = 0,25·fctd·k·(1,2 + 40·ρ1)·bw·d, fctd = 0,7·0,3·fck^(2/3)/1,4, k = 1,6 − d ≥ 1.
5. Grelha das nervuras contra a placa ortótropa de Huber (Timoshenko e Woinowsky-Krieger, Theory of Plates and Shells,
   2ª ed., §86 e §30, como na fatia 2 de lajes): apoiada nas quatro vigas muito rígidas (20 × 300), carga q = 10 kN/m²,
   Dx = Dy = E·I/e (I da T de uma nervura com a capa do intereixo, integrada à mão por faixas finas; e = 0,61 m),
   2H = 2·G·J/(e·divisor) com G = E/2,4, J = Σ b·t³/3 (capa e alma média) e o divisor de torção das nervuras do
   critério (100): a torção quase não conta. m por metro na nervura central em x (y = 2,50) e na nervura em y mais
   perto do centro (x = 2,695). Tolerância de 10 %, fixada antes de rodar: a malha é o próprio intereixo (61 cm, contra
   35 cm da maciça, que tem 6 %) e as linhas de borda levam a faixa até a viga.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import nervurada as nv
from estructo.lajes import painel as pn
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.modelo.formas_nervura import FormaNervura
from estructo.vigas import processamento as vp
from tests.test_grelha_pavimento import _pilar

pytestmark = pytest.mark.usefixtures("vigas_sem_mesa_na_nervurada",      # D-1056: oráculos sem a mesa da capa
                                     "nervurada_linhas_no_intereixo")    # D-1079: linhas no intereixo

FORMA = FormaNervura("ATEX 61/21", "Atex", "bidirecional", 0.21, 0.61, 0.52, 0.45, 0.61, 0.52, 0.45)


def _retangulo(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def caso(lx=6.0, ly=5.0, hv=0.50, carga=3.0, lajes=1, peso_vigas=True):
    """`lajes` nervuradas lado a lado em x (cada uma lx × ly), vigas 20 × hv nos eixos, cubetas distribuídas."""
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                           Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    xs = [i * lx for i in range(lajes + 1)]
    for i, x in enumerate(xs):
        _pilar(ed, f"P{2 * i + 1}", x, 0.0, fund, fund)
        _pilar(ed, f"P{2 * i + 2}", x, ly, fund, fund)
    k = 1
    for y in (0.0, ly):
        cob.vigas.append(el.Viga(f"V{k}", b=0.20, h=hv, pontos=[(0.0, y), (xs[-1], y)],
                                 sem_peso_proprio=not peso_vigas))
        k += 1
    for x in xs:
        cob.vigas.append(el.Viga(f"V{k}", b=0.20, h=hv, pontos=[(x, 0.0), (x, ly)], sem_peso_proprio=not peso_vigas))
        k += 1
    vigas = [_retangulo(-0.1, y - 0.1, xs[-1] + 0.1, y + 0.1) for y in (0.0, ly)] + \
        [_retangulo(x - 0.1, -0.1, x + 0.1, ly + 0.1) for x in xs]
    for i in range(lajes):
        cont = _retangulo(xs[i], 0.0, xs[i + 1], ly)
        vaz = en.distribuir(cont, FORMA, 0.0, en.CriteriosDistribuicao(), vigas=vigas)
        laje = el.Laje(f"L{i + 1}", tipo="Nervurada", contorno=cont, espessura=0.26,
                       nervura=el.NervuraLaje(FORMA, 0.05, 0.0, 0.0, vaz))
        if carga:
            laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
        cob.lajes.append(laje)
    return proj, ed, cob


# --- 1 a 4: seção, flexão, arranjo e cortante à mão -----------------------------------------------------------------
def _painel(lx=6.0, ly=5.0):
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.025) for lado in pn.LADOS}
    return pn.Painel("l", "L1", 0.0, 0.0, lx, ly, 0.26, apoios, 2.0)


def test_secao_t_da_nervura_e_largura_colaborante():
    n = el.NervuraLaje(FORMA, 0.05, 0.0, 0.0)
    s = nv.secao(n, _painel(), "y")
    assert (s.bw, s.bw_inferior, s.h, s.hf, s.intereixo) == pytest.approx((0.09, 0.09, 0.26, 0.05, 0.61))
    assert s.bf == pytest.approx(0.61)
    # vão curto contínuo dos dois lados: a = 0,60·2,0 = 1,2; b1 = mín(0,26; 0,12) = 0,12 → bf = 0,33
    assert nv.secao(n, _painel(2.0, 2.0), "x", continuas=2).bf == pytest.approx(0.33)
    # fôrma girada 90°: a nervura em x da planta é a «y» da fôrma (aqui iguais)
    assert nv.direcao_da_forma(el.NervuraLaje(FORMA, 0.05, 90.0, 0.0), "x") == "y"


def _as_mao(md_knm, b_cm, d_cm, fck=30.0):
    fcd, fyd, md = fck / 1.4 / 10, 50 / 1.15, md_knm * 100
    x = d_cm / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * b_cm * d_cm ** 2)))
    assert 0.8 * x <= 5.0                       # na capa (T falsa)
    return md / ((d_cm - 0.4 * x) * fyd)


def test_barras_lado_a_lado_ou_empilhadas():
    assert nv.cabem_lado_a_lado(2, 8.0, 0.09, 0.025)
    assert not nv.cabem_lado_a_lado(2, 10.0, 0.09, 0.025)
    emp = nv.Arranjo(2, 10.0, True)
    assert emp.d_linha(0.025) == pytest.approx(0.045)
    assert nv.Arranjo(1, 10.0).d_linha(0.025, phi_abaixo=8.0) == pytest.approx(0.025 + 0.008 + 0.005)


def test_flexao_da_nervura_e_escolha_das_barras():
    n = el.NervuraLaje(FORMA, 0.05, 0.0, 0.0)
    s = nv.secao(n, _painel(), "y")
    # Md = 10 kN·m: 2 φ8 lado a lado (1,005 cm², d = 26 − 2,5 − 0,4 = 23,1 cm) bastam e é a menor área
    arr, as_c, as_m, d = nv.escolher_arranjo(10.0, s, 30.0, 0.025)
    assert as_c == pytest.approx(_as_mao(10.0, 61, 23.1), rel=1e-3)
    assert as_c <= 1.005 and (arr.n, arr.phi, arr.empilhadas) == (2, 8.0, False) and d == pytest.approx(0.231)
    # Md = 11: 2 φ8 não bastam; 1 φ12,5 (1,227, d = 22,875) basta antes de 2 φ10 empilhadas (1,571)
    assert _as_mao(11.0, 61, 23.1) > 1.005 and _as_mao(11.0, 61, 22.875) < 1.227
    arr, as_c, as_m, d = nv.escolher_arranjo(11.0, s, 30.0, 0.025)
    assert (arr.n, arr.phi) == (1, 12.5)
    assert as_c == pytest.approx(_as_mao(11.0, 61, 22.875), rel=1e-3) and 0 < as_m < as_c
    # direção de cima: d desconta a barra de baixo (φ8)
    _arr, _c, _m, d2 = nv.escolher_arranjo(11.0, s, 30.0, 0.025, phi_abaixo=8.0)
    assert d2 == pytest.approx(0.26 - 0.025 - 0.008 - 0.00625)


def test_cortante_da_nervura():
    d = 0.22875
    rho1 = 1.227e-4 / (0.09 * d)
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1000
    esperado = 0.25 * fctd * (1.6 - d) * (1.2 + 40 * rho1) * 0.09 * d
    from estructo.lajes import trelicada as tl
    assert tl.vrd1(0.09, d, 1.227, 30.0) == pytest.approx(esperado, rel=1e-9)


# --- 5: grelha das nervuras contra a placa ortótropa ----------------------------------------------------------------
def navier_ponto(a, b, q, x, y, D, H2, termos=101):
    """(mx, my) na placa ortótropa apoiada a × b no ponto (x, y), sem Poisson (Timoshenko §30 e §86)."""
    mx = my = 0.0
    for m in range(1, termos, 2):
        for n in range(1, termos, 2):
            w = 16 * q / (math.pi ** 6 * m * n * (D * (m / a) ** 4 + H2 * (m / a) ** 2 * (n / b) ** 2
                                                  + D * (n / b) ** 4))
            sx, sy = math.sin(m * math.pi * x / a), math.sin(n * math.pi * y / b)
            mx += D * math.pi ** 2 * (m / a) ** 2 * w * sx * sy
            my += D * math.pi ** 2 * (n / b) ** 2 * w * sx * sy
    return mx, my


def _inercia_t():
    """I da nervura com a capa (faixas finas): trapézio 0,09 → 0,16 em 0,21 e capa 0,61 × 0,05."""
    faixas, n = [], 20000
    for i in range(n):
        z = (i + 0.5) * 0.21 / n
        faixas.append((0.09 + 0.07 * z / 0.21, z, 0.21 / n))
    for i in range(n):
        faixas.append((0.61, 0.21 + (i + 0.5) * 0.05 / n, 0.05 / n))
    a = sum(b * dz for b, _z, dz in faixas)
    zc = sum(b * z * dz for b, z, dz in faixas) / a
    return sum(b * dz * ((z - zc) ** 2 + dz ** 2 / 12) for b, z, dz in faixas)


def test_grelha_das_nervuras_contra_a_placa_ortotropa():
    proj, ed, cob = caso(hv=3.0, carga=10.0, peso_vigas=False)
    laje = cob.lajes[0]
    proc = vp.resolver_grelha(proj, ed, cob.id)
    proc.combinacoes = [cm.CombinacaoAnalise("q", cb.ELU, (("Permanente", 1.0),), "teste")]
    p = pn.painel(ed, cob, laje, lambda v: 0.03)
    mom = es.momentos(proc, p, 0.35)
    E, e = 1.0, 0.61
    D = E * _inercia_t() / e
    J = (0.61 * 0.05 ** 3 + 0.21 * 0.125 ** 3) / 3
    H2 = 2 * (E / 2.4) * J / (e * 100.0)
    mx, _ = navier_ponto(6.0, 5.0, 10.0, 3.0, 2.5, D, H2)
    _, my = navier_ponto(6.0, 5.0, 10.0, 2.695, 2.5, D, H2)
    fx_ = next(f for f in mom.faixas["x"] if abs(f.coord - 2.5) < 1e-3)
    fy_ = next(f for f in mom.faixas["y"] if abs(f.coord - 2.695) < 1e-3)
    assert fx_.m == pytest.approx(mx, rel=0.10)
    assert fy_.m == pytest.approx(my, rel=0.10)


# --- cadeia: processamento, posições e desenho ----------------------------------------------------------------------
@pytest.mark.usefixtures("borda_da_nervurada_em_t_antes_d2640")
def test_processamento_nervuras_e_posicoes():
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso()
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert lp.ok, lp.erro
    d = lp.nervurada
    assert d.ordem == ("y", "x")                 # o menor vão (5 m, barras em y) embaixo
    # nervuras entre as cubetas (centros a cada 61 cm) e a faixa maciça da borda em x
    assert [round(n.coord, 3) for n in d.nervuras["x"]] == [0.67, 1.28, 1.89, 2.5, 3.11, 3.72, 4.33]
    assert all(n.ok for ns in d.nervuras.values() for n in ns)
    pos = [p for p in lp.armacao.posicoes if p.face == dm.INFERIOR]
    assert all(p.por_nervura >= 1 and p.espacamento == pytest.approx(0.61) for p in pos)
    assert [p.marca for p in lp.armacao.posicoes] == list(range(1, len(lp.armacao.posicoes) + 1))
    assert pos[0].direcao == "y"
    # a de cima dobra h − 2c − φ da de baixo (21 − 0,8 → 20 cm)
    cima = next(p for p in pos if p.direcao == "x")
    assert cima.trechos[0] == 20 and pos[0].trechos[0] == 21
    # cada barra de positivo na posição de uma nervura dimensionada
    for p in pos:
        k = 1 if p.direcao == "x" else 0
        coords = {round(n.coord, 4) for n in d.nervuras[p.direcao]}
        assert all(round(f.eixo[0][k], 4) in coords for f in p.faixas)
        assert sum(f.quantidade for f in p.faixas) * p.por_nervura == p.quantidade


def test_memoria_da_nervurada():
    from estructo.lajes import memoria as me
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso()
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    itens = me.memoria_laje(lp)
    nervuras = [i for i in itens if i.papel == "nervura"]
    assert len(nervuras) == sum(len(v) for v in lp.nervurada.nervuras.values())
    texto = me.texto(itens)
    assert "VRd1" in texto and "14.6.2.2" in texto and "negativo de borda" in texto.lower()


def test_capitel_nao_retangular_fica_com_erro():
    # fatia 8 (D-502): o capitel retangular é dimensionado (tests/test_laje_nervurada_macico.py); outro polígono não
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso()
    cob.lajes[0].nervura.capiteis = [[(0.1, 0.1), (1.0, 0.1), (1.2, 1.0), (0.1, 1.0)]]
    assert "capitel" in lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id].erro


def test_continuidade_entre_nervuradas():
    from estructo.lajes import processamento as lpr
    proj, ed, cob = caso(lajes=2)
    res = lpr.processar_pavimento(proj, ed, cob.id)
    l1, l2 = (res.lajes[l.id] for l in cob.lajes)
    assert l1.ok and l2.ok
    assert l1.painel.apoios["x1"].vizinha_id == l2.laje_id
    cont = [p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE]
    assert len(cont) == 1 and cont[0].direcao == "x"
    assert not any(p.papel == dm.NEGATIVA_CONTINUIDADE for p in l2.armacao.posicoes)
    # as barras representativas das duas lajes não ficam no mesmo alinhamento (pedido de 22/11/2026 19h00)
    def ys(lp):
        return [f.eixo[0][1] for p in lp.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x"
                for f in p.faixas]
    # (19h13) a de uma nervura só fica DENTRO da nervura, levemente deslocada: distância > 1 cm e < bw/2
    bw = l2.nervurada.secoes["x"].bw
    assert all(abs(a - b) > 0.01 for a in ys(l1) for b in ys(l2))
    perto = [abs(a - b) for a in ys(l1) for b in ys(l2) if abs(a - b) < 0.10]
    assert all(d < bw / 2 for d in perto)
    # o positivo em x acaba reto na viga comum
    px = next(p for p in l1.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x")
    assert px.trechos[2] == 0 and px.trechos[0] > 0


@pytest.mark.usefixtures("borda_da_nervurada_em_t_antes_d2640")
def test_chamada_c_nerv_e_cubetas_na_planta():
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    proj, ed, cob = caso()
    docs, avisos = ld.documentos(proj, ed)
    pos = next(d for d in docs if d.aplicacao.get("face") == dm.INFERIOR)
    ferros = [o.ferro for o in pos.objetos if o.ferro is not None]
    assert ferros and all(f.por_nervura for f in ferros)
    textos = [fd.texto_chamada(f, formato=fd.FORMATO_LAJE) for f in ferros]
    assert all(" C/NERV C=" in t for t in textos)
    duas = [t for f, t in zip(ferros, textos) if f.grupos == 2]
    assert all(t.startswith("2x") for t in duas)
    assert any(o.nivel == ld.N_ENCHIMENTO for o in pos.objetos)


def test_armadura_de_mesa_em_tela_acima_de_60_cm():
    """Critério do escritório (Eng. Rodrigo, 22/11/2026): cubeta com mais de 60 cm pede armadura de mesa na capa, em
    tela soldada. A cubeta do caso tem 61 cm: leva a tela; com o limite em 65 cm, não."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.modelo import Criterio
    proj, ed, cob = caso()
    docs, _ = ld.documentos(proj, ed)
    tela = [d for d in docs if d.nome.endswith("Armadura de mesa das lajes nervuradas")]
    assert len(tela) == 1
    textos = [o.anotacao.texto for o in tela[0].objetos if o.anotacao is not None]
    assert "TELA Q61" in textos and "LAJES NERVURADAS." in textos
    proj.criterios.append(Criterio("lajes_nervurada_mesa_intereixo", 0.65, "edifício", ed.id))
    docs, _ = ld.documentos(proj, ed)
    assert not any("mesa" in d.nome for d in docs)


def test_mesa_dimensionada_a_flexao_oraculo_manual():
    """19h14 (Eng. Rodrigo): a mesa é dimensionada à flexão com a carga; adota-se a menor tela quadrada que atende.
    Oráculo manual (D-500 item 11): placa quadrada apoiada de lado l, ν = 0,2: β = 1,2 × 0,0368 = 0,04416
    (Timoshenko e Woinowsky-Krieger, Theory of Plates and Shells, 2ª ed., §30, Tabela 8: 0,0479 com ν = 0,3 = 1,3 ×
    0,0368). l = 1,10 m, hf = 5 cm, cargas 10 kN/m², fck 25, CA-60:
      pd = 1,4 × (25 × 0,05 + 10) = 15,75 kN/m²;  Md = 0,04416 × 15,75 × 1,21 = 0,8416 kN·m/m;
      d = 2,5 cm; fcd = 17 857 kN/m², fyd = 521 739 kN/m²;
      0,272·fcd·x² − 0,68·fcd·d·x + Md = 0 → 4857,1·x² − 303,57·x + 0,8416 = 0 → x = 0,002982 m (x/d = 0,12 ≤ 0,45);
      As = 0,8416 / (521 739 × (0,025 − 0,4 × 0,002982)) = 0,6775 cm²/m;
      As,mín = 0,67 × 0,0015 × 100 × 5 = 0,5025 cm²/m;
      Q61 = π·0,34²/4 / 0,15 = 0,605 < 0,6775 ≤ Q75 = π·0,38²/4 / 0,15 = 0,756 → Q75."""
    from estructo.lajes import nervurada as nv
    m = nv.dimensionar_mesa(1.10, 0.05, 10.0, 25.0)
    assert m.pd == pytest.approx(15.75)
    assert m.md == pytest.approx(0.8416, rel=1e-3)
    assert m.as_calc == pytest.approx(0.6775, rel=2e-3)
    assert m.as_min == pytest.approx(0.5025, rel=1e-6)
    assert (m.sugerida, m.tela, m.ok) == ("Q75", "Q75", True)
    # carga pequena: governa a mínima, Q61 (0,605 ≥ 0,5025)
    assert nv.dimensionar_mesa(0.61, 0.05, 3.0, 25.0).tela == "Q61"
    # tela fixada no critério que não atende: fica a do critério, com aviso e a sugerida
    f = nv.dimensionar_mesa(1.10, 0.05, 10.0, 25.0, "Q61")
    assert f.tela == "Q61" and not f.ok and f.sugerida == "Q75" and any("não atende" in a for a in f.avisos)


def test_tela_sugerida_na_memoria_e_fixada_pelo_criterio():
    """O caso (intereixo 61 cm, capa 5 cm, 3 kN/m²): governa a mínima, a sugerida é a Q61 (memória); com o critério
    fixado em Q92, a prancha leva a Q92."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import memoria as mem
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, cob = caso()
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    md = lp.nervurada.mesa_dim
    assert (md.sugerida, md.tela) == ("Q61", "Q61") and md.as_min > md.as_calc
    assert "tela sugerida (menor quadrada que atende): Q61" in mem.texto(mem.memoria_laje(lp))
    proj.criterios.append(Criterio("lajes_nervurada_tela", "Q92", "edifício", ed.id))
    docs, _ = ld.documentos(proj, ed)
    tela = [d for d in docs if "Armadura de mesa" in d.nome]
    assert len(tela) == 1
    assert "TELA Q92" in [o.anotacao.texto for o in tela[0].objetos if o.anotacao is not None]


def test_detalhar_e_emitir(tmp_path):
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, cob = caso()
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("lajes",))
    assert sorted(res.novos) == ["Cobertura - Armadura de mesa das lajes nervuradas", "Cobertura - Armadura negativa",
                                 "Cobertura - Armadura positiva"], res.resumo()
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_laje"]
    for d in docs:
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. lajes", "Armação de lajes", "A1", cob.id)
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "22/11/2026")
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]
