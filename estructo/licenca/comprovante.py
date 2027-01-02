"""Comprovante de licença: conferência da assinatura e situação da licença neste computador (D-920, D-923).

O comprovante vem do site como {"dados": {...}, "assinatura": base64}; a assinatura Ed25519 (RFC 8032) é sobre o JSON
canônico dos dados (chaves em ordem, sem espaços, UTF-8), o mesmo de `estructocalc-site/app/licenca_estructo.py`.

Regras (Eng. Rodrigo, 02/01/2027, D-923):
- válido = assinatura confere, produto «estructo», máquina = esta, agora ≤ `valido_ate` (o site põe emissão + 24 horas; no
  teste, o fim dos 15 dias);
- atrasar o relógio não estende: o «agora» nunca volta (`Licenca.agora_confiavel`), e relógio mais de 1 hora atrás da última
  vez registrada pede para confirmar pela internet;
- sem comprovante válido o programa não abre. Se ele vence com o programa aberto, a edição para (modo de leitura) e a
  janela de licença pede para entrar de novo ou fechar, com a pergunta de sempre para salvar o projeto.
"""
from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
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
    VENCIDA = "vencida"              # passaram as 24 horas sem internet, o teste ou a validade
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
    def teste(self) -> bool:
        return bool(self.dados and self.dados.get("teste"))

    @property
    def restante(self) -> timedelta | None:
        if self.valido_ate is None or self.agora is None:
            return None
        return max(timedelta(0), self.valido_ate - self.agora)


def situacao(envelope: dict | None, *, chave_publica_b64: str, maquina: str, agora: datetime,
             relogio_atrasado: bool = False, exigir: bool = True) -> Situacao:
    """Situação da licença neste computador (sem internet: só o comprovante guardado)."""
    if not exigir:
        return Situacao(Estado.DISPENSADA, "Cópia de desenvolvimento: licença não exigida.")
    if not chave_publica_b64:
        return Situacao(Estado.NAO_LIGADA, "Licenciamento online ainda não ligado nesta versão (uso interno).")
    if not envelope:
        return Situacao(Estado.SEM_ATIVACAO, "Entre com a sua conta e instale uma licença para continuar.", agora=agora)
    try:
        dados = conferir(envelope, chave_publica_b64)
    except ComprovanteInvalido as erro:
        return Situacao(Estado.INVALIDA, f"Comprovante inválido ({erro}). Entre de novo.", agora=agora)
    if dados.get("maquina") != maquina:
        return Situacao(Estado.INVALIDA, "Comprovante de outro computador. Entre de novo.", dados, agora)
    agora = max(agora, instante(dados["emitido_em"]))
    if relogio_atrasado:
        return Situacao(Estado.INVALIDA, "A data ou a hora deste computador voltou no tempo. Acerte no Windows e conecte-se à "
                        "internet para continuar.", dados, agora)
    if agora > instante(dados["valido_ate"]):
        motivo = ("O teste terminou. Para continuar, instale uma licença." if dados.get("teste") else
                  "Passaram 24 horas sem confirmar a licença. Conecte-se à internet para continuar.")
        return Situacao(Estado.VENCIDA, motivo, dados, agora)
    return Situacao(Estado.ATIVA, "Período de teste." if dados.get("teste") else "Licença instalada.", dados, agora)
