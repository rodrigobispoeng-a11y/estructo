"""A lista de material da estrutura metálica em planilha do Excel (AS.8): peças, corte dos perfis, chapas e parafusos. Sem Qt.

Os números vêm de `listas_aco.pecas`; a soma da obra inteira é o peso da lista de material das pranchas. Os totais são fórmulas SUBTOTAL: ao
filtrar uma coluna, o total passa a ser o das linhas à vista.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import listas_aco as li
from estructo.aplicacoes import planilha as pl
from estructo.aplicacoes.planilha import DECIMAL, DUAS, EXTENSAO, INTEIRO, Coluna, Folha  # noqa: F401 (EXTENSAO: a janela lê daqui)


def _descricao_da_chapa(c) -> str:
    return "Dobrada" if getattr(c, "dobra", ()) or getattr(c, "dobras", ()) else "Recortada" if len(c.contorno) != 4 else ""


def folhas(f: fb.Fabricacao, pecas: Iterable[li.Peca], todas: Iterable[li.Peca] | None = None) -> list[Folha]:
    """As folhas da planilha destas peças. `todas`: as da obra, quando `pecas` são só parte delas; os parafusos são os que vão com `pecas` (D-3642)."""
    pecas = li.ordenadas(pecas)
    parafusos = li.parafusos(f, pecas if todas is None else todas)
    sem_dono = todas is not None and any(x.peca is None for x in parafusos)
    if todas is not None:
        chaves = {p.chave for p in pecas if p.chave}
        parafusos = [x for x in parafusos if x.peca is not None and x.peca.chave in chaves]
    # peças iguais no mesmo lote e fase, numa linha
    grupos: dict[tuple, list[li.Peca]] = {}
    for p in pecas:
        grupos.setdefault((p.marca, p.lote, p.fase, p.funcao), []).append(p)
    das_pecas = Folha("Peças", (Coluna("Marca", largura=10), Coluna("Quant.", INTEIRO, 8, True), Coluna("Peça", largura=22), Coluna("Perfil ou chapa", largura=30),
                                Coluna("Aço", largura=22), Coluna("Comprimento (mm)", INTEIRO, 18), Coluna("kg/un.", DECIMAL, 11), Coluna("kg", DECIMAL, 13, True),
                                Coluna("Pintura (m²)", DUAS, 13, True), Coluna("Lote", largura=14), Coluna("Fase", largura=14), Coluna("Pavimentos", largura=26),
                                Coluna("No modelo", largura=40)),
                      nota="Comprimento com as chapas das pontas; o das tesouras e das barras sem detalhe nas pontas é de eixo a eixo." if any(p.de_eixo for p in pecas)
                      else "Comprimento com as chapas das pontas.")
    for (marca, lote, fase, funcao), xs in grupos.items():
        p = xs[0]
        das_pecas.linhas.append((marca, len(xs), funcao, p.perfil, p.aco, p.comprimento, p.peso, sum(x.peso for x in xs), sum(x.pintura for x in xs), lote, fase,
                                 ", ".join(dict.fromkeys(x.pavimento for x in xs if x.pavimento)), ", ".join(dict.fromkeys(x.nome for x in xs if x.nome))))
    # perfis a cortar e o resumo deles
    corte: dict[tuple, list] = {}
    resumo: dict[tuple, list[float]] = {}
    for p in pecas:
        for x in p.perfis:
            v = corte.setdefault((x.aco, x.nome, round(x.comprimento)), [0, 0.0, 0.0, []])
            v[0], v[1], v[2] = v[0] + 1, v[1] + x.comprimento, v[2] + x.peso
            v[3] += [p.marca] if p.marca not in v[3] else []
            r = resumo.setdefault((x.aco, x.nome), [0, 0.0, 0.0, 0.0])
            for k, soma in enumerate((1, x.comprimento / 1000, x.peso, x.pintura)):
                r[k] += soma
    dos_perfis = Folha("Resumo dos perfis", (Coluna("Aço", largura=22), Coluna("Perfil", largura=30), Coluna("Barras", INTEIRO, 9, True), Coluna("Total (m)", DUAS, 12, True),
                                             Coluna("kg/m", DUAS, 10), Coluna("kg", DECIMAL, 13, True), Coluna("Pintura (m²)", DUAS, 13, True)),
                       [(aco, nome, n, m, kg / m if m else 0.0, kg, pele) for (aco, nome), (n, m, kg, pele) in sorted(resumo.items(), key=lambda i: tuple(map(li.ordem, i[0])))])
    do_corte = Folha("Corte dos perfis", (Coluna("Aço", largura=22), Coluna("Perfil", largura=30), Coluna("Comprimento (mm)", INTEIRO, 18), Coluna("Quant.", INTEIRO, 9, True),
                                          Coluna("Total (m)", DUAS, 12, True), Coluna("kg", DECIMAL, 13, True), Coluna("Marcas", largura=40)),
                     [(aco, nome, mm, n, total / 1000, kg, ", ".join(marcas)) for (aco, nome, mm), (n, total, kg, marcas)
                      in sorted(corte.items(), key=lambda i: (li.ordem(i[0][0]), li.ordem(i[0][1]), -i[0][2]))], nota=das_pecas.nota if any(p.de_eixo for p in pecas) else "")
    # chapas
    quantas: Counter = Counter()
    onde: dict[object, list[str]] = {}
    for p in pecas:
        quantas.update(p.chapas)
        for c in dict.fromkeys(p.chapas):
            onde.setdefault(c, []).append(p.marca)
    arruela = next((c for c in f.quantas if c.prefixo == fb.ARRUELA), None)      # uma forma só: a do chumbador dos critérios
    if arruelas := sum(x.arruelas for x in parafusos):
        quantas[arruela] += arruelas
    das_chapas = Folha("Chapas", (Coluna("Marca", largura=10), Coluna("Quant.", INTEIRO, 8, True), Coluna("Largura (mm)", DECIMAL, 13), Coluna("Altura (mm)", DECIMAL, 13),
                                  Coluna("Espessura (mm)", DUAS, 15), Coluna("Aço", largura=22), Coluna("Furos", INTEIRO, 8), Coluna("Forma", largura=12),
                                  Coluna("kg/un.", DUAS, 10), Coluna("kg", DECIMAL, 13, True), Coluna("Pintura (m²)", DUAS, 13, True), Coluna("Nas peças", largura=40)),
                       [(f.chapas[c], n, c.largura, c.altura, c.t, c.aco, len(c.furos) + len(getattr(c, "oblongos", ())), _descricao_da_chapa(c), c.peso, n * c.peso, n * c.pintura,
                         ", ".join(dict.fromkeys(onde.get(c, ()))) or ("Chumbadores" if c.prefixo == fb.ARRUELA else ""))
                        for c, n in sorted(quantas.items(), key=lambda i: nu.ordem_da_marca(f.chapas[i[0]]))])
    dos_parafusos: Counter = Counter()
    for x in parafusos:
        dos_parafusos[(x.chumbador, x.item, *_lote(x))] += x.quantidade
    de_fora = "Os parafusos sem a peça conhecida, como os do arquivo IFC, saem só na planilha da obra inteira." if sem_dono else ""
    return [x for x in (_resumo(pecas, parafusos, arruela, de_fora), das_pecas, do_corte, dos_perfis, das_chapas, Folha(
        "Parafusos", (Coluna("Item", largura=30), Coluna("Diâmetro", largura=12), Coluna("Comprimento", largura=14), Coluna("Aço", largura=22),
                      Coluna("Quant.", INTEIRO, 10, True), Coluna("Lote", largura=14), Coluna("Fase", largura=14)),
        [("Chumbador" if chumbador else "Parafuso com porca e arruela", f"ø{d}", comprimento, aco, n, lote, fase)
         for (chumbador, (d, comprimento, aco), lote, fase), n in sorted(dos_parafusos.items(), key=lambda i: (*i[0][:2], *map(li.ordem, i[0][2:])))],
        "O parafuso vai no lote da última peça montada entre as que ele prende; o chumbador, no do pilar.")) if x.linhas]


def _lote(x: li.Parafusos) -> tuple[str, str]:
    return (x.peca.lote, x.peca.fase) if x.peca is not None else ("", "")


def _resumo(pecas: list[li.Peca], parafusos: list[li.Parafusos], arruela, de_fora: str) -> Folha:
    """O peso e os parafusos por lote e fase."""
    por: dict[tuple, list] = {}
    for p in pecas:
        por.setdefault((p.lote, p.fase), []).append(p)
    quantos: Counter = Counter()
    for x in parafusos:
        por.setdefault(_lote(x), [])                         # os do IFC, sem peça
        quantos[_lote(x)] += 0 if x.chumbador else x.quantidade
    linhas = [(lote or "Sem lote", fase or "Sem fase", len(xs), sum(p.peso for p in xs), sum(p.pintura for p in xs), quantos[lote, fase])
              for (lote, fase), xs in sorted(por.items(), key=lambda i: (not i[0][0], li.ordem(i[0][0]), not i[0][1], li.ordem(i[0][1])))]
    if n := sum(x.arruelas for x in parafusos):
        linhas.append((f"Arruelas dos chumbadores ({n})", "", None, n * arruela.peso, n * arruela.pintura, None))
    return Folha("Resumo", (Coluna("Lote", largura=28), Coluna("Fase", largura=20), Coluna("Peças", INTEIRO, 10, True), Coluna("kg", DECIMAL, 14, True),
                            Coluna("Pintura (m²)", DUAS, 14, True), Coluna("Parafusos", INTEIRO, 12, True)), linhas,
                 " ".join(t for t in ("O peso é o do material líquido, sem perdas, parafusos e solda.", de_fora) if t))


def gravar(edificio, f: fb.Fabricacao, pecas: Iterable[li.Peca], caminho, obra: str = "", escopo: str = "", todas: Iterable[li.Peca] | None = None) -> Path:
    """Grava a planilha. `escopo`: vazio, a obra inteira; ou o que as peças são («Lote 1»), que vai no cabeçalho, com `todas` as da obra."""
    if escopo and todas is None:
        raise ValueError("a planilha de parte das peças precisa de todas as da obra, para saber com quem vai cada parafuso")
    pecas = list(pecas)
    das_pecas, fora = folhas(f, pecas, todas if escopo else None), li.sem_peca(edificio, pecas) if not escopo else []
    for x in das_pecas:
        if fora and x.nome == "Resumo":
            x.alerta = "Fora da lista, sem detalhe de fabricação: " + ", ".join(fora) + "."
    return pl.gravar(caminho, "Lista de material", " · ".join(t for t in (obra, edificio.nome, escopo) if t), edificio.nome, das_pecas,
                     f"Lista de material: {edificio.nome}")
