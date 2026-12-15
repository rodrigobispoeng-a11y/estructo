"""GR.3: o «nível» da entidade do DWG R10 do TQS é o índice na tabela de níveis do cabeçalho.

Oráculo: o cabeçalho do GRE0003.DWG do modelo-padrão e do GRE0004.DWG do edifício-exemplo (TQS V26, lidos no notebook):
descritor em 0x36 = (320, 89, 0, endereço); entrada com a bandeira no byte 0, o nome nos bytes 1–32 e a cor (i16) no 33;
índice 81 → nível 233 (cor 4), 74 → 207 (cor 1). Arquivo sintético com a mesma estrutura (a tabela no fim)."""
import struct

import ezdxf

from estructo.tqs.dwg_para_dxf import converter
from estructo.tqs.dwg_r10 import tabela_niveis


def _linha(indice, x1, y1, x2, y2):
    return struct.pack("<BBHHH4d", 1, 4, 40, indice, 0, x1, y1, x2, y2)


def _dwg(niveis):
    ents = _linha(0, 0, 0, 1, 0) + _linha(2, 0, 1, 1, 1)
    inicio = 0x100
    cab = bytearray(inicio)
    cab[:6] = b"AC1006"
    struct.pack_into("<ii", cab, 0x14, inicio, inicio + len(ents))
    tabela = b""
    for nome, cor in niveis:
        e = bytearray(320)
        e[1:1 + len(nome)] = nome.encode()
        struct.pack_into("<h", e, 33, cor)
        tabela += bytes(e)
    struct.pack_into("<HHHI", cab, 0x36, 320, len(niveis), 0, inicio + len(ents))
    return bytes(cab) + ents + tabela


def test_indice_vira_o_numero_do_nivel(tmp_path):
    d = _dwg([("0", 7), ("1", 1), ("233", 4)])
    assert tabela_niveis(d) == {0: (0, 7), 1: (1, 1), 2: (233, 4)}
    (tmp_path / "g.dwg").write_bytes(d)
    doc = ezdxf.readfile(converter(tmp_path / "g.dwg", tmp_path / "g.dxf"))
    assert sorted(e.dxf.layer for e in doc.modelspace()) == ["0", "233"]
    assert doc.layers.get("233").color == 4


def test_sem_tabela_fica_o_indice(tmp_path):
    d = bytearray(_dwg([("0", 7)]))
    struct.pack_into("<HHHI", d, 0x36, 0, 0, 0, 0)
    assert tabela_niveis(bytes(d)) == {}
    (tmp_path / "g.dwg").write_bytes(bytes(d))
    doc = ezdxf.readfile(converter(tmp_path / "g.dwg", tmp_path / "g.dxf"))
    assert sorted(e.dxf.layer for e in doc.modelspace()) == ["0", "2"]


def test_forma_com_tabela_compactada_le_o_nivel_pelo_nome():
    """GR.4: a fôrma do edifício-exemplo (FOR0005/FOR0002 de 29/11, V26) grava a tabela só com os 157 níveis que existem:
    o índice 122 é o 221 (COTAS) e o 143 o 242 (INSPIL). Com a tabela de 256 níveis (FOR0002 antigo, vigas) o índice é
    o nível. Sintético: índice 2 → nível 221."""
    from estructo.tqs.formas_dwg import entidades_dwg
    d = _dwg([("0", 7), ("1", 1), ("221", 3)])
    assert sorted(e.camada for e in entidades_dwg(d)) == ["0", "COTAS"]
