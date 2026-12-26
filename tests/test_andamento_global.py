"""Travamento ao calcular (Eng. Rodrigo, 22/11/2026): «ao clicar em calcular ou nos botões verificar, o programa trava»
e «o dimensionamento do edifício sempre deve passar pelo processamento global; quero uma janela de progresso e
andamento».

Causa: cada Dimensionar (vigas, pilares, fundações) rodava o cálculo na linha da interface e refazia o pórtico; no
edifício-modelo a tela ficava parada minutos. Regressão coberta aqui:
- o global (`estructo.execucao_global`) resolve o pórtico UMA vez para pilares, sapatas e blocos, e o resultado é o
  mesmo de cada processamento chamado sozinho (oráculo: os próprios processamentos já validados de cada frente, com
  os oráculos à mão nos testes da fatia de pilares e de sapatas);
- a janela de andamento roda o cálculo numa linha própria: o laço de eventos da interface segue vivo enquanto o
  cálculo trabalha (um relógio da tela continua batendo) e o Cancelar para no próximo ponto de checagem;
- os botões Dimensionar da janela principal passam pela janela de andamento.
"""
from __future__ import annotations

import time

import pytest
from test_fatia_pilar_2 import caso as caso_com_sapatas

from estructo import execucao_global as eg


def _caso():
    proj, ed = caso_com_sapatas()
    for s in ed.pavimentos[0].sapatas:
        s.profundidade = 0.60
        s.tensao_admissivel = 200.0
    return proj, ed


def test_passos_do_plano_so_o_que_o_edificio_tem():
    _proj, ed = _caso()
    assert eg.passos_do_plano(ed, eg.DIMENSIONAR["vigas"]) == (eg.PORTICO, eg.VIGAS)
    assert eg.passos_do_plano(ed, eg.DIMENSIONAR["pilares"]) == (eg.PORTICO, eg.VIGAS, eg.PILARES)
    # o edifício não tem blocos: o passo não entra
    assert eg.passos_do_plano(ed, eg.DIMENSIONAR["fundacoes"]) == (eg.PORTICO, eg.VIGAS, eg.SAPATAS)


def test_global_resolve_o_portico_uma_vez_e_da_o_mesmo_resultado(monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import processamento as pp
    proj, ed = _caso()
    sozinho_pil = pp.processar(proj, ed)
    sozinho_sap = ps.processar(proj, ed, pilares=sozinho_pil)       # U.15j: o Ø do arranque vem dos pilares
    chamadas = []
    original = pm.portico_resolvido
    monkeypatch.setattr(pm, "portico_resolvido", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    andamentos = []
    r = eg.executar(proj, ed, ("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes"),
                    aviso=andamentos.append)
    assert r.ok, (r.erros, r.erros_vigas)
    assert len(chamadas) == 1                                   # antes: uma por pilares, sapatas e blocos
    assert set(r.vigas) == {p.id for p in ed.pavimentos if p.vigas}
    for pid, p in sozinho_pil.pilares.items():               # a tabela «Resultados de pilares», linha a linha
        for a, b in zip(p.lances, r.pilares.pilares[pid].lances, strict=True):
            assert pp.linha(p, a) == pp.linha(r.pilares.pilares[pid], b)
    for sid, s in sozinho_sap.sapatas.items():
        assert r.sapatas.sapatas[sid].ok == s.ok and s.ok
        assert repr(r.sapatas.sapatas[sid].resultado) == repr(s.resultado)
    # andamento: cada passo começa rodando e termina ok; os lances de pilar contam de 0 ao total
    assert [a.passo for a in andamentos if a.estado == "ok"] == list(r.passos)
    lances = [(a.feitos, a.total) for a in andamentos if a.passo == eg.PILARES and a.total and a.estado == "rodando"]
    assert lances[0][0] == 0 and lances[-1][0] == lances[-1][1] == len(lances) - 1


def test_cancelar_para_no_proximo_ponto():
    proj, ed = _caso()
    vistos = []
    r = eg.executar(proj, ed, eg.DIMENSIONAR["pilares"], aviso=vistos.append,
                    cancelar=lambda: any(a.passo == eg.VIGAS and a.estado == "ok" for a in vistos))
    assert r.cancelado and not r.ok
    assert r.vigas and r.pilares is None                        # o que ficou pronto volta; pilares não rodaram


def test_portico_que_nao_monta_vira_erro_do_passo(monkeypatch):
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = _caso()

    def falha(*_a, **_k):
        raise ValueError("o pórtico não monta (teste)")
    monkeypatch.setattr(pm, "portico_resolvido", falha)
    r = eg.executar(proj, ed, eg.DIMENSIONAR["pilares"])
    assert "não monta" in r.erros[eg.PORTICO] and "pórtico não resolvido" in r.erros[eg.PILARES]
    assert r.vigas                                              # as grelhas não dependem do pórtico


def test_janela_de_andamento_nao_trava_a_tela(qtbot, monkeypatch, tmp_path):
    """O cálculo roda fora da linha da interface: durante ele, um QTimer da tela continua batendo e a janela recebe
    o andamento; ao terminar sem erro, fecha sozinha com o resultado."""
    from PySide6.QtCore import QSettings, QTimer

    from estructo_ui.janelas import andamento as ja
    # o exec real (a fixture `andamento_sem_bloquear` troca): começa o cálculo e entra no laço de eventos do diálogo
    monkeypatch.setattr(ja.JanelaAndamento, "exec", lambda self: (QTimer.singleShot(0, self.iniciar),
                                                                  ja.QDialog.exec(self))[1])
    proj, ed = _caso()

    def lento(projeto, edificio, grupos, aviso=None, cancelar=None, processos=1, detalhar=False, pavimento=""):
        passos = eg.passos_do_plano(edificio, grupos)
        for p in passos:
            for k in range(5):
                aviso(eg.Andamento(p, k, 5, f"{p} {k}"))
                time.sleep(0.05)            # cálculo «pesado» fora da linha da interface
            aviso(eg.Andamento(p, 1, 1, "concluído", "ok"))
        return eg.ResultadoGlobal(passos)
    monkeypatch.setattr(eg, "executar", lento)
    batidas = []
    relogio = QTimer()
    relogio.timeout.connect(lambda: batidas.append(1))
    relogio.start(10)
    cfg = QSettings(str(tmp_path / "a.ini"), QSettings.Format.IniFormat)
    janela = ja.JanelaAndamento(proj, ed, eg.DIMENSIONAR["pilares"], configuracoes=cfg)
    qtbot.addWidget(janela)
    inicio = time.monotonic()
    janela.exec()
    relogio.stop()
    duracao = time.monotonic() - inicio
    assert janela.resultado is not None and janela.resultado.ok
    assert duracao >= 0.7
    assert len(batidas) >= 20                       # a interface continuou respondendo durante o cálculo
    assert janela.barra_total.value() == janela.barra_total.maximum()
    assert all(janela._itens[p].text(0) == "✓" for p in janela.passos)


def test_cancelar_na_janela(qtbot, monkeypatch, tmp_path):
    from PySide6.QtCore import QSettings, QTimer

    from estructo_ui.janelas import andamento as ja
    proj, ed = _caso()

    def lento(projeto, edificio, grupos, aviso=None, cancelar=None, processos=1, detalhar=False, pavimento=""):
        r = eg.ResultadoGlobal(eg.passos_do_plano(edificio, grupos))
        for k in range(200):
            if cancelar():
                r.cancelado = True
                return r
            aviso(eg.Andamento(eg.PORTICO, k, 200, "rodando"))
            time.sleep(0.01)
        return r
    monkeypatch.setattr(eg, "executar", lento)
    janela = ja.JanelaAndamento(proj, ed, eg.DIMENSIONAR["pilares"],
                                configuracoes=QSettings(str(tmp_path / "a.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(janela)
    QTimer.singleShot(0, janela.iniciar)
    QTimer.singleShot(150, janela.botao_cancelar.click)
    qtbot.waitUntil(lambda: janela.resultado is not None, timeout=5000)
    assert janela.resultado.cancelado
    assert "cancelado" in janela.texto.text()
    # CN.1 (decisão do Eng. Rodrigo, 16/12/2026): cancelado fecha sozinho, mesmo sem «Fechar ao terminar»
    janela.fechar_ao_terminar.setChecked(False)
    qtbot.waitUntil(lambda: janela.result() == ja.QDialog.DialogCode.Accepted, timeout=3000)


def test_dimensionar_da_janela_principal_passa_pelo_global(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    abertas = []
    original = ja.JanelaAndamento.executar_aqui
    monkeypatch.setattr(ja.JanelaAndamento, "exec", lambda self: abertas.append(self.passos) or original(self))
    proj, ed = _caso()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._edificio_de_trabalho = lambda: ed
    j.registro.executar("dimensionamento.fundacoes.processar")
    assert abertas == [(eg.PORTICO, eg.VIGAS, eg.SAPATAS)]
    assert ed.id in j.processamentos_sapatas and j.processamentos_vigas
    assert j.janela_andamento is None
    linhas = [j.lista_processamento.item(k).text() for k in range(j.lista_processamento.count())]
    assert any(t.startswith("Sapatas:") for t in linhas)


@pytest.mark.parametrize("seg,texto", [(5, "0:05"), (65, "1:05"), (3725, "1:02:05")])
def test_tempo(seg, texto):
    from estructo_ui.janelas.andamento import _tempo
    assert _tempo(seg) == texto


def test_esforco_na_estacao_nao_soma_a_grelha_inteira(monkeypatch):
    """Lentidão achada no travamento: `esforcos_combinados` chamava `combinar` (soma de deslocamentos, reações e
    esforços de TODA a grelha) em cada estação só para conferir a superposição. Agora confere sem somar; o valor segue
    o oráculo à mão da viga biapoiada (q = 5 kN/m, L = 4 m): M(0,5) = 5·0,5·3,5/2 = 4,375 kN·m, e as recusas seguem."""
    from dataclasses import replace

    from test_solver_snapshot import _grelha_v1

    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    s = _grelha_v1()
    r = cm.resolver_casos(s)

    def proibido(*_a, **_k):
        raise AssertionError("esforço numa estação não pode somar a grelha inteira")
    monkeypatch.setattr(cm, "_soma", proibido)
    primeira = min((b for b in s.barras if b.tipo == "grelha_viga"), key=lambda b: s.no(b.no_i).x)
    c = cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),))
    m = cm.esforcos_combinados(s, r, c, cm.Estacao(primeira.id, 0.5, "esq"))
    assert m[cm.COMPONENTES.index("My")] == pytest.approx(-4.375, rel=1e-9)
    outro = replace(r["Permanente"], caso="X", conjunto="ELU_vertical")
    with pytest.raises(ValueError, match="conjuntos de rigidez"):
        cm.esforcos_combinados(s, {**r, "X": outro},
                               cm.CombinacaoAnalise("C", cb.ELU, (("Permanente", 1.0), ("X", 1.0))),
                               cm.Estacao(primeira.id, 0.5, "esq"))


def test_indice_do_snapshot_nao_muda_hash_nem_igualdade():
    """O índice por id (nós, barras, cargas) fica guardado na instância, fora dos campos: o hash canônico e a
    igualdade do snapshot não mudam, e a busca dá o mesmo nó da busca linear."""
    from dataclasses import replace

    from test_solver_snapshot import _grelha_v1

    from estructo.analitico import combinacoes as cm
    from estructo.analitico import contrato as ct
    s = _grelha_v1()
    t = replace(s)                                     # cópia sem o índice
    antes = ct.texto_canonico(s)
    for n in s.nos:
        assert s.no(n.id) is next(x for x in s.nos if x.id == n.id)
    cm._indice(s)
    assert ct.texto_canonico(s) == antes and s == t
    with pytest.raises(StopIteration):
        s.no("não existe")


def test_grelha_que_nao_fecha_aparece_no_andamento(monkeypatch):
    """Planta cuja grelha não resolve: o passo termina com ✗ e o texto diz qual planta e por quê (na captura do
    edifício-modelo o passo saía vermelho com «concluído»)."""
    from estructo.vigas import processamento as pv
    proj, ed = _caso()

    def falha(*_a, **_k):
        raise ValueError("mecanismo (teste)")
    monkeypatch.setattr(pv, "processar_pavimento", falha)
    vistos = []
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], aviso=vistos.append)
    fim = next(a for a in vistos if a.passo == eg.VIGAS and a.estado == "erro")
    esperado = "; ".join(f"{p.nome} (mecanismo (teste))" for p in ed.pavimentos if p.vigas)
    assert fim.texto == f"grelha não resolvida em {esperado}" and not r.ok


def test_janela_de_andamento_sai_de_vez_depois_do_global(qtbot, monkeypatch):
    """«Ao inserir um furo na viga, o programa travava e fechava» (Eng. Rodrigo, 24/11/2026): o Inserir furo roda o
    global duas vezes (refazer o detalhe e verificar o furo); cada janela de andamento ficava filha da principal sem
    referência do Python, com a linha do cálculo dentro, e a memória se corrompia (reproduzido fora dos testes:
    «malloc(): unaligned tcache chunk»). Depois do global, nenhuma janela de andamento fica pendurada na principal e a
    linha do cálculo já terminou."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    linhas = []
    original = ja.JanelaAndamento.executar_aqui
    monkeypatch.setattr(ja.JanelaAndamento, "exec", lambda self: linhas.append(self.linha) or original(self))
    proj, ed = _caso()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    for _ in range(2):
        assert j.processar_global((eg.VIGAS,), "Verificar furo", ed) is not None
    assert j.findChildren(ja.JanelaAndamento) == []
    assert len(linhas) == 2 and not any(linha.isRunning() for linha in linhas)


def test_grelhas_dos_pavimentos_em_paralelo_dao_o_mesmo_resultado():
    """PG.8 (28/11/2026): com 3 processos, a grelha e as vigas de cada planta vão aos processos de trabalho; esforços,
    dimensionamento, armação e flechas de cada viga iguais aos do serial (repr exato dos floats; as `marcas` da armação
    são chaveadas por id() do objeto, que muda de processo para processo, e saem da comparação as chaves)."""
    import re

    def texto(x):
        return re.sub(r"\b\d{12,}: ", "", repr(x))
    proj, ed = _caso()
    grupos = eg.DIMENSIONAR["vigas"]
    serie = eg.executar(proj, ed, grupos)
    andamentos = []
    paralelo = eg.executar(proj, ed, grupos, processos=3, aviso=andamentos.append)
    assert serie.ok and paralelo.ok, (paralelo.erros, paralelo.erros_vigas)
    assert len(serie.vigas) == 2 and list(paralelo.vigas) == list(serie.vigas)
    for pid, proc in serie.vigas.items():
        outro = paralelo.vigas[pid]
        assert proc.vigas.keys() == outro.vigas.keys()
        for vid, vp in proc.vigas.items():
            wp = outro.vigas[vid]
            assert vp.flechas
            for campo in ("esforco", "dimensionamento", "armacao", "flechas", "avisos", "erro"):
                assert texto(getattr(wp, campo)) == texto(getattr(vp, campo)), (vid, campo)
            # as marcas voltam do processo de trabalho ligadas às peças recriadas (N de cada peça igual ao serial)
            assert [wp.armacao.marca(q) for _l, q in wp.armacao._pecas_com_lugar()] == [
                vp.armacao.marca(q) for _l, q in vp.armacao._pecas_com_lugar()]
    assert any("pavimentos em paralelo" in a.texto for a in andamentos)


def test_marcas_da_armacao_sobrevivem_ao_pickle_e_a_copia():
    """PG.8: a armação das vigas copiada (pickle entre processos, deepcopy) mantém o N de cada peça e a ordem das marcas."""
    import copy
    import pickle

    from estructo.vigas import processamento as pv
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.vigas)
    proc = pv.processar_pavimento(proj, ed, pav.id, servico=False)
    arms = [vp.armacao for vp in proc.vigas.values() if vp.armacao is not None]
    assert arms
    for arm in arms:
        numeros = [arm.marca(q) for _l, q in arm._pecas_com_lugar()]
        for outra in (pickle.loads(pickle.dumps(arm)), copy.deepcopy(arm)):
            assert [outra.marca(q) for _l, q in outra._pecas_com_lugar()] == numeros
            assert list(outra.marcas.values()) == list(arm.marcas.values())
            assert outra.posicoes() == arm.posicoes()


@pytest.mark.parametrize("processos", [1, 3])
def test_flechas_desligadas_nos_criterios_saem_do_global_com_aviso(processos, monkeypatch):
    """PG.12 (Eng. Rodrigo, 29/11/2026: «algumas coisas poderiam ser opcionais, por exemplo: grelha não linear»): com
    `grelha_nl_flechas` em «Não calcular», a grelha não linear das flechas não roda (nem a serial nem a paralela), o ELU
    das vigas fica igual ao do cálculo completo e cada viga leva o aviso de que a flecha não foi calculada."""
    import re

    from estructo.modelo import Criterio
    from estructo.vigas import processamento as vp

    def texto(x):
        # o hash do snapshot muda com a lista de critérios (o critério novo entra nele)
        return re.sub(r"snapshot [0-9a-f]{12}", "snapshot", re.sub(r"\b\d{12,}: ", "", repr(x)))
    proj, ed = _caso()
    grupos = eg.DIMENSIONAR["vigas"]
    completo = eg.executar(proj, ed, grupos)
    # mantém os critérios do caso (o vento desligado do oráculo vertical, D-368) e acrescenta o das flechas
    proj.criterios.append(Criterio("grelha_nl_flechas", vp.SEM_FLECHAS, "edifício", ed.id))
    chamadas = []
    monkeypatch.setattr(vp, "flechas_do_pavimento", lambda *a, **k: chamadas.append(1) or {})
    monkeypatch.setattr(vp, "_flechas_do_pavimento_no_processo", lambda *a, **k: chamadas.append(1) or {})
    rapido = eg.executar(proj, ed, grupos, processos=processos)
    assert rapido.ok and not chamadas
    assert list(rapido.vigas) == list(completo.vigas)
    for pid, proc in completo.vigas.items():
        for vid, vc in proc.vigas.items():
            vr = rapido.vigas[pid].vigas[vid]
            assert vc.flechas and vr.flechas == ()
            for campo in ("esforco", "dimensionamento", "armacao", "erro"):
                assert texto(getattr(vr, campo)) == texto(getattr(vc, campo)), (vid, campo)
            assert vr.avisos == [a for a in vc.avisos if not a.startswith("flecha")] + [vp.AVISO_SEM_FLECHAS]
