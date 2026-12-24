"""SE.6d: o topo do tubulão (contato do pilar, fretagem e traspasse) e as barras dele no 3D e no IFC.

Contas à mão no próprio teste. Caso do modelo (o da SE.6b2): fuste 1,00 m, base 2,00 m com 1,10 m, 6,00 m; C25 com γc 2,2 (NBR 6122, Tabela 4), fcd = 11,364 MPa."""
import math

import pytest

from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.aplicacoes import tubuloes_do_modelo as tm
from estructo.bim import exportar_ifc as xi
from estructo.bim import posicao_detalhe as pd
from estructo.colisao import colocacao as co
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from estructo.fundacoes import topo_tubulao as tt
from estructo.fundacoes.estacas.fundacalc import armadura as ar
from estructo.modelo.blocos import cobrimento_do_bloco
from estructo.pilares.contrato import EsforcoPilar
from tests.test_tubulao_interacao_se6b2 import conjunto, edificio

FCD = 25000.0 / 2.2


def _ret(b, h, x=0.0, y=0.0):
    return ((x - b / 2, y - h / 2), (x + b / 2, y - h / 2), (x + b / 2, y + h / 2), (x - b / 2, y + h / 2))


# ------------------------------------------------------------------------------------------------ contato
def test_fator_do_contato():
    """Ampliada em torno do centro até o canto tocar o círculo: k = D/diagonal, no máximo 3,3. Fora do centro, em x = 0,20 com 0,30 × 0,30 em D = 1,00: o
    canto (0,15; 0,15)·k + (0,20; 0) no raio 0,50: 0,045·k² + 0,06·k − 0,21 = 0, k = 1,5944."""
    assert tt.fator_do_contato(_ret(0.30, 0.40), 1.0) == pytest.approx(1.0 / 0.5)
    assert tt.fator_do_contato(_ret(0.20, 0.20), 1.0) == 3.3
    assert tt.fator_do_contato(_ret(0.30, 0.30, 0.20), 1.0) == pytest.approx((-0.06 + math.sqrt(0.06 ** 2 + 4 * 0.045 * 0.21)) / 0.09)
    assert tt.fator_do_contato(_ret(0.60, 0.90), 1.0) == 1.0                             # sai do fuste: sem o ganho da área


def test_tensao_de_contato():
    """N/A + 6·Mx/(b·h²) + 6·My/(h·b²), 0,30 × 0,40: 1000/0,12 + 6·20/(0,3·0,16) + 6·15/(0,4·0,09) = 8333,3 + 2500 + 2500."""
    c = tt.contato(tt.CargaDoPilar("P1", _ret(0.30, 0.40), 1000.0, 20.0, 15.0), 1.0, FCD, "ELU1")
    assert c.sigma == pytest.approx(13333.333) and c.limite == pytest.approx(2.0 * FCD) and c.atende and not c.tracionado
    assert tt.contato(tt.CargaDoPilar("P1", _ret(0.30, 0.40), 500.0, 20.0, 15.0), 1.0, FCD).tracionado               # 4166,7 < 5000
    assert not tt.contato(tt.CargaDoPilar("P1", _ret(0.30, 0.40), 2800.0), 1.0, FCD).atende                         # 23 333 > 22 727


def test_dois_pilares_nao_dividem_a_mesma_area():
    """20 × 20 em x = ±0,15: as áreas ampliadas se tocam em 0,10·k = 0,15, k = 1,5, abaixo do que cabe no fuste. O terceiro, longe, fica com o dele."""
    a, b, c = _ret(0.20, 0.20, -0.15), _ret(0.20, 0.20, 0.15), _ret(0.10, 0.10, 0.0, 0.42)
    assert tt.fatores_do_contato((a, b), 1.0) == pytest.approx((1.5, 1.5), abs=1e-4)
    assert tt.fatores_do_contato((a, b, c), 1.0)[2] == pytest.approx(tt.fator_do_contato(c, 1.0))
    topo = tt.verificar({"ELU1": [tt.CargaDoPilar("P1", a, 1120.0), tt.CargaDoPilar("P2", b, 1120.0)]}, 1.0, FCD)
    assert not topo.atende and topo.contatos[0].limite == pytest.approx(1.5 * FCD, rel=1e-4)                       # 28,0 contra 17,0 MPa


# ------------------------------------------------------------------------------------------------ fretagem
def test_tracao_da_fretagem():
    """T = 0,25·N·(1 − a/D), a = a menor largura: 0,25·2000·(1 − 0,30) = 350 kN. Dois pilares: a soma. Girado 30°, o mesmo."""
    a = tt.CargaDoPilar("P1", _ret(0.30, 0.40), 2000.0)
    b = tt.CargaDoPilar("P2", _ret(0.20, 0.20, 0.3), 400.0)
    assert tt.tracao_da_fretagem([a], 1.0) == pytest.approx(350.0)
    assert tt.tracao_da_fretagem([a, b], 1.0) == pytest.approx(350.0 + 0.25 * 400.0 * 0.8)
    c, s = math.cos(math.pi / 6), math.sin(math.pi / 6)
    assert tt.menor_largura(tuple((c * x - s * y, s * x + c * y) for x, y in _ret(0.30, 0.40))) == pytest.approx(0.30)
    ele = ((0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6))
    assert tt.menor_largura(ele) == pytest.approx(0.80 / math.sqrt(2.0))                    # a 45°: de x + y = 0 a 0,80, na ponta das abas
    topo = tt.verificar({"A": [a], "B": [b]}, 1.0, FCD)
    assert (topo.tracao, topo.combinacao) == (pytest.approx(350.0), "A") and {k.pilar for k in topo.contatos} == {"P1", "P2"}


def _gaiola(phi_t=8.0, s=20.0, comprimento=3.0):
    return ar.Armadura(n_barras=8, phi_l_mm=20.0, phi_t_mm=phi_t, s_cm=s, cobrimento_cm=4.5, comprimento_m=comprimento)


def test_estribos_do_topo():
    """D = 1,00 m, 1º estribo a 4,5 + 0,8 = 5,3 cm do topo. ø8 c/20: 5,3 a 85,3, 5 estribos, 2·5·0,50265 = 5,027 cm². 350 kN/43,478 = 8,05 cm²: ø8 pede 9 estribos (9,05) e c/12,5 dá
    ⌊94,7/12,5⌋ + 1 = 8 (8,04 < 8,05), c/10 dá 10; ø10 c/20 dá 7,85, c/15 dá 7 (11,0)."""
    a = _gaiola()
    assert tt.no_topo(a, 1.0) == 5 and tt.as_da_fretagem(a, 1.0) == pytest.approx(10 * math.pi * 0.16)
    assert tt.as_necessaria(350.0) == pytest.approx(8.05, abs=1e-6)
    assert tt.estribos(a, 1.0, 200.0, lambda _a: True) is a                                                       # 4,6 cm²: bastam os da gaiola
    nova = tt.estribos(a, 1.0, 350.0, lambda _a: True, (8.0, 10.0))
    # aço de 3,00 m: ø8, 10 c/10 + (294,7 − 90)/20 = 20,2 estribos × 0,503 = 10,2; ø10, 7 c/15 + 10,2 = 17,2 × 0,785 = 13,5
    assert (nova.phi_t_mm, nova.n_topo, nova.s_topo_cm, nova.s_cm) == (8.0, 10, 10.0, 20.0)
    assert tt.estribos(a, 1.0, 350.0, lambda x: x.phi_t_mm > 8.0, (8.0, 10.0)).phi_t_mm == 10.0
    assert tt.estribos(a, 1.0, 5000.0, lambda _a: True) is None


# ------------------------------------------------------------------------------------------------ no modelo
def test_interacao_confere_o_topo():
    """2000 kN no pilar de 40 × 40, ELU 1,4: σ = 2800/0,16 = 17,5 MPa; limite 1/(0,4·√2) = 1,768 × 11,364 = 20,09 MPa. T = 0,25·2800·0,6 = 420 kN,
    9,66 cm² nos estribos do primeiro metro. O peso próprio do pilar não entra (forças dadas)."""
    ed, t, projeto, m = conjunto({"PP": [(0.0, 2000.0)], "Variável": [(0.0, 0.0)]})
    [e] = m.tubuloes
    [c] = e.topo.contatos
    assert (c.pilar, c.sigma, c.limite) == ("P1", pytest.approx(17500.0, rel=1e-6), pytest.approx(FCD / (0.4 * math.sqrt(2.0)), rel=1e-6))
    assert e.topo.tracao == pytest.approx(420.0, rel=1e-6) and "contato" not in e.situacao
    a = m.armadura(t.id, 0)
    assert a.adotada.n_topo > 0 and tt.as_da_fretagem(a.adotada, 1.0) >= 9.66 and "no topo" in a.texto
    assert all(v.ok for v in a.verificacoes) and [v.item for v in a.verificacoes[-2:]] == [
        "Contato do pilar P1 no topo do fuste: σ máxima", "Fretagem: estribos em 100 cm do topo"]
    [doc], avisos = tm.documentos(projeto, ed, m)
    dados = doc.aplicacao["dados"]
    n1 = sum(o.ferro.quantidade for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1)
    assert avisos == [] and n1 == dados["n_estribos"] == len(dados["z_est"]) == a.resultado.n_estribos
    s = a.adotada.s_topo_cm
    assert dados["z_est"][:3] == pytest.approx([5.3, 5.3 + s, 5.3 + 2 * s]) and dados["z_est"][-1] <= 300.0
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "texto", None)]
    assert any(x.startswith(f"N1 {a.adotada.n_topo} C/") for x in textos)


def test_contato_que_nao_atende():
    """2000 kN em 30 × 30: 2800/0,09 = 31,1 MPa; limite 1/(0,3·√2)·11,364 = 26,8 MPa."""
    _ed, _t, _p, m = conjunto({"PP": [(0.0, 2000.0)], "Variável": [(0.0, 0.0)]}, lado=0.30)
    assert "contato do pilar no topo" in m.tubuloes[0].situacao


def test_tracao_na_cabeca_nao_impede_os_estribos():
    """2000 kN para baixo numa combinação e 250 para cima na outra: T = 0,25·1,0·2000·0,6 = 300 kN, 6,90 cm². O tubulão não atende por arrancar, e o fuste sai
    armado mesmo assim."""
    ed, t, projeto, m = conjunto({"PP": [(0.0, 2000.0)], "Variável": [(0.0, -2250.0)]})
    a = m.armadura(t.id, 0)
    assert m.tubuloes[0].topo.tracao == pytest.approx(300.0, rel=1e-6) and "equilíbrio da base" in m.tubuloes[0].situacao
    assert a.adotada is not None and a.adotada.n_topo > 0 and tt.as_da_fretagem(a.adotada, 1.0) >= 6.90


def test_pilar_com_parte_tracionada_sai_com_aviso():
    """500 kN com 40 kN no topo do pilar de 3 m: M = 120 kN·m > N·h/6 = 33."""
    _ed, t, _p, m = conjunto({"PP": [(40.0, 500.0)], "Variável": [(0.0, 0.0)]})
    assert any("P1" in x and "parte da seção traciona" in x for x in m.tubuloes[0].avisos)
    assert "parte da seção traciona" in next(v.calculado for v in m.armadura(t.id, 0).verificacoes if v.item.startswith("Contato"))


# ------------------------------------------------------------------------------------------------ traspasse
def _base(n, mx=0.0):
    return [EsforcoPilar("x", "L", "base", 0.0, "ELU1", N=n, Mx=mx)]


def test_traspasse_com_a_base_tracionada():
    """40 × 40 com N = 300 kN: traciona quando M > N·h/6 = 20 kN·m. ø16 em C25: ℓb,nec = (16/4)·434,78/2,885 = 602,8 mm; ℓ0t = max(α0t·ℓb,nec; 40φ), α0t do critério;
    distância livre: 50 − c − (20 − c do pilar), mais que 4φ."""
    from dataclasses import replace

    from estructo import criterios as cr
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    ed, t, _p = edificio(modelo=0, fck=25.0)
    p = ed.pilares[0]
    leve, forte = ([replace(e, pilar=p.id) for e in _base(300.0, mx)] for mx in (19.9, 20.1))
    assert not pm.base_tracionada(ed, p, leve) and pm.base_tracionada(ed, p, forte) and not pm.base_tracionada(ed, p, None)
    assert pm.arranque_do_pilar(ed, p, 25.0, 16.0, esforcos=leve) == pm.arranque_do_pilar(ed, p, 25.0, 16.0)
    fbd = 2.25 * 0.7 * 0.3 * 25.0 ** (2 / 3) / 1.4
    a0t, c = float(cr.POR_CHAVE["pilares_tirante_alfa_0t"].padrao), cobrimento_do_bloco(ed, t)
    l0t = max(a0t * 4.0 * 500.0 / 1.15 / fbd / 1000.0, 0.64)
    livre = 0.50 - c - (0.20 - cobrimento_do_pilar(ed, p))
    pede = c + math.ceil(l0t * 20 - 1e-6) / 20 + livre
    emb, gancho, na_fundacao, pend = pm.arranque_do_pilar(ed, p, 25.0, 16.0, esforcos=forte)
    assert (gancho, na_fundacao, pend) == (0, True, []) and emb == pytest.approx(math.ceil(pede * 20 - 1e-6) / 20) and emb > 0.65
    t.comprimento = 1.30
    emb, *_r, [aviso] = pm.arranque_do_pilar(ed, p, 25.0, 16.0, esforcos=forte)
    assert emb == pytest.approx(1.30 - c) and "ancoragem não verificada" in aviso


# ------------------------------------------------------------------------------------------------ ferros em 3D e IFC
@pytest.fixture(scope="module")
def detalhado():
    ed, t, projeto, m = conjunto({"PP": [(0.0, 2000.0)], "Variável": [(0.0, 0.0)]}, desnivel_topo=0.30, angulo=0.4)
    t.origem = (3.0, -2.0)
    [doc], _avisos = tm.documentos(projeto, ed, m)
    return ed, t, m.armadura(t.id, 0).adotada, doc


def test_gaiola_no_3d(detalhado):
    """z = 0 no topo do fuste. Longitudinais de −0,045 a −3,00 m; estribos a partir de −0,053 (um φt abaixo da ponta das barras), no raio 50 − 4,5 − φt/2; nada acima do topo; base alargada
    na vista, com o volume do sólido (6,126106 m³) menos o do fuste dentro dela."""
    _ed, _t, a, doc = detalhado
    c = co.do_documento(doc)
    n2 = [b for b in c.barras if b.marca == 2]
    assert len(n2) == a.n_barras and all((b.pontos[0][2], b.pontos[-1][2]) == pytest.approx((-0.045, -3.0)) for b in n2)
    n1 = sorted((b for b in c.barras if b.marca == 1), key=lambda b: -b.pontos[0][2])
    z = [-b.pontos[0][2] for b in n1]
    s = a.s_topo_cm / 100.0
    assert z[:a.n_topo] == pytest.approx([0.053 + k * s for k in range(a.n_topo)]) and z[a.n_topo] - z[a.n_topo - 1] == pytest.approx(a.s_cm / 100.0)
    (x0, y0, _), (x1, y1, _) = n1[0].pontos[:2]
    assert math.hypot((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx(0.455 - a.phi_t_mm / 2000.0)
    [fuste] = [h for h in c.hospedeiros if isinstance(h, hp.Prisma)]
    [base] = [h for h in c.hospedeiros if isinstance(h, hp.MalhaDeVista)]
    assert fuste.origem[2] == pytest.approx(-6.0) and fuste.comprimento == pytest.approx(6.0) and c.origem == "tubulão"
    from estructo.modelo.muros import volume_da_malha
    exato = 6.126106 - math.pi / 4.0 * 4.90                                                   # o fuste acima da base tem 6,00 − 1,10
    poligono = 48 / (2 * math.pi) * math.sin(2 * math.pi / 48)
    assert volume_da_malha(base.vertices, base.triangulos) == pytest.approx(exato * poligono, rel=1e-6)
    assert [o for o in oc.verificar(c.barras, hp.prismas(c.hospedeiros), c.contatos) if o.severidade != "leve"] == []


def test_barras_no_ifc(detalhado):
    """No lugar do modelo: eixo em (3,00; −2,00), topo em 0,00 − 0,30."""
    ed, t, a, doc = detalhado
    [p] = pd.posicao_analitica(ed, doc)["elementos"]
    assert (p["id"], p["x"], p["y"], p["z"]) == (t.id, 3.0, -2.0, pytest.approx(-0.30))
    from estructo.geometria import solidos as so
    ed.documentos.append(doc)
    try:
        barras, avisos = xi.barras_do_edificio(ed, so.solidos_do_tubulao(ed, t, ed.pavimentos[0].id), {t.id: "T1"})
    finally:
        ed.documentos.remove(doc)
    assert avisos == [] and {b.elemento_id for b in barras} == {t.id}
    cota = ed.pavimentos[0].cota
    pts = [q for b in barras for q in b.pontos]
    assert max(q[2] for q in pts) == pytest.approx(cota - 0.345) and min(q[2] for b in barras for q in b.pontos if b.posicao == "N2") == pytest.approx(cota - 3.30)
    assert max(math.dist(q[:2], (3.0, -2.0)) for q in pts) < 0.50 and len(barras) == len(co.do_documento(doc).barras)


def test_tubuloes_iguais_no_ifc():
    """Detalhe «T1=T2»: a gaiola em cada um dos dois."""
    from tests.test_tubuloes_prancha_se6c import _outro
    ed, _t, projeto = edificio(modelo=0, tensao_admissivel=300.0)
    _outro(ed, "T2", 5.0, comprimento=7.0)
    [doc], _avisos = tm.documentos(projeto, ed)
    assert [(p["x"], p["z"]) for p in pd.posicao_analitica(ed, doc)["elementos"]] == [(0.0, 0.0), (5.0, 0.0)]
