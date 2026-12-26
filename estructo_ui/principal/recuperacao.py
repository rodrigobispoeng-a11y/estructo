"""Erros inesperados e recuperação depois de uma queda (estabilidade, pedido do Eng. Rodrigo de 28/11/2026).

Métodos da `JanelaPrincipal`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`.

- `ligar_registro_de_falhas`: o `app.py` entrega o `registro_falhas.RegistroDeFalhas` já instalado e o que ele achou
  da sessão anterior. Erro não tratado (de qualquer linha) chega aqui pela fila do Qt e vira aviso, sem fechar o
  programa; a sessão interrompida ou cópias de recuperação abrem a janela «Recuperar trabalho».
- A cópia de recuperação ganha ao lado um `.origem.json` com o arquivo de onde veio: abrir a cópia devolve o projeto
  com as alterações e com o caminho do arquivo original, marcado como não salvo (Ctrl+S grava no original).
- Antes de um processamento global, a cópia de recuperação é gravada (se houver alteração não salva).
"""
from __future__ import annotations

import datetime as _dt
import json
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QSizePolicy, QSpacerItem

INTERVALO_AVISOS_S = 60.0         # um aviso em caixa por minuto; os outros só na barra e nas ocorrências
SUFIXO_ORIGEM = ".origem.json"


class _PonteDeErro(QObject):
    erro = Signal(str, str)        # (resumo, caminho do registro); chega na linha da interface pela fila


def origem_da_copia(copia: Path) -> dict:
    try:
        dados = json.loads(Path(str(copia) + SUFIXO_ORIGEM).read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


class RecuperacaoMixin:
    registro_falhas = None
    _ultimo_aviso_erro = -1e9

    # --- registro de falhas -------------------------------------------------------------------
    def ligar_registro_de_falhas(self, registro, interrompida=None, oferecer: bool = True) -> None:
        self.registro_falhas = registro
        self._ponte_erro = _PonteDeErro(self)
        self._ponte_erro.erro.connect(self._mostrar_erro_inesperado)
        registro.ao_erro = self._ponte_erro.erro.emit
        self._atualizar_marcador_da_sessao()
        if oferecer and (interrompida is not None or self.arquivos_de_recuperacao()):
            QTimer.singleShot(0, lambda: self.oferecer_recuperacao(interrompida))

    def _atualizar_marcador_da_sessao(self, recuperacao: str | None = None) -> None:
        if self.registro_falhas is not None:
            self.registro_falhas.atualizar_sessao(projeto=str(self.caminho_projeto or ""), recuperacao=recuperacao)

    def _mostrar_erro_inesperado(self, resumo: str, caminho: str) -> None:
        texto = f"Erro inesperado: {resumo}"
        self.lista_ocorrencias.addItem(f"{texto} (registro em {caminho})" if caminho else texto)
        self.statusBar().showMessage(texto + " — o programa continua aberto", 15000)
        agora = time.monotonic()
        if agora - self._ultimo_aviso_erro < INTERVALO_AVISOS_S:
            return
        self._ultimo_aviso_erro = agora
        caixa = QMessageBox(QMessageBox.Icon.Warning, "Erro inesperado",
                            f"{resumo}\n\nO Estructo continua aberto e o comando foi interrompido. Se algo parecer "
                            "errado, salve com outro nome (Salvar como) e abra de novo.", parent=self)
        caixa.setObjectName("avisoErroInesperado")
        if caminho:
            caixa.setInformativeText(f"Detalhes gravados em {Path(caminho).name}, na pasta do registro de falhas.")
            abrir = caixa.addButton("Abrir a pasta do registro", QMessageBox.ButtonRole.ActionRole)
            abrir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(caminho).parent))))
        caixa.addButton(QMessageBox.StandardButton.Ok)
        grade = caixa.layout()          # largura mínima: a caixa padrão quebra o texto em linhas curtas demais
        grade.addItem(QSpacerItem(460, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding),
                      grade.rowCount(), 0, 1, grade.columnCount())
        caixa.setModal(False)
        caixa.show()
        self.aviso_erro = caixa

    # --- cópias de recuperação ----------------------------------------------------------------
    def gravar_origem_da_copia(self, copia: Path) -> None:
        dados = {"original": str(self.caminho_projeto or ""),
                 "obra": (self.projeto.obra.nome if self.projeto else "") or "",
                 "gravada": _dt.datetime.now().astimezone().isoformat(timespec="seconds")}
        try:
            Path(str(copia) + SUFIXO_ORIGEM).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        self._atualizar_marcador_da_sessao(recuperacao=str(copia))

    def copias_de_recuperacao(self) -> list:
        from estructo_ui.janelas.recuperacao import Copia
        copias = []
        for p in self.arquivos_de_recuperacao():
            o = origem_da_copia(p)
            try:
                gravada = _dt.datetime.fromisoformat(o["gravada"]) if o.get("gravada") else None
            except ValueError:
                gravada = None
            if gravada is None:
                gravada = _dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone()
            nome = p.name.removesuffix(".recuperacao.estructo.json")
            copias.append(Copia(p, o.get("obra") or nome, o.get("original", ""), gravada))
        return copias

    def oferecer_recuperacao(self, interrompida=None, aceitar=None) -> int:
        """A janela «Recuperar trabalho». `aceitar(janela) -> bool` substitui o exec (testes). Devolve a escolha."""
        from estructo_ui.janelas.recuperacao import JanelaRecuperacao
        pasta = str(self.registro_falhas.pasta) if self.registro_falhas is not None else ""
        from estructo_ui.splash import fechar_telas_de_carregamento
        fechar_telas_de_carregamento()       # a tela de carregamento fica por cima de tudo: sai antes da janela
        janela = JanelaRecuperacao(self.copias_de_recuperacao(), interrompida, pasta, self)
        self.janela_recuperacao = janela
        ok = aceitar(janela) if aceitar is not None else bool(janela.exec())
        if not ok:
            return 0
        if janela.escolha == janela.ABRIR_COPIA and janela.copia_escolhida() is not None:
            self.abrir_copia_de_recuperacao(janela.copia_escolhida().caminho)
        elif janela.escolha == janela.ABRIR_SALVO and janela.arquivo_salvo():
            self.abrir_projeto(janela.arquivo_salvo())
        elif janela.escolha == janela.APAGAR:
            for c in janela.copias:
                c.caminho.unlink(missing_ok=True)
                Path(str(c.caminho) + SUFIXO_ORIGEM).unlink(missing_ok=True)
            self.statusBar().showMessage(f"Cópias de recuperação apagadas: {len(janela.copias)}", 6000)
        return janela.escolha

    def abrir_copia_de_recuperacao(self, copia: str | Path) -> bool:
        """Abre a cópia como o projeto de onde ela veio, com as alterações marcadas como não salvas."""
        from estructo_ui import recentes as rec
        copia = Path(copia)
        original = origem_da_copia(copia).get("original", "")
        if not self.abrir_projeto(str(copia)):
            return False
        rec.remover(self.configuracoes, str(copia))           # a cópia não entra nos recentes
        if original and Path(original).parent.is_dir():
            self.caminho_projeto = original
            rec.registrar(self.configuracoes, self.projeto, original)
        self._alteracoes_fora_das_pilhas = True
        self.atualizar_estado_do_projeto()
        self._atualizar_marcador_da_sessao()
        destino = original or "um arquivo novo (Salvar como)"
        self.statusBar().showMessage(f"Cópia de recuperação aberta; salve para gravar em {destino}", 10000)
        self.lista_comandos.addItem(f"Recuperado de {copia.name}: alterações não salvas; Ctrl+S grava em {destino}")
        return True

    # --- versões anteriores (salvamento automático) ---------------------------------------------
    def abrir_versoes_anteriores(self, aceitar=None, confirmar=None) -> int:
        """Ferramentas › Versões anteriores. `aceitar(janela) -> bool` e `confirmar(texto) -> bool` substituem o exec
        e a pergunta (testes). Devolve a escolha (0 = fechou)."""
        from estructo_ui import versoes as ver
        from estructo_ui.janelas.versoes import JanelaVersoes
        if self.projeto is None or not self.caminho_projeto:
            self.statusBar().showMessage("Versões anteriores: salve o projeto primeiro (as versões ficam ao lado do "
                                         "arquivo)", 6000)
            return 0
        janela = JanelaVersoes(str(self.caminho_projeto), ver.versoes(self.caminho_projeto), self,
                               quantas=self.preferencias.versoes_salvamento)
        self.janela_versoes = janela
        if not (aceitar(janela) if aceitar is not None else bool(janela.exec())):
            return 0
        versao = janela.versao_escolhida()
        if janela.escolha == janela.ABRIR_PASTA:
            pasta = ver.pasta_versoes(self.caminho_projeto)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta if pasta.is_dir() else pasta.parent)))
        elif janela.escolha == janela.ABRIR_COPIA and versao is not None:
            self.abrir_versao_como_copia(versao)
        elif janela.escolha == janela.RESTAURAR and versao is not None:
            self.restaurar_versao(versao, confirmar=confirmar)
        return janela.escolha

    def abrir_versao_como_copia(self, versao) -> bool:
        """A versão abre como projeto sem arquivo: Salvar pede o nome e o original não muda."""
        from estructo_ui import recentes as rec
        if not self.abrir_projeto(str(versao)):
            return False
        rec.remover(self.configuracoes, str(versao))
        self.caminho_projeto = None
        self._alteracoes_fora_das_pilhas = True
        self.atualizar_estado_do_projeto()
        self.statusBar().showMessage(f"Versão {Path(versao).name} aberta como cópia: Salvar pede um nome novo", 10000)
        return True

    def restaurar_versao(self, versao, confirmar=None) -> bool:
        """Troca o arquivo do projeto pela versão escolhida. O arquivo atual vira versão nova antes (nada se perde) e
        alterações não salvas entram na pergunta de sempre (Salvar, Descartar, Cancelar)."""
        import shutil
        from estructo_ui import versoes as ver
        original = str(self.caminho_projeto)
        texto = (f"Restaurar {Path(versao).name} sobre {Path(original).name}?\n\nO arquivo atual fica guardado como "
                 "versão nova antes da troca.")
        ok = (confirmar(texto) if confirmar is not None else QMessageBox.question(
            self, "Restaurar versão", texto) == QMessageBox.StandardButton.Yes)
        if not ok or not self.pode_descartar_alteracoes():
            return False
        import tempfile
        try:
            # a versão escolhida vai antes para um temporário: guardar a atual pode podar as versões mais velhas
            with tempfile.NamedTemporaryFile(dir=Path(original).parent, suffix=".tmp", delete=False) as t:
                temporario = Path(t.name)
            shutil.copy2(versao, temporario)
            guardada = ver.guardar_versao(original, max(self.preferencias.versoes_salvamento, 1))
            from estructo.modelo.arquivo_provisorio import substituir
            substituir(temporario, original)
        except OSError as erro:
            QMessageBox.critical(self, "Não foi possível restaurar", f"{versao}\n\n{erro}")
            return False
        finally:
            if "temporario" in locals():
                temporario.unlink(missing_ok=True)
        self._limpar_pilhas()
        self._alteracoes_fora_das_pilhas = False
        if not self.abrir_projeto(original):
            return False
        self.statusBar().showMessage(f"Restaurado {Path(versao).name}; o anterior ficou em {Path(guardada).name}"
                                     if guardada else f"Restaurado {Path(versao).name}", 10000)
        return True
