"""Licença deste computador: entrar na conta, instalar, testar, desinstalar e renovar (D-920, D-923). Sem Qt.

`Licenca` junta o comprovante guardado, a chave pública e a conversa com o site; a janela e a abertura do programa
usam só esta classe. A renovação é «silenciosa»: sem internet ou com o site fora do ar, nada muda e vale o
comprovante guardado até o fim das 24 horas (ou do teste).

A mesma licença roda em um computador por vez (como na Autodesk): a renovação é também o sinal de que o programa está
aberto aqui. Se ela está aberta em outro, o site recusa com «em_uso», `em_uso` guarda o nome dele e a tela pergunta; o
programa aqui para e solta a licença. Ela só passa para outro computador quando este avisa que parou ou o comprovante vence;
por isso, ao sair, o comprovante é apagado daqui, a não ser que a pessoa tenha pedido para usar sem internet (`reservar`).

Quando a licença é exigida (D-922, hipótese): só na cópia instalada (PyInstaller, `sys.frozen`). A cópia de
desenvolvimento (git, testes, CI) é dispensada; ESTRUCTO_LICENCA=exigir força a conferência (para testar a janela).
"""
from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from estructo.licenca import armazenamento, cliente, comprovante, maquina
from estructo.licenca.chave_publica import CHAVE_PUBLICA
from estructo.licenca.comprovante import Situacao

RECUSAS_DA_LICENCA = ("bloqueada", "vencida", "desinstalada")
EM_USO = "em_uso"
FOLGA_DO_RELOGIO = timedelta(hours=1)


def exigida() -> bool:
    if getattr(sys, "frozen", False):
        return True                  # na cópia instalada nenhuma variável de ambiente desliga a licença
    escolha = os.environ.get("ESTRUCTO_LICENCA", "").strip().lower()
    return escolha in ("exigir", "1", "sim")


def _agora() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class Licenca:
    def __init__(self, *, pasta: Path | None = None, chave_publica: str | None = None, exigir: bool | None = None,
                 id_maquina: str | None = None, nome_maquina: str | None = None, versao: str = "",
                 agora: Callable[[], datetime] = _agora, decorrido: Callable[[], float] = time.monotonic, cliente_site=cliente) -> None:
        self.pasta = pasta
        self.chave_publica = CHAVE_PUBLICA if chave_publica is None else chave_publica
        self.exigir = exigida() if exigir is None else exigir
        self.maquina = id_maquina or maquina.id_maquina()
        self.nome_maquina = nome_maquina or maquina.nome_maquina()
        self.versao = versao
        self.agora = agora
        self.cliente = cliente_site
        self.guardado = armazenamento.ler(pasta)
        self.sessao, self.email, self.licencas, self.teste = "", "", [], "nao"      # conta aberta: só em memória
        self.em_uso: dict = {}      # {computador, conectado, livre_em} quando a licença está presa a outro computador
        self.reservar = False       # ao sair, a licença fica neste computador, para abrir sem internet
        self.decorrido = decorrido
        self._marcar(self.agora())

    # --- tempo ------------------------------------------------------------------------
    def _marcar(self, momento: datetime) -> None:
        self._marco, self._marco_decorrido = momento, self.decorrido()

    def agora_confiavel(self) -> datetime:
        """O relógio do Windows, mas que nunca volta: conta da última vez registrada mais o tempo de programa aberto."""
        contado = self._marco + timedelta(seconds=int(self.decorrido() - self._marco_decorrido))
        return max(t for t in (self.agora(), contado, self.guardado.ultima_vista) if t)

    # --- situação -------------------------------------------------------------------
    def situacao(self) -> Situacao:
        vista = self.guardado.ultima_vista
        return comprovante.situacao(self.guardado.comprovante, chave_publica_b64=self.chave_publica,
                                    maquina=self.maquina, agora=self.agora_confiavel(), exigir=self.exigir,
                                    relogio_atrasado=bool(vista) and self.agora() < vista - FOLGA_DO_RELOGIO)

    @property
    def ligada(self) -> bool:
        """Há o que conferir: licença exigida e chave pública presente."""
        return self.exigir and bool(self.chave_publica)

    def registrar_abertura(self) -> Situacao:
        """Na abertura: guarda o instante (relógio atrasado não estende a licença) e devolve a situação."""
        s = self.situacao()
        if self.ligada and self.guardado.comprovante:
            agora = self.agora_confiavel()
            if self.guardado.ultima_vista is None or agora > self.guardado.ultima_vista:
                self.guardado.ultima_vista = agora
                self._gravar()
        return s

    # --- site -----------------------------------------------------------------------
    def _guardar(self, guardado: armazenamento.Guardado) -> Situacao:
        dados = comprovante.conferir(guardado.comprovante, self.chave_publica)     # resposta adulterada não é gravada
        guardado.ultima_vista = max(self.agora(), comprovante.instante(dados["emitido_em"]))
        self.guardado, self.em_uso = guardado, {}
        self._marcar(guardado.ultima_vista)
        self._gravar()
        return self.situacao()

    def _esquecer(self) -> None:
        self.guardado, self.em_uso = armazenamento.Guardado(), {}
        armazenamento.apagar(self.pasta)

    def _anotar(self, resposta: dict) -> None:
        self.licencas = list(resposta.get("licencas", self.licencas))
        self.teste = str(resposta.get("teste", self.teste))

    def entrar(self, email: str, senha: str) -> None:
        """Login do site; levanta `cliente.Recusado` (com a mensagem do site) ou `cliente.SemConexao`."""
        resposta = self.cliente.entrar(email.strip(), senha, self.maquina)
        self.sessao, self.email = str(resposta["sessao"]), str(resposta["email"])
        self._anotar(resposta)

    def sair(self) -> None:
        """Esquece a conta nesta sessão; a licença instalada continua."""
        self.sessao, self.email, self.licencas, self.teste = "", "", [], "nao"

    def listar(self) -> None:
        self._anotar(self.cliente.listar(self.sessao, self.maquina))

    def instalar(self, serie: str, assumir: bool = False) -> Situacao:
        if self.guardado.token and self._serie() != serie:
            self._soltar()           # este computador passa a usar outra licença: a atual fica livre
        resposta = self.cliente.instalar(self.sessao, serie, self.maquina, self.nome_maquina, self.versao, assumir)
        self._anotar(resposta)
        return self._guardar(armazenamento.Guardado(resposta.get("comprovante"), str(resposta.get("token", ""))))

    def testar(self) -> Situacao:
        """Teste de 15 dias, só para quem não tem licença no cadastro; o comprovante já vale até o fim do teste."""
        resposta = self.cliente.testar(self.sessao, self.maquina, self.nome_maquina)
        self.teste = "em_curso"
        return self._guardar(armazenamento.Guardado(resposta.get("comprovante")))

    def desinstalar(self, serie: str, maquina_alvo: str | None = None) -> Situacao:
        """Tira a licença de um computador (None: de todos); se era a deste, apaga o comprovante daqui."""
        if maquina_alvo == self.maquina and self._serie() == serie:
            self._soltar()
        self._anotar(self.cliente.desinstalar(self.sessao, serie, maquina_alvo))
        if maquina_alvo not in (None, self.maquina):
            return self.situacao()
        if maquina_alvo == self.maquina or self._serie() == serie:
            self._esquecer()
        return self.situacao()

    def renovar(self, assumir: bool = False, tempo: float = cliente.TEMPO_LIMITE) -> Situacao | None:
        """Renovação silenciosa. None quando não há o que renovar ou sem conexão. Licença bloqueada, vencida ou desinstalada
        no site: apaga o comprovante (o bloqueio vale na hora para quem tem internet) e levanta `Recusado`. Aberta
        em outro computador: também levanta, e `assumir=True` traz o uso para cá."""
        token = self.guardado.token
        if not self.ligada or not token:
            return None
        try:
            resposta = self.cliente.renovar(self.maquina, token, self.versao, assumir, tempo=tempo)
        except cliente.SemConexao:
            return None
        except cliente.Recusado as erro:
            if self.guardado.token != token or erro.codigo not in (*RECUSAS_DA_LICENCA, EM_USO):
                return None
            if erro.codigo == EM_USO:
                # pedida em outro computador: aqui para primeiro e só então avisa o site, que a passa adiante
                self.guardado.comprovante = None
                self._gravar()
                self.em_uso = {"computador": "outro computador", **erro.dados}
                self._soltar()
            else:
                self._esquecer()
            raise
        if self.guardado.token != token:         # outra licença instalada enquanto o site respondia
            return None
        return self._guardar(armazenamento.Guardado(resposta.get("comprovante"), token))

    def fechar(self) -> None:
        """Ao sair do programa: a licença fica livre para outro computador e este só abre de novo com internet. Sem internet
        agora, ou com `reservar`, ela continua presa aqui até o comprovante vencer."""
        if self.ligada and self.guardado.comprovante and not self.reservar:
            self._soltar()

    def _serie(self) -> str | None:
        return ((self.guardado.comprovante or {}).get("dados") or {}).get("serie")

    def _soltar(self) -> bool:
        """Avisa o site que o programa parou aqui; só com a resposta dele o comprovante sai deste computador."""
        if not self.guardado.token:
            return False
        try:
            self.cliente.fechar(self.maquina, self.guardado.token, tempo=3)
        except (cliente.SemConexao, cliente.Recusado):
            return False
        self.guardado.comprovante = None
        self._gravar()
        return True

    def _gravar(self) -> None:
        try:
            armazenamento.gravar(self.guardado, self.pasta)
        except OSError:
            pass                    # sem gravar, a licença vale só nesta sessão; nunca impede abrir o programa
