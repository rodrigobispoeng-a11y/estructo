"""GR.11: lê um GRE####.DWG do TQS (R10) e grava o JSON de entidades que `gre_json_png.py` desenha: linhas, textos e
blocos inseridos (nós, $ELA, $APOELA, $CE…), estes pela tabela de blocos do cabeçalho.

gre_dwg_json.py <GRE####.DWG> <saída.json> [chave]          (chave padrão «tudo»)

Formato medido no GRE0005.DWG da obra-padrão (TQS V26): a tabela de blocos tem o descritor em 0x2C (u16 tamanho da
entrada = 292, u16 quantidade, u16 bandeira, u32 endereço), o nome (ASCII terminado em 0) nos bytes 1–32 de cada entrada
(X, R, E, $APOELA, $ELA, ART, $ART, $ARF, $CE, $X, $R, $E); o INSERT (tipo 14) guarda o índice do bloco (u16) no byte 8,
x e y (double) nos bytes 10 e 18 e, conforme os bits 0, 1 e 2 das opções, escala x, escala y e rotação (radianos).
O arquivo do TQS não entra no repositório: o JSON fica na pasta privada."""
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

INSERT = 14


def blocos(d: bytes) -> dict[int, str]:
    tam, qtd, _bandeira, endereco = struct.unpack_from("<HHHI", d, 0x2C)
    if tam < 33 or endereco + tam * qtd > len(d):
        return {}
    return {i: d[endereco + i * tam + 1:endereco + i * tam + 33].split(b"\0")[0].decode("ascii", "replace")
            for i in range(qtd)}


def entidades(caminho: str) -> dict:
    from estructo.tqs.dwg_para_dxf import texto_850
    from estructo.tqs.dwg_r10 import conteudo, entidades_r10, tabela_niveis, texto_r10
    d = conteudo(caminho)
    niveis, nomes = tabela_niveis(d), blocos(d)
    saida = []
    for e in entidades_r10(d):
        if e.propria:
            continue
        nivel = niveis.get(e.nivel, (e.nivel, None))[0]
        r = e.registro
        if e.tipo == 1 and len(r) >= 40:
            saida.append(["L", nivel, *struct.unpack_from("<4d", r, 8)])
        elif e.tipo == 7 and (t := texto_r10(e)) is not None:
            x, y, h, s, ang = t
            saida.append(["T", nivel, x, y, h, math.degrees(ang), texto_850(s)])
        elif e.tipo == INSERT and len(r) >= 26:
            indice = struct.unpack_from("<H", r, 8)[0]
            x, y = struct.unpack_from("<2d", r, 10)
            p, valores = 26, []
            for bit in (1, 2, 4):
                if e.opcoes & bit and p + 8 <= len(r):
                    valores.append(struct.unpack_from("<d", r, p)[0])
                    p += 8
                else:
                    valores.append(None)
            ex = valores[0] if valores[0] is not None else 1.0
            ey = valores[1] if valores[1] is not None else ex
            rot = math.degrees(valores[2]) if valores[2] is not None else 0.0
            saida.append(["I", nivel, nomes.get(indice, str(indice)), x, y, ex, ey, rot])
    return {"niveis_cor": {str(n): c for n, c in niveis.values() if c is not None}, "lista": saida}


if __name__ == "__main__":
    lido = entidades(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8") as arq:
        json.dump({"niveis_cor": lido["niveis_cor"], sys.argv[3] if len(sys.argv) > 3 else "tudo": lido["lista"]},
                  arq, ensure_ascii=False)
    print(len(lido["lista"]), "entidades")
