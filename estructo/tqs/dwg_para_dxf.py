"""DWG R10 do TQS → DXF (só linhas, círculos, textos e polilinhas), para os leitores que esperam o DXF do TQS.

OBRA-9 R02 (10/12/2026, D-1693): o TQS grava a elevação e a tabela dos cabos das vigas protendidas só em DWG
(`PRO####E.DWG`, `PRO####T.DWG`) quando o DXF não foi exportado. O leitor do VigaCalc (`protensao_tqs`) lê DXF pelo
ezdxf; este módulo escreve um DXF equivalente a partir do DWG (`dwg_r10`), com a camada = nível do TQS (o mesmo número
que o TQS usa como camada no DXF que ele exporta), lido na tabela de níveis do cabeçalho (`tabela_niveis`, GR.3). Entidades próprias do TQS e blocos (INSERT) ficam de fora.

Texto: o DWG do TQS guarda a página de código 850 (DOS); `texto_r10` lê como 1252, então aqui o texto volta a 850
(«PROTENSÇO» → «PROTENSÃO»), e «{» (ø no fonte do TQS) vira «%%c», como no DXF do TQS. Sem Qt.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

LINHA, CIRCULO, TEXTO, FIM_SEQ, POLILINHA, VERTICE = 1, 3, 7, 17, 19, 20


def texto_850(s: str) -> str:
    """O texto do DWG do TQS lido como 1252 de volta à página 850 («UNITµRIO» → «UNITÁRIO»)."""
    try:
        return s.encode("cp1252").decode("cp850")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def converter(dwg: str | Path, dxf: str | Path) -> Path:
    """Escreve `dxf` com as linhas, círculos, textos e polilinhas do `dwg` (R10 do TQS). Devolve o caminho."""
    import ezdxf

    from estructo.tqs.dwg_r10 import conteudo, entidades_r10, tabela_niveis, texto_r10

    doc = ezdxf.new("R2000")
    msp = doc.modelspace()
    poli: tuple[str, list] | None = None
    d = conteudo(Path(dwg))
    niveis = tabela_niveis(d)          # GR.3: a entidade guarda o índice na tabela; a camada é o número do nível
    for e in entidades_r10(d):
        if e.propria:
            continue
        numero, cor = niveis.get(e.nivel, (e.nivel, None))
        r, camada = e.registro, str(numero)
        if camada not in doc.layers:
            doc.layers.add(camada, color=cor) if cor and 0 < cor < 256 else doc.layers.add(camada)
        if e.tipo == LINHA and len(r) >= 40:
            x1, y1, x2, y2 = struct.unpack_from("<4d", r, 8)
            msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": camada})
        elif e.tipo == CIRCULO and len(r) >= 32:
            x, y, raio = struct.unpack_from("<3d", r, 8)
            msp.add_circle((x, y), raio, dxfattribs={"layer": camada})
        elif e.tipo == TEXTO and (t := texto_r10(e)) is not None:
            x, y, h, s, ang = t
            msp.add_text(texto_850(s).replace("{", "%%c"),
                         dxfattribs={"layer": camada, "height": h, "insert": (x, y), "rotation": math.degrees(ang)})
        elif e.tipo == POLILINHA:
            poli = (camada, [])
        elif e.tipo == VERTICE and poli is not None and len(r) >= 24:
            poli[1].append(struct.unpack_from("<2d", r, 8))
        elif e.tipo == FIM_SEQ and poli is not None:
            if len(poli[1]) >= 2:
                msp.add_lwpolyline(poli[1], dxfattribs={"layer": poli[0]})
            poli = None
    doc.saveas(str(dxf))
    return Path(dxf)
