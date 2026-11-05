"""Captura de telas para docs/capturas/ (modo offscreen, sem abrir janela).

Uso: python tools/capturar.py amostra docs/capturas/B1.png
     python tools/capturar.py principal docs/capturas/B2.png
     python tools/capturar.py "edificio:Gerais" docs/capturas/C9/02-aba-gerais.png 1366x768
O terceiro argumento (opcional) redimensiona a tela antes da captura.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo_ui.tema.qt import aplicar_tema  # noqa: E402


def criar(nome: str):
    if nome == "amostra":
        from estructo_ui.amostra_tema import AmostraTema
        return AmostraTema()
    if nome == "principal":
        from estructo_ui.janela_principal import JanelaPrincipal
        return JanelaPrincipal()
    if nome == "principal_projeto":
        # aba Projeto do ribbon (C.9.2: comando "Novo edifício" no grupo Dados)
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.ribbon.setCurrentIndex(0)
        return janela
    if nome == "inspector":
        from PySide6.QtCore import QItemSelectionModel
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.arvore.selectionModel().select(janela.item_projeto.index(),
                                              QItemSelectionModel.SelectionFlag.ClearAndSelect)
        return janela
    if nome == "novo_projeto":
        from estructo_ui.janelas.projeto import AssistenteNovoProjeto
        assistente = AssistenteNovoProjeto()
        assistente.show()
        assistente.next()
        assistente.next()
        return assistente
    if nome == "edificio" or nome.startswith("edificio:"):
        # C.9.2: Dados do edifício. "edificio:<aba>" abre na aba pedida (padrão: Pavimentos).
        from estructo.modelo import (Corpo, Edificio, Incendio, Junta, Obra, Pavimento, Projeto,
                                      RegiaoDurabilidade)
        from estructo_ui.janelas.edificio import ABAS_EDIFICIO, JanelaEdificio
        exemplo = Edificio("Torre (exemplo)", "residencial", pavimentos=[
            Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10),
            Pavimento("Cobertura", 31.80, 3.0, "Cobertura"), Pavimento("Ático", 34.80, 2.5, "Outro")])
        projeto = Projeto(obra=Obra("exemplo"), edificios=[exemplo],
                          regioes=[RegiaoDurabilidade("Superestrutura", "II"), RegiaoDurabilidade("Fundação", "III")],
                          incendio=Incendio(60, "NBR 14432 tabela A.1 (exemplo)"))
        torre, garagem = Corpo("Torre"), Corpo("Garagem")
        exemplo.corpos, exemplo.juntas = [torre, garagem], [Junta("J1", torre.id, garagem.id, 0.025)]
        from estructo.modelo import Criterio
        from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO
        projeto.obra = Obra("Residencial Exemplo", "Cliente (exemplo)", "Recife", "PE", "Rua Exemplo, 100",
                            ["Eng. Rodrigo"])
        projeto.materiais = [m for m in BIBLIOTECA_PADRAO if m.nome in ("C30", "C35", "CA-50", "CA-60")]
        projeto.criterios = [Criterio("gama_c", 1.4, "escritório", autor="Eng. Rodrigo", data="05/11/2026")]
        projeto.revisao = 12
        janela = JanelaEdificio(exemplo, projeto=projeto)
        janela.tabela.selectRow(2)   # Tipo ×10
        aba = nome.partition(":")[2] or "Pavimentos"
        janela.mostrar_aba(aba)
        if aba == "Materiais":
            janela.materiais.tabela.selectRow(0)
        if os.environ.get("ESTRUCTO_ZOOM"):   # captura de etapa: corte aproximado
            janela.show()
            janela.painel_corte.definir_zoom(float(os.environ["ESTRUCTO_ZOOM"]))
        return janela
    if nome == "edificio_cotas" or nome.startswith("edificio_cotas:"):
        # C.9.4: exemplo com Fundação, título, descrição, número do projeto e datas; o Térreo recebe a
        # cota absoluta 812,40 m pelo "Definir cota" (as demais cotas acompanham). "edificio_cotas:<aba>".
        # ESTRUCTO_MODO_COTA=1: só ativa o modo, sem aplicar a cota (etapa anterior).
        from estructo.modelo import Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janelas.edificio import JanelaEdificio
        exemplo = Edificio("Torre (exemplo)", "residencial", pavimentos=[
            Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
            Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10), Pavimento("Cobertura", 31.80, 3.0, "Cobertura"),
            Pavimento("Ático", 34.80, 2.5, "Outro")],
            titulo="Torre Norte — Residencial Exemplo", descricao="Edifício residencial de exemplo.\n"
            "Cotas absolutas a partir do levantamento (exemplo).", criado_em="2026-11-05T09:12:00",
            modificado_em="2026-11-05T14:30:00")
        projeto = Projeto(obra=Obra("Residencial Exemplo", "Cliente (exemplo)", "Recife", "PE", "Rua Exemplo, 100",
                                    ["Eng. Rodrigo"]), numero="2026-031", edificios=[exemplo], revisao=12)
        janela = JanelaEdificio(exemplo, projeto=projeto)
        aba = nome.partition(":")[2] or "Pavimentos"
        janela.mostrar_aba(aba)
        terreo = exemplo.pavimentos[1].id
        janela.selecionar_pavimento(terreo)
        if os.environ.get("ESTRUCTO_MODO_COTA"):
            janela.painel_corte.botao_definir_cota.setChecked(True)
        else:
            janela.definir_cota(terreo, 1, 812.40)
        return janela
    if nome.startswith("edificio_atp:"):
        # C.9.5: aba Gerais com o grupo da ATP no estado pedido (os mesmos sinais da edição pelo usuário):
        # padrao | cc2_dispensa | cc2_sem_justificativa | cc3_aviso | vida_60 | perfil_2014
        janela = criar("edificio_cotas:Gerais")
        estado = nome.partition(":")[2]
        janela.atp_responsavel.setText("Eng. Avaliador (exemplo), CREA 000000")
        janela.atp_responsavel.textEdited.emit(janela.atp_responsavel.text())
        if estado in ("cc2_dispensa", "cc2_sem_justificativa", "cc3_aviso"):
            janela.classe.setCurrentIndex(janela.classe.findData("CC2"))
            janela.classe.activated.emit(janela.classe.currentIndex())
            janela.atp_dispensada.setChecked(True)
            if estado != "cc2_sem_justificativa":
                janela.atp_justificativa.setText("Acordo de dispensa assinado em 05/11/2026 (exemplo)")
                janela.atp_justificativa.textEdited.emit(janela.atp_justificativa.text())
        if estado == "cc3_aviso":
            janela.classe.setCurrentIndex(janela.classe.findData("CC3"))
            janela.classe.activated.emit(janela.classe.currentIndex())
        if estado in ("vida_60", "perfil_2014"):
            janela.vida_util.setValue(60)
        if estado == "perfil_2014":
            janela.norma.setCurrentText("NBR 6118:2014 (só validação)")
            janela.norma.activated.emit(janela.norma.currentIndex())
        return janela
    if nome == "edificio_novo":
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.edificio import JanelaEdificio, edificio_novo
        projeto = Projeto(obra=Obra("exemplo"))
        return JanelaEdificio(edificio_novo(projeto), projeto=projeto, novo=True)
    if nome == "materiais":
        from estructo.modelo import Obra, Projeto
        from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO, JanelaMateriais
        janela = JanelaMateriais(Projeto(obra=Obra("exemplo"), materiais=list(BIBLIOTECA_PADRAO)))
        janela.tabela.selectRow(1)
        return janela
    if nome == "secoes":
        from estructo.modelo import Obra, Projeto, Secao
        from estructo_ui.janelas.secoes import JanelaSecoes
        return JanelaSecoes(Projeto(obra=Obra("exemplo"), secoes=[
            Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60}),
            Secao("VT 20x60", "T", {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10})]))
    if nome == "durabilidade":
        from estructo.modelo import Incendio, Obra, Projeto, RegiaoDurabilidade
        from estructo_ui.janelas.durabilidade import JanelaDurabilidade
        return JanelaDurabilidade(Projeto(obra=Obra("exemplo"), regioes=[
            RegiaoDurabilidade("Superestrutura", "II"),
            RegiaoDurabilidade("Fundação", "III", cobrimentos_usuario={"em contato com o solo": 50.0},
                               justificativa="exemplo: exigência do contratante")],
            incendio=Incendio(60, "NBR 14432 tabela A.1 (exemplo)")))
    if nome == "criterios" or nome.startswith(("criterios:", "criterios_pesquisa:")):
        # C.10.2: "criterios:<tipo>" abre na seção do tipo (padrão: CR5, em Vigas);
        # "criterios_pesquisa:<texto>" mostra a pesquisa por código ou nome.
        from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
        from estructo_ui.janelas.criterios import JanelaCriterios
        e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
        projeto = Projeto(obra=Obra("exemplo", autores=["Eng. Rodrigo"]), edificios=[e], criterios=[
            Criterio("inercia_vigas", 0.5, "escritório", autor="Eng. Rodrigo", data="05/11/2026"),
            Criterio("inercia_vigas", 0.35, "pavimento", e.pavimentos[0].id, "Eng. Rodrigo", "05/11/2026"),
            Criterio("flecha_denominador", 300.0, "escritório", autor="Eng. Rodrigo", data="05/11/2026")])
        if nome.startswith("criterios:"):
            return JanelaCriterios(projeto, tipo=nome.partition(":")[2])
        janela = JanelaCriterios(projeto, codigo="CR5")
        if nome.startswith("criterios_pesquisa:"):
            janela.pesquisa.setText(nome.partition(":")[2])
        return janela
    if nome == "principal_criterios":
        # C.10.2: aba Critérios do ribbon (logo depois de Projeto)
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Critérios"))
        return janela
    if nome.startswith("principal_aba:"):
        # C.11: janela principal com a aba <nome> do ribbon aberta (ex.: "principal_aba:Reservatórios")
        from estructo_ui.janela_principal import JanelaPrincipal
        janela = JanelaPrincipal()
        janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index(nome.partition(":")[2]))
        return janela
    if nome in ("biblioteca_avisos", "biblioteca_avisos_comparacao"):
        # C.10.1b/C.10.2: aplicar uma biblioteca formato versão 1 com sobrescrita da flecha. Passa pelo
        # caminho real (JanelaPrincipal.aplicar_biblioteca); a caixa "Biblioteca aberta com avisos" é
        # remontada com o título e o texto que o programa mostrou, e a comparação é a janela real.
        import json
        import tempfile
        from PySide6.QtWidgets import QMessageBox
        from estructo.modelo import Criterio, Obra, Projeto
        from estructo.modelo import biblioteca as bib
        from estructo_ui.janela_principal import JanelaPrincipal
        from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca
        caminho = Path(tempfile.mkdtemp()) / ("escritorio-antiga" + bib.EXTENSAO)
        caminho.write_text(json.dumps({"formato": bib.FORMATO, "versao_formato": 1, "biblioteca": {
            "nome": "Escritório (exemplo, formato 1)",
            "criterios": [{"chave": "flecha_denominador", "valor": 300.0, "escopo": "escritório",
                           "autor": "Eng. Rodrigo", "data": "01/10/2026", "id": "antiga"}]}}), encoding="utf-8")
        principal = JanelaPrincipal()
        principal.definir_projeto(Projeto(obra=Obra("exemplo", autores=["Eng. Rodrigo"]),
                                          criterios=[Criterio("gama_c", 1.4, "escritório")]))
        vistos: dict = {}
        original_info = QMessageBox.information
        original_exec = JanelaAplicarBiblioteca.exec
        QMessageBox.information = lambda _pai, titulo, texto, *a, **k: vistos.update(caixa=(titulo, texto))
        JanelaAplicarBiblioteca.exec = lambda self: vistos.update(janela=self) or 0
        try:
            principal.aplicar_biblioteca(str(caminho))
        finally:
            QMessageBox.information, JanelaAplicarBiblioteca.exec = original_info, original_exec
        if nome == "biblioteca_avisos_comparacao":
            return vistos["janela"]
        titulo, texto = vistos["caixa"]
        caixa = QMessageBox(QMessageBox.Icon.Information, titulo, texto, QMessageBox.StandardButton.Ok)
        caixa.setObjectName("caixaBibliotecaAvisos")
        return caixa
    if nome == "biblioteca":
        from estructo.modelo import Criterio, Material, Obra, Projeto
        from estructo.modelo.biblioteca import Biblioteca
        from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca
        projeto = Projeto(obra=Obra("exemplo"), materiais=[Material("C30", "concreto", 30.0),
                                                           Material("CA-50", "aço passivo", 500.0, None, 78.5)],
                          criterios=[Criterio("gama_c", 1.5, "escritório")])
        lida = Biblioteca("Escritório (exemplo)", [Material("C30", "concreto", 30.0),
                                                   Material("CA-50", "aço passivo", 500.0, 200000.0, 78.5),
                                                   Material("C40", "concreto", 40.0)],
                          [Criterio("gama_c", 1.4, "escritório"), Criterio("flecha_denominador", 300.0, "escritório")])
        return JanelaAplicarBiblioteca(projeto, lida)
    raise SystemExit(f"tela desconhecida: {nome}")


def main() -> None:
    nome, destino = sys.argv[1], Path(sys.argv[2])
    app = QApplication.instance() or QApplication(sys.argv)
    aplicar_tema(app)
    tela = criar(nome)
    if len(sys.argv) > 3:
        largura, altura = (int(x) for x in sys.argv[3].lower().split("x"))
        tela.resize(largura, altura)
    tela.show()
    for _ in range(5):
        app.processEvents()
    destino.parent.mkdir(parents=True, exist_ok=True)
    tela.grab().save(str(destino))
    print(destino)


if __name__ == "__main__":
    main()
