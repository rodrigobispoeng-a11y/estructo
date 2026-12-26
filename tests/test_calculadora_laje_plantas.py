"""P.12c-laje4: plantas de armação positiva e negativa na calculadora de laje maciça.

As plantas saem do MESMO `aplicacoes.laje_desenho.documento` das plantas do pavimento (um elemento, um desenho), só
com a laje da calculadora e a forma do contorno dela. Os testes conferem o que a calculadora acrescenta (as duas
plantas, o título com o nome da laje, a forma sem as vizinhas de hipótese, as barras de cada face iguais às posições
da armação) e a regra geral de desenho (texto nunca sob uma linha, lição 43 do HANDOFF): nenhuma chamada de ferro é
cruzada por outra barra ou por uma linha de faixa, nos casos simples e com lados contínuos. Não há cálculo novo.
"""
import pytest
from shapely.geometry import LineString, Polygon

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import ferro_desenho as fd
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.lajes import calculadora as cl

CASOS = {"simples": {}, "contínua em dois lados": {"continuos": ("x1", "y0")},
         "contínua nos quatro lados": {"continuos": ("x0", "x1", "y0", "y1")},
         "engaste": {"continuos": ("x1",), "continuidade": "engaste"},
         "uma direção": {"vao_x": 3.0, "vao_y": 8.0}}


@pytest.fixture(scope="module")
def plantas():
    return {nome: (r := cl.resolver(cl.DadosLajeIsolada(**kw)), cl.plantas(r)) for nome, kw in CASOS.items()}


def test_duas_plantas_com_o_nome_da_laje(plantas):
    r, docs = plantas["simples"]
    assert [d.aplicacao["face"] for d in docs] == [cl.FACE_POSITIVA, cl.FACE_NEGATIVA]
    assert [d.nome for d in docs] == ["L1 - Armadura positiva", "L1 - Armadura negativa"]
    titulos = [o.anotacao.texto for d in docs for o in d.objetos if o.nivel == ld.N_TITULO]
    assert titulos == ["L1 - Armadura positiva", "L1 - Armadura negativa"]
    assert r.pavimento.nome == "Térreo"           # o pavimento provisório não muda; só a cópia do desenho


@pytest.mark.parametrize("caso", CASOS)
def test_uma_barra_por_faixa_de_cada_posicao(plantas, caso):
    r, docs = plantas[caso]
    for d in docs:
        posicoes = r.laje.armacao.da_face(d.aplicacao["face"])
        ferros = [o.ferro for o in d.objetos if o.ferro is not None]
        assert len(ferros) == sum(len(p.faixas) for p in posicoes) > 0
        assert {(f.bitola, f.comprimento_cm) for f in ferros} == {(p.bitola, p.comprimento_cm) for p in posicoes}


@pytest.mark.parametrize("caso", CASOS)
def test_forma_so_do_contorno_da_laje(plantas, caso):
    _r, docs = plantas[caso]
    for d in docs:
        rotulos = {o.anotacao.texto for o in d.objetos if o.nivel == ld.N_ROTULO}
        assert {t for t in rotulos if t[0] == "P"} == {"P1", "P2", "P3", "P4"}
        assert {t for t in rotulos if t[0] == "V"} == {"V1", "V2", "V3", "V4"}
        assert [o.anotacao.texto for o in d.objetos if o.nivel == ld.N_NOME][0] == "L1"


def test_continuidade_na_planta_negativa(plantas):
    r, docs = plantas["contínua em dois lados"]
    neg = next(d for d in docs if d.aplicacao["face"] == cl.FACE_NEGATIVA)
    cont = [p for p in r.laje.armacao.posicoes if p.papel == "negativo de continuidade"]
    assert sum(len(p.faixas) for p in cont) == 2       # uma faixa por lado contínuo (barras iguais dividem a marca)
    ferros = [o.ferro for o in neg.objetos if o.ferro is not None]
    # o negativo de continuidade passa da viga comum: sobre x = 4,00 (V2) e y = 0 (V1)
    assert any(min(p[0] for p in f.pontos) < 4.0 < max(p[0] for p in f.pontos) for f in ferros)
    assert any(min(p[1] for p in f.pontos) < 0.0 < max(p[1] for p in f.pontos) for f in ferros)


def test_laje_com_erro_sem_planta():
    r = cl.resolver(cl.DadosLajeIsolada())
    r.laje.erro = "teste"
    assert cl.plantas(r) == []


def _caixa(t, mm):
    """Retângulo do texto: o ponto é o meio da linha de base (`ferro_desenho._textos_laje`), altura para cima."""
    import math
    w = largura_do_texto(t.texto, t.altura_texto) * mm / 2
    h = t.altura_texto * mm
    (x, y), a = t.pontos[0], t.angulo
    u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    return Polygon([(x - u[0] * w, y - u[1] * w), (x + u[0] * w, y + u[1] * w),
                    (x + u[0] * w + n[0] * h, y + u[1] * w + n[1] * h), (x - u[0] * w + n[0] * h, y - u[1] * w + n[1] * h)])


@pytest.mark.parametrize("caso", CASOS)
def test_chamada_no_meio_e_barra_so_cruza_sem_outro_lugar(plantas, caso):
    """Eng. Rodrigo (22/12/2026): «texto do ferro centralizado em relação ao ferro, mesmo que cause sobreposição». Antes
    (22/11/2026) a chamada saía do meio para não ser cruzada; agora quem sai de cima dela é a outra barra, e só fica a
    que não tem lugar: a faixa de menos de 5 barras, ou a que cabe inteira sob a chamada."""
    _r, docs = plantas[caso]
    for d in docs:
        mm = d.escala / 1000.0
        ferros = [o.ferro for o in d.objetos if o.ferro is not None]
        linhas = []
        for f in ferros:
            linhas += [(f, "barra", LineString(s)) for s in zip(f.pontos, f.pontos[1:])]
            linhas.append((f, "faixa", LineString([tuple(f.faixa[0]), tuple(f.faixa[1])])))
        for f in ferros:
            reta = max(LineString(s).length for s in zip(f.pontos, f.pontos[1:]))
            for t in fd._textos_laje(f, mm):
                if " N" not in t.texto and "C/" not in t.texto:
                    continue                     # só a chamada (os comprimentos ficam junto das pontas)
                caixa = _caixa(t, mm).buffer(-0.2 * mm)
                curto = largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), t.altura_texto) * mm > reta

                def ignora(g, tipo, ln):
                    if g is not f:
                        return False
                    return (tipo == "barra" and _paralela(ln, t)) or (tipo == "faixa" and curto)

                def sem_lugar(g, tipo):
                    if g is f or tipo != "barra":
                        return False
                    p, q = map(tuple, g.faixa[:2])
                    k = 0 if abs(p[0] - q[0]) > abs(p[1] - q[1]) else 1
                    t0, t1 = sorted((p[k], q[k]))
                    passo = (t1 - t0) / (g.faixa[3] - 1) if g.faixa[3] > 1 else 0.0
                    lo, hi = caixa.bounds[k], caixa.bounds[k + 2]
                    return g.faixa[3] < 5 or (t0 + passo > lo and t1 - passo < hi)
                if getattr(f, "chamada_centrada", False):
                    a, b = max(zip(f.pontos, f.pontos[1:]), key=lambda s: LineString(s).length)
                    k = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1
                    assert t.pontos[0][k] == pytest.approx((a[k] + b[k]) / 2, abs=1e-6), f"{d.nome}: «{t.texto}»"
                cruzam = [g.marca for g, tipo, ln in linhas if ln.intersects(caixa) and not ignora(g, tipo, ln)
                          and not sem_lugar(g, tipo)]
                assert not cruzam, f"{d.nome}: «{t.texto}» cruzada por N{cruzam}"


def _paralela(ln, t):
    """O próprio trecho reto da barra corre paralelo à chamada, afastado dela: não conta."""
    import math
    (x0, y0), (x1, y1) = ln.coords[0], ln.coords[-1]
    return abs(math.sin(math.atan2(y1 - y0, x1 - x0) - t.angulo)) < 1e-6


def test_abas_das_plantas_na_tela(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    c = CalculadoraLaje()
    qtbot.addWidget(c)
    assert [c.abas.tabText(i) for i in range(c.abas.count())] == ["Resultados", "Planta positiva", "Planta negativa"]
    assert all(isinstance(c.vistas[f], VistaDocumento) for f in (cl.FACE_POSITIVA, cl.FACE_NEGATIVA))
    assert c.documentos[cl.FACE_NEGATIVA].nome == "L1 - Armadura negativa"
    c.lados["x1"].setCurrentIndex(c.lados["x1"].findData("vizinha"))
    antiga = c.vistas[cl.FACE_NEGATIVA]
    assert c.calcular() and c.vistas[cl.FACE_NEGATIVA] is not antiga       # refeita a cada cálculo
    c.vao_x.setValue(0.5)
    c.b_viga.setValue(0.8)                                  # vão menor que a viga: plantas ficam as últimas
    assert not c.calcular() and c.documentos


# P.12c-laje6 (pedido do Eng. Rodrigo de 29/11/2026): o lado contínuo mostra a laje continuando além da viga comum,
# com as faces das vigas seguindo para fora e uma linha de interrupção em zigue-zague depois de tudo o que já passa
# da viga (ferros e textos).

def _interrupcoes(doc):
    return [o.primitiva for o in doc.objetos if o.nivel == ld.N_FORMA and o.primitiva is not None
            and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 6]


def test_interrupcao_so_nos_lados_continuos(plantas):
    from estructo.desenho import documento as dd
    _r, docs = plantas["simples"]
    assert all(not _interrupcoes(d) for d in docs)
    r, docs = plantas["contínua em dois lados"]
    pa = r.laje.painel
    for d in docs:
        linhas = _interrupcoes(d)
        assert len(linhas) == 2
        x1 = next(p for p in linhas if abs(p.pontos[0][0] - p.pontos[-1][0]) < 1e-9)      # vertical: lado x1
        y0 = next(p for p in linhas if abs(p.pontos[0][1] - p.pontos[-1][1]) < 1e-9)      # horizontal: lado y0
        xs, ys = x1.pontos[0][0], y0.pontos[0][1]
        assert xs > pa.x1 and ys < pa.y0
        # além de todo ferro e texto
        caixas = [dd.caixa_objeto(o) for o in d.objetos if (o.ferro is not None or o.anotacao is not None)
                  and o.nivel not in (ld.N_TITULO, ld.N_ESCALA)]
        assert max(c[2] for c in caixas) < xs and min(c[1] for c in caixas) > ys
        # zigue-zague: os dois pontos do meio saem da reta para os dois lados
        desvios = [q[0] - xs for q in x1.pontos[2:4]]
        assert desvios[0] * desvios[1] < 0


def test_titulo_acima_da_interrupcao_de_cima(plantas):
    from estructo.desenho import documento as dd
    _r, docs = plantas["contínua nos quatro lados"]
    for d in docs:
        assert len(_interrupcoes(d)) == 4
        topo_forma = max(dd.caixa_objeto(o)[3] for o in d.objetos if o.nivel == ld.N_FORMA)
        escala = next(o for o in d.objetos if o.nivel == ld.N_ESCALA)
        assert escala.anotacao.pontos[0][1] > topo_forma
        assert not dd.validar(d)


def test_interrupcoes_se_encontram_no_canto(plantas):
    """Pedido de 29/11/2026 09h46: entre dois lados contínuos, as linhas de interrupção se ligam no canto."""
    for caso, n_cantos in (("contínua em dois lados", 1), ("contínua nos quatro lados", 4)):
        _r, docs = plantas[caso]
        for d in docs:
            pontas = [tuple(round(c, 9) for c in q) for p in _interrupcoes(d) for q in (p.pontos[0], p.pontos[-1])]
            assert sum(pontas.count(q) == 2 for q in set(pontas)) == n_cantos
