"""Abrir a biblioteca de detalhes típicos (frente JA, JA.17, 20/12/2026): `dt.abrir` várias vezes seguidas, como a
janela Blocos de detalhes a cada abertura, contra a leitura estrita de antes (`_de_texto` do texto). Confere que cada
`abrir` devolve objetos novos e iguais aos da leitura estrita (dicionário de cada detalhe, categorias e camadas).

Sem arquivo, gera uma biblioteca sintética do tamanho da do notebook (73 detalhes, ~136 mil primitivas, ~22 MB).
A memória em disco do GD.10b fica numa pasta temporária (ESTRUCTO_MEMORIA_LANCES), vazia no começo.

Uso: python medir_abrir_biblioteca.py <raiz> [biblioteca.json] [n=5]"""
import os, sys, tempfile, time  # noqa: E401
RAIZ = sys.argv[1]
ARQ = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].isdigit() else None
N = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 5
sys.path.insert(0, RAIZ)
TEMP = tempfile.mkdtemp(prefix="ja17-")
os.environ["ESTRUCTO_MEMORIA_LANCES"] = os.path.join(TEMP, "memoria-lances")
from pathlib import Path
from estructo.desenho import detalhes_tipicos as dt


def sintetica(caminho: Path) -> None:
    import random
    rnd = random.Random(17)
    b = dt.BibliotecaDetalhes()
    for k in range(73):
        prims = []
        for _ in range(1860):
            x, y = rnd.uniform(0, 3), rnd.uniform(0, 2)
            prims.append(dt.Primitiva("Linha", [(x, y), (x + rnd.uniform(0.01, 0.5), y + rnd.uniform(0.01, 0.5))]))
        b.detalhes.append(dt.DetalheTipico(nome=f"Detalhe {k}", categoria=b.categorias[k % len(b.categorias)],
                                           escala=25, primitivas=prims))
    dt.gravar(b, caminho)


if __name__ == "__main__":
    caminho = Path(ARQ) if ARQ else Path(TEMP) / "sintetica.estructo-detalhes.json"
    if not ARQ:
        sintetica(caminho)
    print(f"{caminho.name}: {caminho.stat().st_size / 1e6:.1f} MB")
    t = time.perf_counter(); ref = dt._de_texto(caminho.read_text(encoding="utf-8"), caminho)
    print(f"leitura estrita (antes, a cada abertura): {(time.perf_counter() - t) * 1000:.0f} ms")
    chave = lambda b: (b.categorias, [dt.para_dict(d) for d in b.detalhes], b.camadas)   # noqa: E731
    esperado = chave(ref)
    vistas = []
    for i in range(N):
        t = time.perf_counter(); b = dt.abrir(caminho); dt_ms = (time.perf_counter() - t) * 1000
        assert chave(b) == esperado, "abrir devolveu outra biblioteca"
        assert all(b is not v and b.detalhes[0] is not v.detalhes[0] for v in vistas), "objetos compartilhados"
        vistas.append(b)
        print(f"abrir {i + 1}ª: {dt_ms:.0f} ms")
    dt._abrir_para_leitura(caminho)                   # o Gerar detalhamento grava a memória em disco (GD.10b)
    dt._COPIAS.update(par=None, proxima=None)          # nova sessão: vem da memória em disco do GD.10b
    t = time.perf_counter(); b = dt.abrir(caminho)
    print(f"abrir na sessão seguinte (memória em disco): {(time.perf_counter() - t) * 1000:.0f} ms")
    assert chave(b) == esperado
