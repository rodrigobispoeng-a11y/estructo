"""Altura útil do cortante no TQS (D-2454): yg de cada faixa do vão contra os momentos da mesma faixa.

Lê, só para leitura, as listagens de uma pasta VIGAS do TQS: yg por faixa (RELDTVeT.LST) e os momentos característicos
nos 13 pontos do vão (RELDTFNG.LST, negativo; RELDTFPS.LST, positivo). Escreve uma linha CSV por faixa, em cm e tf·cm.

Uso: python tools/bench/yg_faixas_reldtvet.py <pasta VIGAS> [<pasta VIGAS> ...] > yg.csv
"""

import csv
import re
import sys
from pathlib import Path


def _por_viga(caminho):
    textos = {}
    for bloco in caminho.read_text(encoding="cp1252").split("VIGA = ")[1:]:
        m = re.match(r"\s*\d+ - (\S+)", bloco)
        if m:
            textos[m[1]] = textos.get(m[1], "") + bloco
    return textos


def _momentos(texto, padrao):
    """Momentos dos 13 pontos por vão; a listagem imprime inteiros seguidos de ponto."""
    saida = {}
    for m in re.finditer(padrao + r"\s*(\d+)\s+(.*)", texto):
        valores = [float(v) for v in re.findall(r"-?\d+(?=\.)", m[2])[:13]]
        if len(valores) == 13:
            saida[int(m[1])] = valores
    return saida


def _faixas(texto):
    faixa = None
    for linha in texto.splitlines():
        m = re.search(r"Vao=\s*(\d+)\s+-\s+Faixa=\s*(\d+)\s+-\s+Ini\.=\s*([\d.]+)\s*cm\s+-\s+Fim=\s*([\d.]+)", linha)
        if m:
            faixa = int(m[1]), int(m[2]), float(m[3]), float(m[4])
        m = re.search(r"yg=\s*([-\d.]+)", linha)
        if m and faixa:
            yield *faixa, float(m[1])


def linhas(pasta):
    pasta = Path(pasta)
    cortante = _por_viga(pasta / "RELDTVeT.LST")
    negativos = _por_viga(pasta / "RELDTFNG.LST")
    positivos = _por_viga(pasta / "RELDTFPS.LST")
    for viga, texto in cortante.items():
        neg = _momentos(negativos.get(viga, "").split("ELIMINA")[0], r"Mk,neg=")
        pos = _momentos(positivos.get(viga, ""), r"M,pos=")
        geometria = {
            int(m[1]): [float(v) for v in m[2].split()]
            for m in re.finditer(r"^\s{4,8}(\d+)\s{2,}((?:[\d.]+\s+){7,9}[\d.]*)\s*$", positivos.get(viga, ""), re.MULTILINE)
        }
        for vao, faixa, inicio, fim, yg in _faixas(texto):
            if vao not in neg or vao not in pos or vao not in geometria:
                continue
            comprimento, b, h = geometria[vao][:3]
            # a faixa da ponta vai até o eixo do apoio: os pontos 1 e 13 entram nela
            a = 0.0 if faixa == 1 else inicio
            z = comprimento if faixa == 3 else fim
            dentro = [j for j in range(13) if a <= comprimento * j / 12 <= z]
            yield (pasta.parent.name, viga, vao, faixa, b, h, yg,
                   -min(0.0, *(neg[vao][j] for j in dentro)), max(0.0, *(pos[vao][j] for j in dentro)))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    escritor = csv.writer(sys.stdout, lineterminator="\n")
    escritor.writerow(["planta", "viga", "vao", "faixa", "b_cm", "h_cm", "yg_cm", "mneg_tfcm", "mpos_tfcm"])
    for pasta in sys.argv[1:]:
        if not (Path(pasta) / "RELDTVeT.LST").exists():
            print(f"sem RELDTVeT.LST: {pasta}", file=sys.stderr)
            continue
        escritor.writerows(linhas(pasta))


if __name__ == "__main__":
    main()
