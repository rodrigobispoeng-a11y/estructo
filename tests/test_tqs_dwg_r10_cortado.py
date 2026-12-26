"""T1+T2 (revisão do código, 10/12/2026): DWG do TQS cortado ou corrompido não derruba a importação.

Um DWG cortado no meio (cópia interrompida, OneDrive ainda sincronizando) gerava `struct.error`, que não é o
`ErroDWGTQS` que `tqs/edificio_pasta.py` captura, e a importação da obra inteira parava. Agora o leitor único do R10
(`estructo.tqs.dwg_r10`) confere cada leitura e converte em `ErroDWGTQS`.

Oráculo (do formato, `docs/inventario/TQS-DWG-FERROS.md`): para QUALQUER corte do arquivo, os dois leitores (ferros
e fôrma) ou leem o desenho ou levantam `ErroDWGTQS`; nunca outro tipo de erro. Cortes em três posições escolhidas à
mão (dentro do cabeçalho do arquivo, logo depois do cabeçalho de 264 bytes da entidade própria, no meio do bloco
do ferro) e depois todos os cortes, com o fim da seção do cabeçalho mantido ou ajustado ao tamanho cortado.
"""
import struct

import pytest
from test_tqs_dwg_ferros import _ferro, _linha, _texto

from estructo.tqs.dwg_ferros import ErroDWGTQS, ler_dwg_tqs
from estructo.tqs.formas_dwg import entidades_dwg

_INICIO = 0x100


def _propria(nome, bloco, bit80=False):
    cab = bytearray(264)
    cab[0] = 22
    if bit80:
        cab[7] = 0x80
    struct.pack_into("<H", cab, 2, 264)
    cab[8:14] = nome
    prefixo = bytes.fromhex("02001000dc0000000100ffff00000000") if bit80 else b""
    return bytes(cab) + prefixo + struct.pack("<i", len(bloco)) + bloco


def _poli():
    return (struct.pack("<BBHHH", 19, 0, 8, 1, 0) + struct.pack("<BBHHH2d", 20, 0, 24, 1, 0, 0.0, 10.0)
            + struct.pack("<BBHHH2d", 20, 0, 24, 1, 0, 390.0, 10.0) + struct.pack("<BBHHH", 17, 0, 8, 1, 0))


def _arquivo():
    ents = (_linha(0.0, 0.0, 100.0, 0.0) + _texto(5.0, 5.0, 10.0, "V1")
            + _propria(b"IPOFER", _ferro(1, 0, 2, 1, 10.0, reto=300.0), bit80=True)
            + _poli() + _propria(b"IPOCOT", b"\x7f" * 40) + _propria(b"IPOFER", _ferro(2, 0, 1, 1, 8.0, reto=50.0)))
    d = bytearray(b"AC1006" + b"\0" * (_INICIO - 6))
    struct.pack_into("<ii", d, 0x14, _INICIO, _INICIO + len(ents))
    return bytes(d) + ents


def _com_fim(d: bytes, fim: int) -> bytes:
    b = bytearray(d)
    struct.pack_into("<i", b, 0x18, fim)
    return bytes(b)


def _so_le_ou_erro_do_modulo(d: bytes):
    for ler in (ler_dwg_tqs, entidades_dwg):
        try:
            ler(d)
        except ErroDWGTQS:
            pass


def test_arquivo_inteiro_le_os_dois_ferros_e_a_linha():
    des = ler_dwg_tqs(_arquivo())
    assert [f.posicao for f in des.ferros] == [1, 2] and len(des.linhas) == 1 and len(des.polilinhas) == 1
    assert [e.tipo for e in entidades_dwg(_arquivo())] == ["LINE", "TEXT", "POLYLINE"]


@pytest.mark.parametrize("corte", [0x10, _INICIO + 40 + 36 + 264, _INICIO + 40 + 36 + 264 + 16 + 4 + 100])
def test_cortes_escolhidos_a_mao_viram_erro_do_modulo(corte):
    d = _arquivo()[:corte]
    for cortado in (d, _com_fim(d, corte) if corte >= 0x1C else d):
        with pytest.raises(ErroDWGTQS):
            ler_dwg_tqs(cortado)
        with pytest.raises(ErroDWGTQS):
            entidades_dwg(cortado)


def test_qualquer_corte_le_ou_da_erro_do_modulo():
    inteiro = _arquivo()
    for k in range(len(inteiro)):
        d = inteiro[:k]
        _so_le_ou_erro_do_modulo(d)
        if k >= 0x1C:
            _so_le_ou_erro_do_modulo(_com_fim(d, max(_INICIO, k)))
