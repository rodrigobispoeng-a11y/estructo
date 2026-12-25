"""MET.20f: pilar treliçado inteiro, com a flambagem do conjunto (D-3144) e o vento direto nele (D-3145).

Oráculos: o exemplo do pilar treliçado de *Single-Storey Steel Buildings, Part 6* (Steel Buildings in Europe: ArcelorMittal, Peiner Träger e
Corus; apêndice A), a flambagem linear de um pórtico plano montado barra a barra aqui no teste e a estática à mão.
"""
import math

import numpy as np
import pytest

from estructo import mapa_aproveitamento
from estructo import resultados_grupos as rgp
from estructo.aco import pilar_trelicado as pt
from estructo.aco import troca_perfis
from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento_paredes as vpa
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pre_moldado as pm
from estructo.modelo.barras_metalicas import BarraMetalica
from tests.test_vento_cobertura_met21c2 import B, H, carregado
from tests.test_vento_local_met21e import _q, galpao

E = 2.0e8                                    # kN/m²


# --- fórmulas -------------------------------------------------------------------------------------------------------
def test_exemplo_publicado_do_pilar_trelicado():
    """Banzos HE 220 A (64,3 cm²) a 80 cm, painel de 1,25 m, diagonais L 90 × 9 (15,52 cm²) e montantes L 80 × 8 (12,27 cm²) nas duas faces,
    L = 10 m, N = 900 kN e M = 450 kN·m. O exemplo usa E = 210 GPa; a norma brasileira, 200."""
    e = 210 / 200
    ief = pt.inercia_efetiva(64.3e-4, 0.8)
    assert ief * 1e8 == pytest.approx(205_800, rel=1e-3)
    sv = pt.rigidez_com_diagonais(15.52e-4, 1.25, 0.8, 2, 12.27e-4)
    # o exemplo arredonda a diagonal para 1,48 m; com ela o número dele sai exato, e a função usa a hipotenusa, 1,484 m
    assert sv * e * (math.hypot(1.25, 0.8) / 1.48) ** 3 == pytest.approx(134_100, rel=2e-3)
    t = pt.Trecho(0, 0.0, 10.0, 10.0, math.pi ** 2 * E * e * ief / 100, sv * e)
    assert t.ne == pytest.approx(42_650, rel=1e-3)
    curva, mais = t.segunda_ordem(900.0, 450.0)
    assert 450 + curva + mais == pytest.approx(481.4, rel=1e-3)
    assert 900 / 2 + (450 + curva + mais) / 0.8 == pytest.approx(1052, rel=1e-3)


def _critica_do_portico(L, h0, paineis, banzo, alma, travessas):
    """Menor força crítica (kN) do pilar plano biarticulado: rigidez elástica e geométrica de barras de pórtico (Przemieniecki, Theory of Matrix
    Structural Analysis, 15.2), com o N repartido por igual nos dois banzos. `banzo` e `alma`: (A, I); a diagonal leva só axial. O banzo é contínuo nos nós, como na obra."""
    from scipy.linalg import eigh
    a, partes = L / paineis, 4 if travessas else 1               # o banzo do quadro dobra entre as travessas: quatro barras por painel
    n = paineis * partes + 1
    nos = [(x, k * a / partes) for x in (0.0, h0) for k in range(n)]
    k0, kg = np.zeros((3 * len(nos),) * 2), np.zeros((3 * len(nos),) * 2)

    def barra(i, j, area, inercia, n_unitario=0.0):
        (x0, y0), (x1, y1) = nos[i], nos[j]
        c = math.hypot(x1 - x0, y1 - y0)
        cs, sn = (x1 - x0) / c, (y1 - y0) / c
        ea, ei = E * area / c, E * inercia
        k = np.zeros((6, 6))
        k[np.ix_((0, 3), (0, 3))] = ea * np.array([[1, -1], [-1, 1]])
        f = np.array([[12, 6 * c, -12, 6 * c], [6 * c, 4 * c * c, -6 * c, 2 * c * c], [-12, -6 * c, 12, -6 * c], [6 * c, 2 * c * c, -6 * c, 4 * c * c]])
        k[np.ix_((1, 2, 4, 5), (1, 2, 4, 5))] = ei / c ** 3 * f
        g = np.zeros((6, 6))
        g[np.ix_((1, 2, 4, 5), (1, 2, 4, 5))] = n_unitario / (30 * c) * np.array(
            [[36, 3 * c, -36, 3 * c], [3 * c, 4 * c * c, -3 * c, -c * c], [-36, -3 * c, 36, -3 * c], [3 * c, -c * c, -3 * c, 4 * c * c]])
        r = np.zeros((6, 6))
        for b in (0, 3):
            r[b:b + 3, b:b + 3] = [[cs, sn, 0], [-sn, cs, 0], [0, 0, 1]]
        gl = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        k0[np.ix_(gl, gl)] += r.T @ k @ r
        kg[np.ix_(gl, gl)] += r.T @ g @ r
    for lado in (0, n):
        for k in range(n - 1):
            barra(lado + k, lado + k + 1, *banzo, 0.5)
    for k in range(paineis + 1):
        if travessas or k in (0, paineis):                       # as da ponta fecham o treliçado
            barra(k * partes, n + k * partes, *(alma if travessas else (1.0, 0.0)))
        if not travessas and k < paineis:
            barra(*((k, n + k + 1) if k % 2 == 0 else (n + k, k + 1)), alma[0], 0.0)
    presos = [0, 3 * n, 3 * (n - 1), 3 * (2 * n - 1), 1]          # x embaixo e em cima nos dois banzos; y num ponto, para o giro ficar livre
    # as duas pontas giram: o pé do segundo banzo desce o que o primeiro sobe
    livres = [i for i in range(len(k0)) if i not in presos and i != 3 * n + 1]
    t = np.zeros((len(k0), len(livres) + 1))
    for c, i in enumerate(livres):
        t[i, c] = 1.0
    t[1, -1], t[3 * n + 1, -1] = 1.0, -1.0
    vals = eigh(t.T @ kg @ t, t.T @ k0 @ t, eigvals_only=True)
    return 1.0 / vals.max()


@pytest.mark.parametrize("diagonal", [15.52e-4, 1.5e-4])
def test_forca_critica_com_diagonais_contra_o_portico(diagonal):
    """A segunda diagonal é fina de propósito: a alma tira mais de um quarto da força crítica."""
    s = secao("W 150 × 22,5")
    L, h0, n = 8.0, 0.6, 16
    ne = math.pi ** 2 * E * pt.inercia_efetiva(s.area, h0) / L ** 2
    t = pt.Trecho(0, 0.0, L, L, ne, pt.rigidez_com_diagonais(diagonal, L / n, h0))
    if diagonal < 2e-4:
        assert t.ncr < 0.75 * ne
    exata = _critica_do_portico(L, h0, n, (s.area, s.iy), (diagonal, 0.0), False)
    assert 0.96 * exata < t.ncr < exata                          # a fórmula despreza a flexão do próprio banzo: fica pouco abaixo


def test_forca_critica_so_com_travessas_contra_o_portico():
    """A fórmula espalha as travessas pelo comprimento: fica abaixo do quadro barra a barra e chega nele quando os painéis são muitos."""
    s = secao("W 150 × 22,5")
    L, h0, ib = 16.0, 0.5, 400e-8
    erros = []
    for n in (10, 20, 40):
        ief = pt.inercia_efetiva(s.area, h0, s.iy, L)
        t = pt.Trecho(0, 0.0, L, L, math.pi ** 2 * E * ief / L ** 2, pt.rigidez_com_travessas(s.iy, ib, L / n, h0))
        erros.append(1 - t.ncr / _critica_do_portico(L, h0, n, (s.area, s.iy), (30e-4, ib), True))
        if n == 10:
            assert t.ncr < 0.7 * t.ne                            # a alma pesa: não é uma comparação de duas colunas cheias
    assert erros[0] > erros[1] > erros[2] > 0
    assert erros[1] < 0.02 and erros[2] < 0.01


# --- no edifício ----------------------------------------------------------------------------------------------------
def _mastro(altura=8.0, carga=100.0, **valores):
    """Um pilar treliçado sozinho com uma viga de 1 m no topo dele, do centro para os dois banzos, carregada."""
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", altura, altura, "Cobertura")
    e = Edificio(nome="Mastro", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    p = Projeto(obra=Obra("Mastro", autores=["A"]))
    adicionar_edificio(p, e)
    macro = cj.ConjuntoMetalico("PT1", cj.PILAR, [(0.0, 0.0, 0.0), (0.0, 0.0, altura)], parametros=valores)
    cm.aplicar(e, cj.lancar(e, macro))
    e.barras_metalicas.append(BarraMetalica("B1", inicio=(-0.3, 0.0, altura), fim=(0.3, 0.0, altura), perfil="W 200 × 15,0",
                                            carga_permanente=carga / 0.6))
    p.criterios.append(Criterio("analise_acoes_horizontais", 0.0, "edifício", e.id))
    return p, e


def _resultado(p, e):
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    return v, v.resultado()


def test_conjunto_do_edificio_a_mao():
    """Topo livre: KL = 2,1·8 m. Sem momento no pórtico, o banzo leva N/2 e o momento da curvatura inicial."""
    p, e = _mastro()
    v, r = _resultado(p, e)
    q = next(x for x in r.perfis if x.tipo == ve.PILAR_TRELICADO)
    s, d = secao("W 150 × 22,5"), secao('L 2" × 3/16"')
    a = 8.0 / 14                                                 # painel de até 60 cm
    kl = 2.1 * 8.0
    ne = math.pi ** 2 * E * 0.5 * 0.6 ** 2 * s.area / kl ** 2
    sv = E * d.area * a * 0.36 / math.hypot(a, 0.6) ** 3
    ncr = 1 / (1 / ne + 1 / sv)
    por = {x.nome: x for x in q.verificacoes}
    n = por["Compressão do conjunto"].solicitante
    peso = sum(secao(b.perfil).area * math.dist(b.inicio, b.fim) for b in e.barras_metalicas) * 78.5
    assert n == pytest.approx(1.5 * 100 + 1.25 * peso, rel=5e-3)  # NBR 8800, Tabela 1: demais permanentes e perfis laminados
    assert q.nome == "PT1" and q.perfil == "2 × W 150 × 22,5" and q.flambagem[0] == pytest.approx(kl)
    lam0 = math.sqrt(2 * s.area * 345e3 / ncr)
    chi = 0.658 ** (lam0 ** 2) if lam0 <= 1.5 else 0.877 / lam0 ** 2
    assert por["Compressão do conjunto"].resistente == pytest.approx(chi * 2 * s.area * 345e3 / 1.1, rel=2e-3)
    m = n * kl / 500 / (1 - n / ncr)
    assert por["Banzo mais comprimido"].solicitante == pytest.approx(n / 2 + m / 0.6, rel=0.01)    # o zigue-zague não é simétrico: M do pórtico quase nulo
    # o que o conjunto acrescenta chega às barras: axial no banzo e cortante π·M/L nas diagonais
    onde = {x.rotulo: k for k, x in enumerate(v.pecas)}
    banzo = v._esforcos(onde["PT1-BZ1"])[..., 0]
    assert -banzo.min() == pytest.approx(n / 2 + m / 0.6, rel=0.01)      # as diagonais levam parte de N
    diagonal = v._esforcos(onde["PT1-D7"])[..., 0]
    assert np.ptp(diagonal, axis=0).max() >= 2 * math.pi * m / kl * math.hypot(a, 0.6) / 0.6 * 0.99
    assert not any("treliçado" in a for a in r.avisos)


def test_travado_no_topo_quatro_banzos_e_so_travessas():
    p, e = _mastro(banzos="4", trelicado=cj.TRAVESSAS)
    v, r = _resultado(p, e)
    q = next(x for x in r.perfis if x.tipo == ve.PILAR_TRELICADO)
    c, *_ = v.conjuntos[0]
    assert len(c.trechos) == 2 and {t.eixo for t in c.trechos} == {0, 1} and c.lados == 2
    s, t = secao("W 150 × 22,5"), secao("U 100 × 40 × 3,00")
    # largura de 60 cm: dois banzos por lado e duas faces de travessas; a alma do banzo fica de frente para a face, então ele dobra pelo eixo fraco
    esperado = 24 * E * 2 * s.iy / ((8 / 14) ** 2 * (1 + 2 * 2 * s.iy * 0.6 / (2 * t.ix * 8 / 14)))
    assert c.trechos[0].sv == pytest.approx(min(esperado, 2 * math.pi ** 2 * E * 2 * s.iy / (8 / 14) ** 2))
    assert q.verificado and {x.nome for x in q.verificacoes} == {"Compressão do conjunto", "Banzo mais comprimido", "Esbeltez"}


def test_carga_acima_da_critica_nao_passa():
    p, e = _mastro(carga=2500.0)
    _v, r = _resultado(p, e)
    q = next(x for x in r.perfis if x.tipo == ve.PILAR_TRELICADO)
    assert not q.ok and math.isinf(q.aproveitamento)
    # o mapa de cores marca os dois banzos, e a troca de perfis avisa quando o pilar inteiro deixa de atender
    mapa = mapa_aproveitamento.Mapa()
    mapa_aproveitamento._perfis_de_aco(mapa, r)
    assert all(mapa.elementos[b.id].situacao == rgp.NAO_ATENDE for b in e.barras_metalicas if b.nome.startswith("PT1-BZ"))
    _p, leve = _mastro()
    antes = _resultado(_p, leve)[1]
    assert "PT1" in troca_perfis._deixam_de_atender(antes, r, {q.elemento_id})[0]


def test_a_viga_contraventada_encurta_o_pilar():
    """Uma escora a meia altura na direção da largura, presa a outra base por uma diagonal, corta o comprimento de flambagem."""
    p, e = _mastro()
    z = 8.0 / 14 * 7
    e.barras_metalicas += [BarraMetalica("B2", inicio=(0.3, 0.0, z), fim=(4.0, 0.0, z), perfil="TQ 80 × 3,00", articulada_inicio=True),
                           BarraMetalica("B3", inicio=(4.0, 0.0, 0.0), fim=(4.0, 0.0, z), perfil="W 150 × 22,5"),
                           BarraMetalica("B4", inicio=(4.0, 0.0, z), fim=(0.3, 0.0, 0.0), perfil="TQ 80 × 3,00", funcao="Contraventamento",
                                         articulada_inicio=True, articulada_fim=True)]
    v, _r = _resultado(p, e)
    trechos = v.conjuntos[0][0].trechos
    assert [(t.x0, pytest.approx(t.x1)) for t in trechos] == [(0.0, z), (pytest.approx(z), 8.0)]
    assert trechos[0].kl == pytest.approx(z) and trechos[1].kl == pytest.approx(2.1 * (8 - z))


def test_banzo_apagado_a_mao_vira_aviso():
    p, e = _mastro()
    i = next(b.id for b in e.barras_metalicas if b.nome == "PT1-BZ2")
    b = next(b for b in e.barras_metalicas if b.id == i)
    b.inicio = (0.9, 0.0, 0.0)
    v, r = _resultado(p, e)
    assert not v.conjuntos and any("PT1" in a and "à mão" in a for a in r.avisos)


# --- vento direto -----------------------------------------------------------------------------------------------------
def _galpao_trelicado():
    """O galpão de 10 × 20 × 5 m do teste da parede com os dez pilares treliçados, 60 cm na direção do vão, com o banzo de fora no lugar do pilar."""
    p, e = galpao()
    e.pilares.clear()
    for k, (y, u) in enumerate(((0.0, 1.0), (B, -1.0)), 1):
        macro = cj.ConjuntoMetalico(f"PT{k}", cj.PILAR, [(0.0, y, 0.0), (0.0, y, H)], u=(0.0, u, 0.0), normal=(1.0, 0.0, 0.0),
                                    parametros={"linha": cj.BANZO_1, "quantidade": 5, "espacamento": 5.0})
        cm.aplicar(e, cj.lancar(e, macro))
    e.vento.paredes = True
    return p, e


def test_vento_nos_pilares_trelicados_e_o_mesmo_dos_de_um_perfil():
    """A pressão da parede vai ao banzo de fora, (Ce − cpi)·q·5 m por metro, e o total na base é o do arrasto, com ou sem as paredes."""
    p, e = _galpao_trelicado()
    s, avisos = carregado(p, e)
    assert not any("sem pilar" in a or "VENTO-PISO" in a or "VENTO-BASE" in a for a in avisos)
    banzo = {b.id: b for b in e.barras_metalicas}
    q, caso = _q(e), "Vento 90° cpi +0,20"
    (f,) = vpa.paredes(e)[0]
    assert (f.a, f.b) == pytest.approx((20.0, 10.0), abs=0.4)
    por = {}
    for c in s.cargas:
        if c.caso == caso and c.origem[0].motivo == dp.VENTO_NA_PAREDE:
            b = banzo[c.origem[0].elemento_id]
            por.setdefault((round(b.inicio[0], 3), round(b.inicio[1], 3)), set()).add(tuple(round(v, 6) for v in c.q[:2]))
    assert {y for x, y in por if 0 < x < 20} == {0.0, B}         # o banzo de dentro não encosta na parede
    for x in (5.0, 10.0, 15.0):
        assert [v[1] for v in por[(x, 0.0)]] == pytest.approx([(0.7 - 0.2) * q * 5.0], rel=1e-5)
    e.vento.paredes = False
    sem, _ = carregado(p, e)
    from estructo.analitico.solver import snapshot as ss
    total = {}
    for nome, snap in (("com", s), ("sem", sem)):
        r = ss.resolver_snapshot(snap, next(c.id for c in snap.casos if c.id.startswith("Vento 90°")))
        total[nome] = sum(np.array(v[:3]) for v in r.reacoes.values())
    cota = [i.cota for i in e.instancias()]
    assert cota[-1] == H and total["com"][:2] == pytest.approx(total["sem"][:2], abs=1e-6)
    from estructo.cargas import arrasto
    d = arrasto.dimensoes(e, math.pi / 2)
    assert (d.l1, d.l2) == pytest.approx((20.0, 10.0), abs=0.4) and abs(total["com"][1]) > 1.0


def test_so_os_banzos_de_fora_dividem_a_carga_da_empena():
    """Na empena a largura do pilar fica ao longo da parede: os dois banzos levam metade cada um."""
    p, e = _galpao_trelicado()
    s, _ = carregado(p, e)
    banzo = {b.id: b for b in e.barras_metalicas}
    canto = {}
    for c in s.cargas:
        if c.caso == "Vento 90° cpi +0,20" and c.origem[0].motivo == dp.VENTO_NA_PAREDE:
            b = banzo[c.origem[0].elemento_id]
            if b.inicio[0] == 0.0 and b.inicio[1] < 1.0:
                canto.setdefault(round(b.inicio[1], 3), set()).add(round(c.q[0], 6))
    assert canto[0.0] == canto[0.6] and len(canto[0.0]) == 1
    (f,) = vpa.paredes(e)[0]
    meia, k = f.b / 2, (f.a / f.b - 1.5) / 0.5
    assert 2 * canto[0.6].pop() == pytest.approx((-0.8 - 0.1 * k - 0.2) * _q(e) * meia, rel=1e-5)
