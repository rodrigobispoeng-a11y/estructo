"""Leitor único da seção de entidades do DWG R10 (``AC1006``) que o TQS grava. Só leitura, sem Qt.

T1+T2 da revisão do código (10/12/2026): o laço que percorre o DWG estava copiado em `dwg_ferros.ler_dwg_tqs` e em
`formas_dwg.entidades_dwg` (a correção do bit 0x80 teve de ser feita duas vezes), e um arquivo cortado no meio gerava
`struct.error`, que quem chama (`edificio_pasta`) não captura: a importação da obra inteira parava. Aqui cada leitura é
conferida contra o tamanho do arquivo e todo defeito vira `ErroDWGTQS`.

Formato registrado em ``docs/inventario/TQS-DWG-FERROS.md``: a seção de entidades vai de ``[0x14]`` a ``[0x18]``;
cada entidade começa com tipo (1 byte), bandeiras (1), tamanho (2), nível do TQS (2) e opções (2), e os dados vêm a
partir do byte 8. Entidade própria do TQS = tipo 22 com cabeçalho de 264 bytes, o nome da aplicação no byte 8
(``IPOFER``, ``IPOCOT``) e um bloco de dados (tamanho int32 + bytes); com o bit 0x80 no 8º byte do cabeçalho vem antes
do tamanho um prefixo de u16 bytes (T.10f, Rangel V108 e FOR0003/0006/0007 do Ronaldo).
"""
from __future__ import annotations

import struct
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ASSINATURA_R10 = b"AC1006"
PROPRIA = 22
TAM_CABECALHO_PROPRIO = 264


class ErroDWGTQS(ValueError):
    """Arquivo que não é um DWG do TQS legível por este leitor (inclusive cortado ou corrompido)."""


@dataclass(frozen=True)
class EntidadeR10:
    """Uma entidade da seção. ``registro`` = os ``tam`` bytes da entidade (cabeçalho de 8 bytes incluído); na própria
    do TQS, ``nome`` é a aplicação e ``bloco`` o bloco de dados."""
    posicao: int
    tipo: int
    nivel: int
    opcoes: int
    registro: bytes
    nome: bytes = b""
    bloco: bytes = b""

    @property
    def propria(self) -> bool:
        return bool(self.nome)


def _u16(d: bytes, o: int) -> int:
    if o < 0 or o + 2 > len(d):
        raise ErroDWGTQS(f"arquivo cortado: leitura em {o} passa do fim ({len(d)} bytes)")
    return struct.unpack_from("<H", d, o)[0]


def _i32(d: bytes, o: int) -> int:
    if o < 0 or o + 4 > len(d):
        raise ErroDWGTQS(f"arquivo cortado: leitura em {o} passa do fim ({len(d)} bytes)")
    return struct.unpack_from("<i", d, o)[0]


def conteudo(origem: str | Path | bytes) -> bytes:
    """O arquivo (caminho ou bytes), com a assinatura do R10 conferida."""
    d = origem if isinstance(origem, bytes) else Path(origem).read_bytes()
    if d[:6] != ASSINATURA_R10:
        raise ErroDWGTQS(f"não é um DWG R10 do TQS (assinatura {d[:6]!r})")
    return d


def entidades_r10(d: bytes) -> Iterator[EntidadeR10]:
    """As entidades da seção, na ordem do arquivo. Levanta `ErroDWGTQS` (nunca `struct.error`) se o arquivo estiver
    cortado ou fora do formato."""
    inicio, fim = _i32(d, 0x14), _i32(d, 0x18)
    if not (0 < inicio <= fim <= len(d)):
        raise ErroDWGTQS("seção de entidades fora do arquivo")
    p = inicio
    while p < fim:
        if p + 8 > fim:
            raise ErroDWGTQS(f"entidade incompleta em {p}")
        tipo, tam = d[p], _u16(d, p + 2)
        nivel, opcoes = _u16(d, p + 4), _u16(d, p + 6)
        if tam < 8 or p + tam > len(d):
            raise ErroDWGTQS(f"entidade de tamanho inválido em {p}")
        if tipo == PROPRIA and tam == TAM_CABECALHO_PROPRIO:
            nome = d[p + 8:p + 14]
            if d[p + 7] & 0x80:
                tam += _u16(d, p + tam + 2)
            n = _i32(d, p + tam)
            if n < 0 or p + tam + 4 + n > len(d):
                raise ErroDWGTQS(f"bloco da entidade própria {nome!r} incompleto em {p}")
            yield EntidadeR10(p, tipo, nivel, opcoes, d[p:p + TAM_CABECALHO_PROPRIO], nome,
                              d[p + tam + 4:p + tam + 4 + n])
            p += tam + 4 + n
            continue
        yield EntidadeR10(p, tipo, nivel, opcoes, d[p:p + tam])
        p += tam


def texto_r10(e: EntidadeR10) -> tuple[float, float, float, str, float] | None:
    """TEXT (tipo 7): x, y, altura, texto cru (cp1252) e rotação em radianos (bit 0 das opções). None se curto."""
    r = e.registro
    if len(r) < 34:
        return None
    x, y, h = struct.unpack_from("<3d", r, 8)
    n = struct.unpack_from("<H", r, 32)[0]
    s = r[34:34 + n].split(b"\0")[0].decode("cp1252", "replace")
    ang = struct.unpack_from("<d", r, 34 + n)[0] if e.opcoes & 1 and len(r) >= 42 + n else 0.0
    return x, y, h, s, ang
