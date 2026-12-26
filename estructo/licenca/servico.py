"""Licença deste computador: situação, ativação, renovação silenciosa e liberação (D-920). Sem Qt.

`Licenca` junta o comprovante guardado, a chave pública e a conversa com o site; a janela e a abertura do programa
usam só esta classe. A renovação é «silenciosa»: sem internet ou com o site fora do ar, nada muda e vale o
comprovante guardado até o fim da tolerância.

Quando a licença é exigida (D-922, hipótese): só na cópia instalada (PyInstaller, `sys.frozen`). A cópia de
desenvolvimento (git, testes, CI) é dispensada; ESTRUCTO_LICENCA=exigir força a conferência (para testar a janela),
ESTRUCTO_LICENCA=dispensar a desliga.
"""
from __future__ import annotations

import os
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from estructo.licenca import armazenamento, cliente, comprovante, maquina
from estructo.licenca.chave_publica import CHAVE_PUBLICA
from estructo.licenca.comprovante import Situacao


def exigida() -> bool:
    escolha = os.environ.get("ESTRUCTO_LICENCA", "").strip().lower()
    if escolha in ("exigir", "1", "sim"):
        return True
    if escolha in ("dispensar", "0", "nao", "não"):
        return False
    return bool(getattr(sys, "frozen", False))


def _agora() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class Licenca:
    def __init__(self, *, pasta: Path | None = None, chave_publica: str | None = None, exigir: bool | None = None,
                 id_maquina: str | None = None, nome_maquina: str | None = None, versao: str = "",
                 agora: Callable[[], datetime] = _agora, cliente_site=cliente) -> None:
        self.pasta = pasta
        self.chave_publica = CHAVE_PUBLICA if chave_publica is None else chave_publica
        self.exigir = exigida() if exigir is None else exigir
        self.maquina = id_maquina or maquina.id_maquina()
        self.nome_maquina = nome_maquina or maquina.nome_maquina()
        self.versao = versao
        self.agora = agora
        self.cliente = cliente_site
        self.guardado = armazenamento.ler(pasta)

    # --- situação -------------------------------------------------------------------
    def situacao(self) -> Situacao:
        return comprovante.situacao(self.guardado.comprovante, chave_publica_b64=self.chave_publica,
                                    maquina=self.maquina, agora=self.agora(), ultima_vista=self.guardado.ultima_vista,
                                    exigir=self.exigir)

    @property
    def ligada(self) -> bool:
        """Há o que ativar: licença exigida e chave pública presente."""
        return self.exigir and bool(self.chave_publica)

    def registrar_abertura(self) -> Situacao:
        """Na abertura: guarda o instante (relógio atrasado não estende a licença) e devolve a situação."""
        s = self.situacao()
        if self.ligada and self.guardado.comprovante:
            agora = self.agora()
            if self.guardado.ultima_vista is None or agora > self.guardado.ultima_vista:
                self.guardado.ultima_vista = agora
                self._gravar()
        return s

    # --- site -----------------------------------------------------------------------
    def _aceitar(self, resposta: dict, token: str | None = None) -> Situacao:
        envelope = resposta.get("comprovante")
        comprovante.conferir(envelope, self.chave_publica)     # resposta adulterada não é gravada
        self.guardado.comprovante = envelope
        if token:
            self.guardado.token = token
        self.guardado.ultima_vista = self.agora()
        self._gravar()
        return self.situacao()

    def ativar(self, email: str, senha: str) -> Situacao:
        """Login do site; levanta `cliente.Recusado` (com a mensagem do site) ou `cliente.SemConexao`."""
        resposta = self.cliente.ativar(email.strip(), senha, self.maquina, self.nome_maquina, self.versao)
        return self._aceitar(resposta, str(resposta.get("token", "")))

    def renovar(self) -> Situacao | None:
        """Renovação silenciosa. None quando não há o que renovar ou sem conexão; `Recusado` sobe (máquina liberada
        ou assinatura encerrada no site), mas o comprovante guardado continua valendo até vencer."""
        if not self.ligada or not self.guardado.token:
            return None
        try:
            resposta = self.cliente.renovar(self.maquina, self.guardado.token, self.versao)
        except cliente.SemConexao:
            return None
        return self._aceitar(resposta)

    def liberar(self) -> None:
        """Solta este computador no site (para ativar outro) e apaga o comprovante local: abre em leitura."""
        if self.guardado.token:
            self.cliente.liberar(self.maquina, self.guardado.token)
        self.guardado = armazenamento.Guardado()
        armazenamento.apagar(self.pasta)

    def _gravar(self) -> None:
        try:
            armazenamento.gravar(self.guardado, self.pasta)
        except OSError:
            pass                    # sem gravar, a licença vale só nesta sessão; nunca impede abrir o programa
