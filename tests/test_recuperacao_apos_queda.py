"""Recuperação depois de uma queda (estabilidade, 28/11/2026): janela «Recuperar trabalho», cópia com o arquivo de
origem, aviso de erro inesperado sem fechar e cópia antes do global."""
from __future__ import annotations

import json

from PySide6.QtCore import QSettings

from estructo.modelo import Criterio, Obra, Projeto
from estructo_ui import preferencias as pref
from estructo_ui import registro_falhas as rf


def _janela(qtbot, tmp_path, registro=None, interrompida=None):
    from estructo_ui.janela_principal import JanelaPrincipal
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    if registro is not None:
        jp.ligar_registro_de_falhas(registro, interrompida, oferecer=False)
    return jp


def _alterar(jp):
    from estructo_ui.janelas.criterios import SubstituirCriterios
    jp.pilha_desfazer.push(SubstituirCriterios(jp.projeto, [Criterio("gama_c", 1.5)], jp.projeto.norma))


def _projeto_salvo(jp, tmp_path, nome="Obra A"):
    jp.definir_projeto(Projeto(obra=Obra(nome)))
    jp.caminho_projeto = str(tmp_path / "obra.estr")
    assert jp.salvar_projeto()
    return jp.caminho_projeto


def test_copia_guarda_o_arquivo_de_origem_e_volta_a_ele(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path)
    original = _projeto_salvo(jp, tmp_path)
    _alterar(jp)
    copia = jp.salvar_recuperacao()
    origem = json.loads((tmp_path / "rec" / (copia.name + ".origem.json")).read_text(encoding="utf-8"))
    assert origem["original"] == original and origem["obra"] == "Obra A" and origem["gravada"]

    outra = _janela(qtbot, tmp_path)                      # «depois da queda»: outra sessão abre a cópia
    assert outra.abrir_copia_de_recuperacao(copia)
    assert outra.caminho_projeto == original               # Ctrl+S grava no original, não na cópia
    assert outra.ha_alteracoes()
    assert outra.projeto.obra.nome == "Obra A"
    from estructo_ui import recentes as rec
    assert str(copia) not in [r.caminho for r in rec.ler(outra.configuracoes)]   # a cópia não vira recente


def test_salvar_apaga_a_copia_e_a_origem(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path)
    _projeto_salvo(jp, tmp_path)
    _alterar(jp)
    copia = jp.salvar_recuperacao()
    assert jp.salvar_projeto()
    assert not copia.exists() and not (tmp_path / "rec" / (copia.name + ".origem.json")).exists()


def test_janela_de_recuperacao_na_abertura_depois_de_queda(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path)
    original = _projeto_salvo(jp, tmp_path)
    _alterar(jp)
    copia = jp.salvar_recuperacao()

    registro = rf.RegistroDeFalhas(tmp_path / "registro")
    interrompida = rf.SessaoInterrompida("2026-11-28T10:00:00-04:00", "2026-11-28T10:40:00-04:00", original,
                                         str(copia), "0.1.900")
    nova = _janela(qtbot, tmp_path)
    vistas = []

    def aceitar(janela):
        vistas.append((janela.texto.text(), janela.lista.count(), janela.botao_abrir_salvo.isEnabled()))
        janela._escolher(janela.ABRIR_COPIA)
        return True

    nova.ligar_registro_de_falhas(registro, None, oferecer=False)   # a janela é aberta abaixo, com `aceitar`
    assert nova.oferecer_recuperacao(interrompida, aceitar=aceitar) == 10
    texto, n, salvo = vistas[0]
    assert "fechou de forma inesperada" in texto and "28/11/2026 10:40" in texto and original in texto
    assert n == 1 and salvo
    assert nova.caminho_projeto == original and nova.ha_alteracoes()


def test_apagar_as_copias(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path)
    jp.definir_projeto(Projeto(obra=Obra("Sem arquivo")))
    _alterar(jp)
    copia = jp.salvar_recuperacao()

    def aceitar(janela):
        assert not janela.botao_abrir_salvo.isEnabled()      # projeto sem arquivo: nada salvo para abrir
        janela._escolher(janela.APAGAR)
        return True

    assert jp.oferecer_recuperacao(None, aceitar=aceitar) == 12
    assert not copia.exists() and jp.arquivos_de_recuperacao() == []


def test_decidir_depois_mantem_as_copias(qtbot, tmp_path):
    jp = _janela(qtbot, tmp_path)
    jp.definir_projeto(Projeto(obra=Obra("X")))
    _alterar(jp)
    copia = jp.salvar_recuperacao()
    assert jp.oferecer_recuperacao(None, aceitar=lambda janela: False) == 0
    assert copia.exists()


def test_erro_inesperado_vira_aviso_sem_fechar(qtbot, tmp_path):
    registro = rf.RegistroDeFalhas(tmp_path / "registro")
    jp = _janela(qtbot, tmp_path, registro)
    try:
        raise RuntimeError("falha de teste")
    except RuntimeError:
        import sys
        caminho = registro.registrar_excecao(*sys.exc_info())
    qtbot.waitUntil(lambda: getattr(jp, "aviso_erro", None) is not None, timeout=2000)
    assert jp.aviso_erro.isVisible() and "falha de teste" in jp.aviso_erro.text()
    assert caminho.name in jp.aviso_erro.informativeText()
    textos = [jp.lista_ocorrencias.item(i).text() for i in range(jp.lista_ocorrencias.count())]
    assert any("Erro inesperado: RuntimeError: falha de teste" in t for t in textos)
    jp.aviso_erro.close()


def test_erro_em_outra_linha_chega_pela_fila(qtbot, tmp_path):
    import sys
    import threading
    registro = rf.RegistroDeFalhas(tmp_path / "registro")
    jp = _janela(qtbot, tmp_path, registro)

    def falhar():
        try:
            raise ValueError("na linha do cálculo")
        except ValueError:
            registro.registrar_excecao(*sys.exc_info(), onde="linha calculo")

    t = threading.Thread(target=falhar)
    t.start()
    t.join()
    qtbot.waitUntil(lambda: any("na linha do cálculo" in jp.lista_ocorrencias.item(i).text()
                                for i in range(jp.lista_ocorrencias.count())), timeout=2000)
    jp.aviso_erro.close()


def test_marcador_acompanha_o_projeto_aberto(qtbot, tmp_path):
    registro = rf.RegistroDeFalhas(tmp_path / "registro")
    registro.abrir_sessao()
    jp = _janela(qtbot, tmp_path, registro)
    original = _projeto_salvo(jp, tmp_path)
    dados = json.loads(registro.marcador.read_text(encoding="utf-8"))
    assert dados["projeto"] == original
    _alterar(jp)
    copia = jp.salvar_recuperacao()
    assert json.loads(registro.marcador.read_text(encoding="utf-8"))["recuperacao"] == str(copia)
    registro.fechar_sessao()


def test_global_grava_a_copia_antes_de_calcular(qtbot, tmp_path, monkeypatch):
    jp = _janela(qtbot, tmp_path)
    jp.definir_projeto(Projeto(obra=Obra("G")))
    _alterar(jp)
    chamadas = []
    monkeypatch.setattr(jp, "salvar_recuperacao", lambda **k: chamadas.append(k))
    jp.processar_global(("pilares",))                 # sem edifício: volta logo, mas depois da cópia? não
    assert chamadas == []                             # sem edifício não há cálculo nem cópia
    from estructo.modelo import Edificio
    jp.projeto.edificios.append(Edificio(nome="E"))
    monkeypatch.setattr(jp, "_edificio_de_trabalho", lambda: jp.projeto.edificios[0])
    from estructo_ui.janelas import andamento
    monkeypatch.setattr(andamento.JanelaAndamento, "exec", lambda self: 0)
    jp.processar_global(("pilares",))
    assert chamadas == [{"forcar": True}]          # mesmo com uma janela modal aberta (o Processar de um diálogo)


def test_abertura_com_copias_agenda_a_janela(qtbot, tmp_path, monkeypatch):
    jp = _janela(qtbot, tmp_path)
    jp.definir_projeto(Projeto(obra=Obra("Y")))
    _alterar(jp)
    jp.salvar_recuperacao()
    nova = _janela(qtbot, tmp_path)
    chamadas = []
    monkeypatch.setattr(nova, "oferecer_recuperacao", lambda interrompida=None: chamadas.append(interrompida))
    nova.ligar_registro_de_falhas(rf.RegistroDeFalhas(tmp_path / "registro"), None)
    qtbot.waitUntil(lambda: chamadas == [None], timeout=2000)
