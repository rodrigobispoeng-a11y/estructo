"""AS.4l: a base do pilar de altura variável em «Ligações do projeto»: a seção do pé, os esforços do pórtico, o cálculo e a ida ao 3D (D-3960).

Oráculos à mão, nas docstrings: as retas das mesas, a estática da reação e a simetria do pórtico. O pilar IV 300/800 × 200 × 8 × 12,5 tem 300 mm no pé, em z = 0.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, portico
from test_ligacoes_do_projeto_altura_variavel_as4j import leitura, no_3d
from test_ligacoes_do_projeto_met29 import chapa, do_projeto, galpao

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.secoes import secao
from estructo.analitico.combinacoes import combinar
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.criterios.catalogo.metalicas import EXCENTRICIDADE
from estructo.geometria.pecas_de_aco import prismas
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf

NOME = "IV 800/300 × 200 × 8 × 12,5"                         # a maior altura primeiro, em qualquer sentido de lançamento
CONE = 0.5 / 6                                               # m/m


def base(e, b):
    (x,) = [x for x in lp.lugares(e) if x.pecas == (b.id,)]
    return x


def com_posicao(posicao, ao_contrario=False):
    g = portico(COLUNA, VIGA)
    g.C1.pos_plano = posicao                                 # com o giro do pórtico, a alma corre no eixo lateral da linha
    if ao_contrario:
        g.C1.inicio, g.C1.fim, g.C1.perfil = g.C1.fim, g.C1.inicio, pf.invertido(g.C1.perfil)
    return g


# --- o que o modelo dá à calculadora ------------------------------------------------------------------------------------
@pytest.mark.parametrize("posicao", bm.NO_PLANO)
@pytest.mark.parametrize("ao_contrario", [False, True])
def test_a_secao_do_pe(posicao, ao_contrario):
    """300 mm no pé, abrindo 0,5 m em 6. O ponto é o meio do pé, e a alma aponta para o lado em que o meio da seção de cima se afasta dele: 250 mm com uma mesa
    a prumo, zero com as duas inclinadas."""
    g = com_posicao(posicao, ao_contrario)
    x = base(g.e, g.C1)
    assert x.no == lgp.BASE and not x.motivo and x.perfis == ("", NOME)
    m, p = x.medida(1), x.pontas[0]
    assert m.altura == pytest.approx(300.0, abs=0.1) and m.cone == pytest.approx(CONE, abs=1e-5)
    q, = prismas(g.e, {g.C1.id}, inteiras=True)
    pe, topo = sorted(q.faces[:2], key=lambda f: f[0][2])
    pe, topo = ((f.min(0) + f.max(0)) / 2 for f in (pe, topo))
    assert p.o == pytest.approx(pe, abs=1e-6) and p.X == (0.0, 0.0, 1.0)
    anda = (topo - pe)[:2]
    if posicao == bm.MEIO:
        assert m.reta == lt.NENHUMA and np.linalg.norm(anda) < 1e-9
    else:
        assert m.reta == lt.CIMA and anda == pytest.approx(0.25 * np.array(p.Z)[:2], abs=1e-6)


def test_so_a_barra_pilar_que_chega_ao_nivel_mais_baixo():
    g = portico()
    assert base(g.e, g.C1).no == lgp.BASE and base(g.e, g.C1).perfis[1] == g.C1.perfil and not base(g.e, g.C1).medidas
    g.C1.inicio = (*g.C1.inicio[:2], 1.0)                    # nasce acima
    g.C2.funcao = "Barra"
    assert not [x for x in lp.lugares(g.e) if x.pecas in ((g.C1.id,), (g.C2.id,))]


def test_a_linha_inclinada_fica_de_fora_com_o_motivo():
    """Lançado pelo meio da altura, com a linha a 250 mm do prumo em 6 m."""
    g = portico(COLUNA, VIGA)
    g.C1.fim = (0.25, *g.C1.fim[1:])
    x = base(g.e, g.C1)
    assert not x.calculavel and "a prumo" in x.motivo and "posição do perfil" in x.motivo


def test_a_comparacao_dos_esforcos_usa_o_pe():
    """Duas mesas de 200 × 12,5 e a alma de 275 × 8: 7.200 mm². Zx = 2.500 · 287,5 + 8 · 275²/4 = 870.000 mm³."""
    x = base((g := portico(COLUNA, VIGA)).e, g.C1)
    rd = lp.resistencias(NOME, 345.0, x.medida(1))
    assert rd[0] == pytest.approx(7200e-6 * 345e3 / 1.1, rel=1e-4) and rd[4] == pytest.approx(870000e-9 * 345e3 / 1.1, rel=1e-4)


# --- os esforços --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("dentro", [1.0, -1.0])
@pytest.mark.parametrize("sentido", [1.0, -1.0])
@pytest.mark.parametrize("excentrico", [True, False])
def test_a_reacao_do_pe_com_a_escora(dentro, sentido, excentrico):
    """Pilar de 6 m com uma viga de 2 m em balanço no topo, 30 kN/m, e uma escora do pé à ponta dela. Ao pé chega a carga toda, sem força horizontal: 1,5 · 60 = 90 kN,
    mais 1,25 vez os pesos. O momento é em relação ao meio do pé, a 150 mm da linha lançada: a carga está a 1 m da linha, e o peso do pilar, com A(h) = 4800 + 8h mm²,
    fica a E[A·h/2]/E[A] = 284 mm dela, 134 mm do meio do pé. A carga comprime o lado dela: My é positivo, puxando o lado da mesa inclinada, quando ela está do lado
    oposto ao da viga. Com o critério da excentricidade desligado, o pórtico corre todo na linha: 1 m, e o pilar sem momento. `dentro`: para que lado a seção cresce; `sentido`: para que lado vai a viga."""
    g = portico(COLUNA, VIGA)
    c = g.C1
    c.nome, c.perfil = "P1", COLUNA
    y = c.inicio[1]
    g.e.pilares, g.e.barras_metalicas = [], [c]
    for pav in g.e.pavimentos:
        pav.vigas = []
    lado = next(k for k in bm.NO_PLANO if k != bm.MEIO and _cresce(g, c, k) * dentro > 0)
    c.pos_plano = lado
    a, b, t = c.inicio, (2.0 * sentido, y, 6.0), c.fim
    v = bm.BarraMetalica("V1", inicio=t, fim=b, perfil="W 200 × 15,0", carga_permanente=30.0)
    s = bm.BarraMetalica("E1", inicio=a, fim=b, perfil="W 200 × 15,0")
    g.e.barras_metalicas += [v, s]
    if not excentrico:
        g.projeto.criterios = [q for q in g.projeto.criterios if q.chave != EXCENTRICIDADE] + [Criterio(EXCENTRICIDADE, "Não", "edifício", g.e.id)]
    x = base(g.e, c)
    assert np.sign(x.pontas[0].Z[0]) == dentro
    d = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False)).no_lugar(x)
    n, vy, vz, _t, my, mz = d.valores[d.nomes.index("ELU1")]
    peso = {q.nome: secao(q.perfil).area * 77.0 * math.dist(q.inicio, q.fim) for q in g.e.barras_metalicas}
    assert n == pytest.approx(-(90.0 + 1.25 * sum(peso.values())), rel=2e-3)
    assert abs(vy) < 1e-6 and abs(vz) < 1e-6 and abs(mz) < 1e-6
    carga, x_carga, x_pilar = 90.0 + 1.25 * (peso["V1"] + peso["E1"]), sentido - 0.15 * dentro, 0.134 * dentro
    if not excentrico:
        x_carga, x_pilar = sentido, 0.0
    assert my == pytest.approx(-dentro * (carga * x_carga + 1.25 * peso["P1"] * x_pilar), rel=2e-3)


def _cresce(g, c, posicao) -> float:
    c.pos_plano = posicao
    q, = prismas(g.e, {c.id}, inteiras=True)
    pe, topo = sorted(q.faces[:2], key=lambda f: f[0][2])
    return float(topo[:, 0].min() + topo[:, 0].max() - pe[:, 0].min() - pe[:, 0].max())


@pytest.mark.parametrize("chegando", [False, True])
@pytest.mark.parametrize("escora, avanco, folga", [(None, 0.0, 1e-3), (0.0, 0.0, 1e-3), (0.03, 0.0, 1e-3), (None, 0.1, 0.8)])
def test_a_base_recebe_a_reacao_do_no(escora, avanco, folga, chegando):
    """Com empuxo e escora ao mesmo tempo, o que a base recebe é a reação do nó de apoio do pórtico, com o sinal trocado, levada ao meio do pé medido no sólido. A
    escora que chega 30 mm acima do pé é ligada pelo pórtico ao nó dele. Com o perfil 100 mm abaixo do nó, o cortante de 115 kN soma 11,5 kN·m; a folga ali é a do
    eixo do pórtico, que não anda os 4 mm de lado do trecho de baixo. `chegando`: a escora lançada de cima para o pé, e não a partir dele."""
    g = portico(COLUNA, VIGA, por_fora=True)
    y = g.C1.inicio[1]
    g.V1.carga_permanente = g.V2.carga_permanente = 10.0
    g.C1.ponta_inicio = avanco
    if escora is not None:
        g.e.barras_metalicas += [bm.BarraMetalica("B1", inicio=(-3.0, y, 6.0), fim=(0.0, y, 6.0), perfil="W 200 × 15,0", carga_permanente=30.0),
                                 bm.BarraMetalica("E1", inicio=(0.0, y, escora), fim=(-3.0, y, 6.0), perfil="W 200 × 15,0")]
        if chegando:
            e1 = g.e.barras_metalicas[-1]
            e1.inicio, e1.fim = e1.fim, e1.inicio
    x, resolvido = base(g.e, g.C1), portico_resolvido(g.projeto, g.e, "teste", extras=False)
    F, p = _reacao_do_no(g, x, resolvido, folga)
    assert abs(F[0]) > 80.0 and p.o[2] == pytest.approx(-avanco)


@pytest.mark.parametrize("x_pe", [0.12, -0.12])
@pytest.mark.parametrize("chegando", [False, True])
def test_a_escora_na_face_do_pilar_do_pavimento(x_pe, chegando):
    """O mesmo oráculo no pilar do pavimento, com a escora a 120 mm do centro dele, nos dois sentidos de lançamento."""
    g = galpao()
    a, b = (x_pe, 0.0, 0.0), (6.0, 0.0, 4.0)
    a, b = (b, a) if chegando else (a, b)
    g.e.barras_metalicas.append(bm.BarraMetalica("E1", inicio=a, fim=b, perfil="W 200 × 15,0", carga_permanente=5.0))
    x, resolvido = base(g.e, g.e.pilares[0]), portico_resolvido(g.projeto, g.e, "teste", extras=False)
    F, _p = _reacao_do_no(g, x, resolvido, 1e-3)
    assert -F[2] < -30.0


def _reacao_do_no(g, x, resolvido, folga):
    """Confere o lugar com a reação do nó de apoio mais perto do pé; devolve a força dela e a ponta."""
    esf, p = lp.Esforcos(g.projeto, g.e, resolvido), x.pontas[0]
    d, (snap, porcaso) = esf.no_lugar(x), resolvido[:2]
    vinculados = {v.no for v in snap.vinculos}
    no = min((q for q in snap.nos if q.id in vinculados), key=lambda q: math.dist((q.x, q.y), p.o[:2]))
    eixos = np.array([p.X, p.Y, p.Z])
    reacao = np.array(combinar(porcaso, next(c for c in esf.v.ultimas if c.nome == "ELU1")).reacoes[no.id])
    F = reacao[:3]
    M = reacao[3:] - np.cross(np.array(p.o) - (no.x, no.y, no.z), F)
    assert d.valores[d.nomes.index("ELU1")] == pytest.approx(-np.r_[eixos @ F, eixos @ M], abs=folga)
    return F, p


def test_os_dois_lados_do_portico_sao_a_mesma_base():
    """Pórtico simétrico com carga simétrica: com a alma apontando para dentro nos dois, os esforços das duas bases são os mesmos, com o mesmo sinal, e elas
    recebem um detalhe só."""
    g = portico(COLUNA, VIGA, por_fora=True)
    for v in (g.V1, g.V2):
        v.carga_permanente = 10.0
    a, b = base(g.e, g.C1), base(g.e, g.C2)
    assert a.forma == b.forma > 0 and a.pontas[0].Z == pytest.approx((1.0, 0.0, 0.0)) and b.pontas[0].Z == pytest.approx((-1.0, 0.0, 0.0))
    esf = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    da, db = esf.no_lugar(a), esf.no_lugar(b)
    k = [i for i, n in enumerate(da.nomes) if n == "ELU1"][0]
    assert da.valores[k][[0, 2, 4]] == pytest.approx(db.valores[db.nomes.index("ELU1")][[0, 2, 4]], rel=1e-3, abs=1e-3) and abs(da.valores[k][4]) > 1.0
    lida = replace(leitura(g), esforcos=esf, modelo="m1")
    novas, _saem = lj.sugerir_grupos(lida)
    (x,) = [x for x in novas if x.no == lgp.BASE and "IV" in x.entrada["pilar"]["perfil"]]
    assert len(x.lugares) == 2 and x.origem == lgp.DO_PORTICO and x.entrada["vao"] == pytest.approx(5.6, abs=0.4)
    p = gd.ler(x.entrada)
    assert p.pilar.secao.h == pytest.approx(0.3) and p.pilar.cone == pytest.approx(CONE, abs=1e-5) and p.placa_x < 600
    lt.montar(p)


# --- o cálculo ----------------------------------------------------------------------------------------------------------
def test_o_pe_com_as_duas_mesas_inclinadas():
    """Meia abertura para cada lado: à altura L da placa, os meios das mesas ficam a ±(143,75 + 1000·L·0,25/6) mm. O momento positivo puxa os chumbadores do lado +X, e
    no equilíbrio C − T = 60 kN."""
    pilar = gd.barra("Pilar", NOME, "ASTM A572 Gr. 50", 1, 6.0, 0.0, lt.NENHUMA)
    p = replace(lt.sugerir(lt.BASE, None, pilar), casos={"A": (-60.0, 0.0, 5.0, 0.0, 40.0, 0.0)}, elemento=60.0)
    g = lt.montar(p)
    alma = np.vstack(g.peca("Pilar alma").poligonos)
    t = p.t_chapa / 1000
    topo = alma[alma[:, 2] > t + 1e-6]
    alto = topo[0, 2] - t
    assert sorted(topo[:, 0]) == pytest.approx([-0.14375 - alto * 0.25 / 6, 0.14375 + alto * 0.25 / 6])
    assert g.extremos[0].aplicacao[:2] == pytest.approx((0.0, 0.0))
    r = lm.calcular(g)
    b = r.casos[0].base
    puxam = {n: f for n, (f, _v) in b.chumbadores.items() if f > 0.5}
    onde = {c.nome: c.centro[0] for c in g.base.chumbadores}
    assert r.casos[0].fator == 1.0 and puxam and all(onde[n] > 0 for n in puxam)
    assert b.compressao - sum(f for f, _v in b.chumbadores.values()) == pytest.approx(60.0, rel=0.01)


def test_ajustar_ate_passar_guarda_o_pe():
    """O detalhe entregue atende, refeito do zero, e o pilar continua o mesmo."""
    p = lt.sugerir(lt.BASE, None, gd.barra("Pilar", NOME, "ASTM A572 Gr. 50", 1, 6.0))
    p.casos, p.elemento = {"A": (-60.0, 0.0, 10.0, 0.0, 130.0, 0.0)}, 60.0
    a = aj.ajustar(p, 1.0, 6.0)
    q = gd.ler(gd.guardar(a.parametros))
    assert a.ok and a.mudancas and q.pilar == p.pilar and lm.calcular(lt.montar(q)).ok


# --- a ida ao 3D --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("posicao", bm.NO_PLANO)
def test_vai_ao_3d_igual_ao_calculado(posicao):
    """A placa fica centrada no pé, com o comprimento na direção da alma, e os chumbadores nas posições da conta."""
    g = com_posicao(posicao)
    x = base(g.e, g.C1)
    p = gd.ler(lj.nova(leitura(g), [x]).entrada)
    p.casos = {"ELU 1": (-60.0, 0.0, 5.0, 0.0, 20.0, 0.0)}
    y, m = no_3d(g, p, x)
    o, Z, Y = (np.array(v) for v in (x.pontas[0].o, x.pontas[0].Z, x.pontas[0].Y))
    c = chapa(g, m)
    cantos = np.array([c.ponto(a, b, 0.0) for a, b in c.contorno]) - o
    assert np.ptp(cantos @ Z) == pytest.approx(p.placa_x / 1000, abs=1e-6) and np.ptp(cantos @ Y) == pytest.approx(p.placa_y / 1000, abs=1e-6)
    assert (cantos.min(0) + cantos.max(0))[:2] == pytest.approx((0.0, 0.0), abs=1e-6)
    furos = np.array(next(q for q in g.e.parafusos_metalicos if q.id == m.criadas["CB"]).lugares) - o
    assert sorted((round(float(f @ Z), 4), round(float(f @ Y), 4)) for f in furos) == sorted((round(a / 1000, 4), round(b / 1000, 4)) for a, b in p.furos.posicoes)
    assert il.situacao(g.e, do_projeto(g, y.id)).nome == il.NO_3D


def test_mudar_a_altura_desatualiza_e_reler_acerta():
    g = com_posicao(bm.DIREITA)
    x = base(g.e, g.C1)
    y, _m = no_3d(g, gd.ler(lj.nova(leitura(g), [x]).entrada), x)
    assert lj.reler(leitura(g), y).entrada == y.entrada
    g.C1.perfil = "IV 400/800 × 200 × 8 × 12,5"
    assert il.situacao(g.e, y).nome == il.DESATUALIZADA
    g.C1.perfil = COLUNA
    g.C1.fim = (*g.C1.fim[:2], 3.0)
    motivo = il.situacao(g.e, y).motivo                      # a mesma abertura em metade da altura: 0,5 m em 3
    assert "167" in motivo and "83" in motivo, motivo
    g.C1.fim = (*g.C1.fim[:2], 6.0)
    g.C1.pos_plano = bm.MEIO
    s = il.situacao(g.e, y)
    assert s.nome == il.DESATUALIZADA and "do pilar que segue reta" in s.motivo
    z = lj.reler(leitura(g), y)
    assert z.entrada["pilar"]["reta"] == lt.NENHUMA and il.situacao(g.e, z).nome == il.A_DIMENSIONAR


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_a_mesa_reta_na_calculadora(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    visivel = lambda: c.secoes[cj.PILAR].layout_conteudo.itemAt(0).layout().isRowVisible(c.reta_pilar)  # noqa: E731
    c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
    assert not visivel()
    c._por_perfil(c.pilar, NOME)
    assert visivel() and c.dados().pilar.reta == lt.CIMA
    c.reta_pilar.setCurrentIndex(c.reta_pilar.findData(lt.NENHUMA))
    p = c.dados()
    assert p.pilar.reta == lt.NENHUMA and p.pilar.secao.h == pytest.approx(0.3) and c.atualizar_previa()
    p = replace(p, casos={"A": (-60.0, 0.0, 5.0, 0.0, 20.0, 0.0)})
    c.abrir_dados(p, 5.0, 5.0)
    assert gd.guardar(c.dados(), 5.0, 5.0) == gd.guardar(p, 5.0, 5.0)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    assert not visivel()


@pytest.mark.parametrize("posicao, reta", [(bm.DIREITA, lt.CIMA), (bm.MEIO, lt.NENHUMA)])
def test_aberta_pelo_projeto(qtbot, posicao, reta):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    g = com_posicao(posicao)
    g.C2.pos_plano = g.C1.pos_plano
    j.definir_projeto(g.projeto)
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = next(x for x in g.e.ligacoes_projeto if x.no == lgp.BASE and "IV" in x.entrada["pilar"]["perfil"])
    j.ligacoes.abrir(x.id)
    v = j.ligacoes.calculadoras[x.id]
    try:
        assert not v.mudada and "Não vai ao 3D" not in v.calc.faixa.texto.text(), v.calc.faixa.texto.text()
        assert v.calc.reta_pilar.currentData() == reta and "300" in v.calc.ponta_pilar.currentText()
        assert not any(w.isEnabled() for w in (v.calc.pilar, v.calc.variavel_pilar, v.calc.ponta_pilar, v.calc.comprimento_pilar, v.calc.reta_pilar))
    finally:
        j.ligacoes.fechar()
