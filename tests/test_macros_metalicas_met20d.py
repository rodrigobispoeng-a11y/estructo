"""MET.20d: macros de tesoura, terças, contraventamentos e pilar treliçado.

Oráculos à mão: a geometria de cada macro, a carga das terças por faixa de influência e o banzo no meio do vão da tesoura pelo equilíbrio
da seção (N·h = M).
"""
import copy
import math
from dataclasses import replace

import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio, validar
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.processamento import assinaturas

VAO, PASSO, H = 12.0, 5.0, 6.0


def _galpao(porticos: int = 4):
    """Pórticos de 12 m a cada 5 m, pilares de 6 m e uma viga ligando os topos de cada lado."""
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", H, H, "Cobertura")
    e = Edificio(nome="Galpão", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    p = Projeto(obra=Obra("Galpão", autores=["A"]))
    adicionar_edificio(p, e)
    for j in range(porticos):
        for x in (0.0, VAO):
            q = el.Pilar(nome=f"P{len(e.pilares) + 1}", x=x, y=j * PASSO, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
            q.lances = [el.LancePilar(c.id, perfil="HP 250 × 62,0")]
            e.pilares.append(q)
    for lado in (0, 1):
        c.vigas.append(el.Viga(nome=f"V{lado + 1}", pontos=[(lado * VAO, j * PASSO) for j in range(porticos)], perfil="W 200 × 15,0",
                               apoios=[q.id for q in e.pilares[lado::2]]))
    return p, e


def _por(e, tipo, pontos=(), base=(), u=(1.0, 0.0, 0.0), normal=(0.0, 1.0, 0.0), **valores):
    if tipo == cj.TERCAS:                                    # as contas daqui são com uma terça só na cumeeira; com duas: test_tercas_na_cumeeira_as9n
        valores.setdefault("cumeeira", cj.UMA)
        valores.setdefault("calha", cj.UMA)
    if tipo == cj.AREA:                                      # e com a laje até a linha marcada; até a ponta da mesa: test_fixacoes_kingspan_as2z7
        valores.setdefault("borda", cj.NA_MARCA)
    c = cj.ConjuntoMetalico(cj.proximo_nome(e, tipo), tipo, list(pontos), u, normal, list(base), valores)
    cm.aplicar(e, cj.lancar(e, c))
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


def _tesoura(e, **valores):
    """Com a alma dos banzos de pé e o montante do apoio em W, os dos oráculos destes testes; a deitada, com as cantoneiras em U, está em
    test_tesoura_em_u_met37, e o montante do apoio com o perfil do banzo, em test_montante_do_apoio_met37d."""
    return _por(e, cj.TESOURA, [(0.0, 0.0, H), (VAO, 0.0, H)], **{"quantidade": 4, "alma": "De pé", **({} if "perfil_apoio" in valores else {"montante_do_apoio": "W 150 × 22,5"}), **valores})


def _das(e, conjunto) -> dict:
    por_id = {b.id: b for b in e.barras_metalicas}
    return {k: por_id[i] for k, i in conjunto.barras.items()}


def _superiores(conjunto, repeticao: int = 1) -> list[str]:
    return [i for k, i in conjunto.barras.items() if k.startswith(f"{repeticao}|BS")]


def _completo(**valores):
    p, e = _galpao()
    t = _tesoura(e, **valores)
    tercas = _por(e, cj.TERCAS, base=_superiores(t))
    cobertura = _por(e, cj.COBERTURA, base=_superiores(t))
    vertical = _por(e, cj.VERTICAL, [(0.0, 0.0, 0.0), (0.0, PASSO, 0.0), (0.0, PASSO, H), (0.0, 0.0, H)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
                    quantidade=2, afastamento=VAO)
    return p, e, t, tercas, cobertura, vertical


# --- geometria ------------------------------------------------------------------------------------------------------
def test_tesoura_de_duas_aguas():
    _p, e = _galpao()
    b = _das(e, _tesoura(e))
    # 12 m a cada 1,50 m: 8 painéis, 9 montantes e 8 diagonais; dois banzos superiores retos e um inferior; quatro vezes
    assert len(b) == 4 * (9 + 8 + 3)
    assert b["1|BS1"].inicio == pytest.approx((0.0, 0.0, 6.5)) and b["1|BS1"].fim == pytest.approx((6.0, 0.0, 7.1))          # 0,50 + 10 % de 6 m
    assert b["4|BI1"].inicio == pytest.approx((0.0, 15.0, 6.0)) and b["4|BI1"].fim == pytest.approx((12.0, 15.0, 6.0))
    assert b["2|M5"].inicio == pytest.approx((6.0, 5.0, 6.0)) and b["2|M5"].fim == pytest.approx((6.0, 5.0, 7.1))
    # Pratt: a diagonal desce para o meio do vão
    assert {b["1|D1"].inicio, b["1|D1"].fim} == {(0.0, 0.0, 6.5), (1.5, 0.0, 6.0)}
    # o montante do apoio continua o pilar: engastado embaixo e articulado em cima
    assert not b["1|M1"].articulada_inicio and b["1|M1"].articulada_fim and b["1|M1"].perfil == "W 150 × 22,5"
    assert b["1|BS1"].nome == "TS1.1-BS1" and b["1|BS1"].funcao == "Banzo" and b["1|BI1"].funcao == "Banzo inferior"


@pytest.mark.parametrize("contorno, trelicado, altura, passo", [
    (cj.DUAS_AGUAS, "Pratt", 0.0, 1.5), (cj.DUAS_AGUAS, "Warren", 0.5, 1.5), (cj.UMA_AGUA, "Howe", 0.5, 1.5), (cj.PARALELOS, "X", 1.0, 1.5),
    (cj.PARALELOS, "K", 1.0, 1.5), (cj.ARCO, "Pratt", 0.5, 1.5), (cj.DUAS_AGUAS, "Fink", 0.5, 1.5)])
def test_o_painel_do_banzo_superior_nao_passa_do_pedido(contorno, trelicado, altura, passo):
    v = {**cj.padroes(cj.TESOURA), "contorno": contorno, "trelicado": trelicado, "altura": altura, "painel": passo}
    t = cj._trelica(v, VAO)
    xs = sorted(t.nos[k][0] for k in t.superior)
    assert max(b - a for a, b in zip(xs, xs[1:])) == pytest.approx(1.5)


def test_uma_agua_sobe_do_primeiro_para_o_segundo_ponto_com_beiral():
    _p, e = _galpao()
    b = _das(e, _tesoura(e, contorno=cj.UMA_AGUA, quantidade=1, beiral=1.0))
    # 0,50 m no pé e 0,50 + 10 % de 12 m no alto; o beiral segue a inclinação
    assert b["BS1"].inicio == pytest.approx((-1.0, 0.0, 6.4)) and b["BS1"].fim == pytest.approx((13.0, 0.0, 7.8))


def test_tercas_nos_nos_com_a_carga_da_faixa():
    _p, e, _t, tercas, *_ = _completo()
    b = _das(e, tercas)
    assert len(b) == 9 * 3                                 # nove nós, três vãos, biapoiadas; a da cumeeira é uma só
    linhas = sorted({(round(x.inicio[0], 3), round(x.inicio[2], 3)) for x in b.values()})
    assert linhas[0] == (0.0, 6.5) and linhas[4] == (6.0, 7.1) and linhas[8] == (12.0, 6.5)
    meio = next(x for x in b.values() if abs(x.inicio[0] - 3.0) < 1e-6)
    borda = next(x for x in b.values() if abs(x.inicio[0]) < 1e-6)
    assert meio.carga_variavel == pytest.approx(0.25 * 1.5) and borda.carga_variavel == pytest.approx(0.25 * 0.75)          # em planta
    assert meio.carga_permanente == pytest.approx(0.10 * 1.5 * math.sqrt(1.01))                                            # na inclinada
    # de pé na água: a altura da seção fica normal ao telhado (sobe 1 em 10)
    assert abs(math.degrees(meio.angulo)) == pytest.approx(math.degrees(math.atan(0.1)), abs=1e-3)


def test_contraventamento_da_cobertura_nos_vaos_extremos():
    _p, e, _t, _tr, cobertura, _cv = _completo()
    b = _das(e, cobertura)
    # água de 6,03 m por vão de 5 m: um painel quase quadrado por água, duas diagonais, duas águas, dois vãos
    assert len(b) == 8 and all(x.so_tracao and x.funcao == "Contraventamento" for x in b.values())
    ys = {tuple(sorted((x.inicio[1], x.fim[1]))) for x in b.values()}
    assert ys == {(0.0, 5.0), (10.0, 15.0)}
    assert all(math.dist(x.inicio, x.fim) == pytest.approx(math.sqrt(36.36 + 25.0)) for x in b.values())


def test_contraventamento_vertical_e_os_arranjos():
    _p, e, *_resto, vertical = _completo()
    b = _das(e, vertical)
    assert len(b) == 4 and {x.inicio[0] for x in b.values()} == {0.0, 12.0}
    assert all(math.dist(x.inicio, x.fim) == pytest.approx(math.sqrt(61.0)) and x.so_tracao for x in b.values())
    cantos = vertical.pontos
    v = cj.gerar(cj.ConjuntoMetalico(tipo=cj.VERTICAL, pontos=cantos, parametros={"arranjo": cj.V_INVERTIDO, "topo": True}))
    pontas = [q for x in v.values() for q in (x.inicio, x.fim)]
    assert pontas.count((0.0, 2.5, 6.0)) >= 2 and not any(x.so_tracao for x in v.values())


@pytest.mark.parametrize("banzos, trelicado, quantas", [
    # 6 m em painéis de 0,60 m: 10 níveis
    ("2", cj.ZIGUE, 2 + 10 + 1), ("2", cj.MONTANTES, 2 + 10 + 10), ("2", cj.TRAVESSAS, 2 + 10), ("4", cj.ZIGUE, 4 + 4 * 11)])
def test_pilar_trelicado(banzos, trelicado, quantas):
    _p, e = _galpao()
    b = _das(e, _por(e, cj.PILAR, [(6.0, 0.0, 0.0), (6.0, 0.0, 6.0)], banzos=banzos, trelicado=trelicado))
    assert len(b) == quantas
    fundo = 0.2 if banzos == "4" else 0.0
    pes = {tuple(round(c, 6) + 0.0 for c in b[f"BZ{k + 1}"].inicio) for k in range(int(banzos))}
    assert pes == {(5.7, -fundo, 0.0), (6.3, -fundo, 0.0), (5.7, fundo, 0.0), (6.3, fundo, 0.0)}


def test_o_pilar_trelicado_pode_marcar_o_banzo():
    c = cj.ConjuntoMetalico(tipo=cj.PILAR, pontos=[(0.0, 0.0, 6.0), (0.0, 0.0, 0.0)], parametros={"linha": cj.BANZO_1})
    b = cj.gerar(c)
    assert b["BZ1"].inicio == (0.0, 0.0, 0.0) and b["BZ2"].inicio == (0.6, 0.0, 0.0)


@pytest.mark.parametrize("tipo, pontos, valores, motivo", [
    (cj.TESOURA, [(0, 0, 6), (0.2, 0, 6)], {}, "50 cm"), (cj.TESOURA, [(0, 0, 6), (12, 0, 7)], {}, "mesma cota"),
    (cj.TESOURA, [(0, 0, 6), (12, 0, 6)], {"painel": -1.0}, ""), (cj.PILAR, [(0, 0, 0), (0, 0, 0.1)], {}, "50 cm"),
    (cj.TESOURA, [(0, 0, 6), (12, 0, 6)], {"diagonal": "W 9999"}, ""), (cj.TERCAS, [], {}, "")])
def test_recusa_com_motivo(tipo, pontos, valores, motivo):
    _p, e = _galpao()
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        cj.lancar(e, cj.ConjuntoMetalico("X1", tipo, pontos, parametros=valores))


def test_sugestao_de_repeticao_pelos_pilares():
    _p, e = _galpao()
    vistas = {v.nome: v for v in vt.prontas(e)}
    quantos, passo = cj.porticos_paralelos(vistas["Pilares P1, P2"], e.pilares)
    assert quantos == 4 and abs(passo) == 5.0
    n = vistas["Pilares P1, P2"].normal
    assert n[1] * passo == pytest.approx(5.0)              # para o lado dos outros pórticos
    assert cj.porticos_paralelos(vistas["Pilares P3, P4"], e.pilares) is None                # no meio deles
    assert cj.porticos_paralelos(vistas["Cobertura"], e.pilares) is None


# --- no edifício ----------------------------------------------------------------------------------------------------
def test_mudar_um_parametro_refaz_no_lugar_e_leva_as_tercas():
    p, e, t, tercas, *_ = _completo()
    antes, ids = copy.deepcopy(e), dict(t.barras)
    h = cm.Historico(p)
    h.executar(cj.lancar(e, replace(t, parametros={**t.parametros, "inclinacao": 0.2})))
    t2 = next(c for c in e.conjuntos_metalicos if c.id == t.id)
    assert t2.barras == ids                                # as mesmas barras, com os mesmos ids
    assert _das(e, t2)["1|BS1"].fim == pytest.approx((6.0, 0.0, 7.7))
    de_cima = _das(e, next(c for c in e.conjuntos_metalicos if c.id == tercas.id))
    assert max(b.inicio[2] for b in de_cima.values()) == pytest.approx(7.7)
    assert not [x for x in validar(p) if x.severidade == "erro"]
    h.desfazer()
    assert e == antes


def test_menos_paineis_apaga_as_barras_que_sobram():
    _p, e = _galpao()
    t = _tesoura(e, quantidade=1)
    cm.aplicar(e, cj.lancar(e, replace(t, parametros={**t.parametros, "painel": 3.0})))
    t, = e.conjuntos_metalicos
    assert len(t.barras) == len(e.barras_metalicas) == 5 + 4 + 3                             # 4 painéis de 3 m


def test_barra_que_ja_existe_no_lugar_nao_entra_de_novo():
    _p, e, t, *_ = _completo()
    n = len(e.barras_metalicas)
    with pytest.raises(cm.ComandoRecusado, match="já existem"):
        _tesoura(e)
    assert len(e.barras_metalicas) == n


def test_mover_girar_copiar_apagar_e_soltar():
    p, e, t, *_ = _completo()
    h = cm.Historico(p)
    todos = [*(b.id for b in e.barras_metalicas), *(q.id for q in e.pilares), *(v.id for v in e.pavimentos[1].vigas)]
    antes = copy.deepcopy(e)
    h.executar(cm.mover(e, todos, 3.0, 1.0))
    t2 = e.conjuntos_metalicos[0]
    assert t2.pontos[0] == pytest.approx((3.0, 1.0, 6.0))
    # a macro movida, refeita com os mesmos parâmetros, não muda nada
    assert not cj.lancar(e, t2).alterados and not cj.lancar(e, t2).criados
    h.desfazer()
    assert e == antes
    h.executar(cm.girar(e, todos, (0.0, 0.0), math.pi / 2))
    t2 = e.conjuntos_metalicos[0]
    assert t2.pontos[1] == pytest.approx((0.0, 12.0, 6.0)) and t2.normal == pytest.approx((-1.0, 0.0, 0.0))
    d = cj.lancar(e, t2)
    assert not d.criados and not d.apagados
    h.desfazer()
    ids = list(t.barras.values())
    h.executar(cm.copiar(e, ids, 0.0, 40.0))
    copia = e.conjuntos_metalicos[-1]
    assert copia.tipo == cj.TESOURA and copia.id != t.id and copia.pontos[0] == pytest.approx((0.0, 40.0, 6.0))
    assert not set(copia.barras.values()) & set(ids) and set(copia.barras.values()) <= {b.id for b in e.barras_metalicas}
    h.executar(cm.apagar(e, copia.barras.values()))        # sem barra nenhuma, a macro vai junto
    assert e == antes
    n = len(e.barras_metalicas)
    h.executar(cm.apagar(e, [t.id]))                       # soltar: só a macro sai
    assert len(e.barras_metalicas) == n and len(e.conjuntos_metalicos) == 3


def test_arquivo_e_assinatura():
    p, e, *_ = _completo()
    volta = de_dicionario(para_dicionario(p)).edificios[0]
    assert volta.conjuntos_metalicos == e.conjuntos_metalicos
    antes = assinaturas(e)
    e.conjuntos_metalicos.clear()                          # soltar as macros não muda o que se calcula
    assert assinaturas(e) == antes


# --- no pórtico -----------------------------------------------------------------------------------------------------
def test_banzo_no_meio_do_vao_pelo_equilibrio_da_secao():
    """Tesoura do segundo pórtico só com as terças: 0,25 kN/m² em 5 m dão w = 1,25 kN/m, levada aos nós a cada 1,50 m. Corte junto da cumeeira,
    momentos no nó de baixo (h = 1,10 m): N·h/raiz(1,01) = w·L²/8 menos o momento que o pilar segura no apoio (o empuxo passa pelo nó)."""
    p, e = _galpao()
    t = _tesoura(e)
    _por(e, cj.TERCAS, base=_superiores(t))
    snap = pdm.portico_resolvido(p, e)[0]
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
    r, b = ss.resolver_snapshot(snap, "Variável"), _das(e, t)
    xyz = {n.id: (n.x, n.y, n.z) for n in snap.nos}

    def na_ponta(barra, ponto):
        """Os seis esforços da peça na ponta que chega ao ponto."""
        for x in snap.barras:
            if x.origem[0].elemento_id == barra.id:
                for no, corte in ((x.no_i, slice(0, 6)), (x.no_j, slice(6, 12))):
                    if math.dist(xyz[no], ponto) < 1e-6:
                        return r.esforcos[x.id][corte]
    n = abs(na_ponta(b["2|BS1"], (6.0, 5.0, 7.1))[0])
    preso = max(map(abs, na_ponta(b["2|M1"], (0.0, 5.0, 6.0))[4:6]))                           # o banzo inferior chega articulado
    assert 0 < preso < 5
    assert n * 1.10 / math.sqrt(1.01) == pytest.approx(1.25 * 12 ** 2 / 8 - preso, rel=0.01)


def test_reacao_vertical_da_sobrecarga():
    """0,25 kN/m² × 12 m × 15 m = 45 kN, inteiros nos oito pilares."""
    p, e, *_ = _completo()
    snap = pdm.portico_resolvido(p, e)[0]
    r = ss.resolver_snapshot(snap, "Variável")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(45.0, rel=1e-6)


def test_comprimentos_de_flambagem_e_avisos():
    p, e, t, *_ = _completo()
    _por(e, cj.PILAR, [(6.0, -4.0, 0.0), (6.0, -4.0, 6.0)])
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    por_nome = {q.nome: q for q in r.perfis}
    banzo, inferior = por_nome["TS1.2-BS1"], por_nome["TS1.2-BI1"]
    # no plano da treliça, entre os montantes; fora dele, da borda à cumeeira: são os nós do contraventamento
    assert banzo.flambagem == pytest.approx((1.5 * math.sqrt(1.01), 6 * math.sqrt(1.01)), abs=1e-3)
    assert inferior.flambagem == pytest.approx((1.5, 12.0), abs=1e-3)                        # nada segura o banzo inferior de lado
    assert por_nome["PT1"].tipo == "Pilar treliçado"                                         # o conjunto, desde o MET.20f
    snap = pdm.portico_resolvido(p, e)[0]
    assert any("PT1-BZ1" in d.mensagem and "D-3142" in d.mensagem for d in snap.diagnosticos)


# --- na tela --------------------------------------------------------------------------------------------------------
def test_macro_pela_vista_de_trabalho(qtbot):
    from PySide6.QtCore import QPoint, Qt
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e = _galpao()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.TESOURA)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P2"))
    w.quadro.grab()
    assert w.painel.isVisible() and w.painel.valores()["quantidade"] == 4                    # os quatro pórticos iguais

    def clicar(ponto):
        q = w.quadro.na_tela(ponto)
        qtbot.mouseClick(w.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(q.x()), round(q.y())))
    clicar((0.0, 6.0))
    assert len(w.quadro.previa_do_traco((0.0, 0.0, 6.0), (12.0, 0.0, 6.0))) == 80
    clicar((12.0, 6.0))
    assert len(e.barras_metalicas) == 80 and w.macro.nome == "TS1" and w.painel.botao_apagar.isVisible()
    # terças clicando num banzo
    w.usar(cj.TERCAS)
    clicar((3.0, 6.81))
    assert w.painel.resumo.text().startswith("30 barras")        # três vãos de cinco terças por água, com uma de cada lado da cumeeira
    w.painel.botao_aplicar.click()
    assert [c.nome for c in e.conjuntos_metalicos] == ["TS1", "TR1"]
    # clicar numa barra da tesoura abre os parâmetros dela; mudar e aplicar refaz as duas macros
    clicar((1.5, 6.0))
    assert w.macro.nome == "TS1" and not w.painel.botao_aplicar.isEnabled()
    w.painel.campos["trelicado"].definir_valor("Howe")
    w.painel.campos["inclinacao"].definir_valor(0.2)
    w.painel._ao_mudar()
    w.painel.botao_aplicar.click()
    assert e.conjuntos_metalicos[0].parametros["trelicado"] == "Howe"
    assert max(b.fim[2] for b in e.barras_metalicas if b.funcao == "Terça") == pytest.approx(7.7 - 0.15 * 0.2 / math.sqrt(1.04), abs=1e-5)      # a 15 cm da cumeeira
    janela.desfazer_modelo()
    w.recarregar()
    assert w.painel.valores()["trelicado"] == "Pratt"
    w.painel.botao_soltar.click()
    assert [c.nome for c in e.conjuntos_metalicos] == ["TR1"] and len(e.barras_metalicas) == 110 and not w.painel.isVisible()


def test_tercas_continuas_sobre_tesouras_nao_soltam_o_portico():
    """As pontas da linha são presas só pela alma, como nos outros apoios; engastadas no banzo articulado, a terça girava solta e o pórtico não resolvia."""
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _galpao()
    tercas = _das(e, _por(e, cj.TERCAS, base=_superiores(_tesoura(e)), apoio=cj.CONTINUAS))
    assert all(b.articulada_inicio and b.articulada_fim for b in tercas.values())
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert len([q for q in r.perfis if q.tipo == "Terça"]) >= len(tercas) and any(q.verificado for q in r.perfis)
