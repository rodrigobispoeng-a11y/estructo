"""T.4g: a fôrma do TQS lida direto do `FOR<nnnn>.DWG` nativo do TQS (só leitura). Sem Qt.

Pedido do Eng. Rodrigo (29/11/2026): o TQS do notebook (licença acadêmica) não exporta DXF, e o DWG que o TQS grava
não é o do AutoCAD (nenhum conversor abre), então a conferência da fôrma (`formas_dxf`) passa a ler o próprio DWG,
como `dwg_ferros` já lê os ferros. Formato registrado em `docs/inventario/TQS-DWG-FERROS.md` (R10, ``AC1006``):

- a seção de entidades vai de ``[0x14]`` a ``[0x18]``; cada entidade começa com tipo (1 byte), bandeiras (1), tamanho
  (2), camada (2) e opções (2), e os dados vêm a partir do byte 8;
- a camada é o NÚMERO do nível do TQS, o mesmo do `LAYERST.DAT` (VIGAS 1, PILARES 3 ...). O DXF que o TQS exporta usa o
  nome do nível quando ele tem nome e o número quando não tem («237»). `NOMES_CAMADAS` traz só os níveis que a
  conferência usa, conferidos entidade a entidade no FOR0004 do edifício de conferência (DWG × DXF exportado pelo
  próprio TQS, fora do repositório);
- entidades: LINE (1: x1 y1 x2 y2), CIRCLE (3: x y r), TEXT (7: x y h, tamanho e texto, e a rotação em radianos se o
  bit 0 das opções estiver ligado), POLYLINE (19) / VERTEX (20: x y) / SEQEND (17); a polilinha fechada tem o bit 0
  das opções ligado e a bandeira 1 no 1º byte dos dados;
- entidades próprias do TQS (tipo 22, cabeçalho de 264 bytes e bloco de dados) são puladas, menos a cotagem associativa
  (T.10, «IPOCOT» no byte 8 do cabeçalho), que vira uma entidade «COTA» (`_cota_associativa`). O bloco dela, decifrado no
  FOR0004 do edifício de conferência (117 cotas, todas iguais às do DXF que o próprio TQS exportou, fora do
  repositório): dois textos com tamanho int32 na frente («TQS Modelador Estrutural», «Cotagem Associativa»), três int32
  e, a partir daí (base `o`), os pontos medidos A e B e o meio da linha de cota (6 doubles, cm), o ângulo da medida em
  graus em `o + 64` e o ponto de inserção do texto em `o + 248` (2 doubles, cm). O valor escrito não está no bloco: é a
  medida, com uma casa (`formas_dxf`). Formato em `docs/inventario/TQS-DWG-FERROS.md`.

Coordenadas em cm, como no DXF.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

from estructo.tqs.dwg_ferros import ASSINATURA_R10, ErroDWGTQS
from estructo.tqs.formas_dxf import EntidadeForma

_LINHA, _CIRCULO, _TEXTO, _FIM_SEQ, _POLILINHA, _VERTICE, _PROPRIA = 1, 3, 7, 17, 19, 20, 22
_TAM_CABECALHO_PROPRIO = 264
_IPOCOT = b"IPOCOT"

# Nível do TQS → nome da camada no DXF exportado pelo TQS (só os que `formas_dxf` usa). Os outros ficam pelo número.
NOMES_CAMADAS = {
    1: "VIGAS", 2: "PILNASC", 3: "PILARES", 4: "PILMOR", 8: "NOMEVIGA", 9: "NOMEPIL", 10: "NOMELAJE",
    11: "DIMVIGA", 12: "DIMPIL", 13: "DIMLAJE", 29: "TITEIXOS", 205: "EIXOS", 206: "BURACO", 221: "COTAS",
    227: "SAPATAS", 242: "INSPIL",
}

_CODIGOS_TEXTO = {"%%c": "Ø", "%%C": "Ø", "%%d": "°", "%%D": "°", "%%p": "±", "%%P": "±", "%%%": "%"}


def _texto_limpo(s: str) -> str:
    """Como o `plain_text` do ezdxf no TEXT do DXF: «%%c30» → «Ø30»; «%%u»/«%%o» (sublinhado) somem. O TQS grava o
    diâmetro como «{» no DWG («{30»), que o DXF dele exporta como «%%c30» (FOR0004: os 4 pilares circulares)."""
    s = s.replace("{", "Ø")
    for cod, troca in _CODIGOS_TEXTO.items():
        s = s.replace(cod, troca)
    return s.replace("%%u", "").replace("%%U", "").replace("%%o", "").replace("%%O", "").strip()


def _cota_associativa(bloco: bytes, camada: str) -> EntidadeForma | None:
    """A cotagem associativa do TQS (IPOCOT) como entidade «COTA»: pontos = (A, B, meio da linha de cota, inserção do
    texto), rotação = ângulo da medida em graus. None se o bloco não tem o formato conhecido (a cota fica de fora e a
    conferência não a conta)."""
    try:
        o = 0
        for _ in range(2):                                        # «TQS Modelador Estrutural», «Cotagem Associativa»
            n = struct.unpack_from("<i", bloco, o)[0]
            if not 0 <= n <= 64:
                return None
            o += 4 + n
        if b"Cotagem" not in bloco[:o]:
            return None
        o += 12
        ax, ay, bx, by, lx, ly = struct.unpack_from("<6d", bloco, o)
        angulo = struct.unpack_from("<d", bloco, o + 64)[0]
        tx, ty = struct.unpack_from("<2d", bloco, o + 248)
    except struct.error:
        return None
    valores = (ax, ay, bx, by, lx, ly, angulo, tx, ty)
    if not all(math.isfinite(v) and abs(v) < 1e7 for v in valores):
        return None
    return EntidadeForma(camada, "COTA", ((ax, ay), (bx, by), (lx, ly), (tx, ty)), rotacao=angulo)


def entidades_dwg(origem: str | Path | bytes) -> list[EntidadeForma]:
    """As entidades da fôrma no DWG do TQS, na ordem do arquivo (a ordem importa para as cotas do DXF)."""
    d = origem if isinstance(origem, bytes) else Path(origem).read_bytes()
    if d[:6] != ASSINATURA_R10:
        raise ErroDWGTQS(f"não é um DWG R10 do TQS (assinatura {d[:6]!r})")
    inicio, fim = struct.unpack_from("<ii", d, 0x14)
    if not (0 < inicio <= fim <= len(d)):
        raise ErroDWGTQS("seção de entidades fora do arquivo")
    saida: list[EntidadeForma] = []
    p, poli = inicio, None
    while p < fim:
        if p + 8 > fim:
            raise ErroDWGTQS(f"entidade incompleta em {p}")
        tipo, tam = d[p], struct.unpack_from("<H", d, p + 2)[0]
        nivel, opcoes = struct.unpack_from("<HH", d, p + 4)
        if tam < 8 or p + tam > len(d):
            raise ErroDWGTQS(f"entidade de tamanho inválido em {p}")
        if tipo == _PROPRIA and tam == _TAM_CABECALHO_PROPRIO:
            # T.10f (FOR0003/0006/0007 do Ronaldo): o mesmo prefixo do bit 0x80 de `dwg_ferros.ler_dwg_tqs`
            if d[p + 7] & 0x80:
                tam += struct.unpack_from("<H", d, p + tam + 2)[0]
            n = struct.unpack_from("<i", d, p + tam)[0]
            if n < 0 or p + tam + 4 + n > len(d):
                raise ErroDWGTQS(f"bloco da entidade própria incompleto em {p}")
            if d[p + 8:p + 14] == _IPOCOT:
                cota = _cota_associativa(d[p + tam + 4:p + tam + 4 + n], NOMES_CAMADAS.get(nivel, str(nivel)))
                if cota is not None:
                    saida.append(cota)
            p += tam + 4 + n
            continue
        r = d[p:p + tam]
        camada = NOMES_CAMADAS.get(nivel, str(nivel))
        if tipo == _LINHA and tam >= 40:
            x1, y1, x2, y2 = struct.unpack_from("<4d", r, 8)
            saida.append(EntidadeForma(camada, "LINE", ((x1, y1), (x2, y2))))
        elif tipo == _CIRCULO and tam >= 32:
            x, y, raio = struct.unpack_from("<3d", r, 8)
            saida.append(EntidadeForma(camada, "CIRCLE", ((x, y),), raio=raio))
        elif tipo == _TEXTO and tam >= 34:
            x, y, _h = struct.unpack_from("<3d", r, 8)
            n = struct.unpack_from("<H", r, 32)[0]
            s = r[34:34 + n].split(b"\0")[0].decode("cp1252", "replace")
            ang = struct.unpack_from("<d", r, 34 + n)[0] if opcoes & 1 and tam >= 42 + n else 0.0
            saida.append(EntidadeForma(camada, "TEXT", ((x, y),), texto=_texto_limpo(s), rotacao=math.degrees(ang)))
        elif tipo == _POLILINHA:
            fechada = bool(opcoes & 1 and tam > 8 and r[8] & 1)
            poli = (camada, fechada, [])
        elif tipo == _VERTICE and poli is not None and tam >= 24:
            poli[2].append(struct.unpack_from("<2d", r, 8))
        elif tipo == _FIM_SEQ and poli is not None:
            saida.append(EntidadeForma(poli[0], "POLYLINE", tuple(poli[2]), poli[1]))
            poli = None
        p += tam
    return saida
