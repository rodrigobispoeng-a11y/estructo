"""C.3: edifício, corpos, juntas, pavimentos, instâncias do tipo e encadeamento de cotas."""
import pytest

from estructo.modelo import AVISO, ERRO, Corpo, Edificio, Junta, Obra, Pavimento, Projeto, cotas_encadeadas, validar
from estructo.modelo.arquivo_provisorio import abrir, salvar


def edificio_exemplo() -> Edificio:
    # Cálculo manual: Térreo 0,00 (h 3,00) → Tipo começa em 3,00, 8 × 2,88 = 23,04 → Cobertura em 26,04
    return Edificio("Torre", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
        Pavimento("Cobertura", 26.04, 3.0, "Cobertura"),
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


def test_encadear_cotas():
    e = edificio_exemplo()
    e.pavimentos[1].altura = 3.0
    e.encadear_cotas()
    # 3,00 + 8 × 3,00 = 27,00
    assert e.pavimentos[2].cota == pytest.approx(27.0)
    assert e.pavimentos[0].cota == 0.0


def test_cotas_pelo_pe_direito():
    # Cálculo manual (pedido de 08/11/2026): Fundação −1,00 (h 1,00), Térreo h 3,00, Tipo h 2,88 × 8, Cobertura.
    # Relativas a partir da Fundação: 0; 1,00; 4,00; 4,00 + 23,04 = 27,04. Âncora na Fundação (−1,00).
    alturas, reps = [1.0, 3.0, 2.88, 3.0], [1, 1, 8, 1]
    assert cotas_encadeadas(alturas, reps, 0, -1.0) == pytest.approx([-1.0, 0.0, 3.0, 26.04])
    # Térreo levado a +0,50: tudo sobe 0,50 e nenhum pé-direito muda
    assert cotas_encadeadas(alturas, reps, 1, 0.5) == pytest.approx([-0.5, 0.5, 3.5, 26.54])
    with pytest.raises(ValueError):
        cotas_encadeadas(alturas, reps, 4, 0.0)


def test_pavimento_que_invade_o_de_cima_e_erro():
    e = edificio_exemplo()
    e.pavimentos[1].altura = 3.0   # termina em 27,00, cobertura em 26,04
    problemas = validar(_projeto(e))
    assert any(p.severidade == ERRO and "invade" in p.mensagem for p in problemas)


def test_vao_entre_pavimentos_e_aviso():
    e = edificio_exemplo()
    e.pavimentos[2].cota = 27.0
    problemas = validar(_projeto(e))
    assert any(p.severidade == AVISO and "Vão entre" in p.mensagem for p in problemas)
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
    assert novo.pavimentos[-1].cota == pytest.approx(27.0)    # 3 + 8 × 3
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
    assert [l["altura"] for l in m.linhas] == pytest.approx([3.0, 2.88, 3.0, 1.0])
    m.setData(m.index(3, 3), "2")            # pé-direito da Fundação 1,00 → 2,00: a Fundação fica, o resto sobe 1,00
    cotas = {l["nome"]: l["cota"] for l in m.linhas}
    assert cotas == pytest.approx({"Cobertura": 28.54, "Tipo": 5.5, "Térreo": 2.5, "Fundação": 0.5})
    assert "Sem pendências" in j.pendencias.text()


def test_janela_remover_pavimento_reencadeia(qtbot):
    j = JanelaEdificio(edificio_exemplo())
    qtbot.addWidget(j)
    j.tabela.selectRow(1)                     # remove o Tipo: a Cobertura desce para 3,00
    j._remover_selecionada(j.tabela)
    cotas = {l["nome"]: l["cota"] for l in j.tabela.modelo.linhas}
    assert cotas == pytest.approx({"Cobertura": 3.0, "Térreo": 0.0, "Fundação": -1.0})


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
