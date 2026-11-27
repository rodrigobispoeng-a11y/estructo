"""Revisão geral do editor de armaduras (pedido do Eng. Rodrigo, 27/11/2026 00h58 Cuiabá: «faça uma revisão geral do
editor de armadura e identifique possíveis falhas»; 01h35: «pode aplicar todas as correções»).

Cada teste reproduz uma falha achada na varredura automática (comandos sorteados em 135 detalhes reais do
edifício-exemplo) e falha sem a correção. Oráculos à mão em cada teste.
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import mover_ponta as mp
from estructo.desenho.ferro_desenho import Ferro


def _doc(objetos, tipo="armadura_laje"):
    return dd.DocumentoDesenho(tipo=tipo, nome="D", escala=50, objetos=objetos,
                               niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Textos")])


# --- item 7: ponta levada ao próprio vértice vizinho -----------------------------------------------------------------
def _barra_com_dobra():
    """A N1 positiva da laje Tipo: dobra de 7 cm em (−0,045; 1,095)–(−0,045; 1,025) e corpo até (4,545; 1,025)."""
    f = Ferro(pontos=[(-0.045, 1.095), (-0.045, 1.025), (4.545, 1.025)], bitola=5.0, aco="60A", marca=1)
    return _doc([dd.ObjetoDesenho(220, ferro=f, id="N1")])


def test_mover_ponta_ate_o_vertice_vizinho_e_recusa_e_nao_erro_do_python():
    """Levar a ponta do corpo (4,545; 1,025) até a quina (−0,045; 1,025) zera o corpo: antes saía «ValueError: pontos
    repetidos seguidos» de dentro do comando; agora é uma recusa do editor, que não muda nada."""
    doc = _barra_com_dobra()
    with pytest.raises(cd.ComandoRecusado, match="sem comprimento"):
        mp.mover_ponta(doc, "N1", (4.545, 1.025), (-0.045, 1.025))
    with pytest.raises(cd.ComandoRecusado):
        cd.mover_vertice(doc, "N1", 2, (-0.045, 1.025), alinhado=True)


def test_ferramenta_mover_ponta_continua_depois_da_recusa(qtbot):
    """Na ferramenta, o segundo ponto recusado sai: o clique seguinte num ponto bom move a ponta (antes a ferramenta
    ficava com 2 pontos e quebrava no clique seguinte)."""
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    v = VistaDocumento(_barra_com_dobra())
    qtbot.addWidget(v)
    v.selecionar(["N1"])
    v.iniciar_ferramenta("Mover ponta")
    recusas = []
    v.comandoRecusado.connect(recusas.append)
    v.clicar_ponto((4.545, 1.025))
    v.clicar_ponto((-0.045, 1.025))                 # recusado: a ponta cairia na quina
    assert recusas and "sem comprimento" in recusas[-1]
    v.clicar_ponto((4.0, 1.025))                    # ponto bom: a ponta encurta 54,5 cm
    f = next(o for o in v.doc.objetos if o.id == "N1").ferro
    assert f.pontos[-1][0] == pytest.approx(4.0, abs=1e-6)


# --- item 8: faixa de estribos encurtada até menos de 2 estribos ------------------------------------------------------
def test_faixa_curta_demais_recusa_em_portugues():
    """Faixa de 2,88 m com 24 estribos a 12 cm (pilar P8). Encurtada para 4 cm, a regra da armação dá 1 estribo, e a
    faixa precisa de 2: recusa com a posição e o motivo, sem o id interno do objeto."""
    f = Ferro(pontos=[(0.0, 0.0), (0.3, 0.0), (0.3, 0.3), (0.0, 0.3)], bitola=5.0, aco="60A", marca=2, tipo="estribo",
              uso="estribo", faixa=[(2.9, 14.52), (2.9, 17.40), 0.12, 24])
    doc = _doc([dd.ObjetoDesenho(220, ferro=f, id="3dcc5e8ad794", conjunto="N2")], tipo="armadura_pilar")
    with pytest.raises(cd.ComandoRecusado) as erro:
        cd.mover_vertice(doc, "3dcc5e8ad794", len(f.pontos) + 1, (2.9, 14.56))
    assert "N2" in str(erro.value) and "2 estribos" in str(erro.value)
    assert "3dcc5e8ad794" not in str(erro.value)


# --- item 9: valor digitado no grip preso ---------------------------------------------------------------------------
def test_valor_digitado_nao_fica_para_o_proximo_grip(qtbot):
    """Grip preso, digita 5 e termina com um clique: o «5» não pode ficar guardado (no grip seguinte, 0 virava 50)."""
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    f = Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1)
    v = VistaDocumento(_doc([dd.ObjetoDesenho(220, ferro=f, id="F")], tipo="armadura_viga"))
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.enquadrar()
    pix = lambda p: QPointF(v.canvas.mapFromScene(QPointF(*p)))       # noqa: E731
    v._arrasto_vertice, v._grip_preso = ("F", 0, pix((0.0, 0.0))), True
    v.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_5, Qt.KeyboardModifier.NoModifier, "5"))
    assert v._valor_no_grip == "5"
    v.clique_esquerdo(pix((-0.2, 0.0)))
    assert v._valor_no_grip == ""


# --- itens 4, 5 e 6: o editor depois de uma ação no modelo (apagar a barra da viga) ------------------------------------
@pytest.fixture
def principal(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _apagar_n2(principal, qtbot):
    from test_editor_nao_fecha_25_11 import _de_cima, _editor
    ed, v, doc, ed_j = _editor(principal, qtbot)
    principal.confirmar_detalhar = lambda texto: False
    n2 = next(o for o in _de_cima(ed_j.vista.doc) if o.ferro.bitola == 10)
    assert ed_j.vista.ao_apagar([n2.id])
    return ed, v, doc, ed_j


def test_detalhe_refeito_entra_com_os_niveis_travados(principal, qtbot):
    """Depois do detalhe refeito na mesma janela, os níveis ficam como ao abrir: só os de ferro livres e o nível
    «Desenho do usuário» existe (antes, nenhum nível travado e contorno, cotas e título soltos)."""
    ed, v, doc, ed_j = _apagar_n2(principal, qtbot)
    travados_ao_abrir = sorted(n.numero for n in ed_j.vista.doc.niveis if n.travado)
    qtbot.waitUntil(lambda: len(v.edicoes_armadura) == 1, timeout=20000)
    qtbot.wait(50)
    d = ed_j.vista.doc
    assert cd.nivel_do_usuario(d) is not None
    assert sorted(n.numero for n in d.niveis if n.travado) == travados_ao_abrir
    assert ed_j.campos_alterados() == {}


def test_ctrl_z_do_editor_desfaz_a_acao_no_modelo(principal, qtbot):
    """Com a pilha do editor vazia depois do pedido, o Ctrl+Z desfaz a ação no modelo (a edição da armação sai da viga)
    e o detalhe de antes volta, com a barra ø 10 de cima (antes o Ctrl+Z não fazia nada)."""
    from test_editor_nao_fecha_25_11 import _de_cima
    ed, v, doc, ed_j = _apagar_n2(principal, qtbot)
    qtbot.waitUntil(lambda: len(v.edicoes_armadura) == 1, timeout=20000)
    qtbot.wait(50)
    assert 10.0 not in [o.ferro.bitola for o in _de_cima(ed_j.vista.doc)]
    assert ed_j.vista.desfazer()
    assert v.edicoes_armadura == []
    assert 10.0 in [o.ferro.bitola for o in _de_cima(ed_j.vista.doc)]
    assert not ed_j.vista.desfazer()                              # nada mais a desfazer


def test_recusa_do_modelo_aparece_no_editor(principal, qtbot, monkeypatch):
    """O motivo da recusa (aqui o cálculo que não gera o detalhe) aparece na linha de mensagem do editor, não só na
    barra da janela principal, que fica atrás do editor maximizado."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import comandos as cm

    def recusa(*_a, **_k):
        raise cm.ComandoRecusado("o cálculo de agora não gera este detalhe")
    monkeypatch.setattr(dtl, "refazer_pelo_calculo", recusa)
    ed, v, doc, ed_j = _apagar_n2(principal, qtbot)
    qtbot.waitUntil(lambda: "não gera este detalhe" in ed_j.mensagem.text(), timeout=20000)


# --- item 3: refazer a viga resolve só a grelha do pavimento dela, sem as flechas ------------------------------------
def test_refazer_a_viga_processa_so_o_pavimento_dela_sem_flechas(monkeypatch):
    """Viga biapoiada de `test_fatia_viga_grelha` (Térreo) e uma segunda planta «Cobertura» com outra viga. Antes o
    «Refazer pelo cálculo» chamava `gerar` e resolvia as grelhas de TODAS as plantas com as flechas (ELS não linear,
    D-287): 352 s no edifício-exemplo. Agora resolve só o Térreo, com `servico=False` (o detalhe não usa as flechas), e o
    desenho sai igual ao do Detalhar elementos completo (mesma assinatura)."""
    import copy as cp
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo import Pavimento
    from estructo.vigas import processamento as pr
    from test_fatia_viga_grelha import caso
    proj, ed, ter, v = caso(q=20.0)
    cob = Pavimento("Cobertura", 6.0, 3.0, "Tipo")
    cob.vigas.append(el.Viga("V9", b=v.b, h=v.h, pontos=list(v.pontos)))
    ed.pavimentos.append(cob)
    cm.aplicar(ed, dtl.detalhar(proj, ed, tipos=("vigas",)).diferenca)
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga" and d.pavimento_id == ter.id)
    completo = dtl.assinatura_documento(doc)
    chamadas = []
    original = pr.processar_pavimento

    def espiao(projeto, edificio, pavimento_id, *a, **k):
        chamadas.append((pavimento_id, k.get("servico", True)))
        return original(projeto, edificio, pavimento_id, *a, **k)
    monkeypatch.setattr(pr, "processar_pavimento", espiao)
    antes = cp.deepcopy(doc)
    dif = dtl.refazer_pelo_calculo(proj, ed, doc.id)
    assert chamadas == [(ter.id, False)]
    assert dtl.assinatura_documento(dif.alterados[0].depois) == completo
    assert dif.alterados[0].antes == antes


def test_calculo_do_refazer_fora_da_linha_da_interface(qtbot):
    """`em_segundo_plano.executar`: a função roda em outra linha (a da interface continua tratando eventos: o
    temporizador de 10 ms dispara enquanto o cálculo de 0,3 s espera), o resultado volta, e a recusa também."""
    import threading
    import time
    from PySide6.QtCore import QTimer
    from estructo_ui.janelas import em_segundo_plano as sp
    from estructo.modelo import comandos as cm
    principal = threading.get_ident()
    batidas, linhas = [], []
    relogio = QTimer()
    relogio.timeout.connect(lambda: batidas.append(1))
    relogio.start(10)

    def calculo():
        linhas.append(threading.get_ident())
        time.sleep(0.3)
        return 42
    assert sp.executar(calculo, "teste") == 42
    relogio.stop()
    assert linhas and linhas[0] != principal and len(batidas) >= 5

    def recusa():
        raise cm.ComandoRecusado("o cálculo de agora não gera este detalhe")
    with pytest.raises(cm.ComandoRecusado, match="não gera"):
        sp.executar(recusa, "teste")


# --- item 10: estribo da viga com o uso «estribo» ----------------------------------------------------------------------
def test_estribos_da_viga_saem_com_uso_estribo_sem_aviso_falso_de_pino():
    """Os estribos do detalhe da viga (croqui, faixas e estribo do corte) saíam com o uso padrão «longitudinal»: a
    conferência usava o pino de barra longitudinal (NBR 6118, 9.4.2.2/Tabela 9.1: 5φ no CA-50/60 com φ < 20) em vez do
    de estribo (9.4.6.1/Tabela 9.2: 3φ para φ ≤ 10) e acusava «trecho curto para as dobras do pino» nos ganchos do
    croqui (61 croquis no edifício-exemplo). Agora todo ferro `tipo="estribo"` da viga tem `uso="estribo"` e a
    conferência não acusa BARRA nos estribos."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import relacao_ferros as rf
    from test_fatia_viga_grelha import caso
    proj, ed, _ter, _v = caso(q=20.0)
    docs, _ = dtl.gerar(proj, ed, ("vigas",))
    doc = next(d for d in docs if d.tipo == "armadura_viga")
    estribos = [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo"]
    assert estribos and {o.ferro.uso for o in estribos} == {"estribo"}
    ids = {o.id for o in estribos}
    assert [a for a in rf.conferir(doc) if a.codigo == "BARRA" and ids & set(a.ids)] == []


# --- item 2: barra de posição repetida editada vira posição nova ------------------------------------------------------
def _v2_com_n1_nas_duas_pontas():
    """A V2 da viga contínua com balanço (`test_fatia_viga_continua`): o N1 (2 ø, C=185, dobra de 23 cm) aparece nas
    duas pontas, em x de −0,07 a 1,54 m e de 4,46 a 6,07 m, cada um com a chamada «N1» centrada no corpo."""
    import re
    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import ferro_desenho as fdz
    from test_fatia_viga_continua import caso
    proj, ed, *_ = caso()
    docs, _ = dtl.gerar(proj, ed, ("vigas",))
    doc = next(d for d in docs if d.nome == "V2")
    n1 = sorted((o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1 and not fdz.e_estribo(o.ferro)),
                key=lambda o: o.ferro.pontos[0][0])
    assert len(n1) == 2 and {fdz.comprimento_cm(o.ferro) for o in n1} == {185}
    textos = lambda d, n: sorted(round(o.anotacao.pontos[0][0], 3) for o in d.objetos       # noqa: E731
                                 if o.anotacao is not None and o.anotacao.tipo == "Texto"
                                 and re.fullmatch(rf"N{n}", o.anotacao.texto or ""))
    return doc, n1, textos


def test_encurtar_um_n1_das_duas_pontas_vira_posicao_nova():
    """Encurtar o N1 da esquerda 20 cm (ponta do corpo de 1,544 para 1,344 m): ele vira N7 (a maior N do detalhe é 6),
    C = 185 − 20 = 165, com a chamada «N7»; o N1 da direita fica N1, C=185. A relação tem as duas linhas (antes só
    N1 com o C da maior)."""
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import relacao_ferros as rf
    doc, (esq, dir_), textos = _v2_com_n1_nas_duas_pontas()
    assert max(o.ferro.marca for o in doc.objetos if o.ferro is not None) == 6
    x0 = textos(doc, 1)
    ponta = esq.ferro.pontos[-1]
    dif = mp.mover_ponta(doc, esq.id, ponta, (ponta[0] - 0.20, ponta[1]))
    cd.aplicar(doc, dif)
    f_esq = next(o for o in doc.objetos if o.id == esq.id).ferro
    f_dir = next(o for o in doc.objetos if o.id == dir_.id).ferro
    assert (f_esq.marca, fdz.comprimento_cm(f_esq)) == (7, 165)
    assert (f_dir.marca, fdz.comprimento_cm(f_dir)) == (1, 185)
    assert next(o for o in doc.objetos if o.id == esq.id).conjunto == "N7"
    assert textos(doc, 1) == [x0[1]] and len(textos(doc, 7)) == 1
    linhas = {p.marca: p for p in rf.posicoes(doc)}
    assert linhas[1].comprimento_cm == 185 and linhas[7].comprimento_cm == 165
    assert "posição nova: N1 → N7" in dif.descricao
    cd.reverter(doc, dif)                                        # desfazer volta ao N1
    assert next(o for o in doc.objetos if o.id == esq.id).ferro.marca == 1 and textos(doc, 1) == x0


def test_posicao_unica_ou_editada_junto_mantem_a_marca():
    """A marca fica quando a forma não muda (só a quantidade) e quando não sobra outra barra igual com a mesma N (o
    segundo N1 encurtado depois do primeiro, que já virou N7: o da direita é o único N1 e continua N1)."""
    doc, (esq, dir_), _textos = _v2_com_n1_nas_duas_pontas()
    dif = cd.editar_ferro(doc, esq.id, quantidade=3)
    assert {e.depois.ferro.marca for e in dif.alterados if e.depois.ferro is not None} == {1}
    for o in (esq, dir_):
        ponta = next(x for x in doc.objetos if x.id == o.id).ferro.pontos[-1 if o is esq else 0]
        passo = -0.20 if o is esq else 0.20
        cd.aplicar(doc, mp.mover_ponta(doc, o.id, ponta, (ponta[0] + passo, ponta[1])))
    assert [next(x for x in doc.objetos if x.id == o.id).ferro.marca for o in (esq, dir_)] == [7, 1]
