"""C.12.2: editor de vento (janela própria) aberto pela aba Cargas da janela Dados do edifício.

A tela só exibe o que `estructo.cargas.vento` calcula: os testes comparam as células com os valores do
domínio passados pela mesma conversão de borda. Conversões (° ↔ rad, kPa ↔ tf/m², kN ↔ tf, velocidade)
conferidas com fatores escritos à mão.
"""
import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from estructo import unidades as u
from estructo.cargas.vento import forcas_arrasto, vento_por_pavimento
from estructo.modelo import DirecaoVento, Edificio, Obra, Pavimento, Projeto, Vento
from estructo_ui.janelas.edificio import CAMPOS_EDITADOS, AplicarDadosEdificio, JanelaEdificio
from estructo_ui.janelas.vento import (
    FAIXA_VALIDACAO, UNIDADE_VELOCIDADE, JanelaVento, apresentar_forca, apresentar_pressao, apresentar_velocidade,
    avisos_de_origem, velocidade_de_interna, velocidade_para_interna,
)


def _edificio(vento: Vento | None = None) -> Edificio:
    # Fundação 0,00 (h 0); Térreo 0,00 (h 3,00); Tipo ×10 a partir de 3,00 (h 2,88) → 31,80; Cobertura 31,80
    return Edificio("Torre", "residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10), Pavimento("Cobertura", 31.80, 3.0, "Cobertura")],
        vento=vento)


def _vento() -> Vento:
    return Vento(40.0, categoria="IV", classe="B", grupo_s3=2,
                 origens={"v0": "isopleta (exemplo)", "categoria": "urbana densa", "classe": "fachada 34 m",
                          "grupo_s3": "residencial"},
                 direcoes=[DirecaoVento("X+", 0.0, 1.30, 20.0, {"ca": "figura 4 (exemplo)", "largura": "planta"}),
                           DirecaoVento("Y+", math.pi / 2, 1.10, 30.0, {"ca": "figura 4 (exemplo)",
                                                                         "largura": "planta"})])


def _janela_vento(qtbot, vento=None) -> JanelaVento:
    j = JanelaVento(_edificio(vento))
    qtbot.addWidget(j)
    j.show()
    return j


def _digitar(campo, texto: str) -> None:
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def _escolher(combo, dado) -> None:
    combo.setCurrentIndex(combo.findData(dado))


def _celula(tabela, chave: str, linha: int, texto: str) -> None:
    modelo = tabela.modelo
    k = next(i for i, c in enumerate(modelo.colunas) if c.chave == chave)
    modelo.setData(modelo.index(linha, k), texto)


def _preencher(j: JanelaVento) -> None:
    """Exemplo do C.12.2: V0 40, categoria IV classe B, grupo 2, duas direções."""
    _digitar(j.v0, "40")
    j.origem_v0.setText("isopleta (exemplo)")
    _escolher(j.categoria, "IV")
    j.origem_categoria.setText("urbana densa")
    _escolher(j.classe, "B")
    j.origem_classe.setText("fachada 34 m")
    _escolher(j.grupo, 2)
    j.origem_grupo.setText("residencial")
    for linha, (ang, ca, larg) in enumerate((("0", "1,3", "20"), ("90", "1,1", "30"))):
        j.botao_adicionar.click()
        _celula(j.tabela, "angulo", linha, ang)
        _celula(j.tabela, "ca", linha, ca)
        _celula(j.tabela, "origem_ca", linha, "figura 4 (exemplo)")
        _celula(j.tabela, "largura", linha, larg)
        _celula(j.tabela, "origem_largura", linha, "planta")
    j.origem_grupo.textEdited.emit(j.origem_grupo.text())


def _textos(tabela, coluna: int) -> list[str]:
    return [tabela.item(r, coluna).text() for r in range(tabela.rowCount())]


# --- abertura e gravação -------------------------------------------------------------------
def test_botao_da_aba_cargas_abre_o_editor_sobre_a_copia_de_trabalho(qtbot, monkeypatch):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto)
    qtbot.addWidget(j)
    j.mostrar_aba("Cargas")
    assert j.botoes_cargas["vento"].isEnabled() and j.botoes_cargas["vento"].text() == "Editor de vento…"
    assert j.resumo_vento.text() == "Vento não informado."
    j.nome.setText("Torre Nova")              # alteração ainda não gravada: o editor já vê
    vistos = {}

    def exec_cancela(self):
        vistos["titulo"] = self.windowTitle()
        vistos["pavimentos"] = len(self.edificio.instancias())
        return 0
    monkeypatch.setattr(JanelaVento, "exec", exec_cancela)
    j.botoes_cargas["vento"].click()
    assert vistos == {"titulo": "Vento (NBR 6123) — Torre Nova", "pavimentos": 13}
    assert j.edificio().vento is None          # Cancelar no editor não muda nada


def test_editar_gravar_e_desfazer_em_um_passo(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto)

    def vento_ok(self):
        _preencher(self)
        assert self.barra.botao_aplicar.isEnabled()
        return 1

    def edificio_ok(self):
        assert not self.barra.botao_aplicar.isEnabled()   # nada alterado ainda
        assert self.editar_vento()
        assert self.barra.botao_aplicar.isEnabled()
        assert "alterado, grava com o OK" in self.resumo_vento.text()
        return 1
    monkeypatch.setattr(JanelaVento, "exec", vento_ok)
    monkeypatch.setattr(JanelaEdificio, "exec", edificio_ok)
    jp.registro.executar("projeto.edificio")
    v = projeto.edificios[0].vento
    assert (v.v0, v.categoria, v.classe, v.grupo_s3) == (40.0, "IV", "B", 2)
    assert [(d.nome, d.ca, d.largura) for d in v.direcoes] == [("X+", 1.3, 20.0), ("Y+", 1.1, 30.0)]
    assert v.direcoes[1].angulo == pytest.approx(math.pi / 2)
    assert v.origens["classe"] == "fachada 34 m" and v.direcoes[0].origens == {"ca": "figura 4 (exemplo)",
                                                                                "largura": "planta"}
    assert jp.pilha_desfazer.count() == 1      # vento e edifício num único passo
    jp.pilha_desfazer.undo()
    assert projeto.edificios[0].vento is None
    jp.pilha_desfazer.redo()
    assert projeto.edificios[0].vento == v


def test_aplicar_dados_edificio_leva_o_vento(qtbot):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    alvo = projeto.edificios[0]
    j = JanelaEdificio(alvo, projeto=projeto)
    qtbot.addWidget(j)
    assert "vento" in CAMPOS_EDITADOS
    v = _vento()
    j._vento = v
    assert j.edificio_alterado() and j.edificio().vento == v
    cmd = AplicarDadosEdificio(projeto, alvo, j.edificio())
    cmd.redo()
    assert alvo.vento == v
    cmd.undo()
    assert alvo.vento is None


# --- resultados ----------------------------------------------------------------------------
def test_resultados_por_pavimento_sao_os_do_dominio(qtbot):
    j = _janela_vento(qtbot, _vento())
    assert j.resultados_visiveis and j.abas_resultado.isVisible() and not j.sem_resultados.isVisible()
    dominio = list(reversed(vento_por_pavimento(_edificio(_vento()))))   # tela: de cima para baixo
    t = j.tabela_pavimentos
    assert t.rowCount() == len(dominio) == 13
    assert [t.horizontalHeaderItem(k).text() for k in range(6)] == [
        "Pavimento", "Cota N.O (m)", "z (m)", "S2", "Vk (m/s)", "q (tf/m²)"]
    assert _textos(t, 0) == [p.nome for p in dominio]
    assert _textos(t, 2) == [u.formatar_numero(p.z, 3) for p in dominio]
    assert _textos(t, 3) == [u.formatar_numero(p.s2, 3) for p in dominio]
    assert _textos(t, 4) == [u.formatar_numero(p.vk, 2) for p in dominio]
    # q: kPa do domínio ÷ 9,80665 (1 tf/m² = 9,80665 kPa) na tela
    assert _textos(t, 5) == [u.formatar_numero(p.q / 9.80665, 4) for p in dominio]


def test_forcas_por_direcao_e_total_sao_os_do_dominio(qtbot):
    j = _janela_vento(qtbot, _vento())
    dominio = forcas_arrasto(_edificio(_vento()))
    assert [j.abas_direcoes.tabText(i) for i in range(j.abas_direcoes.count())] == ["X+", "Y+"]
    for i, fd in enumerate(dominio):
        pagina = j.abas_direcoes.widget(i)
        t = pagina.findChild(type(j.tabela_pavimentos), f"tabelaForcas_{fd.nome}")
        niveis = list(reversed(fd.niveis))
        assert t.rowCount() == len(niveis) + 1
        assert _textos(t, 6)[:-1] == [u.formatar_numero(n.forca / 9.80665, 3) for n in niveis]   # kN → tf
        assert t.item(len(niveis), 0).text() == "Total"
        assert t.item(len(niveis), 6).text() == u.formatar_numero(fd.total / 9.80665, 3)
        assert f"total {u.formatar_numero(fd.total / 9.80665, 3)} tf" in pagina.findChild(QLabel, "cabecalhoDirecao").text()
    # Fundação e Térreo na mesma cota formam um nível
    assert j.abas_direcoes.widget(0).findChild(type(j.tabela_pavimentos), "tabelaForcas_X+").item(11, 0).text() \
        == "Fundação + Térreo"


def test_faixa_de_validacao_sempre_sobre_os_resultados(qtbot):
    for vento in (_vento(), Vento()):
        j = _janela_vento(qtbot, vento)
        faixa = j.faixa_validacao
        assert faixa.isVisible() and faixa.property("aviso") == "ambar"
        rotulos = faixa.findChildren(QLabel)
        assert rotulos[0].pixmap() is not None and not rotulos[0].pixmap().isNull()   # ícone além da cor
        assert rotulos[1].text() == FAIXA_VALIDACAO
        assert "D-10" in FAIXA_VALIDACAO and "D-11" in FAIXA_VALIDACAO and "hipótese conservadora" in FAIXA_VALIDACAO


def test_dados_invalidos_nao_mostram_resultados(qtbot):
    j = _janela_vento(qtbot)                    # vento novo: nada informado
    assert not j.resultados_visiveis and j.sem_resultados.isVisible() and not j.abas_resultado.isVisible()
    textos = [j.pendencias.item(i).text() for i in range(j.pendencias.count())]
    assert any("V0" in t and t.startswith("Erro:") for t in textos)
    assert any("categoria de rugosidade" in t for t in textos) and any("grupo de S3" in t for t in textos)
    assert j.tabela_pavimentos.rowCount() == 0
    # com tudo válido aparecem; um erro novo (Ca sem origem) some com eles de novo
    _preencher(j)
    assert j.resultados_visiveis
    _celula(j.tabela, "origem_ca", 0, "")
    assert not j.resultados_visiveis
    assert any("origem de Ca" in j.pendencias.item(i).text() for i in range(j.pendencias.count()))


def test_campo_invalido_bloqueia_ok_e_resultados(qtbot):
    j = _janela_vento(qtbot, _vento())
    _digitar(j.v0, "abc")
    assert not j.campos_validos() and not j.barra.botao_aplicar.isEnabled()
    assert not j.resultados_visiveis
    _digitar(j.v0, "45")
    assert j.barra.botao_aplicar.isEnabled() and j.vento().v0 == 45.0 and j.resultados_visiveis


def test_avisos_de_origem_faltando(qtbot):
    v = _vento()
    v.origens.pop("categoria")
    v.origens.pop("grupo_s3")
    v.direcoes[1].origens.pop("largura")
    assert avisos_de_origem(v) == ["Informe a origem da categoria de rugosidade.", "Informe a origem do grupo de S3.",
                                   "Y+: informe a origem da largura."]
    j = _janela_vento(qtbot, v)
    textos = [j.pendencias.item(i).text() for i in range(j.pendencias.count())]
    assert "Aviso: Y+: informe a origem da largura." in textos
    assert j.resultados_visiveis                 # aviso não bloqueia
    assert not j.pendencias.item(0).icon().isNull()


# --- conversões de borda -------------------------------------------------------------------
def test_angulo_em_graus_na_tela_e_rad_no_modelo(qtbot):
    j = _janela_vento(qtbot, _vento())
    k = next(i for i, c in enumerate(j.tabela.modelo.colunas) if c.chave == "angulo")
    assert j.tabela.modelo.headerData(k, Qt.Orientation.Horizontal) == "Ângulo (°)"
    assert j.tabela.modelo.index(1, k).data() == "90,0"           # π/2 rad
    _celula(j.tabela, "angulo", 1, "45")
    assert j.vento().direcoes[1].angulo == pytest.approx(math.pi / 4)
    _celula(j.tabela, "angulo", 0, "180")
    assert j.vento().direcoes[0].angulo == pytest.approx(math.pi)


def test_pressao_forca_e_velocidade_na_unidade_de_apresentacao():
    # perfil TQS: 1 tf/m² = 9,80665 kPa; 1 tf = 9,80665 kN (g padrão)
    assert u.unidade_de_apresentacao("pressao") == "tf/m²" and u.unidade_de_apresentacao("forca") == "tf"
    assert apresentar_pressao(9.80665) == "1,0000"
    assert apresentar_pressao(0.981) == u.formatar_numero(0.981 / 9.80665, 4)
    assert apresentar_forca(98.0665) == "10,000"
    # velocidade (conversão local da tela, sem mexer na tabela global do ADR-0001): 3,6 km/h = 1 m/s
    assert UNIDADE_VELOCIDADE == "m/s"
    assert velocidade_para_interna(36.0, "km/h") == pytest.approx(10.0)
    assert velocidade_de_interna(10.0, "km/h") == pytest.approx(36.0)
    assert velocidade_de_interna(38.5) == 38.5 and apresentar_velocidade(38.5) == "38,50"
    assert "velocidade" not in u.GRANDEZAS                # a tela não altera a tabela do domínio


def test_v0_mostra_m_s(qtbot):
    j = _janela_vento(qtbot, _vento())
    assert j.v0.rotulo_unidade.text() == "m/s" and j.v0.editor.text() == "40,0"
    _digitar(j.v0, "42,5")
    assert j.vento().v0 == 42.5                           # m/s na tela e no modelo


# --- S1, classe, terreno -------------------------------------------------------------------
def test_s1_do_usuario_so_no_talude_com_origem_obrigatoria(qtbot):
    j = _janela_vento(qtbot, _vento())
    assert not j.s1.isEnabled() and j.s1.editor.text() == "1,00"      # plano: 5.2 a
    _escolher(j.caso_s1, "vale")
    assert j.s1.editor.text() == "0,90" and not j.s1.isEnabled()
    _escolher(j.caso_s1, "talude ou morro")
    assert j.s1.isEnabled() and j.origem_s1.isEnabled()
    _digitar(j.s1, "1,12")
    assert not j.resultados_visiveis
    assert any("exige a origem" in j.pendencias.item(i).text() for i in range(j.pendencias.count()))
    j.origem_s1.setText("cálculo da 5.2 b (exemplo)")
    j.origem_s1.textEdited.emit(j.origem_s1.text())
    assert j.resultados_visiveis and j.vento().s1 == pytest.approx(1.12)
    assert "S1 = 1,12 — usuário: cálculo da 5.2 b (exemplo)" in j.fatores.text()
    # volta ao plano: S1 do usuário não entra e o valor gravado continua o original
    _escolher(j.caso_s1, "plano")
    assert j.vento().s1 == _vento().s1


def test_classe_pela_maior_dimensao(qtbot):
    j = _janela_vento(qtbot)
    assert not j.botao_classe.isEnabled()
    _digitar(j.maior_dimensao, "34")
    assert "classe B" in j.sugestao_classe.text()
    assert j.classe.currentData() == ""        # só sugere; o usuário escolhe
    j.botao_classe.click()
    assert j.classe.currentData() == "B" and "5.3.2" in j.origem_classe.text() and "34,00 m" in j.origem_classe.text()
    _digitar(j.maior_dimensao, "60")
    assert j.aplicar_classe_pela_dimensao() == "C"


def test_cota_do_terreno_padrao_d09_e_informada(qtbot):
    j = _janela_vento(qtbot, _vento())
    assert not j.cota_terreno.isEnabled()
    assert "Em uso (padrão): 0,000 m" in j.terreno_padrao.text() and "D-09" in j.terreno_padrao.text()
    j.informar_terreno.setChecked(True)
    _digitar(j.cota_terreno, "-1,5")
    j.origem_terreno.setText("levantamento (exemplo)")
    j.origem_terreno.textEdited.emit(j.origem_terreno.text())
    v = j.vento()
    assert v.cota_terreno == -1.5 and v.origens["cota_terreno"] == "levantamento (exemplo)"
    assert j.tabela_pavimentos.item(0, 2).text() == "33,300"          # Cobertura: 31,80 − (−1,50)
    j.informar_terreno.setChecked(False)
    assert j.vento().cota_terreno is None


# --- preservação ---------------------------------------------------------------------------
def test_sem_alteracao_devolve_o_mesmo_vento(qtbot):
    v = _vento()
    v.origens["outra"] = "campo futuro"                # chave que a tela não edita
    v.direcoes[0].origens["nota"] = "anotação"
    v.s1 = 1.05                                        # guardado, não usado no caso plano
    j = _janela_vento(qtbot, v)
    assert j.vento() == v and not j.alterado() and not j.barra.botao_aplicar.isEnabled()
    assert [d.id for d in j.vento().direcoes] == [d.id for d in v.direcoes]
    _celula(j.tabela, "ca", 0, "1,4")
    novo = j.vento()
    assert novo.direcoes[0].ca == 1.4 and novo.direcoes[0].origens["nota"] == "anotação"
    assert novo.origens["outra"] == "campo futuro" and novo.s1 == 1.05


def test_vento_preservado_ao_editar_outra_coisa_no_edificio(qtbot):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio(_vento())])
    alvo = projeto.edificios[0]
    j = JanelaEdificio(alvo, projeto=projeto)
    qtbot.addWidget(j)
    j.uso.setText("comercial")
    j.uso.textEdited.emit("comercial")
    novo = j.edificio()
    assert novo.vento == alvo.vento and novo.vento is not alvo.vento
    cmd = AplicarDadosEdificio(projeto, alvo, novo)
    cmd.redo()
    assert alvo.uso == "comercial" and alvo.vento == novo.vento
    cmd.undo()
    assert alvo.uso == "residencial" and alvo.vento == novo.vento


def test_cancelar_no_editor_nao_muda_o_vento(qtbot, monkeypatch):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio(_vento())])
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto)
    qtbot.addWidget(j)

    def exec_cancela(self):
        _digitar(self.v0, "30")
        return 0
    monkeypatch.setattr(JanelaVento, "exec", exec_cancela)
    assert not j.editar_vento()
    assert j.edificio().vento.v0 == 40.0 and not j.edificio_alterado()


def test_remover_e_adicionar_direcao(qtbot):
    j = _janela_vento(qtbot, _vento())
    j.tabela.selectRow(0)
    j.botao_remover.click()
    assert [d.nome for d in j.vento().direcoes] == ["Y+"]
    j.botao_adicionar.click()
    nova = j.vento().direcoes[-1]
    assert nova.nome == "X+" and nova.angulo == 0.0 and nova.ca == 0.0
    assert not j.resultados_visiveis              # Ca não informado: erro do domínio
