"""T.1 (D-521): tabela de cargas do edifício do TQS (`TABCAR.DAT`, na raiz da pasta do edifício). Sem Qt.

Arquivo binário (leitura liberada pelo Eng. Rodrigo em 22/11/2026, CLAUDE.md). Formato estudado em dois edifícios da
V22 (docs/inventario/TQS-TABCAR.md), conferido contra o texto: as cargas dadas por nome no LDF (`'COBERT3' PERM`)
avaliadas com esta tabela têm de bater com o caso 1 (total) do próprio LDF, que traz os valores somados (a conferência
caso 1 = casos 2 + 3 + 4 do `importar_ldf`).

- Registros de 128 bytes; os dois primeiros são cabeçalho (contagens), não guardados.
- Registro: int16 LE do tipo (0 por área, tf/m²; 1 alvenaria, tf/m² de parede, vezes a altura no LDF; 2 parapeito;
  3 concentrada, tf; 255 separador), nome em 10 bytes (ASCII, terminado em zero), descrição em 40 bytes (ISO-8859-1),
  depois float32 LE: permanente e acidental (unidade do TQS, tf).
- O mesmo nome pode aparecer em mais de um bloco (tabela do edifício e cópia da geral); fica o primeiro, com aviso se
  os valores diferirem.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

TAMANHO_REGISTRO = 128
TIPOS = {0: "área", 1: "alvenaria", 2: "parapeito", 3: "concentrada"}


@dataclass(frozen=True)
class CargaTabela:
    nome: str
    tipo: str
    descricao: str
    permanente: float     # tf, tf/m ou tf/m² (unidade do TQS)
    acidental: float


def ler_tabcar(conteudo: bytes) -> tuple[dict[str, CargaTabela], list[str]]:
    """Cargas por nome e avisos. Arquivo vazio ou fora do formato: erro."""
    if len(conteudo) < 2 * TAMANHO_REGISTRO or len(conteudo) % TAMANHO_REGISTRO:
        raise ValueError(f"TABCAR.DAT com {len(conteudo)} bytes: não é múltiplo de {TAMANHO_REGISTRO}")
    cargas: dict[str, CargaTabela] = {}
    avisos: list[str] = []
    for k in range(2, len(conteudo) // TAMANHO_REGISTRO):
        r = conteudo[k * TAMANHO_REGISTRO:(k + 1) * TAMANHO_REGISTRO]
        (codigo,) = struct.unpack_from("<h", r, 0)
        if codigo not in TIPOS:
            continue
        nome = r[2:12].split(b"\0")[0].decode("latin-1").strip()
        if not nome or not nome.isprintable():
            continue
        descricao = r[12:52].split(b"\0")[0].decode("latin-1").strip()
        perm, acid = struct.unpack_from("<2f", r, 52)
        carga = CargaTabela(nome, TIPOS[codigo], descricao, round(perm, 6), round(acid, 6))
        anterior = cargas.get(nome)
        if anterior is None:
            cargas[nome] = carga
        elif (anterior.permanente, anterior.acidental) != (carga.permanente, carga.acidental):
            avisos.append(f"TABCAR: {nome} repetida com valores diferentes "
                          f"({anterior.permanente}/{anterior.acidental} e {carga.permanente}/{carga.acidental}); "
                          "fica a primeira")
    return cargas, avisos


def tabela_para_ldf(cargas: dict[str, CargaTabela]) -> dict[str, tuple[float, float]]:
    """nome → (permanente, acidental), o formato que `ler_ldf` usa nas expressões de carga."""
    return {n: (c.permanente, c.acidental) for n, c in cargas.items()}
