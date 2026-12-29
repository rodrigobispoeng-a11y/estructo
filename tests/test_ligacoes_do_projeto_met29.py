"""MET.29: criar a ligação de cada nó, dimensionar por grupos e importar para o 3D (pedido do Eng. Rodrigo de 25/12/2026).

Os oráculos são contas de equilíbrio e de geometria feitas à mão: balanço e viga biapoiada para os esforços, medidas de chapas e furos para o 3D.
Perfis do catálogo Gerdau, em mm: HP 250 × 62,0 (d 246, bf 256) e W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7).
"""
from __future__ import annotations

import copy
import dataclasses
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest
from test_vistas_de_trabalho_met20c import HP, W, _galpao

from estructo import criterios as cr
from estructo.aco import ancoragem as anc
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.analitico.combinacoes import Estacao
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

A572 = "ASTM A572 Gr. 50"
OUTRO_HP = "HP 200 × 53,0"
RD = np.array([1000.0, 300.0, 300.0, 100.0, 100.0, 100.0])


def galpao(girado: bool = True):
    """O da MET.20c com os pilares girados: as vigas chegam às mesas deles."""
    p, e = _galpao()
    for q in e.pilares:
        q.angulo = math.pi / 2 if girado else 0.0
    return SimpleNamespace(projeto=p, e=e, h=cm.Historico(p))


@pytest.fixture
def g():
    return galpao()


def entrada(tipo: str, **mudar) -> lt.Parametros:
    p = lt.sugerir(tipo, gd.barra("Viga", W, A572), gd.barra("Pilar", HP, A572))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 40.0, 0.0)}
    for k, v in mudar.items():
        setattr(p, k, v)
    return p


def dimensionada(g, p: lt.Parametros, lugares, ok: bool = True, **mudar) -> lgp.LigacaoDeProjeto:
    """Guardada no projeto como a calculadora a guarda depois de calcular."""
    no = next(n for n, tipos in lp.TIPOS_DO_NO.items() if p.tipo in tipos)
    d = gd.guardar(p)
    x = lgp.LigacaoDeProjeto(lgp.proximo_nome(g.e), no, [lgp.LugarDaLigacao(list(q)) for q in lugares], d, lgp.DIGITADOS,
                             resultado={"ok": ok, "aproveitamento": 0.8, "assinatura": lgp.assinatura(d)}, **mudar)
    g.h.executar(lgp.guardar(g.e, x))
    return do_projeto(g, x.id)


def do_projeto(g, ident):
    return next(x for x in g.e.ligacoes_projeto if x.id == ident)


def importar(g, ids=None):
    r = il.importar(g.e, ids)
    if r.diferenca is not None:
        g.h.executar(r.diferenca)
    return r


def na_mesa(g):
    return [x.pecas for x in lp.lugares(g.e) if x.no == lgp.MESA]


def macro(g, x, k: int = 0):
    return next(m for m in g.e.ligacoes_metalicas if m.id == x.lugares[k].macro)


def chapa(g, m, chave: str = "CH"):
    return next(c for c in g.e.chapas_metalicas if c.id == m.criadas[chave])


def furos_na_chapa(g, m, chave: str = "CH", grupo: str = "PF"):
    """mm, a partir do centro da chapa."""
    c = chapa(g, m, chave)
    xs, ys = zip(*c.contorno)
    ox, oy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    pontos = [c.no_plano(p) for p in next(q for q in g.e.parafusos_metalicos if q.id == m.criadas[grupo]).lugares]
    return sorted((round(1000 * (x - ox), 1), round(1000 * (y - oy), 1)) for x, y, _z in pontos)


def lados(c):
    xs, ys = zip(*c.contorno)
    return round(1000 * (max(xs) - min(xs)), 1), round(1000 * (max(ys) - min(ys)), 1)


# --- os lugares ---------------------------------------------------------------------------------------------------------
def test_lugares_do_galpao(g):
    achados = lp.lugares(g.e)
    # 6 pilares; 2 vigas de 2 vãos por pavimento, em 3 pilares cada, em 2 pavimentos
    assert [x.no for x in achados].count(lgp.BASE) == 6 and [x.no for x in achados].count(lgp.MESA) == 12 and len(achados) == 18
    meio = next(x for x in achados if x.pecas == (g.e.pavimentos[1].vigas[0].id, g.e.pilares[1].id))
    # a viga contínua chega pelos dois lados do pilar do meio, a 246/2 mm do eixo dele
    assert sorted(p.o[0] for p in meio.pontas) == pytest.approx([6.0 - 0.123, 6.0 + 0.123])
    assert all(np.dot(np.cross(p.X, p.Y), p.Z) == pytest.approx(1.0) for x in achados for p in x.pontas)


def test_o_que_a_calculadora_nao_trata_fica_na_lista_com_o_motivo():
    """A viga na alma do pilar e a viga em viga entraram na MET.29d, e o U, na MET.29i; o Ue e a viga que não cabe continuam fora."""
    g = galpao(girado=False)
    g.e.pavimentos[1].vigas += [el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil="Ue 150 × 60 × 20 × 2,00"),
                                el.Viga(nome="V4", pontos=[(9.0, 0.0), (9.0, 5.0)], perfil="W 610 × 155,0")]
    motivos = {x.motivo for x in lp.lugares(g.e) if not x.calculavel}
    assert len(motivos) == 2 and any("só tem viga de perfil I, H, U, T ou tubo" in m for m in motivos), motivos


def test_pilar_que_nasce_em_viga_nao_tem_placa_de_base(g):
    q = g.e.pilares[1]
    motivos = {}
    for nasce in el.APOIOS_PILAR:
        q.nasce_em = nasce
        [x] = [x for x in lp.lugares(g.e) if x.pecas == (q.id,)]
        motivos[nasce] = x.no, x.motivo.split(":")[0]
    assert motivos == {"Vinculado no solo": (lgp.BASE, ""), "Viga": ("", "nasce em viga"), "Laje": ("", "nasce em laje"),
                       "Pilar, sapata, bloco, tubulão ou cortina": (lgp.BASE, "")}
    # sobre outro pilar, também não: o de baixo termina onde este começa
    mezanino = g.e.pavimentos[1].id
    cima = copy.deepcopy(q)
    cima.id, cima.nome, cima.nasce_pavimento_id, cima.lances = "cima", "P99", mezanino, cima.lances[1:]
    q.nasce_em, q.morre_pavimento_id, q.lances = el.APOIOS_PILAR[0], mezanino, q.lances[:1]
    g.e.pilares.append(cima)
    pes = {x.pecas[0]: (x.no, x.motivo.split(":")[0]) for x in lp.lugares(g.e) if len(x.pecas) == 1}
    assert pes["cima"] == ("", "nasce em outro pilar") and pes[q.id] == (lgp.BASE, "")


def test_emenda_de_duas_vigas_alinhadas(g):
    v = g.e.pavimentos[1].vigas[0]
    v.pontos = [(0.0, 0.0), (6.0, 0.0), (8.0, 0.0)]
    outra = el.Viga(nome="V9", pontos=[(8.0, 0.0), (12.0, 0.0)], perfil=W)
    g.e.pavimentos[1].vigas.append(outra)
    [x] = [x for x in lp.lugares(g.e) if x.no == lgp.EMENDA]
    assert set(x.pecas) == {v.id, outra.id} and x.ponto[:2] == pytest.approx((8.0, 0.0))


# --- os esforços --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("t", [0.0, 0.123, 1.0, 2.9, 6.0])
def test_esforcos_entre_estacoes_da_viga_biapoiada(t):
    # q = 10 kN/m em 6 m. O trecho até t tem a reação de 30 para cima e 10 t para baixo: a ação do resto nele é −(30 − 10 t), e o momento que
    # traciona embaixo, negativo aqui, vale 30 t − 10 t²/2. Quatro trechos de 1,5 m.
    ests = [Estacao("B", x, "esq") for x in (0.0, 1.5, 3.0, 4.5, 6.0)]
    s = np.array([[[5.0, 0.0, -(30 - 10 * e.x), 0.0, -(30 * e.x - 5 * e.x ** 2), 0.0] for e in ests]])
    lido = lp.na_secao(s, ests, "B", t, 1.0)[0]
    assert lido == pytest.approx([5.0, 0.0, -(30 - 10 * t), 0.0, -(30 * t - 5 * t * t), 0.0])


def test_carga_deitada_na_viga_biapoiada():
    # 10 kN/m na direção +Y em 6 m: as reações são −30 e o corte em t dá +(30 − 10 t); o momento no trecho, por M = r × F, é −(30 t − 5 t²)
    ests = [Estacao("B", x, "esq") for x in (0.0, 3.0, 6.0)]
    s = np.array([[[0.0, 30 - 10 * e.x, 0.0, 0.0, 0.0, -(30 * e.x - 5 * e.x ** 2)] for e in ests]])
    assert lp.na_secao(s, ests, "B", 1.0, 1.0)[0] == pytest.approx([0.0, 20.0, 0.0, 0.0, 0.0, -25.0])


def _balanco(sentido: float, carga: float = 10.0):
    """Um pilar girado e uma barra de 2 m em balanço para +x ou −x, a 3,845 m, com carga permanente."""
    g = galpao()
    g.e.pilares, g.e.pavimentos[1].vigas, g.e.pavimentos[2].vigas = g.e.pilares[:1], [], []
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 3.5), fim=(2.0 * sentido, 0.0, 3.5), perfil=W, funcao="Viga de cobertura", carga_permanente=carga)
    g.e.barras_metalicas.append(b)
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    lugares = {x.no: x for x in lp.lugares(g.e)}
    return g, b, esforcos, lugares


@pytest.mark.parametrize("sentido", [1.0, -1.0])
def test_balanco_na_face_do_pilar_e_no_pe(sentido):
    g, b, esforcos, lugares = _balanco(sentido)
    d = esforcos.no_lugar(lugares[lgp.MESA])
    gama = {c: cr.valor_efetivo(c, g.projeto.criterios, g.e.norma, edificio=g.e.id).valor for c in ("metalicas_gama_permanente", "metalicas_gama_peso_proprio")}
    from estructo.aco.secoes import secao
    proprio = secao(W).area * 7850 * 9.81 / 1000                          # kN/m
    k = int(d.valores[:, 2].argmin())
    q = gama["metalicas_gama_permanente"] * 10.0 + gama["metalicas_gama_peso_proprio"] * proprio
    livre = 2.0 - 0.123                                                   # da face do pilar à ponta
    # a viga puxa a ligação para baixo e traciona a mesa de cima, dos dois lados do pilar
    assert d.valores[k] == pytest.approx([0.0, 0.0, -q * livre, 0.0, q * livre ** 2 / 2, 0.0], rel=0.01, abs=0.01)
    assert not d.rotulada
    base, ponta = esforcos.no_lugar(lugares[lgp.BASE]), lugares[lgp.BASE].pontas[0]
    k = int(np.abs(base.valores[:, 4]).argmax())
    assert base.valores[k, 0] < -q * 2.0                                   # comprimida pela barra e pelo peso do pilar
    # no eixo do pilar o braço é 1 m; o chumbador tracionado fica do lado contrário ao da barra, e My positivo traciona o lado positivo da alma
    lado_da_alma = ponta.Z[0]
    assert base.valores[k, 4] == pytest.approx(-sentido * lado_da_alma * q * 2.0 * 1.0, rel=0.01)


def test_ponta_rotulada_nao_leva_momento_a_ligacao():
    g = galpao()
    g.e.pavimentos[1].vigas = []
    b = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 3.5), fim=(6.0, 0.0, 3.5), perfil=W, funcao="Viga de cobertura", carga_permanente=10.0,
                         articulada_inicio=True, articulada_fim=True)
    g.e.barras_metalicas.append(b)
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    x = next(x for x in lp.lugares(g.e) if x.pecas == (b.id, g.e.pilares[0].id))
    d = esforcos.no_lugar(x)
    assert d.rotulada and not d.valores[:, 3:].any() and d.valores[:, 2].min() < -20.0
    assert next(q.tipo for q in lp.agrupar(g.e, g.projeto, [x], esforcos)) == lt.CHAPA_SIMPLES


# --- os casos e os grupos -----------------------------------------------------------------------------------------------
def demanda(*linhas) -> lp.Demanda:
    return lp.Demanda([f"C{k + 1}" for k in range(len(linhas))], np.array(linhas, float))


def test_casos_que_governam():
    d = demanda((0, 0, -100, 0, 50, 0), (0, 0, -40, 0, 20, 0), (0, 0, -30, 0, -25, 0), (80, 0, -90, 0, 10, 0))
    # C2 fica dentro de C1; C3 inverte o momento; C4 é o único com tração
    assert set(lp.casos_de_calculo({"N1": d}, RD)) == {"C1", "C3", "C4"}
    dois = lp.casos_de_calculo({"N1": demanda((0, 0, -100, 0, 50, 0)), "N2": demanda((0, 0, -120, 0, 30, 0))}, RD)
    assert dois == {"C1, N1": (0, 0, -100, 0, 50, 0), "C1, N2": (0, 0, -120, 0, 30, 0)}


@pytest.mark.parametrize("forte, solta", [((-600, 0, 70, 0, 20, 0), (-40, 0, 69, 0, 19, 0)), ((-600, 0, 20, 0, 90, 0), (-20, 0, 19, 0, 89, 0)),
                                          ((-300, 0, -60, 0, 60, 0), (0, 0, -59, 0, 59, 0)), ((-600, 0, 20, 90, 0, 20), (-20, 0, 19, 89, 0, 19))])
def test_menos_compressao_nao_fica_coberta(forte, solta):
    """A compressão alivia chumbadores e parafusos e dá o atrito da base: a combinação de menos compressão entra na conta mesmo com os outros
    esforços um pouco menores."""
    perfil = np.array([2907.0, 1357.0, 409.0, 145.0, 308.0, 145.0])          # kN e kN·m: W 250 × 73,0 com fy de 345 MPa
    assert set(lp.casos_de_calculo({"N1": demanda(forte, solta)}, perfil)) == {"C1", "C2"}
    # com a mesma compressão, o menor não acrescenta nada
    assert set(lp.casos_de_calculo({"N1": demanda(forte, (forte[0], *solta[1:]))}, perfil)) == {"C1"}


@pytest.mark.parametrize("semente", range(12))
def test_menos_compressao_entra_entre_muitas(semente):
    """Chumbador a favor da segurança: braço de 0,40 m, T = |M|/0,40 − |N|/2. O maior T de 200 combinações está entre as escolhidas."""
    sorte = np.random.default_rng(semente)
    v = np.zeros((200, 6))
    v[:, 0], v[:, 2], v[:, 4] = sorte.uniform(-600, 0, 200), sorte.uniform(-70, 70, 200), sorte.uniform(-90, 90, 200)
    casos = lp.casos_de_calculo({"N1": demanda(*v)}, np.array([2907.0, 1357.0, 409.0, 145.0, 308.0, 145.0]))
    tracao = np.abs(v[:, 4]) / 0.40 + v[:, 0] / 2
    escolhidos = [abs(c[4]) / 0.40 + c[0] / 2 for c in casos.values()]
    assert max(escolhidos) >= 0.98 * tracao.max() and len(casos) <= 20
    deslize = np.abs(v[:, 2]) + 0.3 * v[:, 0]                               # o que o atrito da base não segura
    assert max(abs(c[2]) + 0.3 * c[0] for c in casos.values()) >= 0.98 * deslize.max()


def test_grupos_pela_envoltoria():
    # em relação ao perfil: 0,80; 0,60; 0,30 e 0,28. Com 30 %, 0,60 ≥ 0,7 × 0,80 − 0,05 = 0,51 entra; 0,30 não; 0,28 fica com 0,30
    env = [np.array([0.0] * 4 + [m] + [0.0] * 7) for m in (0.30, 0.80, 0.28, 0.60)]
    assert lp._juntar(env, 0.30) == [[1, 3], [0, 2]]  # noqa: SLF001
    assert lp._juntar(env, 1.0) == [[0, 1, 2, 3]]  # noqa: SLF001
    assert lp._juntar(env, 0.0) == [[1], [3], [0, 2]]             # só a diferença miúda, de 5 % do perfil, junta  # noqa: SLF001


def test_sentido_do_momento_separa():
    cima, baixo = np.zeros(12), np.zeros(12)
    cima[4], baixo[10] = 0.5, 0.5                                          # o mesmo momento, um tracionando em cima e o outro embaixo
    assert len(lp._juntar([cima, baixo], 0.30)) == 2  # noqa: SLF001


def test_perfis_diferentes_nao_se_juntam(g):
    g.e.pavimentos[2].vigas[0].perfil = "W 200 × 15,0"
    grupos = lp.agrupar(g.e, g.projeto, lp.lugares(g.e), None)
    # as outras 9 pontas: 6 na Cobertura, onde o pilar acaba no topo da viga (D-3265), ou 3 no pavimento da viga trocada
    assert [(x.no, len(x.lugares)) for x in grupos] == [(lgp.BASE, 6), (lgp.MESA, 3), (lgp.MESA, 6), (lgp.MESA, 3)]


# --- do cálculo ao 3D ---------------------------------------------------------------------------------------------------
def test_chapa_de_topo_igual_a_calculada(g):
    p = entrada(lt.TOPO, t_chapa=19.0, sobra_sup=80.0, sobra_inf=20.0, sobra_lat=17.5, solda_mesa=5.7, solda_alma=3.5, enrijecedores=12.5)
    p.furos = lt.Furacao(19.05, "ASTM A490", posicoes=[(y, z) for z in (195.0, 105.0, -105.0) for y in (-50.0, 50.0)])
    x = dimensionada(g, p, na_mesa(g)[:2])
    r = importar(g)
    x = do_projeto(g, x.id)
    assert r.lugares == 2 and not r.fora and il.situacao(g.e, x).nome == il.NO_3D
    c = chapa(g, macro(g, x))
    # largura 165 + 2 × 17,5 = 200; altura 310 + 80 + 20 = 410, com o centro 30 mm acima do eixo da viga
    assert lados(c) == (200.0, 410.0) and c.espessura == 19.0 and c.aco == A572
    assert furos_na_chapa(g, macro(g, x)) == sorted((y, z - 30.0) for z in (195.0, 105.0, -105.0) for y in (-50.0, 50.0))
    solda = next(s for s in g.e.soldas_metalicas if s.id == macro(g, x).criadas["S"])
    assert solda.perna == pytest.approx(5.7 * math.sqrt(2), abs=0.05)
    grupo = next(q for q in g.e.parafusos_metalicos if q.id == macro(g, x).criadas["PF"])
    assert (grupo.diametro, grupo.classe) == ('3/4"', "ASTM A490")
    assert chapa(g, macro(g, x), "ENC1").espessura == 12.5


def test_chapa_simples_igual_a_calculada(g):
    p = entrada(lt.CHAPA_SIMPLES, t_chapa=9.5, altura_chapa=210.0, largura_chapa=150.0, folga=12.0)
    p.furos = lt.Furacao(15.9, posicoes=[(a, z) for a in (47.0, 107.0) for z in (-70.0, 0.0, 70.0)])
    x = dimensionada(g, p, na_mesa(g)[:1])
    assert not importar(g).fora
    m = macro(g, do_projeto(g, x.id))
    assert lados(chapa(g, m)) == (150.0, 210.0)
    # da face do pilar: 47 e 107; do centro da chapa de 150: −28 e 32
    assert furos_na_chapa(g, m) == sorted((a, z) for a in (-28.0, 32.0) for z in (-70.0, 0.0, 70.0))


def test_placa_de_base_igual_a_calculada(g):
    p = entrada(lt.BASE, t_chapa=25.0, placa_x=480.0, placa_y=360.0, embutimento=500.0, argamassa=45.0)
    p.furos = lt.Furacao(25.4, "ASTM A36", posicoes=[(a, b) for a in (-185.0, 0.0, 185.0) for b in (-125.0, 125.0)])
    x = dimensionada(g, p, [(g.e.pilares[0].id,)])
    assert not importar(g).fora
    m = macro(g, do_projeto(g, x.id))
    assert lados(chapa(g, m)) == (360.0, 480.0)                             # na largura das mesas e na altura da alma
    assert furos_na_chapa(g, m, grupo="CB") == sorted((b, a) for a in (-185.0, 0.0, 185.0) for b in (-125.0, 125.0))
    grupo = next(q for q in g.e.parafusos_metalicos if q.id == m.criadas["CB"])
    assert (grupo.tipo, grupo.embutimento, grupo.graute, grupo.diametro) == (ps.COM_PLACA, 500.0, 45.0, '1"')
    p.ancoragem = anc.Ancoragem(anc.QUIMICO, 25.4, anc.B7, 300.0)
    assert (il.parametros(p)["chumbador"], il.parametros(p)["classe"]) == (ps.QUIMICO, "ASTM A193 B7")


def _com_emenda(g):
    v = g.e.pavimentos[1].vigas[0]
    v.pontos = [(0.0, 0.0), (6.0, 0.0), (8.0, 0.0)]
    outra = el.Viga(nome="V9", pontos=[(8.0, 0.0), (12.0, 0.0)], perfil=W)
    g.e.pavimentos[1].vigas.append(outra)
    return next(x.pecas for x in lp.lugares(g.e) if x.no == lgp.EMENDA)


def test_emenda_com_talas_igual_a_calculada(g):
    pecas = _com_emenda(g)
    p = entrada(lt.EMENDA_TALAS, t_tala=12.5, t_chapa=8.0, altura_chapa=200.0, folga=10.0)
    p.furos = lt.Furacao(19.05, posicoes=[(35.0, z) for z in (-60.0, 0.0, 60.0)])
    p.furos_mesa = lt.Furacao(19.05, posicoes=[(a, b) for a in (35.0, 95.0) for b in (-45.0, 45.0)])
    x = dimensionada(g, p, [pecas])
    assert not importar(g).fora
    m = macro(g, do_projeto(g, x.id))
    # de cada lado: 5 da folga + 95 + 35 até a borda = 135
    assert lados(chapa(g, m, "TMC")) == (270.0, 165.0) and lados(chapa(g, m, "TA")) == (150.0, 200.0)
    assert furos_na_chapa(g, m, "TMC", "PMC") == sorted((s * a, b) for s in (-1, 1) for a in (40.0, 100.0) for b in (-45.0, 45.0))
    assert furos_na_chapa(g, m, "TA", "PA") == sorted((s * 40.0, z) for s in (-1, 1) for z in (-60.0, 0.0, 60.0))


def test_viga_soldada_corta_na_face_e_solda(g):
    x = dimensionada(g, entrada(lt.SOLDADA, solda_mesa=7.0, solda_alma=5.0, enrijecedores=9.5), na_mesa(g)[:1])
    assert not importar(g).fora
    m = macro(g, do_projeto(g, x.id))
    solda = next(s for s in g.e.soldas_metalicas if s.id == m.criadas["S"])
    viga, pilar = m.pecas
    assert (solda.principal, solda.secundarias, solda.uniao) == (pilar, [viga], ps.OBRA) and solda.perna == pytest.approx(9.9)
    from estructo.geometria.solidos_metalicos import das_vigas
    assert min(s.caixa[0] for s in das_vigas(g.e, {viga})[viga]) == pytest.approx(0.123, abs=1e-4)
    assert sorted(m.criadas) == ["ENB1", "ENB2", "ENC1", "ENC2", "S", "SE"]


@pytest.mark.parametrize("tipo", [lt.TOPO, lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.EMENDA_TOPO, lt.EMENDA_TALAS, lt.BASE])
@pytest.mark.parametrize("viga, pilar", [(W, HP), ("W 200 × 15,0", "W 250 × 73,0"), ("W 530 × 66,0", "W 360 × 91,0")])
def test_medidas_sugeridas_vao_ao_3d(tipo, viga, pilar):
    """As sugeridas pela calculadora têm macro com as mesmas medidas, sem mexer em nada."""
    p = lt.sugerir(tipo, gd.barra("Viga", viga, A572), gd.barra("Pilar", pilar, A572))
    lgm.conferir(il.MACRO[tipo], il.parametros(p))


def test_o_que_a_macro_nao_repete_nao_vai(g):
    casos = [
        (dataclasses.replace(entrada(lt.TOPO), tipo="Tipo novo"), "ainda não tem macro"),
        (entrada(lt.TOPO, furos=lt.Furacao(20.0, posicoes=[(-50, 0), (50, 0)])), "M20"),
        (entrada(lt.TOPO, furos=lt.Furacao(19.05, "8.8", posicoes=[(-50, 0), (50, 0)])), "8.8"),
        (entrada(lt.TOPO, furos=lt.Furacao(19.05, posicoes=[(-50, 0), (50, 0), (50, 80)])), "linhas e colunas"),
        (entrada(lt.TOPO, aco_chapa=gd.barra("x", W, "ASTM A992").aco), "A992"),
        # milímetro não vira polegada: 16 mm não é 5/8" (15,9) nem 22 mm é 7/8" (22,2)
        (entrada(lt.TOPO, furos=lt.Furacao(16.0, posicoes=[(-50, 0), (50, 0)])), "M16"),
        (entrada(lt.TOPO, furos=lt.Furacao(22.0, posicoes=[(-50, 0), (50, 0)])), "M22"),
        (entrada(lt.TOPO, furos=lt.Furacao(19.05, posicoes=[(-50, 0), (50, 0)], atrito=0.35)), "atrito"),
        (entrada(lt.TOPO, fw=550.0), "eletrodo"),
        (entrada(lt.SOLDADA, enrijecedores=2, aco_chapa=gd.barra("x", W, "ASTM A992").aco), "A992")]
    com_chave = il.parametros(entrada(lt.BASE, cortante="chave", chave_altura=140.0, chave_largura=150.0, chave_t=19.0))         # MET.38e: a macro já põe a placa de cisalhamento
    assert (com_chave["barra"], com_chave["h_barra"], com_chave["b_barra"], com_chave["t_barra"]) == (lgm.EM_CHAPA, 140.0, 150.0, 19.0)
    for p, motivo in casos:
        with pytest.raises(il.NaoVaiAo3D, match=motivo):
            il.parametros(p)
    il.parametros(entrada(lt.SOLDADA, enrijecedores=0, aco_chapa=gd.barra("x", W, "ASTM A992").aco))     # sem chapa, o aço dela não importa


# --- importar -----------------------------------------------------------------------------------------------------------
def test_so_entra_a_que_atende_e_esta_em_dia(g):
    lugares = na_mesa(g)
    boa = dimensionada(g, entrada(lt.TOPO), lugares[:1])
    ruim = dimensionada(g, entrada(lt.TOPO), lugares[1:2], ok=False)
    mudada = dimensionada(g, entrada(lt.TOPO), lugares[2:3])
    depois = copy.deepcopy(mudada)
    depois.entrada["t_chapa"] = 25.0                                        # editada e não calculada de novo
    g.h.executar(lgp.guardar(g.e, depois))
    r = importar(g)
    assert r.ligacoes == [boa.nome] and [n for n, _m in r.fora] == [ruim.nome, mudada.nome]
    assert len(g.e.ligacoes_metalicas) == 1
    assert "calcule de novo" in r.fora[0][1] and "falta calcular" in r.fora[1][1]


def test_esforcos_de_exemplo_nao_vao_ao_3d(g):
    x = dimensionada(g, entrada(lt.TOPO), na_mesa(g)[:1])
    x = copy.deepcopy(x)
    x.origem = lgp.DE_EXEMPLO
    g.h.executar(lgp.guardar(g.e, x))
    assert importar(g).diferenca is None and il.situacao(g.e, do_projeto(g, x.id)).nome == il.A_DIMENSIONAR


def test_trocar_o_perfil_desatualiza(g):
    lugar = na_mesa(g)[0]
    x = dimensionada(g, entrada(lt.TOPO), [lugar])
    cm.localizar(g.e, lugar[0])[3].perfil = "W 360 × 44,6"
    s = il.situacao(g.e, do_projeto(g, x.id))
    assert s.nome == il.DESATUALIZADA and W in s.motivo


def test_reimportar_refaz_no_lugar_e_desfaz_de_uma_vez(g):
    x = dimensionada(g, entrada(lt.TOPO), na_mesa(g)[:3])
    importar(g)
    macros = [m.id for m in g.e.ligacoes_metalicas]
    assert importar(g).em_dia == [x.nome] and [m.id for m in g.e.ligacoes_metalicas] == macros
    # recalculada com outra chapa: as mesmas macros mudam, sem nada em cima
    x = copy.deepcopy(do_projeto(g, x.id))
    x.entrada = gd.guardar(entrada(lt.TOPO, t_chapa=25.0))
    x.resultado = {"ok": True, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    assert il.situacao(g.e, do_projeto(g, x.id)).nome == il.PRONTA
    importar(g)
    assert [m.id for m in g.e.ligacoes_metalicas] == macros
    assert {chapa(g, m).espessura for m in g.e.ligacoes_metalicas} == {25.0}
    # um Ctrl+Z volta as três
    g.h.desfazer()
    assert {chapa(g, m).espessura for m in g.e.ligacoes_metalicas} == {16.0}
    # outro tipo: a chapa de topo sai e entra a solda, na mesma macro
    x = copy.deepcopy(do_projeto(g, x.id))
    x.entrada = gd.guardar(entrada(lt.SOLDADA, enrijecedores=0.0))
    x.resultado = {"ok": True, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    importar(g)
    assert [m.id for m in g.e.ligacoes_metalicas] == macros and {m.tipo for m in g.e.ligacoes_metalicas} == {lgm.VIGA_SOLDADA}
    assert not g.e.chapas_metalicas and not g.e.parafusos_metalicos


def test_macro_lancada_a_mao_e_refeita_pela_importacao(g):
    from estructo.geometria.ligacoes_metalicas import candidatas
    lugar = na_mesa(g)[0]
    g.h.executar(lgm.lancar(g.e, candidatas(g.e, lgm.SIMPLES, lugar)))
    antes = [m.id for m in g.e.ligacoes_metalicas]
    dimensionada(g, entrada(lt.TOPO), [lugar])
    importar(g)
    assert [m.id for m in g.e.ligacoes_metalicas] == antes and g.e.ligacoes_metalicas[0].tipo == lgm.TOPO


def test_mudar_no_3d_volta_a_pronta(g):
    x = dimensionada(g, entrada(lt.TOPO), na_mesa(g)[:1])
    importar(g)
    m = copy.deepcopy(g.e.ligacoes_metalicas[0])
    m.parametros["espessura"] = 12.5
    g.h.executar(lgm.lancar(g.e, m))
    assert il.situacao(g.e, do_projeto(g, x.id)).nome == il.PRONTA


def test_a_que_nao_cabe_fica_de_fora_e_as_outras_entram(g):
    lugares, antes = na_mesa(g), il.lugares_por_pecas(g.e)
    cm.localizar(g.e, lugares[0][1])[3].angulo = 0.0                         # o pilar girou: a viga chega à alma dele, onde a chapa não cabe
    x = dimensionada(g, entrada(lt.TOPO, sobra_lat=40.0, furos=lt.Furacao(19.05, posicoes=[(y, z) for z in (-105, 105) for y in (-90, 90)])), lugares[:2])
    # com o modelo de agora, a ligação toda para: um dos nós já não é o que foi calculado
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "alma do pilar" in s.motivo
    # e se o encontro passa mas a peça não cabe, só o nó dela fica de fora
    r = il.importar(g.e, lugares=antes)
    g.h.executar(r.diferenca)
    assert r.lugares == 1 and len(r.fora) == 1 and r.fora[0][0].startswith(f"{x.nome}, V1 com P")
    s = il.situacao(g.e, do_projeto(g, x.id), lugares=antes)
    assert (s.nome, s.no_3d) == (il.PRONTA, 1)


# --- o projeto ----------------------------------------------------------------------------------------------------------
def test_o_lugar_que_muda_de_ligacao_sai_da_outra(g):
    lugares = na_mesa(g)
    a = dimensionada(g, entrada(lt.TOPO), lugares[:2])
    b = dimensionada(g, entrada(lt.TOPO), lugares[1:3])
    assert [q.pecas for q in do_projeto(g, a.id).lugares] == [list(lugares[0])]
    dimensionada(g, entrada(lt.TOPO), lugares[:1])
    assert [x.id for x in g.e.ligacoes_projeto if x.id == a.id] == [] and do_projeto(g, b.id)      # sem lugar, sai do projeto


def test_vai_e_volta_do_arquivo(g, tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    p = entrada(lt.BASE, ancoragem=anc.Ancoragem(anc.GANCHO, 25.4, anc.A36, 500.0))
    dimensionada(g, p, [(g.e.pilares[0].id,)])
    dimensionada(g, entrada(lt.EMENDA_TALAS), [("a", "b")])
    ap.salvar(g.projeto, tmp_path / "x.estructo")
    lido = ap.abrir(tmp_path / "x.estructo")
    lido = getattr(lido, "projeto", lido)
    assert lido.edificios[0].ligacoes_projeto == g.e.ligacoes_projeto
    assert gd.ler(lido.edificios[0].ligacoes_projeto[0].entrada) == p


def test_campo_que_falta_no_arquivo_fica_no_padrao():
    d = json.loads(json.dumps(gd.guardar(entrada(lt.TOPO))))
    del d["ponta"]
    d["campo_de_outra_versao"] = 1
    assert gd.ler(d) == entrada(lt.TOPO)
    d["viga"]["perfil"] = "não existe"
    from estructo.aco.ligacao_mef import LigacaoInvalida
    with pytest.raises(LigacaoInvalida):
        gd.ler(d)


def test_nao_muda_o_calculo_da_estrutura(g):
    from estructo.modelo.revisoes import calcular_hash
    antes = calcular_hash(g.projeto, g.e)
    dimensionada(g, entrada(lt.TOPO), na_mesa(g)[:2])
    importar(g)
    assert calcular_hash(g.projeto, g.e) == antes


# --- dos nós ao dimensionamento -----------------------------------------------------------------------------------------
def leitura(g, modelo: str = "m1") -> lj.Leitura:
    portico = portico_resolvido(g.projeto, g.e, "teste", extras=False)
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e), lp.Esforcos(g.projeto, g.e, portico), modelo)


def carregar(g, kn_m: float = 15.0) -> None:
    """Barras carregadas no lugar das vigas do primeiro pavimento, para as duas alturas ficarem diferentes."""
    g.e.pavimentos[1].vigas = []
    for y in (0.0, 5.0):
        g.e.barras_metalicas.append(bm.BarraMetalica(f"B{int(y)}", inicio=(0.0, y, 3.5), fim=(6.0, y, 3.5), perfil=W, funcao="Viga de cobertura",
                                                     carga_permanente=kn_m))


def test_grupos_sugeridos_para_todos_os_nos(g):
    carregar(g)
    lida = leitura(g)
    novas, saem = lj.sugerir_grupos(lida)
    assert not saem and [x.nome for x in novas] == [f"LG{k + 1}" for k in range(len(novas))]
    dados = [tuple(q.pecas) for x in novas for q in x.lugares]
    assert sorted(dados) == sorted(x.pecas for x in lida.lugares if x.calculavel) and len(dados) == len(set(dados))
    barras = {b.id for b in g.e.barras_metalicas}
    for x in novas:                                                         # a barra carregada não divide detalhe com a viga leve de cima
        assert len({q.pecas[0] in barras for q in x.lugares}) == 1 or x.no == lgp.BASE
        assert x.origem == lgp.DO_PORTICO and x.modelo == "m1" and x.entrada["casos"]
        lt.montar(gd.ler(x.entrada))
    g.h.executar(lgp.guardar(g.e, novas))
    # de novo: as que ninguém mexeu dão lugar às novas; a calculada fica
    calculada = copy.deepcopy(g.e.ligacoes_projeto[-1])
    calculada.resultado = {"ok": True, "assinatura": lgp.assinatura(calculada.entrada)}
    g.h.executar(lgp.guardar(g.e, calculada))
    outras, saem = lj.sugerir_grupos(lida)
    assert calculada.id not in saem and len(saem) == len(novas) - 1
    assert not {tuple(q.pecas) for q in calculada.lugares} & {tuple(q.pecas) for x in outras for q in x.lugares}
    g.h.executar(lgp.guardar(g.e, outras, apagar=saem))
    assert len({x.nome for x in g.e.ligacoes_projeto}) == len(g.e.ligacoes_projeto)


def test_o_vao_do_grupo_e_o_menor_vao_livre(g):
    lida = leitura(g)
    # vigas em dois vãos de 6 m entre eixos, com pilares de 246 mm girados: 5,754 m de face a face
    x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.MESA])
    assert x.entrada["vao"] == pytest.approx(5.75, abs=0.011)


def test_reler_mantem_o_resultado_quando_os_esforcos_sao_os_mesmos(g):
    lida = leitura(g)
    x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.MESA][:1])
    x.resultado = {"ok": True, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    assert il.situacao(g.e, do_projeto(g, x.id), "m1").nome == il.PRONTA
    s = il.situacao(g.e, do_projeto(g, x.id), "m2")
    assert s.nome == il.DESATUALIZADA and importar_com(g, "m2").diferenca is None
    y = lj.reler(leitura(g, "m2"), do_projeto(g, x.id))
    assert y.modelo == "m2" and y.entrada == x.entrada and il.situacao(g.e, y, "m2").nome == il.PRONTA
    # com mais carga, os casos mudam e o resultado deixa de valer
    v = cm.localizar(g.e, x.lugares[0].pecas[0])[3]
    v.cargas.append(el.CargaAplicada(valor=20.0))
    y = lj.reler(leitura(g, "m3"), do_projeto(g, x.id))
    assert y.entrada["casos"] != x.entrada["casos"] and il.situacao(g.e, y, "m3").nome == il.A_DIMENSIONAR
    y.origem = lgp.DIGITADOS
    assert lj.reler(leitura(g, "m4"), y).entrada == y.entrada


def importar_com(g, modelo):
    return il.importar(g.e, modelo=modelo)


def test_juntar_e_separar(g):
    lida = leitura(g)
    mesas = [q for q in lida.lugares if q.no == lgp.MESA]
    a, b = lj.nova(lida, mesas[:2]), lj.nova(lida, mesas[2:3], nomes=["LG1"])
    base = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.BASE], nomes=["LG1", "LG2"])
    g.h.executar(lgp.guardar(g.e, [a, b, base]))
    g.h.executar(lgp.guardar(g.e, lj.juntar(lida, [do_projeto(g, a.id), do_projeto(g, b.id)])))
    assert [x.nome for x in g.e.ligacoes_projeto] == ["LG1", "LG3"] and len(do_projeto(g, a.id).lugares) == 3
    g.h.executar(lgp.guardar(g.e, lj.separar(lida, do_projeto(g, a.id), [mesas[1].pecas])))
    assert sorted((x.nome, len(x.lugares)) for x in g.e.ligacoes_projeto) == [("LG1", 2), ("LG2", 1), ("LG3", 6)]
    from estructo.aco.ligacao_mef import LigacaoInvalida
    with pytest.raises(LigacaoInvalida):
        lj.juntar(lida, [do_projeto(g, a.id), do_projeto(g, base.id)])
    with pytest.raises(LigacaoInvalida):
        lj.separar(lida, do_projeto(g, a.id), [q.pecas for q in do_projeto(g, a.id).lugares])


def test_o_no_que_entra_traz_os_esforcos_dele(g):
    """Juntar a uma ligação de esforços digitados não pode deixar «Pronta» com o nó mais carregado fora da conta."""
    carregar(g, 40.0)
    lida, barras = leitura(g), {b.id for b in g.e.barras_metalicas}
    mesas = [q for q in lida.lugares if q.no == lgp.MESA]
    leve, pesada = (next(q for q in mesas if (q.pecas[0] in barras) == k) for k in (False, True))
    a, b = lj.nova(lida, [leve]), lj.nova(lida, [pesada], nomes=["LG1"])
    a.origem, a.modelo, a.entrada["casos"] = lgp.DIGITADOS, "", {"meu": [0.0, 0.0, -5.0, 0.0, 3.0, 0.0]}
    a.resultado = {"ok": True, "assinatura": lgp.assinatura(a.entrada)}
    g.h.executar(lgp.guardar(g.e, [a, b]))
    y = lj.juntar(lida, [do_projeto(g, a.id), do_projeto(g, b.id)])
    casos = list(y.entrada["casos"].values())
    assert y.origem == lgp.DIGITADOS and a.entrada["casos"]["meu"] in casos and all(c in casos for c in b.entrada["casos"].values())
    assert il.situacao(g.e, y, "m1").nome == il.A_DIMENSIONAR
    # os digitados na que entra também vão, e a ligação deixa de seguir o pórtico
    z = lj.juntar(lida, [do_projeto(g, b.id), do_projeto(g, a.id)])
    assert z.origem == lgp.DIGITADOS and [0.0, 0.0, -5.0, 0.0, 3.0, 0.0] in z.entrada["casos"].values()
    # sem o pórtico não há o que ler: recusa
    from estructo.aco.ligacao_mef import LigacaoInvalida
    sem = lj.Leitura(g.projeto, g.e, lida.lugares, None, "m1")
    with pytest.raises(LigacaoInvalida, match="esforços dos nós que entram"):
        lj.juntar(sem, [do_projeto(g, a.id), do_projeto(g, b.id)])


def test_sem_esforcos_para_reler_o_resultado_nao_vale(g):
    lida = leitura(g)
    x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.MESA][:1])
    x.resultado = {"ok": True, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    lida._demandas.update({q.pecas: lp.Demanda(["ELU1"], np.zeros((1, 6))) for q in lida.lugares})  # noqa: SLF001
    y = lj.reler(lida, do_projeto(g, x.id))
    assert y.resultado == {} and y.modelo == "" and il.situacao(g.e, y, "m1").nome == il.A_DIMENSIONAR
    g.h.executar(lgp.guardar(g.e, y))                                       # é um dado válido do projeto


def test_digitada_segue_o_apoio_e_o_perfil_do_no(g):
    """Os esforços digitados não mudam com o modelo, mas o detalhe calculado só vale para o encontro que foi calculado."""
    q = g.e.pilares[0]
    base = dimensionada(g, entrada(lt.BASE), [(q.id,)])
    assert il.situacao(g.e, base).nome == il.PRONTA
    q.nasce_em = "Viga"
    s = il.situacao(g.e, base)
    assert s.nome == il.DESATUALIZADA and "nasce em viga" in s.motivo and il.importar(g.e).diferenca is None
    q.nasce_em = el.APOIOS_PILAR[0]
    # o pilar com um perfil por lance: vale o do nó, não o de qualquer lance. Com outro perfil em cima, o do nó acaba no topo da viga (D-4423)
    viga = g.e.pavimentos[1].vigas[0]
    mesa = dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0), [(viga.id, q.id)])
    q.lances[1].perfil = OUTRO_HP
    assert il.situacao(g.e, mesa).nome == il.PRONTA
    q.lances[0].perfil, q.lances[1].perfil = OUTRO_HP, HP
    s = il.situacao(g.e, mesa)
    assert s.nome == il.DESATUALIZADA and OUTRO_HP in s.motivo


def test_trocar_o_aco_nos_criterios_desatualiza(g):
    lida = leitura(g)
    x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.MESA][:1])
    x.resultado = {"ok": True, "assinatura": lgp.assinatura(x.entrada)}
    x.origem = lgp.DIGITADOS                                                # nem esta escapa: o aço não vem dos esforços
    g.h.executar(lgp.guardar(g.e, x))
    assert il.situacao(g.e, x, "m1", g.projeto).nome == il.PRONTA
    next(c for c in g.projeto.criterios if c.chave == "metalicas_perfil_w" and c.alvo == g.e.id).valor = "ASTM A36"
    s = il.situacao(g.e, x, "m1", g.projeto)
    assert s.nome == il.DESATUALIZADA and "ASTM A36" in s.motivo and il.importar(g.e, modelo="m1", projeto=g.projeto).diferenca is None
    y = lj.reler(leitura(g), x)
    assert {y.entrada[k]["aco"] for k in ("viga", "pilar")} == {"ASTM A36"} and il.situacao(g.e, y, "m1", g.projeto).nome == il.A_DIMENSIONAR


def test_viga_dos_dois_lados_do_pilar(g):
    lida = leitura(g)
    ponta, meio = (next(q for q in lida.lugares if q.pecas == (g.e.pavimentos[1].vigas[0].id, g.e.pilares[k].id)) for k in (0, 1))
    so_um, dois = lj.nova(lida, [ponta]), lj.nova(lida, [meio])
    assert "outra" not in so_um.entrada and set(gd.casos_da_outra(dois.entrada)) == set(dois.entrada["casos"])
    assert not lj.falta_o_outro_lado(lida, so_um) and not lj.falta_o_outro_lado(lida, dois)
    del dois.entrada["outra"]
    assert lj.falta_o_outro_lado(lida, dois)


def test_parecidos_de_uma_ligacao_so(g):
    lida = leitura(g)
    base = [q for q in lida.lugares if q.no == lgp.BASE]
    x = lj.nova(lida, base[:1])
    achados = lj.parecidos(lida, x, tolerancia=1.0)
    assert {q.pecas for q in achados} == {q.pecas for q in base[1:]}
    g.h.executar(lgp.guardar(g.e, dimensionavel(lj.nova(lida, base[1:3]))))
    assert {q.pecas for q in lj.parecidos(lida, x, tolerancia=1.0)} == {q.pecas for q in base[3:]}


def dimensionavel(x):
    x.origem = lgp.DIGITADOS                                                # decidida pelo usuário: a sugestão não mexe nela
    return x


def test_lugares_de_cada_no(g):
    from estructo.modelo import nos_metalicos as nm
    nos, lugares = nm.nos(g.e), lp.lugares(g.e)
    achados = lj.do_no(lugares, nos)
    assert sum(len(v) for v in achados.values()) == len(lugares)
    pe = next(k for k, n in enumerate(nos) if n.ponto == pytest.approx((0.0, 0.0, 0.0)))
    assert [x.no for x in achados[pe]] == [lgp.BASE]


def test_calcular_guarda_o_resumo(g):
    p = entrada(lt.CHAPA_SIMPLES)
    p.casos, p.elemento = {"ELU 1": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)}, 60.0
    x = dimensionada(g, p, na_mesa(g)[:1])
    x.resultado = {}
    y = lj.calcular(x)
    assert y.resultado["ok"] and 0 < y.resultado["aproveitamento"] < 1 and y.resultado["caso"] == "ELU 1"
    assert y.resultado["assinatura"] == lgp.assinatura(x.entrada) and not x.resultado


def test_chapa_simples_fora_do_meio_da_viga():
    """Viga de 310 mm e chapa de 180: no meio ela começa a 155 − 90 = 65 mm do topo; 20 mm mais alta, a 45, com os furos à mesma distância da borda."""
    from dataclasses import replace
    p = entrada(lt.CHAPA_SIMPLES, altura_chapa=180.0)
    p.furos.posicoes = [(45.0, z) for z in (-60.0, 0.0, 60.0)]
    v = il.parametros(p)
    alta = il.parametros(replace(p, chapa_z=20.0, furos=replace(p.furos, posicoes=[(x, z + 20) for x, z in p.furos.posicoes])))
    assert (v["do_topo"], v["borda"]) == (65.0, 30.0) and (alta["do_topo"], alta["borda"]) == (45.0, 30.0)


def test_contraventamento_nao_perde_a_forca_da_diagonal():
    """MET.14j: o pórtico dá seis esforços; a normal da diagonal, digitada, não pode virar zero ao reler nem ao juntar nós."""
    lida = leitura(galpao())
    lugares = [q for q in lida.lugares if q.no == lgp.MESA]
    x = lj.nova(lida, lugares[:1])
    p = gd.ler(x.entrada)
    casos = p.casos
    p = cv.sugerir(p, [lt.Diagonal(cv.barra("D1", 'L 2.1/2" × 1/4"', lm.Aco("ASTM A36", 250.0, 400.0)), 45, 3)])
    p.casos = {k: (*v[:6], 80.0) for k, v in casos.items()}
    x.entrada, x.origem = gd.guardar(p), lgp.DIGITADOS
    assert lj.reler(lida, x).entrada["casos"] == x.entrada["casos"]
    with pytest.raises(lm.LigacaoInvalida, match="à mão"):
        lj.reler(lida, x, do_portico=True)
    with pytest.raises(lm.LigacaoInvalida, match="não vem do pórtico"):
        lj.com_lugares(lida, x, [q.pecas for q in lugares[:2]])


def test_resultado_guardado_com_cantos_vivos_fica_desatualizado():
    """D-3697: a assinatura muda na entrada com enrijecedor de cantos vivos, também quando só a viga do outro lado o tem, e em nenhuma outra."""
    import hashlib

    def antiga(d):
        return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]

    for d, muda in (({"enrijecedores": 10.0, "chanfro": 25.0}, False), ({"enrijecedores": 0.0, "chanfro": 0.0}, False), ({}, False), ({"enrijecedores": 10.0}, True),
                    ({"enrijecedores": 10.0, "chanfro": 0.0}, True), ({"enrijecedores": 10.0, "chanfro": 0.0, "outra": {"enrijecedores": 10.0, "chanfro": 25.0}}, False),
                    ({"enrijecedores": 0.0, "outra": {"enrijecedores": 10.0, "chanfro": 0.0}}, True), ({"chanfro": 0.0, "outra": {"enrijecedores": 10.0, "chanfro": 25.0}}, True),
                    ({"chanfro": 30.0, "outra": {"enrijecedores": 10.0, "chanfro": 25.0}}, False)):
        assert (lgp.assinatura(d) != antiga(d)) is muda, d
