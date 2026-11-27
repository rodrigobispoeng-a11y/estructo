"""C.3: edifício, corpos, juntas, pavimentos, instâncias do tipo e encadeamento de cotas."""
import pytest

from estructo.modelo import AVISO, ERRO, Corpo, Edificio, Junta, Obra, Pavimento, Projeto, cotas_encadeadas, validar
from estructo.modelo.arquivo_provisorio import abrir, salvar


def edificio_exemplo() -> Edificio:
    # Pé-direito até o pavimento de baixo (convenção do TQS, 26/11/2026). Cálculo manual: Térreo 0,00 (o mais baixo,
    # pé-direito 0); Tipo começa em 3,00 (a 3,00 do térreo) e se repete a cada 2,88 → última em 3,00 + 7 × 2,88 =
    # 23,16; Cobertura a 2,88 da última → 26,04
    return Edificio("Torre", pavimentos=[
        Pavimento("Térreo", 0.0, 0.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
        Pavimento("Cobertura", 26.04, 2.88, "Cobertura"),
    ])


def _projeto(e: Edificio) -> Projeto:
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e])


def test_instancias_do_tipo():
    e = edificio_exemplo()
    tipo = e.pavimentos[1]
    inst = e.instancias_de(tipo.id)
    assert [i.nome for i in inst] == [f"Tipo {k}" for k in range(1, 9)]
    # oráculo: cota da k-ésima repetição = 3,00 + (k − 1) × 2,88
    assert [i.cota for i in inst] == pytest.approx([3.0 + (k - 1) * 2.88 for k in range(1, 9)])
    assert inst[-1].cota == pytest.approx(23.16)
    assert len(e.instancias()) == 10


def test_instancias_alturas_ate_a_de_cima_e_pe_direito_ate_a_de_baixo():
    e = edificio_exemplo()
    inst = e.instancias()
    # oráculo pelas cotas: térreo 0 → tipo 1 em 3,00 (3,00); entre tipos 2,88; tipo 8 (23,16) → cobertura 26,04 (2,88)
    assert [i.pe_direito for i in inst] == pytest.approx([0.0, 3.0] + [2.88] * 8)
    assert [i.altura for i in inst][:2] == pytest.approx([3.0, 2.88])
    assert inst[-2].altura == pytest.approx(2.88)             # tipo 8 até a cobertura
    assert inst[-1].altura == pytest.approx(2.88)             # a mais alta: o pé-direito dela (hipótese)


def test_encadear_cotas():
    e = edificio_exemplo()
    e.pavimentos[1].pe_direito = 3.0
    e.encadear_cotas()
    # o tipo continua a 3,00 do térreo; repetições a 3,00 → última em 3,00 + 7 × 3,00 = 24,00; cobertura +2,88 = 26,88
    assert e.pavimentos[1].cota == pytest.approx(3.0)
    assert e.pavimentos[2].cota == pytest.approx(26.88)
    assert e.pavimentos[0].cota == 0.0


def test_cotas_pelo_pe_direito():
    # Cálculo manual (pedidos de 08/11 e 26/11/2026; pé-direito até o de baixo): Fundação −1,00 (0), Térreo 1,00,
    # Tipo 2,88 × 8 com a primeira a 3,00 do térreo, Cobertura 2,88. Relativas a partir da Fundação: 0; 1,00;
    # 1,00 + 3,00 = 4,00; última do tipo 4,00 + 7 × 2,88 = 24,16; cobertura 24,16 + 2,88 = 27,04. Âncora na Fundação.
    pes, reps, primeiros = [0.0, 1.0, 2.88, 2.88], [1, 1, 8, 1], [None, None, 3.0, None]
    assert cotas_encadeadas(pes, reps, 0, -1.0, primeiros) == pytest.approx([-1.0, 0.0, 3.0, 26.04])
    # Térreo levado a +0,50: tudo sobe 0,50 e nenhum pé-direito muda
    assert cotas_encadeadas(pes, reps, 1, 0.5, primeiros) == pytest.approx([-0.5, 0.5, 3.5, 26.54])
    # sem a distância da primeira repetição, o tipo fica a um pé-direito (2,88) do térreo: 0; 1; 3,88; 26,92
    assert cotas_encadeadas(pes, reps, 0, 0.0) == pytest.approx([0.0, 1.0, 3.88, 26.92])
    with pytest.raises(ValueError):
        cotas_encadeadas(pes, reps, 4, 0.0)


def test_pavimento_que_invade_o_de_cima_e_erro():
    e = edificio_exemplo()
    e.pavimentos[1].pe_direito = 3.3   # última repetição em 3,00 + 7 × 3,30 = 26,10, acima da cobertura em 26,04
    problemas = validar(_projeto(e))
    assert any(p.severidade == ERRO and "invade" in p.mensagem for p in problemas)


def test_vao_entre_pavimentos_e_aviso():
    e = edificio_exemplo()
    e.pavimentos[2].cota = 27.0           # 3,84 acima da última repetição do tipo (23,16), com pé-direito 2,88
    problemas = validar(_projeto(e))
    assert any(p.severidade == AVISO and "não confere" in p.mensagem for p in problemas)
    assert not any(p.severidade == ERRO for p in problemas)


def test_corpos_e_juntas():
    a, b = Corpo("Torre"), Corpo("Garagem")
    e = edificio_exemplo()
    e.corpos = [a, b]
    e.juntas = [Junta("J1", a.id, b.id, 0.025)]
    assert not [p for p in validar(_projeto(e)) if p.severidade == ERRO]
    e.juntas.append(Junta("J2", a.id, a.id))
    e.juntas.append(Junta("J3", a.id, "nao-existe"))
    e.juntas.append(Junta("J4", a.id, b.id, 0.0))
    mensagens = [p.mensagem for p in validar(_projeto(e)) if p.severidade == ERRO]
    assert "Junta J2: liga o corpo a ele mesmo." in mensagens
    assert "Junta J3: corpos não encontrados." in mensagens
    assert "Junta J4: abertura deve ser maior que zero." in mensagens


def test_corpos_e_juntas_no_arquivo(tmp_path):
    a, b = Corpo("Torre"), Corpo("Garagem")
    e = edificio_exemplo()
    e.corpos, e.juntas = [a, b], [Junta("J1", a.id, b.id, 0.025)]
    projeto = _projeto(e)
    assert abrir(salvar(projeto, tmp_path / "p.estructo.json")) == projeto


# --- janela (C.3) ---------------------------------------------------------------------
from estructo_ui.janelas.edificio import JanelaEdificio  # noqa: E402


def test_janela_mostra_de_cima_para_baixo_e_instancias(qtbot):
    from estructo.modelo import garantir_fundacao
    e = edificio_exemplo()
    garantir_fundacao(e)                       # edifício completo: abrir sem mudar nada não habilita o OK
    j = JanelaEdificio(e)
    qtbot.addWidget(j)
    nomes = [l["nome"] for l in j.tabela.modelo.linhas]
    assert nomes == ["Cobertura", "Tipo", "Térreo", "Fundação"]   # Fundação obrigatória (08/11/2026)
    j.tabela.selectRow(1)
    texto = j.instancias.text()
    assert "se repete 8 vezes" in texto and "Tipo 8: cota 23,160 m" in texto
    assert not j.barra.botao_aplicar.isEnabled()


def test_janela_edita_mantem_ids_e_encadeia(qtbot):
    e = edificio_exemplo()
    ids = [p.id for p in e.pavimentos]
    j = JanelaEdificio(e)
    qtbot.addWidget(j)
    m = j.tabela.modelo
    m.setData(m.index(1, 3), "3")            # pé-direito do tipo: 2,88 → 3,00; as cotas acima acompanham
    novo = j.edificio()
    assert [p.id for p in novo.pavimentos if p.tipo != "Fundação"] == ids   # a janela acrescenta a Fundação
    # o tipo fica a 3,00 do térreo; última repetição 3 + 7 × 3 = 24; cobertura a 2,88 dela (26/11/2026)
    assert novo.pavimentos[-1].cota == pytest.approx(26.88)
    assert "Sem pendências" in j.pendencias.text()
    assert j.barra.botao_aplicar.isEnabled()


def test_janela_cota_desloca_o_edificio_sem_mudar_pe_direito(qtbot):
    j = JanelaEdificio(edificio_exemplo())
    qtbot.addWidget(j)
    m = j.tabela.modelo
    nomes = [l["nome"] for l in m.linhas]
    assert nomes == ["Cobertura", "Tipo", "Térreo", "Fundação"]
    m.setData(m.index(2, 2), "1,5")          # Térreo: 0,00 → 1,50 (Z global do edifício)
    cotas = {l["nome"]: l["cota"] for l in m.linhas}
    # oráculo: tudo sobe 1,50
    assert cotas == pytest.approx({"Cobertura": 27.54, "Tipo": 4.5, "Térreo": 1.5, "Fundação": 0.5})
    # pé-direito até o de baixo (26/11/2026): a Fundação criada pela janela fica com zero e o Térreo, a 1,00 dela
    assert [l["pe_direito"] for l in m.linhas] == pytest.approx([2.88, 2.88, 1.0, 0.0])
    m.setData(m.index(2, 3), "2")            # pé-direito do Térreo 1,00 → 2,00: a Fundação fica, o resto sobe 1,00
    cotas = {l["nome"]: l["cota"] for l in m.linhas}
    assert cotas == pytest.approx({"Cobertura": 28.54, "Tipo": 5.5, "Térreo": 2.5, "Fundação": 0.5})
    assert "Sem pendências" in j.pendencias.text()


def test_janela_remover_pavimento_reencadeia(qtbot):
    j = JanelaEdificio(edificio_exemplo())
    qtbot.addWidget(j)
    j.tabela.selectRow(1)                     # remove o Tipo: a Cobertura desce para o pé-direito dela, 2,88, sobre o térreo
    j._remover_selecionada(j.tabela)
    cotas = {l["nome"]: l["cota"] for l in j.tabela.modelo.linhas}
    assert cotas == pytest.approx({"Cobertura": 2.88, "Térreo": 0.0, "Fundação": -1.0})


def test_janela_adiciona_pavimento_no_topo(qtbot):
    j = JanelaEdificio(edificio_exemplo())
    qtbot.addWidget(j)
    j.botao_adicionar.click()
    topo = j.tabela.modelo.linhas[0]
    assert topo["cota"] == pytest.approx(29.04)    # cobertura 26,04 + 3,00
    assert len(j.edificio().pavimentos) == 5        # 3 + a Fundação obrigatória + o novo


def test_janela_corpos_e_juntas(qtbot):
    j = JanelaEdificio(edificio_exemplo())
    qtbot.addWidget(j)
    j._adicionar_simples(j.tabela_corpos, "corpo")
    j._adicionar_simples(j.tabela_corpos, "corpo")
    j._adicionar_simples(j.tabela_juntas, "junta")
    mj = j.tabela_juntas.modelo
    mj.setData(mj.index(0, 1), "Corpo 1")
    mj.setData(mj.index(0, 2), "Corpo 2")
    e = j.edificio()
    assert e.juntas[0].corpo_a == e.corpos[0].id and e.juntas[0].corpo_b == e.corpos[1].id
    assert e.juntas[0].abertura == pytest.approx(0.02)


def test_janela_principal_aplica_com_desfazer(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    projeto = _projeto(edificio_exemplo())
    jp.definir_projeto(projeto)
    no = jp.nos["Edifícios"].child(0)
    assert [p.text() for p in jp.pavimentos_do_edificio(no)] == ["Cobertura", "Tipo (×8)", "Térreo"]

    def exec_falso(self):
        self.nome.setText("Torre B")
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_falso)
    jp.registro.executar("projeto.pavimentos")
    assert projeto.edificios[0].nome == "Torre B"
    assert jp.nos["Edifícios"].child(0).text() == "Torre B"
    assert not jp.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    jp.pilha_configuracoes.undo()
    assert projeto.edificios[0].nome == "Torre"


def test_sem_projeto_avisa(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.registro.executar("projeto.edificio")
    assert "Crie ou abra" in jp.statusBar().currentMessage()


def test_adicionar_abaixo_do_terreo_cria_subsolo(qtbot):
    """Pedido de 21/11/2026: abaixo do Térreo (cota 0,00) o pavimento novo é Subsolo, na cota 0,00 − 3,00 = −3,00."""
    j = JanelaEdificio(edificio_exemplo())
    qtbot.addWidget(j)
    terreo = next(r for r, l in enumerate(j.tabela.modelo.linhas) if l["tipo"] == "Térreo")
    j.tabela.selectRow(terreo)
    j.botao_adicionar_abaixo.click()
    novo = j.tabela.modelo.linhas[terreo + 1]
    assert novo["tipo"] == "Subsolo" and novo["cota"] == pytest.approx(-3.0)
