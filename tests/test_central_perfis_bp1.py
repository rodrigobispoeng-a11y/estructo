"""BP.1: a central de perfis e materiais, sem abrir as caixas de mensagem."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QMessageBox

from estructo.aco import biblioteca as bb
from estructo.aco import materiais as mt
from estructo.aco.secoes import secao
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.barras_metalicas import BarraMetalica
from estructo_ui.janelas import central_materiais as cm
from estructo_ui.janelas import central_perfis as cp


@pytest.fixture(autouse=True)
def _limpa(qapp):
    yield
    bb.assumir(None)
    bb.usar(bb.Biblioteca())


@pytest.fixture
def arquivo(tmp_path):
    b = bb.Biblioteca()
    bb.guardar_perfil(b, bb.PerfilProprio("VE 410", bb.I_SOLDADO, "Vigas", h=410, b=180, tw=6.3, tf=12.5))
    bb.guardar_aco(b, mt.Aco("SAC 350", 350, 500))
    bb.gravar(b, tmp_path / bb.NOME_ARQUIVO)
    return tmp_path / bb.NOME_ARQUIVO


def _responder(monkeypatch, classe, ajustar):
    """No lugar do usuário: mexe na janela e dá OK, se ela deixar."""
    def exec_(janela):
        ajustar(janela)
        return QDialog.DialogCode.Accepted if janela.salvar.isEnabled() else QDialog.DialogCode.Rejected
    monkeypatch.setattr(classe, "exec", exec_)


def _projeto(perfil: str) -> Projeto:
    e = Edificio(nome="Galpão", tipo_estrutura="Metálica", pavimentos=[Pavimento(nome="Cobertura")])
    e.barras_metalicas = [BarraMetalica(nome="T1", perfil=perfil, inicio=(0.0, 0.0, 3.0), fim=(5.0, 0.0, 3.0))]
    return Projeto(edificios=[e])


def test_as_categorias_cobrem_o_catalogo_inteiro(arquivo):
    c = cp.CentralDePerfis(arquivo)
    c.recarregar((cp.FABRICA, ""))
    assert len(c.modelo.perfis) == len(pf.de_fabrica())
    c.recarregar((cp.FABRICA, "Tubos"))
    assert {p.familia for p in c.modelo.perfis} == {pf.TUBO_RETANGULAR, pf.TUBO_CIRCULAR}
    c.recarregar((cp.ESCRITORIO, "Vigas"))
    assert [p.nome for p in c.modelo.perfis] == ["VE 410"]
    c.busca.setText("310 38.7")
    assert [p.nome for p in c.modelo.perfis] == ["W 310 × 38,7"]


def test_ordena_pela_inercia(arquivo):
    c = cp.CentralDePerfis(arquivo)
    c.modelo.sort(next(k for k, x in enumerate(c.modelo.colunas) if x.startswith("Ix")), Qt.SortOrder.DescendingOrder)
    ix = [c.modelo.valor(p, 8)[0] for p in c.modelo.perfis]
    assert c.modelo.colunas[8].startswith("Ix") and ix == sorted(ix, reverse=True)


def test_tirar_de_uso_vale_na_hora_e_fica_no_arquivo(arquivo):
    c = cp.CentralDePerfis(arquivo)
    nome = c.modelo.perfis[0].nome
    assert c.modelo.setData(c.modelo.index(0, 0), Qt.CheckState.Unchecked.value, Qt.ItemDataRole.CheckStateRole)
    assert pf.fora_de_uso(pf.perfil(nome)) and bb.abrir(arquivo).fora_de_uso == [nome]
    assert c.uso.text() == "Pôr em uso"
    c.alternar_uso()
    assert bb.abrir(arquivo).fora_de_uso == []


def test_cabo_de_aco_nao_se_copia(arquivo):
    c = cp.CentralDePerfis(arquivo)
    c.recarregar((cp.FABRICA, "Tirantes flexíveis"))
    for familia, copia in ((pf.CABO, False), (pf.REDONDA, True)):
        c.tabela.selectRow(next(i for i, p in enumerate(c.modelo.perfis) if p.familia == familia))
        assert c.copiar.isEnabled() is copia and (copia or not c.editar_ou_copiar())


def test_copiar_um_de_fabrica_para_editar(arquivo, monkeypatch):
    c = cp.CentralDePerfis(arquivo)
    c.selecionar("W 310 × 38,7")
    assert not c.editar.isEnabled()

    def ajustar(j):
        assert j.definicao().nome == "W 310 × 38,7 2"
        j.nome.setText("W 310 reforçado")
        assert j.medidas["area"].value() == 49.7
        j.medidas["tf"].setValue(6)                          # a área publicada era da mesa de 9,7: não pode continuar valendo
    _responder(monkeypatch, cp.JanelaPerfil, ajustar)
    assert c.copiar_para_editar()
    assert bb.abrir(arquivo).perfis[-1].tf == 6 and c.selecionados()[0].nome == "W 310 reforçado"
    s = secao("W 310 reforçado")                             # à mão: duas mesas de 165 × 6, alma de 298 × 5,8 e o raio de 9,86
    assert s.area * 1e4 == pytest.approx(2 * 16.5 * 0.6 + 29.8 * 0.58 + (4 - math.pi) * 0.986 ** 2, rel=2e-3)


def test_medida_errada_nao_salva_e_diz_por_que(arquivo):
    c = cp.CentralDePerfis(arquivo)
    j = cp.JanelaPerfil(bb.PerfilProprio("X", bb.I_SOLDADO, h=300, b=150, tw=6.3, tf=9.5), ["Vigas"], "Novo", lambda d: c._motivo(d, "", set()), pai=c)
    assert j.salvar.isEnabled() and j.croqui.caixa() is not None
    j.medidas["tf"].setValue(160)
    assert not j.salvar.isEnabled() and "não cabem" in j.motivo.text() and j.propriedades.rowCount() == 0
    j.medidas["tf"].setValue(9.5)
    j.nome.setText("VE 410")
    assert not j.salvar.isEnabled() and "Já existe" in j.motivo.text()
    j.nome.setText("X")
    for tipo in bb.TIPOS:
        j.tipo.setCurrentText(tipo)
        j.croqui.grab()


def test_em_uso_no_projeto_entra_com_outro_nome_e_troca_as_pecas(arquivo, monkeypatch):
    bb.usar(bb.abrir(arquivo))
    trocas = []
    bb.assumir(_projeto("VE 410"))
    c = cp.CentralDePerfis(arquivo, lambda *x: trocas.append(x) or True)
    c.recarregar((cp.ESCRITORIO, "Vigas"), "VE 410")

    def ajustar(j):
        j.nome.setText("VE 410")
        j.medidas["tf"].setValue(16)
        assert not j.salvar.isEnabled() and "em uso" in j.motivo.text()
        j.nome.setText("VE 410 reforçado")
    _responder(monkeypatch, cp.JanelaPerfil, ajustar)
    assert c.editar_proprio()
    assert trocas == [("VE 410", "VE 410 reforçado")]
    assert {p.nome: p.tf for p in bb.abrir(arquivo).perfis} == {"VE 410": 12.5, "VE 410 reforçado": 16}


def test_apagar_o_que_o_projeto_usa_deixa_a_medida_no_projeto(arquivo, monkeypatch):
    bb.usar(bb.abrir(arquivo))
    bb.assumir(_projeto("VE 410"))
    c = cp.CentralDePerfis(arquivo)
    c.recarregar((cp.ESCRITORIO, "Vigas"), "VE 410")
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    assert c.apagar_proprios()
    assert bb.abrir(arquivo).perfis == [] and "VE 410" in pf.catalogo() and list(bb.so_do_projeto()[0]) == ["VE 410"]
    c.recarregar((cp.PROJETO, ""), "VE 410")
    assert c.trazer_do_projeto()
    assert [p.nome for p in bb.abrir(arquivo).perfis] == ["VE 410"] and not bb.so_do_projeto()[0]


def test_arquivo_estragado_nao_e_sobrescrito(arquivo, monkeypatch):
    arquivo.write_text("{", encoding="utf-8")
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    c = cp.CentralDePerfis(arquivo)
    assert "não abriu" in c.aviso.text()
    assert not c.marcar_uso(["W 310 × 38,7"], False)
    assert avisos and arquivo.read_text(encoding="utf-8") == "{"


def test_importar_e_exportar(arquivo, tmp_path):
    c = cp.CentralDePerfis(arquivo)
    copia = tmp_path / ("copia" + bb.EXTENSAO)
    assert c.exportar_arquivo(str(copia))
    c2 = cp.CentralDePerfis(tmp_path / "vazia" / bb.NOME_ARQUIVO)
    assert not bb.do_escritorio().perfis and c2.importar_arquivo(str(copia))
    assert [p.nome for p in bb.do_escritorio().perfis] == ["VE 410"] and "Importados: 2" in c2.aviso.text()


def test_materiais(arquivo, monkeypatch):
    c = cp.CentralDePerfis(arquivo)
    m = c.materiais
    for k, grupo in enumerate(cm.NOTAS):
        m.grupos.setCurrentRow(k)
        assert m.tabela.rowCount() == len(cm.linhas(grupo)[1]) > 0
        assert m.novo.isHidden() == (grupo == cm.CONCRETO)
    m.grupos.setCurrentRow(0)
    m.recarregar("ASTM A36")
    assert not m.editar.isEnabled()

    def ajustar(j):
        j.nome.setText("A36 do lote")
        j.campos["fy"].setValue(380)
        assert "1,15" in j.limites.text()
        j.campos["fy"].setValue(270)
    _responder(monkeypatch, cm.JanelaAco, ajustar)
    assert m.copiar_para_editar() and mt.aco("A36 do lote").fy == 270 and m.editar.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    assert m.apagar_proprio() and [a.nome for a in bb.abrir(arquivo).acos] == ["SAC 350"]


def test_na_janela_principal(arquivo, monkeypatch, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.principal import perfis_e_materiais as pm
    monkeypatch.setattr(pm, "caminho_da_biblioteca", lambda _p: arquivo)
    j = JanelaPrincipal()
    qtbot.addWidget(j)        # fecha no fim: aberta, derrubava o Esc de test_vista_documento/test_vista_planta no mesmo processo
    assert "VE 410" in pf.catalogo()                          # lida na partida
    p = _projeto("VE 410")
    j.definir_projeto(p)
    monkeypatch.setattr(j, "_edificio_de_trabalho", lambda: p.edificios[0])
    assert pm.trocar_no_edificio(j, "VE 410", "VS 400 × 28") and p.edificios[0].barras_metalicas[0].perfil == "VS 400 × 28"
    assert not pm.trocar_no_edificio(j, "W 310 × 38,7", "VS 400 × 28")
    abertas = []
    monkeypatch.setattr(cp.CentralDePerfis, "exec", lambda c: abertas.append(c.caminho))
    j.registro.executar("projeto.perfis_e_materiais")
    assert abertas == [arquivo]


def test_ordenar_mantem_o_perfil_escolhido(arquivo):
    c = cp.CentralDePerfis(arquivo)
    c.selecionar("W 310 × 38,7")
    c.tabela.sortByColumn(2, Qt.SortOrder.DescendingOrder)
    assert [p.nome for p in c.selecionados()] == ["W 310 × 38,7"] == [c.titulo.text()]


def test_mudar_a_biblioteca_com_o_projeto_aberto_nao_mexe_nele(arquivo, tmp_path, monkeypatch):
    """O arquivo mudou noutra máquina, ou a pasta das Configurações é outra; e o desfazer traz de volta o que saiu."""
    from types import SimpleNamespace

    from estructo_ui.principal import perfis_e_materiais as pm
    bb.usar(bb.abrir(arquivo))
    p = _projeto("VE 410")
    bb.assumir(p)
    b = bb.abrir(arquivo)
    b.perfis[0].tf = 8.0
    bb.gravar(b, arquivo)
    onde = [arquivo]
    monkeypatch.setattr(pm, "caminho_da_biblioteca", lambda _p: onde[0])
    pm.carregar(SimpleNamespace(preferencias=None))
    assert secao("VE 410").tf == pytest.approx(0.0125)
    p.edificios[0].barras_metalicas[0].perfil = "VS 400 × 28"
    c = cp.CentralDePerfis(arquivo)
    assert "VE 410" in c.em_uso()
    onde[0] = tmp_path / "outra" / bb.NOME_ARQUIVO
    pm.carregar(SimpleNamespace(preferencias=None))
    p.edificios[0].barras_metalicas[0].perfil = "VE 410"
    bb.sincronizar(p)
    assert secao("VE 410").tf == pytest.approx(0.0125) and [d["tf"] for d in p.perfis_proprios] == [12.5]
