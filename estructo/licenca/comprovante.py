"""Comprovante de licença: conferência da assinatura e situação da licença neste computador (D-920).

O comprovante vem do site como {"dados": {...}, "assinatura": base64}; a assinatura Ed25519 (RFC 8032) é sobre o JSON
canônico dos dados (chaves em ordem, sem espaços, UTF-8), o mesmo de `estructocalc-site/app/licenca_estructo.py`.

Regras (D-920, hipóteses conservadoras para nunca travar a entrega de um projeto):
- válido = assinatura confere, produto «estructo», máquina = esta, agora ≤ `valido_ate` (o site põe emissão + 30 dias);
- o «agora» é o maior entre o relógio e a última abertura registrada: atrasar o relógio não estende a licença;
- sem comprovante válido o programa abre em LEITURA E EMISSÃO (abrir, ver, emitir o que já foi calculado, salvar);
  nada é apagado nem bloqueado.
"""
from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from estructo.licenca import ed25519

PRODUTO = "estructo"
FORMATO_INSTANTE = "%Y-%m-%dT%H:%M:%SZ"


class Modo(str, Enum):
    COMPLETO = "completo"            # licença válida (ou licenciamento não ligado/dispensado)
    LEITURA = "leitura"              # leitura e emissão


class Estado(str, Enum):
    NAO_LIGADA = "nao_ligada"        # sem chave pública no programa
    DISPENSADA = "dispensada"        # cópia de desenvolvimento (fora do instalador)
    ATIVA = "ativa"
    SEM_ATIVACAO = "sem_ativacao"
    VENCIDA = "vencida"              # passou a tolerância sem internet
    INVALIDA = "invalida"            # assinatura não confere ou é de outro computador


def canonico(dados: dict) -> bytes:
    return json.dumps(dados, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def instante(texto: str) -> datetime:
    return datetime.strptime(texto, FORMATO_INSTANTE).replace(tzinfo=timezone.utc)


class ComprovanteInvalido(ValueError):
    pass


def conferir(envelope: dict, chave_publica_b64: str) -> dict:
    """Dados do comprovante se a assinatura confere; senão `ComprovanteInvalido`."""
    try:
        dados = envelope["dados"]
        assinatura = base64.b64decode(envelope["assinatura"], validate=True)
        chave = base64.b64decode(chave_publica_b64, validate=True)
    except (KeyError, TypeError, binascii.Error) as erro:
        raise ComprovanteInvalido("comprovante sem dados ou assinatura") from erro
    if not isinstance(dados, dict) or not ed25519.conferir(chave, canonico(dados), assinatura):
        raise ComprovanteInvalido("a assinatura do comprovante não confere")
    if dados.get("produto") != PRODUTO:
        raise ComprovanteInvalido("comprovante de outro produto")
    try:
        instante(dados["emitido_em"]), instante(dados["valido_ate"])
    except (KeyError, TypeError, ValueError) as erro:
        raise ComprovanteInvalido("comprovante sem datas") from erro
    return dados


@dataclass(frozen=True)
class Situacao:
    estado: Estado
    motivo: str
    dados: dict | None = None
    agora: datetime | None = None

    @property
    def modo(self) -> Modo:
        completo = self.estado in (Estado.NAO_LIGADA, Estado.DISPENSADA, Estado.ATIVA)
        return Modo.COMPLETO if completo else Modo.LEITURA

    @property
    def valido_ate(self) -> datetime | None:
        return instante(self.dados["valido_ate"]) if self.dados else None

    @property
    def dias_restantes(self) -> int | None:
        if self.valido_ate is None or self.agora is None:
            return None
        return max(0, (self.valido_ate - self.agora).days)


def situacao(envelope: dict | None, *, chave_publica_b64: str, maquina: str, agora: datetime,
             ultima_vista: datetime | None = None, exigir: bool = True) -> Situacao:
    """Situação da licença neste computador (sem internet: só o comprovante guardado)."""
    if not exigir:
        return Situacao(Estado.DISPENSADA, "Cópia de desenvolvimento: licença não exigida.")
    if not chave_publica_b64:
        return Situacao(Estado.NAO_LIGADA, "Licenciamento online ainda não ligado nesta versão (uso interno).")
    agora = max(agora, ultima_vista) if ultima_vista else agora
    if not envelope:
        return Situacao(Estado.SEM_ATIVACAO, "Licença não ativada neste computador.", agora=agora)
    try:
        dados = conferir(envelope, chave_publica_b64)
    except ComprovanteInvalido as erro:
        return Situacao(Estado.INVALIDA, f"Comprovante inválido ({erro}). Ative de novo.", agora=agora)
    if dados.get("maquina") != maquina:
        return Situacao(Estado.INVALIDA, "Comprovante de outro computador. Ative de novo.", dados, agora)
    if agora > instante(dados["valido_ate"]):
        return Situacao(Estado.VENCIDA, "Passaram os dias de uso sem internet. Conecte-se para renovar.", dados,
                        agora)
    return Situacao(Estado.ATIVA, "Licença ativa.", dados, agora)
