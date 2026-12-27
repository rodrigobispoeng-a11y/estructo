"""MET.20o: placa de base do pilar treliçado, do perfil U e da cantoneira (D-3555). Oráculos: a seção do 3D (`pf.contorno_vivo`, sem os raios), a estática e as contas nos testes."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import rigidez_ligacao as rl
from estructo.aco.secoes import secao
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import placas_de_base
from tests.test_fundacao_trelicado_met20f2 import _excentrico, _sapata, pdm

U, CANTONEIRA = 'U 6" × 12,20', 'L 4" × 1/4"'


def _p(nome, **k):
    return replace(lt.sugerir(lt.BASE, None, gd.barra("Pilar", nome, "ASTM A36")), **{"casos": {"": (0.0,) * 6}, **k})


# --- a seção ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", [U, "U 150 × 60 × 3,00", CANTONEIRA, "W 200 × 26,6"])
def test_as_chapas_do_pe_sao_as_do_perfil_do_3d(nome):
    """O contorno do 3D tem x na largura e y na altura; com Z para cima, a calculadora tem X na altura e Y contra a largura. Cada chapa engrossada tem de ficar dentro dele, e juntas dão a mesma caixa."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    fora = Polygon([(y, -x) for x, y in pf.contorno_vivo(pf.perfil(nome))])
    chapas = []
    for q in (q for q in lt.montar(_p(nome)).pecas if q.barra):
        for pol in q.poligonos:
            a, b = (pol[k][:2] for k in (0, 3)) if abs(pol[0][2] - pol[3][2]) < 1e-9 else (pol[k][:2] for k in (0, 1))
            chapas.append(LineString([a, b]).buffer(q.t / 2, cap_style="flat"))
    todas = unary_union(chapas)
    assert todas.difference(fora.buffer(1e-6)).area < 1e-9
    assert todas.area == pytest.approx(fora.area, rel=0.05)
    t = max(secao(nome).tw, secao(nome).tf)
    assert todas.bounds == pytest.approx(fora.bounds, abs=t / 2 + 1e-6)


@pytest.mark.parametrize("nome", [U, CANTONEIRA])
def test_os_filetes_acompanham_as_chapas(nome):
    g = lt.montar(_p(nome))
    pecas = {q.nome for q in g.pecas}
    assert len(g.soldas) == 2 * (len(pecas) - 1) and {s.nome.split(",")[0] for s in g.soldas} == {n.removeprefix("Pilar ") for n in pecas if n != "Placa de base"}


# --- o centro de gravidade ----------------------------------------------------------------------------------------------
def test_a_forca_normal_entra_no_centro_de_gravidade():
    """U 6\" × 12,20: xg = 12,80 mm das costas e b = 48,77: o centro fica a 24,385 − 12,80 = 11,585 mm do meio da seção, para o lado da alma, que é o +Y. Só com
    compressão e sem chumbador puxado, a resultante no concreto está embaixo dele."""
    r = lm.calcular(lt.montar(_p(U, casos={"N": (-100.0, 0.0, 0.0, 0.0, 0.0, 0.0)})))
    b = r.casos[0].base
    assert all(t < 0.01 for t, _v in b.chumbadores.values()) and b.compressao == pytest.approx(100.0, rel=1e-3)
    assert b.centro == pytest.approx((0.0, 0.011585), abs=2e-5)


@pytest.mark.parametrize("nome", [U, CANTONEIRA])
def test_as_cargas_no_corte_equivalem_aos_esforcos(nome):
    """As seis somas no centro de gravidade. Na cantoneira as duas abas se cruzam num ponto: a torção entra torcendo cada uma."""
    esforcos = (-50.0, 2.0, 5.0, 0.3, 4.0, 1.0)
    g = lt.montar(_p(nome, casos={"M": esforcos}))
    _m, areas, malha, _peca = lm.malhar(g)
    x = g.extremos[0]
    f = lm._cargas(g, malha, areas, x, esforcos).reshape(-1, 6)
    F, M = f[:, :3].sum(axis=0), f[:, 3:].sum(axis=0) + np.cross(malha.nos - x.aplicacao, f[:, :3]).sum(axis=0)
    assert np.concatenate([x.eixos @ F, x.eixos @ M]) == pytest.approx(esforcos, abs=1e-6)
    assert bool(np.abs(f[:, 3:]).max() > 0) is (nome == CANTONEIRA)


def test_a_rigidez_da_cantoneira_nao_se_mede():
    """Abas de linha média a: centro a a/4 da quina, e Iyz = 2·a·t·(a/4)·(−a/4) = −a³·t/8. Fora dos eixos principais o momento gira a barra nos dois planos."""
    s = secao(CANTONEIRA)
    a, t = s.b - s.tw / 2, s.tw
    q = rl.secao_do_corte([(np.zeros(3), np.array([0.0, a, 0.0]), t), (np.zeros(3), np.array([0.0, 0.0, a]), t)], np.zeros(3), np.eye(3))
    assert q.iyz == pytest.approx(-a ** 3 * t / 8) and q.desviada
    u = rl.secao_do_corte([(np.array([0.0, 0.0, -a]), np.array([0.0, 0.0, a]), t), *((np.array([0.0, 0.0, k * a]), np.array([0.0, a, k * a]), t) for k in (1, -1))], np.zeros(3),
                          np.eye(3))
    assert u.iyz == pytest.approx(0.0, abs=1e-15) and not u.desviada


def test_caixao_e_tubo_continuam_fora():
    with pytest.raises(lm.LigacaoInvalida, match="tem de ser perfil I, H, U ou cantoneira"):
        lt.montar(_p("TQ 100 × 3,00"))


# --- no projeto ---------------------------------------------------------------------------------------------------------
def _no_mundo(e, b, x):
    """m, na planta: onde a conta põe a força normal, levada pelos mesmos eixos em que os esforços vêm do pórtico."""
    q = x.pontas[0]
    p = replace(lt.sugerir(lt.BASE, None, gd.barra("Pilar", b.perfil, "ASTM A36")), casos={"": (0.0,) * 6})
    ext = lt.montar(p).extremos[0]
    return (np.array([q.X, q.Y, q.Z]).T @ ext.eixos @ ext.aplicacao)[:2]


def _mastro(altura=0.8, **valores):
    p, e, _viga = _excentrico(**valores)
    (q,) = cj.pilares_da_fundacao(e)
    s = _sapata(e, [q.id])
    s.altura = s.altura_borda = altura
    return p, e, q


def _bases(e):
    return [x for x in lp.lugares(e) if x.no == lgp.BASE]


@pytest.mark.parametrize("valores", [{}, {"banzo": "U 150 × 60 × 3,00"}, {"banzos": "4", "banzo": CANTONEIRA}])
def test_cada_banzo_tem_a_sua_base_na_fundacao_do_pilar(valores):
    """Banzos a 60 cm, na sapata de 2,00 m: 700 e 1.300 mm até as faces; com quatro, a 40 cm na outra direção."""
    p, e, q = _mastro(**valores)
    bases = _bases(e)
    assert {x.pecas[0] for x in bases} == {b.id for b in cj.pilares_trelicados(e)[0][0].banzos}
    outra = {(800.0, 1200.0)} if "banzos" in valores else {(1000.0, 1000.0)}
    for x in bases:
        assert x.concreto.nomes == ("S1",) and tuple(sorted(x.concreto.margens[2:])) == (700.0, 1300.0) and {tuple(sorted(x.concreto.margens[:2]))} == outra


def test_a_barra_que_chega_ao_pe_entra_na_reacao():
    """Pilar de 4 m com uma viga de 2 m em balanço no topo, 30 kN/m, e uma escora do pé à ponta da viga. Ao pé chega a carga toda, sem força horizontal, com o
    momento dela a 1 m: pela NBR 8800, Tabela 1, 1,5 · 60 = 90 kN e 90 kN·m, mais 1,25 vez os pesos. Só com o pilar faltaria a força da escora."""
    p, e, _q = _mastro()
    e.conjuntos_metalicos, e.barras_metalicas = [], [
        bm.BarraMetalica("P1", inicio=(0.0, 0.0, 0.0), fim=(0.0, 0.0, 4.0), perfil="W 200 × 35,9", funcao=bm.PILAR),
        bm.BarraMetalica("V1", inicio=(0.0, 0.0, 4.0), fim=(2.0, 0.0, 4.0), perfil="W 200 × 15,0", carga_permanente=30.0),
        bm.BarraMetalica("E1", inicio=(0.0, 0.0, 0.0), fim=(2.0, 0.0, 4.0), perfil="W 200 × 15,0")]
    pilar, viga, escora = e.barras_metalicas
    e.pavimentos[0].sapatas[-1].pilares = [pilar.id]
    (x,) = [q for q in _bases(e) if q.pecas == (pilar.id,)]
    assert x.pontas[0].outras == (escora.id,)
    esf = lp.Esforcos(p, e, pdm.portico_resolvido(p, e))
    d = esf.no_lugar(x)
    n, vy, vz, _t, _my, mz = d.valores[d.nomes.index("ELU1")]
    peso = {b.nome: secao(b.perfil).area * 77.0 * math.dist(b.inicio, b.fim) for b in e.barras_metalicas}
    assert n == pytest.approx(-(1.5 * 60.0 + 1.25 * sum(peso.values())), rel=1e-3)
    assert abs(vy) < 1e-6 and abs(vz) < 1e-6
    assert abs(mz) == pytest.approx(1.5 * 60.0 + 1.25 * (peso["V1"] + peso["E1"]), rel=1e-3)
    so = esf._na_ponta(x.pontas[0])[1][0]
    assert abs(so[0]) < 0.8 * abs(n) and abs(so[1]) > 0.05 * abs(n)


def test_combinacoes_repetidas_casam_pela_ordem():
    assert lp._mesmas_combinacoes(["A", "B", "A", "B"], ["B", "A"]) == (["A", "B", "A", "B"], [0, 1, 2, 3], [1, 0, 1, 0])
    assert lp._mesmas_combinacoes(["A", "B", "A"], ["A", "A", "B"]) == (["A", "B", "A"], [0, 1, 2], [0, 2, 1])
    assert lp._mesmas_combinacoes(["A", "C"], ["A"]) is None


def test_os_outros_banzos_sao_vizinhos_e_a_ligacao_vai_ao_3d():
    p, e, q = _mastro(banzo="U 150 × 60 × 3,00")
    lida = lj.Leitura(p, e, lp.lugares(e))
    x = lj.nova(lida, _bases(e))
    dele = gd.ler(x.entrada)
    assert sorted(abs(v.y) for no in dele.vizinhas for v in no) == [600.0, 600.0]
    x.origem, x.resultado = lgp.DIGITADOS, {"ok": True, "aproveitamento": 0.5, "governa": "Pressão no concreto", "caso": "ELU 1", "assinatura": lgp.assinatura(x.entrada)}
    e.ligacoes_projeto = [x]
    r = il.importar(e, projeto=p)
    assert r.lugares == 2 and not r.fora
    cm.aplicar(e, r.diferenca)
    placas = placas_de_base.do_pilar(e, q)                                               # as que a sapata mostra no detalhe
    assert len(placas) == 2 and placas[0].medidas == pytest.approx(sorted((dele.placa_x, dele.placa_y), reverse=True))


@pytest.mark.parametrize("perfil", [U, CANTONEIRA])
@pytest.mark.parametrize("invertida", [False, True])
@pytest.mark.parametrize("angulo", [0.0, math.pi / 2, 0.4])
def test_o_centro_de_gravidade_da_conta_e_o_do_3d(perfil, invertida, angulo):
    """A área do contorno do 3D, na planta, tem o centro onde a conta aplica a força, com qualquer giro e nos dois sentidos de lançamento. A cantoneira de cima
    para baixo é outra seção, espelhada: diz para inverter."""
    from shapely.geometry import Polygon
    p, e, _q = _mastro()
    pontas = ((2.0, 0.0, 0.0), (2.0, 0.0, 8.0))
    b = bm.BarraMetalica("P9", inicio=pontas[invertida], fim=pontas[not invertida], perfil=perfil, funcao=bm.PILAR, angulo=angulo)
    e.barras_metalicas.append(b)
    x = next(x for x in lp.lugares(e) if x.pecas == (b.id,))
    if perfil == CANTONEIRA and invertida:
        assert not x.calculavel and "inverta a barra" in x.motivo
        return
    assert x.no == lgp.BASE
    _x, largura, altura = (np.array(v) for v in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    c = Polygon(pf.contorno(pf.perfil(perfil))).centroid
    assert _no_mundo(e, b, x) == pytest.approx((c.x * largura + c.y * altura)[:2], abs=0.002)          # o contorno do U não tem a conicidade das mesas


def test_a_viga_que_passa_pelo_pe_descarrega_dos_dois_lados():
    """O pilar de 4 m com 10 kN no topo e um baldrame de aço contínuo pelo pé, 1 m para cada lado com 30 kN/m. As pontas dele, no nível da fundação, também são
    apoios engastados no pórtico: cada vão deixa metade da carga no pé, 15 kN, e os momentos dos dois lados se anulam. São 1,5 · (10 + 15 + 15) mais 1,25 vez os
    pesos, com a metade do peso do baldrame."""
    p, e, _q = _mastro()
    e.conjuntos_metalicos, e.barras_metalicas = [], [
        bm.BarraMetalica("P1", inicio=(0.0, 0.0, 0.0), fim=(0.0, 0.0, 4.0), perfil="W 200 × 35,9", funcao=bm.PILAR),
        bm.BarraMetalica("V1", inicio=(-0.5, 0.0, 4.0), fim=(0.5, 0.0, 4.0), perfil="W 200 × 15,0", carga_permanente=10.0),
        bm.BarraMetalica("B1", inicio=(-1.0, 0.0, 0.0), fim=(1.0, 0.0, 0.0), perfil="W 200 × 15,0", carga_permanente=30.0)]
    e.pavimentos[0].sapatas[-1].pilares = [e.barras_metalicas[0].id]
    (x,) = [q for q in _bases(e) if q.pecas == (e.barras_metalicas[0].id,)]
    d = lp.Esforcos(p, e, pdm.portico_resolvido(p, e)).no_lugar(x)
    pesos = sum(k * secao(b.perfil).area * 77.0 * math.dist(b.inicio, b.fim) for b, k in zip(e.barras_metalicas, (1.0, 1.0, 0.5)))
    assert d.valores[0][0] == pytest.approx(-(1.5 * 40.0 + 1.25 * pesos), rel=1e-3) and np.abs(d.valores[0][1:]).max() < 1e-6


def test_o_no_perto_do_pe_nao_soma_a_barra_duas_vezes():
    """O pilar é o único apoio: a base leva toda a carga vertical, 1,5 · (10 + 200) mais 1,25 vez os pesos, e nenhum cortante. Um toco preso à diagonal a 6,7 cm do
    pé só acrescenta o próprio peso."""
    def base(cruza):
        p, e, _q = _mastro()
        e.conjuntos_metalicos, e.barras_metalicas = [], [
            bm.BarraMetalica("P1", inicio=(0.0, 0.0, 0.0), fim=(0.0, 0.0, 4.0), perfil="W 200 × 35,9", funcao=bm.PILAR),
            bm.BarraMetalica("V1", inicio=(-0.5, 0.0, 4.0), fim=(0.5, 0.0, 4.0), perfil="W 200 × 15,0", carga_permanente=10.0),
            bm.BarraMetalica("D1", inicio=(0.0, 0.0, 0.0), fim=(2.0, 0.0, 4.0), perfil="W 200 × 15,0"),
            bm.BarraMetalica("V2", inicio=(0.0, 0.0, 4.0), fim=(2.0, 0.0, 4.0), perfil="W 200 × 15,0", carga_permanente=100.0)]
        if cruza:                                    # um toco solto na diagonal, com o nó a 6,7 cm do pé e sem carga
            e.barras_metalicas.append(bm.BarraMetalica("T1", inicio=(0.03, 0.0, 0.06), fim=(0.03, 0.2, 0.06), perfil="W 200 × 15,0"))
        e.pavimentos[0].sapatas[-1].pilares = [e.barras_metalicas[0].id]
        (x,) = [q for q in _bases(e) if q.pecas == (e.barras_metalicas[0].id,)]
        return lp.Esforcos(p, e, pdm.portico_resolvido(p, e)).no_lugar(x).valores[0]
    toda = 1.5 * (10.0 + 200.0) + 1.25 * 77.0 * (secao("W 200 × 35,9").area * 4.0 + secao("W 200 × 15,0").area * (1.0 + 2.0 + math.hypot(2.0, 4.0)))
    toco = 1.25 * 77.0 * secao("W 200 × 15,0").area * 0.2
    assert base(False)[0] == pytest.approx(-toda, rel=1e-3)
    com = base(True)
    assert com[0] == pytest.approx(-toda - toco, rel=1e-3) and np.abs(com[1:3]).max() < 1e-6                    # só cargas verticais: a base não tem cortante


def test_u_e_cantoneira_na_mesma_fundacao_contam_como_vizinhos():
    p, e, _q = _mastro()
    b = bm.BarraMetalica("P9", inicio=(0.0, 0.7, 0.0), fim=(0.0, 0.7, 8.0), perfil=U, funcao=bm.PILAR)
    e.barras_metalicas.append(b)
    e.pavimentos[0].sapatas[-1].pilares.append(b.id)
    bases = _bases(e)
    x = lj.nova(lj.Leitura(p, e, bases), [q for q in bases if q.pecas != (b.id,)][:1])
    assert "P9" in {v.nome for no in gd.ler(x.entrada).vizinhas for v in no}


# --- na tela ------------------------------------------------------------------------------------------------------------
def test_a_calculadora_lista_u_e_cantoneira_so_na_base(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    de_antes = c.pilar.currentText()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
    assert c.pilar.currentText() == de_antes and min(c.pilar.findText(n) for n in (U, CANTONEIRA)) > 0
    c.pilar.setCurrentText(U)
    assert c.dados().pilar.secao.forma == "U"
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    assert c.pilar.findText(U) < 0 and c.pilar.currentText() == de_antes


# --- a arruela do chumbador ---------------------------------------------------------------------------------------------
def test_a_arruela_do_detalhe_e_a_da_lista():
    """1\": 3 · 25,4 = 76,2, de 5 em 5 mm: 80 mm, no detalhe e na lista. Antes o detalhe tinha 99."""
    from estructo.aplicacoes import metalica_cena as mc
    from tools.bench.capturar_met21b import galpao
    projeto, e = galpao()
    f = fb.fabricacao(e, projeto.criterios)
    na_lista = {c.largura for c in f.quantas if c.prefixo == fb.ARRUELA}
    no_desenho = {round(float(np.ptp(c.faces[0][:, 0])), 3) for c in mc.montar(e, f, fb.regras(e, projeto.criterios)).arruelas}
    assert na_lista == no_desenho == {80.0}
