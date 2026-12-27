"""AS.4s: o canto da treliça de banzo em perfil I, com a chapa de topo e a chapa de nó na mesma análise (D-4063).

W 150 × 22,5 no banzo e no montante: h = b = 152, tf = 6,6 e tw = 5,8 mm. As contas são feitas aqui, por trigonometria e equilíbrio."""
from __future__ import annotations

import json
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_canto as ct
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt

H, ANGULO, DESCE, N, V, M, D = 0.152, 28.07, -30.0, -60.0, -5.0, 3.0, 40.0
W, L2, TUBO = "W 150 × 22,5", 'L 2" × 1/4"', "TC 60,30 × 3,00"


def canto(barra: str = L2, desce: float = DESCE, **k) -> lt.Parametros:
    d = lt.Diagonal(gd.barra("D1", barra, "ASTM A36"), desce, pecas=1 if barra == TUBO else 2)
    p = ct.sugerir(gd.barra("Viga", W, "ASTM A572 Gr. 50"), gd.barra("Pilar", W, "ASTM A572 Gr. 50"), [d], ANGULO)
    return replace(p, **{"casos": {"A": (N, 0.0, V, 0.0, M, 0.0, D)}, "t_chapa": 16.0, "elemento": 45.0, **k})


@pytest.fixture(scope="module")
def calculado() -> lm.Resultado:
    return lm.calcular(lt.montar(canto()))


def embaixo(x: float) -> float:
    """z da face de baixo do banzo: o eixo passa por (h/2, 0) e a face fica a h/2 dele, no esquadro."""
    a = math.radians(ANGULO)
    return (x - H / 2) * math.tan(a) - H / 2 / math.cos(a)


def test_a_chapa_fecha_o_canto_dos_dois_perfis():
    """A chapa de topo de 16 mm vai de x = 76 a 92, e a de nó fica a 2 mm dela: começa em x = 94 no banzo e 2 mm abaixo dela no montante, onde segue pelo menos 60 mm."""
    p = canto()
    g = lt.montar(p)
    c = g.peca(lt.CHAPA_DE_NO).poligonos[0]
    assert np.all(np.abs(c[:, 1]) < 1e-12) and c[:, 0].min() == pytest.approx(H / 2)
    fundo = embaixo(0.092) - p.sobra_inf / 1000                # o fundo da chapa de topo
    assert g.peca(po.CHAPA_DE_TOPO).poligonos[0][:, 2].min() == pytest.approx(fundo)
    no_montante = c[np.abs(c[:, 0] - H / 2) < 1e-6][:, 2]
    assert no_montante.max() == pytest.approx(fundo - 0.002, abs=1e-6) and no_montante.min() <= fundo - 0.062 + 1e-6
    folga = np.array([embaixo(x) - z for x, _y, z in c])
    assert folga.min() > -1e-6
    no_banzo = c[folga < 1e-4]
    assert no_banzo[:, 0].min() == pytest.approx(0.094, abs=1e-4)
    # as quatro soldas da chapa correm nessas duas bordas
    cordoes = {s.nome: float(np.linalg.norm(s.b - s.a)) for s in g.soldas if s.de == lt.CHAPA_DE_NO}
    assert sorted(cordoes.values()) == pytest.approx(sorted([np.ptp(no_montante)] * 2 + [np.ptp(no_banzo[:, 0]) / math.cos(math.radians(ANGULO))] * 2), abs=2e-4)


def test_os_eixos_se_encontram_e_a_barra_guarda_a_folga():
    """O eixo do banzo cruza o do montante em z = −76·tan 28,07° = −40,5 mm, e a diagonal passa por aí, a 30° para baixo."""
    p = canto()
    g = lt.montar(p)
    e = next(x for x in g.extremos if x.barra == "D1")
    assert e.eixos[0] == pytest.approx([math.cos(math.radians(30)), 0.0, -0.5])
    assert e.aplicacao == pytest.approx([0.0, 0.0, -0.0405], abs=1e-4)
    da_barra = np.concatenate([q for x in g.pecas if x.barra == "D1" for q in x.poligonos])
    s = p.diagonais[0].barra.secao
    cantos = [np.array(e.aplicacao) + ct.comeco_das_barras(p)[0] / 1000 * e.eixos[0] + v * e.eixos[2] for v in (s.yg, s.yg - s.h)]
    folga = min(min(q[0] for q in cantos) - H / 2, min((embaixo(q[0]) - q[2]) * math.cos(math.radians(ANGULO)) for q in cantos))
    assert p.folga / 1000 - 1e-6 <= folga < p.folga / 1000 + 0.004
    assert da_barra[:, 0].min() > H / 2 + p.folga / 1000


def test_as_reacoes_fecham_com_os_esforcos_dados(calculado):
    """No banzo, u = (cos, sen) e n = (−sen, cos): F = N·u + V·n; na diagonal, D·(cos 30°, −sen 30°). Em relação ao cruzamento dos eixos, a diagonal não dá momento,
    e o banzo dá M e o do V, aplicado na mesa, a 76/cos 28,07° = 86,1 mm do cruzamento."""
    r, a = calculado.casos[0], math.radians(ANGULO)
    fx = N * math.cos(a) - V * math.sin(a) + D * math.cos(math.radians(30))
    fz = N * math.sin(a) + V * math.cos(a) - D * 0.5
    q = r.reacoes.reshape(-1, 6)
    assert r.fator == 1.0 and q[:, :3].sum(axis=0) == pytest.approx([-fx, 0.0, -fz], abs=0.05)
    braco = calculado.nos - np.array([0.0, 0.0, -H / 2 * math.tan(a)])
    momento = (np.cross(braco, q[:, :3]) + q[:, 3:]).sum(axis=0)
    # z cresce para cima e x para a direita: a força para cima à direita do ponto gira no sentido −Y
    assert momento[1] == pytest.approx(-(M - V * H / 2 / math.cos(a)), abs=0.05)


def test_a_forca_da_diagonal_chega_aos_parafusos_dela(calculado):
    """40 kN em dois parafusos de corte duplo: 10 kN por plano. A linha dos furos fica a 30 mm da quina e o eixo, a 15: o momento de 40·0,015 = 0,60 kN·m em dois furos a
    40 mm soma até 15 kN no esquadro, 7,5 por plano, e √(10² + 7,5²) = 12,5 kN. As duas pontas presas da barra aliviam o giro."""
    dela = [v.corte for k, v in calculado.casos[0].parafusos.items() if k.startswith("D1-")]
    assert len(dela) == 2 and all(9.8 <= v <= 12.6 for v in dela)


def test_a_chapa_de_no_trabalha_com_a_de_topo(calculado):
    """Todas as conferências do nó de treliça e da chapa de topo saem na mesma análise."""
    onde = {(v.grupo, v.elemento.split(",")[0].split("-")[0]) for v in calculado.verificacoes}
    assert {("Chapas", lt.CHAPA_DE_NO), ("Chapas", po.CHAPA_DE_TOPO), ("Soldas", lt.CHAPA_DE_NO), ("Soldas", "alma"), ("Parafusos", "D1")} <= onde
    assert calculado.ok and all(v.forca > 0 for k, v in calculado.casos[0].soldas.items() if k.startswith(lt.CHAPA_DE_NO))


def test_o_tubo_entra_rasgado_na_chapa_do_canto():
    """A conferência da chapa recebe os dois trechos soldados, o do montante e o do banzo."""
    g = lt.montar(canto(TUBO))
    t, = g.tubos
    assert len(t.chapa.apoios) == 2 and len([s for s in g.soldas if s.de.startswith("D1 ")]) == 4
    (a, b), (c, d) = t.chapa.apoios
    assert (a[0], b[0]) == pytest.approx((76.0, 76.0)) and [d[1], c[1]] == pytest.approx([1000 * embaixo(q[0] / 1000) for q in (d, c)], abs=0.1)
    # além da parede do tubo, a chapa passa o que o filete pede
    e = next(x for x in g.extremos if x.barra == "D1")
    alto = max(float((q - e.aplicacao) @ e.eixos[2]) for q in g.peca(lt.CHAPA_DE_NO).poligonos[0])
    assert alto >= 0.0603 / 2 + 0.005


@pytest.mark.parametrize("barra", (L2, TUBO))
def test_guardar_e_ler(barra):
    p = canto(barra)
    q = gd.ler(json.loads(json.dumps(gd.guardar(p))))
    assert q.casos == p.casos and q.furos_mesa.d == p.furos_mesa.d and q.portico.angulo == ANGULO
    assert [x.nome for x in lt.montar(q).pecas] == [x.nome for x in lt.montar(p).pecas]


@pytest.mark.parametrize("trecho, muda", [
    ("fica acima do banzo", lambda p: replace(p, diagonais=[replace(p.diagonais[0], angulo=60.0)])),
    ("não cabe entre", lambda p: replace(p, diagonais=[replace(p.diagonais[0], angulo=26.0)])),
    ("não tem barras", lambda p: replace(p, diagonais=[], casos={"A": (N, 0.0, V, 0.0, M, 0.0)})),
    ("a força de cada barra", lambda p: replace(p, casos={"A": (N, 0.0, V, 0.0, M, 0.0)})),
    ("lugar da nervura", lambda p: replace(p, portico=replace(p.portico, nervura=8.0))),
    ("dê outro nome à barra «Viga»", lambda p: replace(p, diagonais=[replace(p.diagonais[0], barra=replace(p.diagonais[0].barra, nome="Viga"))])),
    ("chapa de topo parafusada", lambda p: replace(p, portico=replace(p.portico, parafusada=False))),
    ("chapa de topo parafusada", lambda p: replace(p, portico=replace(p.portico, misula=po.CORTADA)))])
def test_recusas(trecho, muda):
    with pytest.raises(lm.LigacaoInvalida, match=trecho):
        lt.montar(muda(canto()))


@pytest.mark.parametrize("ate", (None, (0.6, -0.9), (0.3, -0.9)))
def test_a_mesma_chapa_que_a_macro_desenha(ate):
    """Dois programas para a mesma chapa: a macro, com o banzo curvo de R = 12,75 m, e a conta, com ele reto na tangente. Com o montante girado, o banzo chega na mesa dele. O
    arco desce até 0,25²/(2·12,75) = 2,5 mm da tangente no trecho da chapa, e a macro arredonda o começo da barra para múltiplos de 5 mm."""
    from shapely.geometry import Polygon
    from test_chapa_de_no_no_banzo_curvo_as4q import PERFIL_I, contorno3d
    from test_macros_de_ligacao_met28 import chapa, fazer
    from test_no_do_apoio_do_banzo_curvo_as4r import tesoura

    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lgm
    g = tesoura(superior_curvo=PERFIL_I)
    g.b["M1"].angulo = math.pi / 2
    d1 = g.b["D1"]
    if ate:                                                  # a diagonal mais em pé
        d1.fim = (d1.inicio[0] + ate[0], 0.0, d1.inicio[2] + ate[1])
    t, = fazer(g, lgm.TOPO, g.b["BS1"], g.b["M1"])
    n, = fazer(g, lgm.NO, g.b["BS1"], g.b["D1"], g.b["M1"], forma=lgm.ENVOLVE, eixo=lgm.PELO_CG)
    topo, no = chapa(g, t, "CH"), chapa(g, n, "CH")
    v, auto = lgm.completos(n), gl.gerar(g.e, n).auto
    para = np.subtract(d1.fim, d1.inicio) * (1 if math.dist(d1.inicio, (0, 0, g.z)) < 0.05 else -1)
    p = canto(desce=math.degrees(math.atan2(para[2], para[0])))
    p = replace(p, t_chapa=topo.espessura, t_tala=no.espessura, folga=v["folga"], entre_furos=v["passo"], ponta=auto["borda"], altura_chapa=auto["pe"])
    p.diagonais[0].n, p.diagonais[0].vira = v["quantidade"], True      # a quina da cantoneira lançada fica para baixo
    # a chapa de topo da macro, no lugar da sugerida
    zs = contorno3d(topo)[:, 2] - g.z
    a, meio = math.radians(ANGULO), H / 2 * math.tan(math.radians(ANGULO))
    baixo, cima = (embaixo(H / 2 + p.t_chapa / 1000) + k * H / math.cos(a) for k in (0, 1))
    p = replace(p, sobra_inf=1000 * (baixo - meio - zs.min()) + 2000 * meio, sobra_sup=1000 * (zs.max() - cima))
    minha = Polygon([(q[0], q[2] + meio) for q in lt.montar(p).peca(lt.CHAPA_DE_NO).poligonos[0]])
    dela = Polygon([(q[0], q[2] - g.z) for q in contorno3d(no)])
    assert minha.difference(dela.buffer(0.005)).area < 1e-9                 # a conta não conta com chapa que o desenho não tem
    # a macro entra com o pé no banzo e corta pela face do arco: a borda dela sobra até 20 mm, e a conta fica com a solda menor
    assert 0.90 < minha.area / dela.area <= 1.0
    # nos dois, a chapa segue o banzo por pelo menos 60 mm além da de topo, mesmo com a diagonal em pé
    for x in (minha, dela):
        assert max(q[0] for q in x.exterior.coords if q[1] > embaixo(q[0]) + meio - 0.004) >= 0.094 + 0.060 * math.cos(a) - 0.002
    for q in [q for q in dela.exterior.coords[:-1] if q[0] < 0.1] + [max(dela.exterior.coords, key=lambda q: q[0])]:
        assert min(math.dist(q, r) for r in minha.exterior.coords) < 0.013          # o pé no apoio, que a macro estica com a chapa, dá até 10 mm a mais para baixo


def test_ajustar_troca_so_os_parafusos_que_reprovam():
    """D1 com 64 kN em dois parafusos de 1/2\" A307 em corte duplo: 16 kN por plano ao menos, e o plano resiste a 0,4·126,7·0,415/1,35 = 15,6 kN. Os da chapa de topo ficam como estavam."""
    from estructo.aplicacoes import ajustar_ligacao as aj
    p = canto('L 2.1/2" × 1/4"', casos={"A": (N, 0.0, V, 0.0, M, 0.0, 64.0)}, elemento=80.0)      # na de 2", o de 5/8" fica perto demais da borda
    p.furos, p.furos_mesa = replace(p.furos, classe="ASTM A307"), replace(p.furos_mesa, d=12.7, classe="ASTM A307")
    r = lm.calcular(lt.montar(p))
    assert {v.elemento for v in r.verificacoes if not v.conferencia.ok} <= {"D1-1", "D1-2"} and not r.ok
    a = aj._Ajustador(p)
    assert a.crescer(r) == "" and a.p.furos == p.furos
    assert a.p.furos_mesa.d == 15.9 and a.p.ponta >= 1.75 * 15.9 and a.p.entre_furos >= 3 * 15.9
    assert [(m.o_que, m.antes, m.depois) for m in a.mudancas()][0] == ("Parafusos da chapa de nó", '1/2" ASTM A307', '5/8" ASTM A307')


def test_o_ajuste_muda_a_classe_nos_dois_grupos():
    from estructo.aplicacoes import ajustar_ligacao as aj
    a = aj._Ajustador(canto())
    assert a._trocar_furos(12.7, "ASTM A490", "motivo", False, "furos_mesa")
    assert a.p.furos.classe == a.p.furos_mesa.classe == "ASTM A490" and a.p.furos.d == canto().furos.d
    assert {m.o_que for m in a.mudancas()} == {"Parafusos da chapa de nó", "Parafusos da chapa de topo"}


def test_a_chapa_de_no_tem_o_nome_dela_no_que_mudou():
    from estructo.aplicacoes import ajustar_ligacao as aj
    a = aj._Ajustador(canto())
    a._chapa("t_tala", "motivo")
    a._chapa("t_chapa", "motivo")
    assert [m.o_que for m in a.mudancas()] == ["Chapa de topo", "Chapa de nó"]


# --- a tela ---------------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(qtbot, monkeypatch):
    from estructo_ui.janelas import calculadora_ligacao_metalica as c
    w = c.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(w)
    w.tipo.setCurrentIndex(w.tipo.findData(lt.CANTO))
    for x in (w.viga, w.pilar):
        x.setCurrentText(W)
    w.inclinacao.setValue(100 * math.tan(math.radians(ANGULO)))
    return w


def test_a_tela_monta_o_canto(tela):
    """Do exemplo da treliça fica a barra de baixo; cada caso tem os seis esforços do banzo e a força dela, e as medidas são as sugeridas."""
    w = tela
    p = w.dados()
    assert p.tipo == lt.CANTO and [(d.barra.nome, d.angulo) for d in p.diagonais] == [("D1", -45.0)] and p.viga.nome == "Banzo"
    assert p.portico.angulo == pytest.approx(ANGULO, abs=0.03) and [len(v) for v in p.casos.values()] == [7]
    s = ct.sugerir(p.viga, p.pilar, p.diagonais, p.portico.angulo)
    assert (p.t_chapa, p.t_tala, p.furos.d, p.furos_mesa.d, p.altura_chapa, p.folga) == (s.t_chapa, s.t_tala, s.furos.d, s.furos_mesa.d, 100.0, 15.0)
    assert np.allclose(sorted(p.furos.posicoes), sorted(s.furos.posicoes), atol=0.5) and lt.montar(p)
    assert [w.casos.horizontalHeaderItem(j).text().split("\n")[0] for j in range(w.casos.columnCount())] == ["Caso", "N", "Vy", "Vz", "Mx", "My", "Mz", "N D1"]


def test_a_tela_acrescenta_e_tira_barra_com_a_coluna_dela(tela):
    w = tela
    w.barras.item(0, 2).setText("-60")
    w.acrescentar_barra()                                    # nasce na horizontal
    assert [d.angulo for d in w.dados().diagonais] == [-60.0, 0.0] and w.casos.columnCount() == 9
    w.casos.item(0, 7).setText("4")
    w.barras.setCurrentCell(1, 0)
    w.tirar_barra()
    assert w.casos.columnCount() == 8 and w.casos.item(0, 7).text() == "4"


def test_a_barra_que_fica_guarda_o_que_a_tabela_nao_mostra(tela):
    """Da treliça aberta com D1 em cima e D2 embaixo, só a D2 cabe no canto, com o lado e os furos dela, não os da D1."""
    w = tela
    um = lambda n, a, **k: lt.Diagonal(gd.barra(n, L2, "ASTM A36"), a, pecas=1, **k)  # noqa: E731
    w.abrir_dados(lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", W, "ASTM A572 Gr. 50"), diagonais=[um("D1", 45.0, vira=True, atras=True, gabarito=25.0), um("D2", -45.0)]), 5.0, 5.0)
    w.tipo.setCurrentIndex(w.tipo.findData(lt.CANTO))
    d, = w.dados().diagonais
    assert (d.barra.nome, d.angulo, d.vira, d.atras, d.gabarito) == ("D2", -45.0, False, False, None)


def test_a_tela_abre_o_que_guardou(tela):
    w, p = tela, canto(TUBO)
    w.abrir_dados(p, 5.0, 5.0)
    q = w.dados()
    assert [x.nome for x in lt.montar(q).pecas][1:3] == [x.nome for x in lt.montar(p).pecas][1:3] and q.cobre == p.cobre and q.furos.d == p.furos.d
    assert q.casos["A"] == pytest.approx(p.casos["A"], abs=0.06)
    # e de volta a outro tipo, os casos voltam a seis esforços, sem inclinação
    w.tipo.setCurrentIndex(w.tipo.findData(lt.TOPO))
    q = w.dados()
    assert q.portico is None and q.diagonais == [] and w.casos.columnCount() == 7 and q.viga.nome == "Viga"


def test_o_detalhe_do_canto_desenha_as_duas_chapas(calculado):
    from estructo.aplicacoes import ligacao_metalica_desenho as ds
    doc = ds.documento(calculado, "L1")
    texto = " ".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto)
    assert "Chapa de nó" in texto and "Chapa de topo" in texto and "CORTE A-A" in texto and "CORTE B-B" in texto
    # cada furação na peça dela: seis de 5/8" na de topo e dois de 1/2" na de nó, com a cota da borda soldada ao primeiro furo
    assert "6x ASTM A325 ø 5/8\" x 2\"" in texto and "2x ASTM A325 ø 1/2\" x 1 3/4\"" in texto
    de_no = ds.folha(calculado.ligacao, calculado.ligacao.peca(lt.CHAPA_DE_NO))
    assert [len(q) for q in de_no.filas] == [2] and len(de_no.furos) == 2 and de_no.do_canto is False


def test_o_clique_na_peca_abre_o_campo_dela(tela, qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as c
    w = tela
    qtbot.waitUntil(lambda: w._malha is not None and any(q.barra == "Banzo" for q in w._malha[0].pecas), timeout=10000)
    for nome, item in (("Banzo alma", c.VIGA), ("Pilar alma", c.PILAR), (lt.CHAPA_DE_NO, c.CHAPA)):
        w.escolher("Chapas", nome)
        assert w.item == item, nome


@pytest.mark.parametrize("n, d, abaixo", [(N, D, {"D1": 40.0}), (-30.0, 50.0, {"Viga": math.hypot(30.0, 5.0)}), (N, 45.0, {})])
def test_a_forca_minima_se_confere_barra_a_barra(n, d, abaixo):
    """45 kN (NBR 8800, 6.1.5.2) no banzo e na diagonal, cada um com a força dele."""
    p = canto(casos={"A": (n, 0.0, V, 0.0, 0.0, 0.0, d)})
    assert dict(lm.abaixo_do_minimo(lt.montar(p))) == {barra: pytest.approx(f) for barra, f in abaixo.items()}
