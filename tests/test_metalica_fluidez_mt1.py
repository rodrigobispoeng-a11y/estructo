"""MT.1/MT.2: o que a metálica guarda de um comando para o outro dá o mesmo que a conta feita do zero."""
from __future__ import annotations

import gc
import math
import random
from concurrent.futures import CancelledError
from dataclasses import replace

import numpy as np
import pytest
from test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura

from estructo.aco import ligacao_mef as lm
from estructo.aplicacoes import detalhar
from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.guardados import Guardados
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import vistas_trabalho as vt


@pytest.fixture
def obra():
    p, e = _galpao(3)
    _por(e, cj.TERCAS, base=_superiores(_tesoura(e, quantidade=3)))
    cm.aplicar(e, lgm.lancar(e, gl.candidatas(e, lgm.BASE, [q.id for q in e.pilares], {})))
    return p, e, cm.Historico(p)


def _limpar() -> None:
    for x in gc.get_objects():
        if isinstance(x, Guardados):
            x.limpar()


def _lido(e) -> tuple:
    v = next(v for v in vt.prontas(e) if v.grupo == vt.ALINHAMENTO)
    c, d = av.conteudo(e, v), e3.estrutura(e)
    with pa.lendo(e):
        pegas = [pa.pegas(e, g) for g in e.parafusos_metalicos]
    return repr(av.prontos(e)), repr(c), repr((d.pecas, d.nos, d.detalhes, sorted(d.apoiam))), repr(pegas)


def test_depois_de_cada_comando_o_guardado_e_igual_ao_feito_do_zero(obra):
    _p, e, h = obra
    _limpar()
    lidos = [_lido(e)]
    assert len(e.chapas_metalicas) >= 6 and len(e.parafusos_metalicos) >= 6
    terca = next(b for b in e.barras_metalicas if b.funcao == "Terça")
    comandos = (lambda: cm.mover(e, [e.pilares[1].id], 0.07, 0.0), lambda: cm.alterar(e, terca.id, perfil="Ue 200 × 75 × 25 × 3,00"),
                lambda: cm.alterar(e, terca.id, nome="T outra"), lambda: cm.apagar(e, [terca.id], propagar=True))
    for comando in comandos:
        h.executar(comando())
        guardado = _lido(e)
        _limpar()
        assert guardado == _lido(e)
        assert guardado != lidos[-1], len(lidos)                     # o comando aparece
        lidos.append(guardado)
    for antes in lidos[-2::-1]:
        h.desfazer()
        assert _lido(e) == antes


def test_guardado_separa_pelo_valor_e_larga_o_mais_antigo():
    g, feitos = Guardados(2), []

    def pedir(chave):
        return g(repr(chave), lambda: feitos.append(chave) or chave)
    pedir(0.0), pedir(-0.0), pedir(0.0)
    assert [math.copysign(1, x) for x in feitos] == [1, -1]          # 0,0 e −0,0 são entradas diferentes
    pedir(5.0)                                                       # cabe duas: sai o −0,0, usado há mais tempo
    assert repr(0.0) in g and repr(-0.0) not in g


def test_encostam_e_a_folga_ate_o_contato(obra):
    _p, e, _h = obra
    ps = pa.prismas(e)
    pares = [(x, y) for k, x in enumerate(ps) for y in ps[k + 1:] if np.all(x.caixa[0] <= y.caixa[1] + 0.05) and np.all(y.caixa[0] <= x.caixa[1] + 0.05)][:60]
    respostas = [pa.encostam([x], [y]) for x, y in pares]
    assert respostas == [pa.folga([x], [y]) <= pa.CONTATO for x, y in pares] and len(set(respostas)) == 2


def test_parafusos_acham_as_pecas_lidas_juntas_ou_uma_a_uma(obra):
    _p, e, _h = obra
    soltos = [[x.id for x in pa._perto(e, g)] for g in e.parafusos_metalicos]
    with pa.lendo(e):
        juntos = [[x.id for x in pa._perto(e, g)] for g in e.parafusos_metalicos]
        novo = replace(e.parafusos_metalicos[0], id="outro")         # o que ainda não está no edifício
        assert [x.id for x in pa._perto(e, novo)] == soltos[0]
    assert juntos == soltos and all(soltos)


def test_por_lugar_nao_perde_quem_esta_perto_e_esquece_quem_saiu(obra):
    _p, e, _h = obra
    lugar = gl.PorLugar(e)
    for g in e.parafusos_metalicos:
        p = np.array(g.lugares[0])
        perto = {x.id for x in e.parafusos_metalicos if any(np.all(np.abs(np.array(q) - p) <= 0.3) for q in x.lugares)}
        assert perto <= {x.id for x in lugar.perto(True, [p], 0.3)}
    lugar.tirar([e.parafusos_metalicos[0].id])
    assert e.parafusos_metalicos[0].id not in {x.id for x in lugar.perto(True, [e.parafusos_metalicos[0].lugares[0]], 0.3)}


def test_camera_em_bloco_igual_a_ponto_por_ponto(obra):
    _p, e, _h = obra
    c = e3.Camera()
    lida = e3.estrutura(e)
    c.enquadrar(lida.pontos)
    pontos = [n.ponto for n in lida.nos]
    na_tela, fundo = c.em_bloco(np.array(pontos))
    assert na_tela == pytest.approx(np.array([c.na_tela(p) for p in pontos])) and fundo == pytest.approx([c.fundo(p) for p in pontos])


def test_estrutura_com_layers_e_a_lida_inteira_sem_o_que_esta_oculto(obra):
    _p, e, _h = obra
    inteira = e3.estrutura(e)

    def mostra(p) -> bool:
        return p.tipo != "Barra"
    parte = e3.so_o_que_aparece(inteira, mostra)
    assert repr(parte) == repr(e3.estrutura(e, mostra=mostra))
    assert {x.peca.tipo for x in parte.pecas} == {"Pilar", "Viga"} and len(parte.nos) < len(inteira.nos)
    assert e3.so_o_que_aparece(inteira, None) is inteira


def test_copia_do_desenho_e_igual_e_independente(obra):
    p, e, _h = obra
    d = e.chapas_metalicas[0]
    outra = detalhar._copia(d)
    assert repr(outra) == repr(d) and outra is not d
    outra.contorno[0] = (9.0, 9.0)
    assert d.contorno[0] != (9.0, 9.0)


def test_pesos_de_muitas_caixas_iguais_aos_de_uma_a_uma():
    sorte, o = random.Random(3), mv.Ocupado()

    def caixa() -> tuple:
        x, y = sorte.uniform(0, 10), sorte.uniform(0, 10)
        return x, y, x + sorte.uniform(0.1, 3), y + sorte.uniform(0.1, 3)
    caixas = [caixa() for _ in range(40)]
    assert o.pesos(caixas) == [0.0] * 40                              # nada ocupado
    for _ in range(30):
        o.caixa(*caixa())
        a = caixa()
        o.reta(a[:2], sorte.choice((a[2:], (a[0], a[3]), (a[2], a[1]))))          # inclinada, de pé e deitada
    pesos = o.pesos(caixas)
    assert pesos == pytest.approx([o.peso(c) for c in caixas], abs=1e-12) and max(pesos) > 0


# --- as análises da ligação ao mesmo tempo --------------------------------------------------------------------------------
def test_acompanhamento_segue_a_ordem_e_passa_por_todos_os_casos():
    vistos: list = []
    with lm._Juntas(["a", "b", "c"], lambda c, p: vistos.append((c, p))) as j:
        a, b, c = map(j.aviso, "abc")
        b(1.0)                                                       # acaba antes da vez dele
        a(0.5), a.outra(0.9), a(1.0), c(1.0)
    assert list(dict.fromkeys(vistos)) == [("a", 0.0), ("a", 0.5), ("a", 1.0), ("b", 1.0), ("c", 0.0), ("c", 1.0)]


def test_cancelar_uma_analise_para_as_outras():
    j = lm._Juntas(["a", "b"], None)
    outro = j.aviso("b")
    with pytest.raises(RuntimeError), j:
        outro(0.1)
        raise RuntimeError("cancelado")
    with pytest.raises(CancelledError):
        outro(0.2)


@pytest.mark.parametrize("comando, layers", [("ocultar", ["tercas"]), ("isolar", ["pilares"]), ("congelar", ["tercas"])])
def test_layers_lidos_de_uma_vez_iguais_aos_de_um_a_um(obra, comando, layers):
    from estructo.modelo import layers_modelo as ly
    e = obra[1]
    todos = [(b.id, "") for b in e.barras_metalicas] + [(q.id, "Pilar") for q in e.pilares] + [(f"{b.id}@2", "") for b in e.barras_metalicas[:3]]
    estados = [ly.LayersDoEdificio(e), ly.LayersDoEdificio(e)]
    getattr(estados[1].estado, comando)(layers)
    for lido in estados:
        assert lido.invisiveis(todos) == {i for i, tipo in todos if not lido.visivel(i, tipo)}
    assert estados[1].invisiveis(todos)


def test_no_clique_o_resto_sai_depois_do_quadro_uma_vez_e_na_ordem(qtbot):
    from estructo_ui.vista_trabalho.quadro import QuadroVista
    w, feito = QuadroVista(), []
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    for k in (1, 2):
        w.depois_de_pintar(lambda k=k: feito.append(k))
    assert feito == []
    qtbot.waitUntil(lambda: len(feito) == 2)
    w.repaint()
    qtbot.wait(20)
    assert feito == [1, 2]


def test_escolher_no_3d_repinta_so_em_volta_e_fica_igual_ao_quadro_inteiro(obra, qtbot):
    from estructo_ui.vista_trabalho import quadro3d as q3
    e = obra[1]
    quadros = []
    for _ in range(2):
        w = q3.Quadro3D()
        qtbot.addWidget(w)
        w.resize(900, 600)
        w.definir_conteudo(e3.estrutura(e))
        quadros.append(w)
    parcial, inteiro = quadros
    parcial.grab()                                                  # já tem a camada das peças, sem nada escolhido
    ids = [b.id for b in e.barras_metalicas]
    for escolha in ({ids[0]}, {ids[0], ids[5]}, {ids[9]}, set()):
        for w in quadros:
            w.selecao = frozenset(escolha)
        inteiro._das_pecas = inteiro._estado_pintado = None         # refaz tudo
        a, b = parcial.grab().toImage(), inteiro.grab().toImage()
        a, b = (np.frombuffer(bytes(i.constBits()), np.uint8).astype(int) for i in (a, b))
        assert np.abs(a - b).max() <= 4                             # de 255: a borda suavizada das linhas no limite do recorte


def test_chumbador_de_catalogo_em_milimetros_e_parafuso_em_polegadas():
    from estructo.aplicacoes.metalica_cena import Parafuso
    p, d = np.zeros(3), np.array([0.0, 0.0, 1.0])
    assert Parafuso(p, d, '1"', "650 mm", "ASTM A36").mm == 650.0
    assert Parafuso(p, d, '3/4"', '3 1/2"', "A325").mm == pytest.approx(88.9)


# --- só o que o comando tocou --------------------------------------------------------------------------------------------
def test_solidos_refeitos_so_do_que_mudou_iguais_aos_do_edificio_inteiro(obra):
    from estructo.aplicacoes.solidos_prontos import SolidosProntos
    _p, e, h = obra
    lidos, sorte, feitos = SolidosProntos(), random.Random(7), 0
    lidos.ler(e)
    inteiras = []
    ler_tudo, lidos._ler_tudo = lidos._ler_tudo, lambda ed: (inteiras.append(1), ler_tudo(ed))

    def comando(k: int):
        b = sorte.choice(e.barras_metalicas)
        return (lambda: cm.apagar(e, [b.id], propagar=True), lambda: cm.alterar(e, b.id, perfil="Ue 200 × 75 × 25 × 3,00"),
                lambda: cm.mover(e, [b.id], sorte.uniform(-0.3, 0.3), 0.1), lambda: cm.mover(e, [sorte.choice(e.chapas_metalicas).id], 0.02, 0.03),
                lambda: cm.mover(e, [sorte.choice(e.parafusos_metalicos).id], 0.02, -0.01), lambda: cm.apagar(e, [sorte.choice(e.parafusos_metalicos).id]),
                lambda: cm.mover(e, [sorte.choice(e.pilares).id], 0.05, 0.0))[k % 7]()
    for k in range(21):
        d = lgm.ajustar_ligacoes(e, comando(k))
        lidos.mudou(h.executar(d) or d)
        if k % 4 == 3:
            continue                                                 # dois comandos numa leitura
        novo, do_zero = lidos.ler(e), av.prontos(e)
        assert list(novo) == list(do_zero) and repr(novo) == repr(do_zero), k
        feitos += 1
    assert feitos > 12 and 0 < len(inteiras) < feitos                # o pilar lê tudo; o resto, não


def test_ligacao_desfeita_devolve_o_que_ela_cortava(obra):
    from estructo.aplicacoes.solidos_prontos import SolidosProntos
    _p, e, h = obra
    lidos = SolidosProntos()
    antes = repr(lidos.ler(e))
    d = cm.apagar(e, [e.ligacoes_metalicas[0].id], propagar=True)
    lidos.mudou(h.executar(d) or d)
    assert repr(lidos.ler(e)) == repr(av.prontos(e)) != antes
    lidos.mudou(h.desfazer())
    assert repr(lidos.ler(e)) == antes


def test_nos_agrupados_como_na_comparacao_de_todos_com_todos():
    from estructo.modelo import nos_metalicos as nm
    sorte = random.Random(2)
    for _ in range(30):
        grade, pontos = nm._Grade(), []
        for _k in range(120):
            p = tuple(round(sorte.uniform(-0.6, 0.6), 3) for _ in range(3))
            if pontos and sorte.random() < 0.5:
                p = tuple(c + sorte.choice((0.0, 0.007, -0.011, 0.019)) for c in sorte.choice(pontos))
            perto = [k for k, q in enumerate(pontos) if math.dist(q, p) <= nm.MESMO_NO]
            achado = grade.por(p)
            if not perto:
                pontos.append(p)
                assert achado == len(pontos) - 1
            else:
                assert achado in perto and math.dist(pontos[achado], p) == min(math.dist(pontos[k], p) for k in perto)


def test_lugares_ocupados_em_bloco_iguais_aos_de_um_a_um():
    from PySide6.QtCore import QRectF

    from estructo_ui.vista_trabalho.quadro import Ocupados
    pontos = np.random.default_rng(1).uniform(-300, 2500, (200, 2))
    bloco, um = Ocupados(), Ocupados()
    bloco.quadrados(pontos, 5.0)
    for x, y in pontos.tolist():
        um.append(QRectF(x - 5, y - 5, 10, 10))
    assert bloco._linhas == um._linhas
    for x, y in pontos[:50].tolist():
        r = QRectF(x + 3, y + 7, 40, 14)
        assert bloco.cabe(bloco.lugar((r,))) is not um.toca(r)


@pytest.mark.parametrize("zoom", (1.0, 3.0))
def test_comando_no_3d_repinta_so_em_volta_e_fica_igual_ao_quadro_inteiro(obra, qtbot, zoom):
    from estructo.aplicacoes.solidos_prontos import SolidosProntos
    from estructo_ui.vista_trabalho import quadro3d as q3
    _p, e, h = obra
    lidos, quadros, terca = SolidosProntos(), [], next(b for b in e.barras_metalicas if b.funcao == "Terça")
    for _ in range(2):
        w = q3.Quadro3D()
        qtbot.addWidget(w)
        w.resize(900, 600)
        w.definir_conteudo(e3.estrutura(e, solidos=lidos.ler(e)))
        w.grab()
        w.camera.escala *= zoom
        w.camera.alvo = tuple((a + b) / 2 for a, b in zip(terca.inicio, terca.fim))
        w.grab()
        quadros.append(w)
    parcial, inteiro = quadros
    parciais = []
    repintar, parcial._repintar = parcial._repintar, lambda *a: (parciais.append(1), repintar(*a))
    meio = sorted(e.barras_metalicas, key=lambda b: math.dist(b.inicio, parcial.camera.alvo))
    for d in (lambda: cm.apagar(e, [meio[0].id], propagar=True), lambda: cm.alterar(e, meio[1].id, perfil="Ue 200 × 75 × 25 × 3,00"),
              lambda: cm.mover(e, [meio[2].id], 0.2, 0.0), None):
        lidos.mudou(h.desfazer() if d is None else (h.executar(feito := d()) or feito))
        estrutura = e3.estrutura(e, solidos=lidos.ler(e))
        for w in quadros:
            w.definir_conteudo(estrutura)
        inteiro._das_pecas = inteiro._estado_pintado = None
        a, b = parcial.grab().toImage(), inteiro.grab().toImage()
        a, b = (np.frombuffer(bytes(i.constBits()), np.uint8).astype(int) for i in (a, b))
        assert np.abs(a - b).max() <= 4
    assert len(parciais) == 4


def test_comando_na_vista_de_trabalho_chega_ao_modelador_depois_do_quadro(obra, qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    monkeypatch.setattr(JanelaPrincipal, "SELECAO_DEPOIS_DO_QUADRO", True)
    monkeypatch.setattr(JanelaPrincipal, "_conferencia_adiada", lambda _j: True)      # como no programa: a conferência vem depois
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(obra[0])
    w = j.abrir_vista_de_trabalho()
    qtbot.waitExposed(w)
    recebidas = []
    monkeypatch.setattr(j.vista_principal, "aplicar_diferenca", lambda d: recebidas.append((d, len(w.quadro.conteudo.pecas))))
    e, antes = w.edificio, len(w.quadro.conteudo.pecas)
    ids = [b.id for b in e.barras_metalicas if b.id in {x.peca.id for x in w.quadro.conteudo.pecas}][:2]
    for i in ids:
        assert w.executor(cm.apagar(e, [i], propagar=True))
    assert recebidas == [] and len(j._modelador_atrasado) == 2
    qtbot.waitUntil(lambda: len(recebidas) == 2, timeout=3000)
    assert [ids[k] in {x.id for x in d.apagados} for k, (d, _n) in enumerate(recebidas)] == [True, True]
    assert all(n < antes for _d, n in recebidas)                     # a vista já mostrava o resultado
    j._executar_dominio(cm.apagar(e, [e.barras_metalicas[0].id], propagar=True))
    assert len(recebidas) == 3                                       # do próprio modelador, na hora
    w.close()
