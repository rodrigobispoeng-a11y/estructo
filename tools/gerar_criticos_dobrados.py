"""Refaz `estructo/aco/criticos_catalogo.py`: a flambagem local e distorcional (faixas finitas) dos perfis dobrados do catálogo.

Rodar ao mudar `faixas_finitas.py` ou as medidas dos perfis dobrados do catálogo (~1 min):
    python tools/gerar_criticos_dobrados.py"""
import os
import sys

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[v] = "1"                                  # matrizes pequenas: as linhas do BLAS só atrapalham
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

CABECALHO = '''"""Tabela gerada por `tools/gerar_criticos_dobrados.py`: não editar à mão.

Flambagem elástica local e distorcional dos perfis dobrados do catálogo (`faixas_finitas.criticos`), que só depende da geometria: cada
seção leva ~0,5 s para calcular. O caixão é o de solda intermitente. Chave: forma e h, b, t, enrijecedor e raio interno em mm. Valor: nos casos N, x+, x-, y+ e y-, o fator,
a meia-onda (mm) e a origem do modo local e do distorcional; «-» onde o modo não existe. `tests/test_lista_de_perfis_met21g.py` confere."""
TABELA = {
'''


def linha(nome: str) -> str:
    from estructo.aco import dobrados as do
    from estructo.aco.secoes import secao
    s = do._dobrada(secao(nome))                                              # noqa: SLF001
    casos = [do._calcular_criticos(s, c) for c in do.CASOS]                   # noqa: SLF001
    textos = ["-" if m is None else f"{m.fator:.12g},{m.meia_onda:.12g},{m.origem}" for c in casos for m in (c.local, c.distorcional)]
    return f"    {do._chave_do_catalogo(s)!r}: {';'.join(textos)!r},\n"           # noqa: SLF001


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    from estructo.modelo import perfis_metalicos as pf
    nomes = [p.nome for p in pf.catalogo().values() if p.familia in pf.DOBRADOS]
    with ProcessPoolExecutor() as ex:
        linhas = list(dict.fromkeys(ex.map(linha, nomes, chunksize=4)))
    with open(os.path.join(RAIZ, "estructo", "aco", "criticos_catalogo.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(CABECALHO + "".join(linhas) + "}\n")
    print(len(linhas), "seções")
