"""Monta a biblioteca padrão de detalhes típicos do escritório no padrão de fôrmas (DT.1, pedido do Eng. Rodrigo de
07/12/2026: «organizar os detalhes típicos e disponibilizar como padrão» e «ajuste layers, formato e tamanhos de texto,
para ficar padronizado de acordo com as plantas de fôrmas»).

Uso: python tools/padronizar_tipicos.py <pasta dos DXFs> <legenda PADRÃO-PENAS.DXF> <biblioteca atual ou -> <saída>

Lê de novo cada DXF da pasta (uma categoria por subpasta, em cm e 1:50, como o Eng. Rodrigo confirmou em 12/11/2026)
com `importar_dxf_detalhe.importar(..., padrao_forma=True)`: níveis da planta de fôrmas e textos na série da fôrma
(`padrao_tipicos`). A legenda dá a camada, a cor e o tipo de linha de cada nível (`BibliotecaDetalhes.camadas`).
Da biblioteca atual ficam os detalhes que não vêm da pasta (paramétricos, desenhados à mão) e o id de cada detalhe de
mesmo nome e categoria (os já inseridos nos projetos continuam ligados a ele). Os DXFs, a legenda e a biblioteca são
do escritório e não vão para o repositório (público).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo.desenho import detalhes_tipicos as dt  # noqa: E402
from estructo.desenho import importar_dxf_detalhe as imp  # noqa: E402
from estructo.desenho import padrao_tipicos as pt  # noqa: E402

# subpasta da biblioteca do escritório → categoria (as da importação de 12/11/2026)
CATEGORIAS = {"DETALHES-FUNDACAO2": "Fundações", "DETALHES-FÔRMAS": "Fôrmas", "DETALHES-LAJES": "Lajes",
              "DETALHES-MURO": "Muros de arrimo", "DETALHES-PILARES": "Pilares", "DETALHES-PISO": "Pisos",
              "DETALHES-PREO": "Reservatórios", "DETALHES-RESERVATÓRIOS": "Reservatórios",
              "DETALHES-PROTENSÃO": "Protensão", "DETALHES-VIGAS": "Vigas"}
ESCALA, UNIDADE = 50, "cm"
DESCRICAO = "Biblioteca padrão do escritório (WSE_DET-TÍPICOS_V0), camadas e textos da planta de fôrmas (DT.1)"


def camadas_da_legenda(legenda, numeros) -> dict:
    """{nível: {camada, cor, tipo_linha}} pela tabela de camadas do DXF da legenda: a camada do nome do padrão de
    fôrmas ou a do número."""
    import ezdxf
    doc = ezdxf.readfile(str(legenda))
    por_nome = {c.dxf.name.upper(): c for c in doc.layers}
    saida = {}
    for n in sorted(numeros):
        nome = next((k for k, v in pt.CAMADAS_FORMA.items() if v == n), str(n))
        camada = por_nome.get(nome.upper())
        cor = abs(int(camada.dxf.color)) if camada is not None else n
        saida[str(n)] = {"camada": camada.dxf.name if camada is not None else nome,
                         "cor": cor if 1 <= cor <= 255 else 7,
                         "tipo_linha": str(camada.dxf.linetype) if camada is not None else "CONTINUOUS"}
    return saida


def montar(pasta, legenda, atual: dt.BibliotecaDetalhes) -> tuple[dt.BibliotecaDetalhes, list]:
    nova = dt.BibliotecaDetalhes(categorias=list(atual.categorias))
    linhas = imp.importar_pasta(pasta, nova, ESCALA, UNIDADE, CATEGORIAS, padrao_forma=True)
    # o id vem do detalhe de mesmo nome e categoria da biblioteca atual, pelo nome do arquivo ou pelo nome já organizado
    # (DT.3: FOR-FURO-VIGA → FOR-JUNTA-01, TELA-PISO-Q92A em Pisos), para os inseridos nos projetos continuarem ligados
    por_chave = {(d.nome.lower(), d.categoria): d for d in atual.detalhes}
    do_arquivo = {id(d): (d.nome.lower(), d.categoria) for d in nova.detalhes}
    for d in nova.detalhes:
        d.descricao = DESCRICAO
    nova.detalhes, nova.categorias = pt.organizar(nova.detalhes, nova.categorias)
    usados = set()
    for d in nova.detalhes:
        antigo = por_chave.get(do_arquivo[id(d)]) or por_chave.get((d.nome.lower(), d.categoria))
        if antigo is not None and antigo.id not in usados:
            d.id = antigo.id
            usados.add(antigo.id)
    outros = [d for d in atual.detalhes if d.id not in usados]
    nova.detalhes = outros + nova.detalhes
    for d in nova.detalhes:
        if d.categoria not in nova.categorias:
            nova.categorias.append(d.categoria)
    numeros = {n for d in nova.detalhes for n, _nome in (d.niveis or [])}
    nova.camadas = {**atual.camadas, **camadas_da_legenda(legenda, numeros)}
    return nova, linhas


def main(pasta: str, legenda: str, atual: str, saida: str) -> None:
    bib = dt.abrir(atual) if atual != "-" and Path(atual).exists() else dt.BibliotecaDetalhes()
    nova, linhas = montar(pasta, legenda, bib)
    dt.gravar(nova, saida)
    for ln in linhas:
        if ln.situacao != "importado":
            print(f"{ln.situacao}: {ln.arquivo} ({ln.resumo})")
    print(f"{sum(ln.situacao == 'importado' for ln in linhas)} detalhes padronizados, {len(nova.detalhes)} na "
          f"biblioteca, {len(nova.camadas)} camadas")


if __name__ == "__main__":
    main(*sys.argv[1:5])
