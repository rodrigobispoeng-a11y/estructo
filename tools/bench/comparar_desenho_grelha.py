"""GR.11: compara o desenho da grelha do Estructo com os GRE####.DWG do TQS, nível a nível, em cada pavimento.

comparar_desenho_grelha.py <projeto.estr | obra-padrao> <pasta do edifício no TQS> [saída]

Para cada pavimento do Estructo com uma pasta de mesmo nome no edifício do TQS (com um GRE*.DWG), converte o DWG
(`tqs.dwg_para_dxf`, camada = nível do TQS) e grava o desenho do Estructo (`desenho_grelha.gravar_dxf`) em <saída>
(padrão /tmp/comparar-grelha), e imprime por nível: linhas (quantidade e comprimento total) dos dois lados e os textos
que só um lado tem. «obra-padrao» monta o projeto de `tools/obra_padrao_tqs.py` (o EST-OBRA-PADRAO do notebook).
Os blocos do TQS (nós, $ELA, $APOELA, $CE) não passam pelo conversor: os níveis 1 e 236 só têm as linhas do Estructo.
Os arquivos do TQS não entram no repositório."""
import collections
import glob
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _resumo(caminho):
    import ezdxf
    comp, qtd = collections.defaultdict(float), collections.Counter()
    textos = collections.defaultdict(collections.Counter)
    for e in ezdxf.readfile(caminho).modelspace():
        k = e.dxf.layer
        if e.dxftype() == "LINE":
            comp[k] += math.hypot(e.dxf.start.x - e.dxf.end.x, e.dxf.start.y - e.dxf.end.y)
            qtd[k] += 1
        elif e.dxftype() == "TEXT":
            textos[k][e.dxf.text] += 1
    return comp, qtd, textos


def _chave(n):
    return (0, int(n)) if str(n).isdigit() else (1, str(n))


def main(argv):
    from estructo.analitico import desenho_grelha as dg
    from estructo.tqs import dwg_para_dxf
    origem, pasta = argv[0], argv[1]
    saida = argv[2] if len(argv) > 2 else "/tmp/comparar-grelha"
    os.makedirs(saida, exist_ok=True)
    if origem == "obra-padrao":
        from tools.obra_padrao_tqs import projeto_padrao
        proj = projeto_padrao()
    else:
        from estructo.modelo import arquivo
        proj = arquivo.abrir(origem)
    ed = proj.edificios[0]
    for pav in ed.pavimentos:
        dwgs = sorted(glob.glob(os.path.join(pasta, pav.nome, "GRE*.DWG")))
        if not dwgs:
            continue
        nome = os.path.splitext(os.path.basename(dwgs[0]))[0]
        tqs, est = os.path.join(saida, f"{nome}-tqs.dxf"), os.path.join(saida, f"{nome}-estructo.dxf")
        dwg_para_dxf.converter(dwgs[0], tqs)
        dg.gravar_dxf(dg.desenho_do_pavimento(proj, ed, pav.id), est)
        a, b = _resumo(tqs), _resumo(est)
        print(f"===== {pav.nome} ({nome}): nível, linhas TQS (qtd, comprimento) | Estructo")
        for k in sorted(set(a[0]) | set(b[0]), key=_chave):
            print(f"  L {k:>4} {a[1][k]:5d} {a[0].get(k, 0):9.2f} | {b[1][k]:5d} {b[0].get(k, 0):9.2f}")
        for k in sorted(set(a[2]) | set(b[2]), key=_chave):
            ta, tb = a[2].get(k, collections.Counter()), b[2].get(k, collections.Counter())
            if ta != tb:
                print(f"  T {k:>4} {sum(ta.values())} | {sum(tb.values())}  só TQS: {dict(list((ta - tb).items())[:6])}"
                      f"  só Estructo: {dict(list((tb - ta).items())[:6])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
