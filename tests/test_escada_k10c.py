"""K.10c (parte do domínio): as cópias da escada levam os apoios quando o elemento de apoio também é copiado.

Regra (tabela escrita à mão a partir do pedido do K.10c, «levar os apoios nas cópias quando o apoio também é copiado»):
- copiar (translação) e espelhar (com cópia): o apoio copiado junto passa à cópia dele, com tipo, extremo e ligação; o
  apoio que fica de fora sai da cópia (a cópia está em outro lugar; a consistência acusa a escada sem apoio);
- copiar planta (para a planta de cima): o apoio copiado junto passa à cópia; o pilar que chega à planta de cima
  continua (os pilares não se copiam, seguem pelo nasce/morre); o pilar que morre abaixo dela e o resto saem;
- o original não muda;
- espelhar troca o lado da viga da escada em balanço (com o pé → topo mantido, a esquerda vira direita).
Caso: o edifício do `test_escada_k10` (V1 no Térreo, P1 da Fundação ao Térreo) com P2 do Térreo ao Tipo.

Escolha pela planta (tela): na tabela «Apoios…», «Escolher na planta» fecha a janela; o clique num elemento que pode
apoiar a escada reabre a tabela com ele na linha escolhida (ou numa nova) e com o resto da lista como estava; o clique
num elemento que não pode apoiar avisa e continua esperando; o clique no vazio volta sem mudar; o OK aplica tudo numa
ação só do Ctrl+Z.
"""
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

from test_escada_k10 import _caso, _pav

A = el.ApoioEscada


def _com_apoios(**k):
    proj, ed, e = _caso(**k)
    p2 = el.Pilar("P2", id="P2", x=4.4, y=3.0, nasce_pavimento_id="TER", morre_pavimento_id="TIP")
    el.sincronizar_lances(ed, p2)
    ed.pilares.append(p2)
    e.apoios = [A("V1", "Viga", "Início", "Engastada"), A("P1", "Pilar", "Fim"), A("P2", "Pilar", "Fim")]
    return proj, ed, e


def _criada(dif, tipo="Escada"):
    (escada,) = [c.objeto for c in dif.criados if c.tipo == tipo]
    return escada, {c.id: c.objeto for c in dif.criados}


def test_apoios_da_copia():
    apoios = [A("V1", "Viga", "Início", "Engastada"), A("P1", "Pilar", "Fim"), A("X", "Muro", "Patamar")]
    assert cmd.apoios_da_copia(apoios, {"V1": "V9"}, {"P1"}) == [A("V9", "Viga", "Início", "Engastada"),
                                                                 A("P1", "Pilar", "Fim")]
    assert cmd.apoios_da_copia(apoios, {}) == [] and cmd.apoios_da_copia(None, {}) == []


def test_copiar_com_a_viga_leva_o_apoio():
    proj, ed, e = _com_apoios()
    dif = cmd.copiar(ed, ["E1", "V1"], 10.0, 0.0)
    nova, criados = _criada(dif)
    (v_nova,) = [i for i, o in criados.items() if isinstance(o, el.Viga)]
    assert nova.apoios == [A(v_nova, "Viga", "Início", "Engastada")]
    assert [a.elemento_id for a in e.apoios] == ["V1", "P1", "P2"]            # o original não muda


def test_copiar_so_a_escada_fica_sem_apoios():
    proj, ed, e = _com_apoios()
    nova, _ = _criada(cmd.copiar(ed, ["E1"], 10.0, 0.0))
    assert nova.apoios == []


def test_espelhar_com_copia_e_lado_da_viga():
    proj, ed, e = _com_apoios(tipo="Balanço", lado_viga="Esquerdo")
    dif = cmd.espelhar(ed, ["E1", "P1"], (20.0, 0.0), (20.0, 1.0))
    nova, criados = _criada(dif)
    (p_novo,) = [i for i, o in criados.items() if isinstance(o, el.Pilar)]
    assert nova.apoios == [A(p_novo, "Pilar", "Fim")]
    assert nova.lado_viga == "Direito" and e.lado_viga == "Esquerdo"


def test_espelhar_movendo_troca_o_lado():
    proj, ed, e = _com_apoios(tipo="Balanço", lado_viga="Direito")
    dif = cmd.espelhar(ed, ["E1"], (20.0, 0.0), (20.0, 1.0), apagar_originais=True)
    (depois,) = [x.depois for x in dif.alterados if x.id == "E1"]
    assert depois.lado_viga == "Esquerdo"


def test_copiar_planta_mantem_o_pilar_que_sobe():
    proj, ed, e = _com_apoios()
    dif = cmd.copiar_planta(ed, "TER", ["Escadas", "Vigas"])
    nova, criados = _criada(dif)
    (v_nova,) = [i for i, o in criados.items() if isinstance(o, el.Viga)]
    # V1 copiada junto → a cópia dela; P1 morre no Térreo → sai; P2 chega ao Tipo → continua
    assert nova.apoios == [A(v_nova, "Viga", "Início", "Engastada"), A("P2", "Pilar", "Fim")]
    assert {c.pavimento_id for c in dif.criados} == {"TIP"}
    nova, _ = _criada(cmd.copiar_planta(ed, "TER", ["Escadas"]))
    assert nova.apoios == [A("P2", "Pilar", "Fim")]


def test_janela_definir_elemento(qtbot):
    from estructo_ui.janelas.apoios_escada import ESCOLHER, JanelaApoiosEscada
    _proj, ed, e = _com_apoios()
    j = JanelaApoiosEscada(e, ed, "TER", apoios=[A("V1", "Viga", "Início", "Engastada")])
    qtbot.addWidget(j)
    assert j.apoios() == [A("V1", "Viga", "Início", "Engastada")] and j.alterado()   # contra os 3 da escada
    assert not j.definir_elemento(0, "NAO_EXISTE")
    assert j.definir_elemento(0, "P1")
    assert j.apoios() == [A("P1", "Pilar", "Início", "Engastada")] and j.linhas[0]["tipo"].text() == "Pilar"
    assert j.definir_elemento(-1, "L1")
    assert j.apoios()[-1] == A("L1", "Laje", "Início", "Articulada")
    j.tabela.setCurrentCell(1, 0)
    j.escolher_na_planta()
    assert j.result() == ESCOLHER and j.linha_a_escolher == 1


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_escolher_na_planta_pela_janela(janela_planta, monkeypatch):
    from estructo.modelo import escadas as esc
    from estructo_ui.janelas import apoios_escada as jae
    janela, _planta, ed, tipo = janela_planta
    campos = esc.parametros_por_dois_pontos(ed, tipo.id, (30.0, 40.0), (34.5, 40.0))
    assert janela._executar_dominio(cmd.criar(ed, el.Escada("E1", **campos), tipo.id))
    e = tipo.escadas[0]
    janela._ao_clicar_no_3d(e.id, False)
    viga, outra = tipo.vigas[0], tipo.vigas[1]
    roteiro = []

    def exec_falso(dialogo):
        passo = roteiro.pop(0)
        return passo(dialogo)

    def adiciona_e_escolhe(d):                  # 1.ª vez: uma linha com a viga e pede a escolha numa linha nova
        d.adicionar(viga.id)
        d.tabela.setCurrentCell(-1, -1)
        d.escolher_na_planta()
        return jae.ESCOLHER

    def confere_e_ok(d):                        # 2.ª vez: a outra viga entrou numa linha nova; OK
        assert [a.elemento_id for a in d.apoios()] == [viga.id, outra.id]
        return 1
    roteiro[:] = [adiciona_e_escolhe, confere_e_ok]
    monkeypatch.setattr(jae.JanelaApoiosEscada, "exec", exec_falso)
    n = janela.pilha_desfazer.count()
    janela.editar_apoios_escada(janela.inspector.objetos[0])
    assert janela._escolha_apoio_escada is not None and e.apoios == []
    janela._ao_clicar_elemento(e.id, False)        # a própria escada não apoia: continua esperando
    assert janela._escolha_apoio_escada is not None and "não pode apoiar" in janela.statusBar().currentMessage()
    janela._ao_clicar_elemento(outra.id, False)    # a outra viga: volta à tabela, que dá OK
    assert janela._escolha_apoio_escada is None and not roteiro
    assert [a.elemento_id for a in e.apoios] == [viga.id, outra.id]
    assert janela.pilha_desfazer.count() == n + 1
    # clique no vazio: volta à tabela sem mudar (e Cancelar não aplica)
    roteiro[:] = [lambda d: (d.escolher_na_planta(), jae.ESCOLHER)[1],
                  lambda d: (d.apoios() == e.apoios and 0) or 0]
    janela._ao_clicar_no_3d(e.id, False)
    janela.editar_apoios_escada(janela.inspector.objetos[0])
    janela._ao_clicar_elemento("", False)
    assert janela._escolha_apoio_escada is None and not roteiro
    assert janela.pilha_desfazer.count() == n + 1
    # trocar de projeto durante a espera encerra a espera
    roteiro[:] = [lambda d: (d.escolher_na_planta(), jae.ESCOLHER)[1]]
    janela.editar_apoios_escada(janela.inspector.objetos[0])
    assert janela._escolha_apoio_escada is not None
    janela.definir_projeto(janela.projeto)
    assert janela._escolha_apoio_escada is None
