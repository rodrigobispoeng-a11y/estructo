"""AS.4q: a chapa de nó presa no banzo curvo (D-3738). A tesoura é a da AS.4o, de 12 m de vão e 1,50 m de flecha: R = (6² + 1,5²)/(2·1,5) = 12,75 m,
com o centro 12,75 m abaixo do meio do arco. A distância ao centro diz onde está cada ponto: a face do banzo é outro círculo, a meia altura do perfil do
eixo. As contas são feitas aqui, sem passar pelo programa."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import nos_tipicos as nt
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from tests.test_macros_de_ligacao_met28 import chapa, fazer
from tests.test_macros_metalicas_met20d import VAO, H, _das, _galpao, _tesoura

R, ALTURA, TUBO, PERFIL_I, L2 = 12.75, 0.5, "TC 114,30 × 6,30", "W 150 × 22,5", 'L 2" × 1/4"'
Z0 = H + ALTURA + 1.5 - R
MEIA = {TUBO: 0.11430 / 2, PERFIL_I: 0.152 / 2}                 # m, do eixo à face
FOLGA, FRESTA = 0.015, 0.001                                  # m, a folga entre as peças do painel e o vão que a borda reta deixa


def tesoura(superior: str = TUBO, inferior: str = cj.RETO, **valores):
    p, e = _galpao()
    c = _tesoura(e, **{"contorno": cj.ARCO_CURVO, "quantidade": 1, "superior_curvo": superior, "inferior": inferior, "montante": L2, "diagonal": L2, **valores})
    g = SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), c=c)
    g.b = _das(e, c)
    return g


def no(g, banzo: str, x: float) -> list:
    """O banzo e as barras que chegam a ele na posição `x` do vão."""
    b = g.b[banzo]
    z = Z0 + math.sqrt(R * R - (x - VAO / 2) ** 2) + b.inicio[2] - (H + ALTURA)
    return [b, *(o for k, o in g.b.items() if k[0] in "MD" and min(math.dist(q, (x, 0.0, z)) for q in (o.inicio, o.fim)) < 0.002)]


def do_centro(p, banzo: str = "BS1") -> float:
    return math.hypot(p[0] - VAO / 2, p[2] - (Z0 - (ALTURA if banzo == "BI1" else 0.0)))


def contorno3d(c) -> np.ndarray:
    return np.array([c.ponto(a, b, 0.0) for a, b in c.contorno])


def ao_longo(p, n: int = 40) -> np.ndarray:
    """Pontos em cada lado do polígono."""
    return np.vstack([a + np.linspace(0, 1, n)[:, None] * (b - a) for a, b in zip(p, np.roll(p, -1, 0))])


def comeco_da_barra(g, b, banzo: str) -> list[float]:
    """m, a distância ao centro de cada vértice da ponta cortada."""
    s, = solidos_do_elemento(g.e, b.id)
    v = np.array(s.vertices)
    d = np.array([do_centro(p, banzo) for p in v])
    eixo = np.array(b.fim) - np.array(b.inicio)
    t = (v - np.array(b.inicio)) @ eixo / (eixo @ eixo)
    perto = t < 0.5 if do_centro(b.inicio, banzo) == pytest.approx(R, abs=1e-3) else t > 0.5
    return list(d[perto])


# --- a chapa no arco ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("superior", (TUBO, PERFIL_I))
@pytest.mark.parametrize("x", (1.5, 6.0, 9.0))
def test_a_borda_acompanha_a_face_de_dentro_do_arco(superior, x):
    g = tesoura(superior)
    m, = fazer(g, lgm.NO, *no(g, "BS1", x))
    assert m.pecas[0] == g.b["BS1"].id and not m.problema
    p = contorno3d(chapa(g, m, "CH"))
    face = R - MEIA[superior]
    d = np.array([do_centro(q) for q in p])
    assert np.all(np.abs(p[:, 1]) < 1e-9)                       # no plano da tesoura
    assert d.max() <= face + 1e-5                               # nada entra no banzo
    na_face = p[d > face - 1e-4]
    assert len(na_face) >= 2
    borda = np.array([do_centro(q) for q in ao_longo(na_face[np.argsort(na_face[:, 0])])[: 40 * (len(na_face) - 1)]])
    assert borda.min() > face - FRESTA - 1e-5                   # e a fresta não passa de 1 mm
    assert not cs.sem_contato(g.e)


@pytest.mark.parametrize("superior", (TUBO, PERFIL_I))
def test_as_barras_param_a_folga_da_face_curva(superior):
    g = tesoura(superior)
    pecas = no(g, "BS1", 3.0)
    fazer(g, lgm.NO, *pecas)
    for b in pecas[1:]:
        fica = max(comeco_da_barra(g, b, "BS1"))
        assert fica <= R - MEIA[superior] - FOLGA + 1e-5


def test_uma_barra_so_encosta_na_folga_exata():
    """O recuo sozinho, antes do arredondamento de 5 mm: o canto da barra fica a 15 mm da face, e 5 mm a menos já não ficaria."""
    g = tesoura()
    banzo, *barras = no(g, "BS1", 6.0)
    m, = fazer(g, lgm.NO, banzo, *barras)
    b, = barras                                                 # no meio do vão só chega o montante
    fica = max(comeco_da_barra(g, b, "BS1"))
    assert R - MEIA[TUBO] - FOLGA - 0.005 < fica <= R - MEIA[TUBO] - FOLGA + 1e-6 and not m.problema


def test_do_lado_de_fora_a_borda_e_tangente():
    """O banzo inferior no mesmo arco recebe as barras por cima, do lado de fora da curva."""
    g = tesoura(PERFIL_I, cj.PARALELO, inferior_do_curvo=PERFIL_I)
    pecas = no(g, "BI1", 6.0)
    assert len(pecas) == 4                                      # o montante e as duas diagonais
    m, = fazer(g, lgm.NO, *pecas)
    face = R + MEIA[PERFIL_I]
    p = contorno3d(chapa(g, m, "CH"))
    d = np.array([do_centro(q, "BI1") for q in ao_longo(p)])
    assert m.pecas[0] == g.b["BI1"].id and d.min() >= face - 1e-5
    junto = p[[do_centro(q, "BI1") < face + FRESTA + 1e-5 for q in p]]
    assert len(junto) >= 2 and np.ptp(junto[:, 0]) > 0.100
    assert min(d) < face + 2e-4 and not cs.sem_contato(g.e)
    for b in pecas[1:]:
        s, = solidos_do_elemento(g.e, b.id)
        assert min(do_centro(q, "BI1") for q in s.vertices) >= face + FOLGA - 1e-5


@pytest.mark.parametrize("raio", (2.0, 4.0, 12.75))
def test_quantos_cortes_retos_a_borda_tem(raio):
    """A corda de comprimento c se afasta c²/8r da face: com 1 mm, c = √(8·r·1 mm). A chapa retangular de 400 mm encosta no arco em quase 400 mm."""
    p, e = _galpao()
    flecha = raio - math.sqrt(raio * raio - 1.0)
    arco = bm.BarraMetalica("A1", inicio=(3.0, 0.0, 9.0), fim=(5.0, 0.0, 9.0), perfil=TUBO, funcao="Banzo", flecha=flecha)
    m1 = bm.BarraMetalica("M1", inicio=(4.0, 0.0, 9.0 + flecha), fim=(4.0, 0.0, 7.0), perfil=L2, funcao="Montante")
    e.barras_metalicas += [arco, m1]
    g = SimpleNamespace(projeto=p, e=e, h=cm.Historico(p))
    m, = fazer(g, lgm.NO, arco, m1, forma=lgm.RETANGULAR, largura=400.0)
    pontos = contorno3d(chapa(g, m, "CH"))
    r = raio - MEIA[TUBO]
    d = np.hypot(pontos[:, 0] - 4.0, pontos[:, 2] - (9.0 + flecha - raio))
    na_face = pontos[np.abs(d - r) < 3e-4]
    corda = 2 * math.sqrt(2 * r * 0.001 - 1e-6)
    assert np.ptp(na_face[:, 0]) == pytest.approx(0.400, abs=1e-3)
    assert len(na_face) - 1 == math.ceil(2 * math.asin(0.2 / r) / (2 * math.asin(corda / 2 / r)))


def test_o_banzo_que_muda_de_flecha_leva_a_chapa():
    g = tesoura()
    m, = fazer(g, lgm.NO, *no(g, "BS1", 6.0))
    antes = contorno3d(chapa(g, m, "CH"))[:, 2].max()
    g.h.desfazer()
    assert not g.e.chapas_metalicas and not g.e.ligacoes_metalicas
    g.h.refazer()
    assert contorno3d(chapa(g, m, "CH"))[:, 2].max() == pytest.approx(antes)


# --- o que não se faz ---------------------------------------------------------------------------------------------------
def test_fora_do_plano_da_curva_se_recusa():
    g = tesoura()
    banzo = g.b["BS1"]
    alto = max(q[2] for k, o in g.b.items() if k[0] == "M" for q in (o.inicio, o.fim))
    d = bm.BarraMetalica("CT1", inicio=(6.0, 0.0, alto), fim=(8.0, 5.0, alto), perfil=L2, funcao="Contraventamento")
    g.e.barras_metalicas.append(d)
    with pytest.raises(gl.LigacaoInvalida, match="plano da curva"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[banzo.id, d.id]))


def test_a_ponta_do_perfil_curvo_nao_entra_como_barra():
    g = tesoura()
    with pytest.raises(gl.LigacaoInvalida, match="ele a recebe"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.b["M1"].id, g.b["BS1"].id]))


def test_a_chapa_que_passa_da_ponta_do_arco():
    g = tesoura()
    with pytest.raises(gl.LigacaoInvalida, match="passa da ponta"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[o.id for o in no(g, "BS1", 0.0)], parametros={"forma": lgm.ENVOLVE}))


# --- fabricação, contato e ligações do projeto ----------------------------------------------------------------------------
def test_as_chapas_saem_na_prancha_da_tesoura_e_as_espelhadas_sao_a_mesma_peca():
    g = tesoura(PERFIL_I)
    for x in (3.0, 4.5, 7.5, 9.0):
        fazer(g, lgm.NO, *no(g, "BS1", x))
    f = fb.fabricacao(g.e)
    t, = f.trelicas
    do_modelo = [c.dono for c in t.peca.chapas if not c.dono.startswith(nt.DO_NO)]             # as outras são as típicas, dos nós sem ligação (MET.22b)
    assert set(do_modelo) == {c.id for c in g.e.chapas_metalicas} and len(do_modelo) == 4
    formas = [f.formas_do_modelo[g.e.ligacoes_metalicas[k].criadas["CH"]] for k in range(4)]
    assert formas[0] == formas[3] != formas[1] == formas[2]     # os nós a 3 m do meio são um o espelho do outro, e os a 1,50 m também
    # o banzo segue com o desenvolvimento; o montante de 3 m perde a meia altura do banzo e a folga na ponta de cima
    assert t.peca.comprimento_da(g.b["BS1"]) == pytest.approx(2 * R * math.asin(6.0 / R))
    m = no(g, "BS1", 3.0)[1:]
    assert all(t.peca.comprimento_da(o) < o.comprimento - 0.09 for o in m)


def test_os_trechos_retos_para_medir_ficam_a_um_milimetro_do_arco():
    g = tesoura()
    qs = pa.prismas(g.e, {g.b["BS1"].id})
    meios = [q.origem + (q.s0 + q.s1) / 2 * q.R[:, 0] for q in qs]
    assert all(R - 0.001 - 1e-9 <= do_centro(p) <= R for p in meios)


def test_o_no_do_projeto_le_o_angulo_pela_tangente():
    """O nó a 3 m do apoio está a 3 m do meio: a tangente sobe asen(3/12,75) = 13,61°. O montante, a prumo, faz esse ângulo com a normal do banzo."""
    g = tesoura(PERFIL_I)
    pecas = no(g, "BS1", 3.0)
    x = next(q for q in lp.lugares(g.e) if q.pecas[0] == pecas[0].id and set(q.pecas) == {o.id for o in pecas})
    montante = next(o for o in pecas[1:] if abs(o.inicio[0] - o.fim[0]) < 1e-6)
    angulo = dict(zip(x.pecas[1:], x.barras))[montante.id].angulo
    assert abs(angulo) == pytest.approx(math.degrees(math.asin(3.0 / R)), abs=0.02)


def test_o_detalhe_calculado_vai_ao_banzo_curvo():
    """A chapa da análise, com a borda reta na tangente, e a do 3D, no arco: a diferença é a flecha da borda, menor que 1 mm nesta medida."""
    from shapely.geometry import Polygon
    from test_ligacoes_do_projeto_met29 import importar, leitura, macro
    from test_no_de_trelica_no_3d_met29h import aprovada

    from estructo.aco import ligacao_guardada as gd
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    g = tesoura(PERFIL_I)
    banzo = g.b["BS1"].id
    meus = [q for q in lp.lugares(g.e) if q.barras and q.pecas[0] == banzo]
    sem = [q.motivo for q in meus if not q.calculavel]
    assert len(meus) - len(sem) == 7 and all("mesmo canto" in t for t in sem)       # nos dois apoios chega também o montante de ligação com o pilar
    x = next(q for q in meus if q.ponto[0] == pytest.approx(3.0))
    ligacao = aprovada(g, lj.nova(leitura(g), [x]))
    r = importar(g)
    assert not r.fora and r.lugares == 1 and il.situacao(g.e, ligacao).nome == il.NO_3D
    m = macro(g, ligacao)
    c = chapa(g, m, "CH")
    normal = np.array([VAO / 2 - x.ponto[0], 0.0, Z0 - x.ponto[2]]) / R
    tangente = np.array([normal[2], 0.0, -normal[0]])
    vista = [(1000 * float((np.array(q) - x.ponto) @ normal), 1000 * float((np.array(q) - x.ponto) @ tangente)) for q in contorno3d(c)]
    calculada = [(1000 * q[0], 1000 * q[2]) for q in lt.montar(gd.ler(ligacao.entrada)).peca(lt.CHAPA_DE_NO).poligonos[0]]
    longe = min(Polygon(vista).hausdorff_distance(Polygon([(a, s * b) for a, b in calculada])) for s in (1, -1))
    assert longe < 1.0


def test_a_conferencia_do_modelo_nao_acusa_as_chapas():
    from estructo.aco import conferencia_modelo as cf
    g = tesoura(PERFIL_I, cj.PARALELO, inferior_do_curvo=PERFIL_I)
    for banzo in ("BS1", "BI1"):
        for x in (3.0, 6.0):
            fazer(g, lgm.NO, *no(g, banzo, x))
    chapas = {c.id for c in g.e.chapas_metalicas}
    casos = [(c.tipo, c.nomes) if hasattr(c, "nomes") else c for c in cf.conferir(g.e, chapas) if {g.b["BS1"].id, g.b["BI1"].id} & set(c.pecas)]
    assert len(chapas) == 4 and not casos


def _no_solto(raio: float, angulos, por_fora: bool = False, **valores):
    """Um arco de 60° e barras que chegam ao meio dele, a `angulos` graus da normal: (os pontos da chapa, vistos do centro do arco; o raio da face)."""
    p, e = _galpao()
    alto = raio * math.cos(math.pi / 6)
    arco = bm.BarraMetalica("A1", inicio=(-raio / 2, 50.0, alto), fim=(raio / 2, 50.0, alto), perfil=PERFIL_I, funcao="Banzo", flecha=raio - alto)
    s = 1.0 if por_fora else -1.0
    barras = [bm.BarraMetalica(f"M{k}", inicio=(0.0, 50.0, raio), fim=(1.5 * math.sin(a), 50.0, raio + s * 1.5 * math.cos(a)), perfil=L2, funcao="Montante")
              for k, a in enumerate(math.radians(x) for x in angulos)]
    e.barras_metalicas += [arco, *barras]
    f = gl.gerar(e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[arco.id, *(b.id for b in barras)], parametros=valores))
    c, = f.chapas.values()
    return contorno3d(c)[:, [0, 2]], raio + s * MEIA[PERFIL_I]


def _frestas(pontos, face: float, por_fora: bool) -> np.ndarray:
    """m, da face a cada ponto do trecho da chapa voltado para o banzo: em cada posição, o ponto da borda mais perto dele."""
    from shapely.geometry import LineString, Polygon
    chapa_ = Polygon(pontos).buffer(0)
    x0, _y0, x1, _y1 = chapa_.bounds
    saida = []
    for x in np.linspace(x0 + 1e-4, x1 - 1e-4, 41):
        corte = chapa_.intersection(LineString([(x, 0.0), (x, 10 * face)])).bounds
        saida.append(math.hypot(x, corte[1]) - face if por_fora else face - math.hypot(x, corte[3]))
    return np.array(saida)


@pytest.mark.parametrize("raio, angulos, por_fora, largura", ((1.5, (-65, 35), False, None), (4.5, (-25, 10, 65), False, None), (12.75, (0,), True, 600.0),
                                                               (2.0, (0,), True, 400.0), (2.0, (-40, 40), True, 600.0), (12.75, (0,), False, 800.0)))
def test_a_chapa_retangular_encosta_na_largura_toda(raio, angulos, por_fora, largura):
    """O retângulo só perde a borda do arco: de lado a lado a fresta fica entre zero e 1 mm."""
    pontos, face = _no_solto(raio, angulos, por_fora, forma=lgm.RETANGULAR, **({"largura": largura} if largura else {}))
    d = _frestas(pontos, face, por_fora)
    assert d.min() > -1e-5 and d.max() < FRESTA + 3e-5


@pytest.mark.parametrize("por_fora", (False, True))
def test_no_um_pouco_alem_da_ponta(por_fora):
    """O banzo recuado 100 mm: o nó fica no círculo, além da ponta, e a chapa segue o mesmo círculo."""
    p, e = _galpao()
    raio, s = 4.0, 1.0 if por_fora else -1.0
    alto = raio * math.cos(math.pi / 6)
    arco = bm.BarraMetalica("A1", inicio=(-raio / 2, 50.0, alto), fim=(raio / 2, 50.0, alto), perfil=PERFIL_I, funcao="Banzo", flecha=raio - alto, ponta_inicio=-0.1)
    para_fora = np.array([-0.5, 0.0, math.cos(math.pi / 6)])
    b = bm.BarraMetalica("M1", inicio=arco.inicio, fim=tuple(np.array(arco.inicio) + s * 1.5 * para_fora), perfil=L2, funcao="Montante")
    e.barras_metalicas += [arco, b]
    f = gl.gerar(e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[arco.id, b.id], parametros={"forma": lgm.RETANGULAR, "largura": 400.0}))
    c, = f.chapas.values()
    d = s * (np.hypot(*ao_longo(contorno3d(c))[:, [0, 2]].T) - raio) - MEIA[PERFIL_I]
    assert -1e-5 < d.min() < 5e-4


def test_o_tirante_com_as_duas_pontas_no_arco():
    """Junto de um montante, o tirante entra pela ponta que está no nó dele."""
    p, e = _galpao()
    raio = 4.0
    arco = bm.BarraMetalica("A1", inicio=(-2.0, 50.0, 3.0), fim=(2.0, 50.0, 3.0), perfil=PERFIL_I, funcao="Banzo", flecha=raio - math.sqrt(12.0))
    centro = 3.0 - math.sqrt(12.0)
    a, b = ((x, 50.0, centro + math.sqrt(raio ** 2 - x * x)) for x in (-1.5, 1.5))
    tirante = bm.BarraMetalica("T1", inicio=a, fim=b, perfil=L2, funcao="Tirante")
    m = bm.BarraMetalica("M1", inicio=b, fim=(1.5, 50.0, 1.0), perfil=L2, funcao="Montante")
    e.barras_metalicas += [arco, tirante, m]
    f = gl.gerar(e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[arco.id, tirante.id, m.id]))
    c, = f.chapas.values()
    assert contorno3d(c)[:, 0].min() > 0.5


def test_a_marca_da_chapa_nao_cai_sobre_as_barras():
    """Na folha da tesoura, o texto de cada chapa fica fora das bordas dos perfis e dos números das barras."""
    from shapely.geometry import LineString, Point, box

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import documento as dd
    g = tesoura(PERFIL_I, cj.PARALELO, inferior_do_curvo=PERFIL_I, altura=0.8)
    for banzo in ("BS1", "BI1"):
        for x in (3.0, 6.0, 9.0):
            fazer(g, lgm.NO, *no(g, banzo, x))
    f = fb.fabricacao(g.e)
    doc = md._trelica_na_escala(md.montar(g.e).o, f.trelicas[0], 0, 25)  # noqa: SLF001
    marcas = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto.startswith("CH")
              and dd.caixa_objeto(o)[1] > 0]                       # abaixo de zero fica o quadro das chapas
    assert len(marcas) == len(f.trelicas[0].peca.chapas) == 6
    linhas = [LineString(q) for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha") for q in [o.primitiva.pontos] if len(q) > 1]
    numeros = [Point(o.primitiva.pontos[0]).buffer(o.primitiva.raio) for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"]
    for m in marcas:
        caixa = box(*dd.caixa_objeto(m))
        assert not any(caixa.intersects(q) for q in (*linhas, *numeros))


@pytest.mark.parametrize("superior", (TUBO, PERFIL_I))
def test_a_ponta_tipica_da_alma_encosta_na_face_do_arco(superior):
    """Sem ligação no modelo, a barra da alma se corta na tangente onde o eixo dela encontra a face: a ponta fica a menos de 0,5 mm do arco de raio
    R − h/2, conferido por Pitágoras, também na diagonal, que o encontra longe do nó."""
    g = tesoura(superior, cj.PARALELO)
    t = fb.fabricacao(g.e).trelicas[0].peca
    face = R - pf.perfil(superior).h / 2000
    pontas = {k: max(do_centro([v / 1000 for v in q.ponto(*p)]) for q in t.cortadas[b.id] for f in cs.faces_do_perfil(q) for p in f)
              for k, b in t.barras if k[0] in "MD"}
    assert len(pontas) == 17 and all(r == pytest.approx(face, abs=0.0005) for r in pontas.values()), pontas
