"""Renumerar pelo CG (J.1o, pedido PLA-45 do Eng. Rodrigo, 09/11/2026). Sem Qt.

Regra pedida:
- pilares, lajes e fundações: da esquerda para a direita, de cima para baixo (leitura de texto: linhas do topo
  para baixo, cada linha da esquerda para a direita);
- vigas: primeiro as horizontais, de cima para baixo e da esquerda para a direita; depois as verticais, da
  esquerda para a direita e de baixo para cima;
- nunca dois elementos com o mesmo número: os números saem do primeiro número do padrão em diante (1 a N, ou 101 a
  100 + N, J.26), um por elemento.

Posição de cada elemento = CG em planta: pilar, o centro da seção do primeiro lance (o título do pilar é o mesmo
em todas as plantas, então o pilar tem um número só); laje, o centroide do contorno (O'Rourke, Computational
Geometry in C, 2ª ed., seção 1.3); viga, o centroide da polilinha do eixo (média dos pontos médios dos trechos
ponderada pelo comprimento). Viga horizontal: a direção geral (da primeira à última ponta) com |dx| ≥ |dy|, a
mesma convenção de `planta.inicio_da_viga`.

Mesma linha (ou coluna): CGs a até TOLERANCIA um do outro na direção da linha contam como alinhados (hipótese D-35).
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

from estructo.geometria import poligonos as pg

from estructo.modelo.titulos import PadraoTitulo, padrao_do_tipo

Ponto = tuple[float, float]
TOLERANCIA = 0.10          # m: CGs alinhados (mesma linha ou coluna), hipótese D-35


def _agrupar(itens: Sequence[tuple[str, Ponto]], eixo: int, decrescente: bool, tol: float) -> list[list[tuple[str, Ponto]]]:
    """Faixas (linhas ou colunas) pela coordenada `eixo`, em ordem; um item entra na faixa enquanto estiver a até
    `tol` do primeiro dela."""
    ordenados = sorted(itens, key=lambda it: (-it[1][eixo] if decrescente else it[1][eixo], it[0]))
    faixas: list[list[tuple[str, Ponto]]] = []
    for it in ordenados:
        if faixas and abs(it[1][eixo] - faixas[-1][0][1][eixo]) <= tol:
            faixas[-1].append(it)
        else:
            faixas.append([it])
    return faixas


def ordem_de_leitura(itens: Sequence[tuple[str, Ponto]], tol: float = TOLERANCIA) -> list[str]:
    """Da esquerda para a direita, de cima para baixo: linhas pelo y decrescente, cada uma pelo x crescente."""
    return [i for linha in _agrupar(itens, 1, True, tol) for i, _ in sorted(linha, key=lambda it: (it[1][0], it[0]))]


def ordem_das_vigas(itens: Sequence[tuple[str, Ponto, bool]], tol: float = TOLERANCIA) -> list[str]:
    """Horizontais de cima para baixo e da esquerda para a direita; depois verticais da esquerda para a direita e de
    baixo para cima. `itens` = (id, CG, horizontal)."""
    horizontais = [(i, c) for i, c, h in itens if h]
    verticais = [(i, c) for i, c, h in itens if not h]
    saida = ordem_de_leitura(horizontais, tol)
    for coluna in _agrupar(verticais, 0, False, tol):
        saida += [i for i, _ in sorted(coluna, key=lambda it: (it[1][1], it[0]))]
    return saida


def cg_da_polilinha(pontos: Sequence[Ponto]) -> Ponto:
    total, sx, sy = 0.0, 0.0, 0.0
    for a, b in zip(pontos, pontos[1:]):
        comp = math.dist(a, b)
        total += comp
        sx += comp * (a[0] + b[0]) / 2
        sy += comp * (a[1] + b[1]) / 2
    if total <= 0.0:
        return (float(pontos[0][0]), float(pontos[0][1])) if pontos else (0.0, 0.0)
    return (sx / total, sy / total)


def viga_horizontal(pontos: Sequence[Ponto]) -> bool:
    p0, pn = pontos[0], pontos[-1]
    return abs(pn[0] - p0[0]) >= abs(pn[1] - p0[1])


def cg_do_pilar(pilar) -> Ponto:
    lance = pilar.lances[0] if pilar.lances else None
    from estructo.geometria.solidos import contorno_do_pilar
    return pg.centroide(contorno_do_pilar(pilar, lance)) if lance else (pilar.x, pilar.y)


def renumerar(edificio, tipo: str, pavimento_id: str = "", padroes: Iterable[PadraoTitulo] = (),
              tol: float = TOLERANCIA, somente: Iterable[str] | None = None):
    """Diferença (ação do modelo, desfaz) que renumera pelo CG: pilares do edifício inteiro; vigas ou lajes do
    pavimento. Só entram os elementos cujo título muda.

    `somente` (pedido de 10/11/2026 00h26): renumera só esses elementos, na mesma ordem pelo CG; cada um recebe o
    menor número cujo título nenhum elemento fora da seleção usa (nunca repete título)."""
    from estructo.modelo import comandos as cm
    # RPU das lajes protendidas (pedido do Eng. Rodrigo, 05/12/2026 19h41): a mesma lógica das vigas, título «RPU n»
    padrao = PadraoTitulo("RPU", "RPU ") if tipo == "RPU" else padrao_do_tipo(list(padroes), tipo)
    if tipo == "Pilar":
        elementos = list(edificio.pilares)
        ordem = ordem_de_leitura([(p.id, cg_do_pilar(p)) for p in elementos], tol)
    else:
        pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
        if pav is None:
            raise cm.ComandoRecusado("escolha o pavimento a renumerar")
        if tipo == "Viga":
            elementos = [v for v in pav.vigas]
            com_eixo = [v for v in elementos if len(v.pontos) >= 2]
            ordem = ordem_das_vigas([(v.id, cg_da_polilinha(v.pontos), viga_horizontal(v.pontos)) for v in com_eixo], tol)
            ordem += [v.id for v in elementos if len(v.pontos) < 2]       # sem eixo (lançadas pelo painel): no fim
        elif tipo == "RPU":
            elementos = list(pav.rpus)
            com_linha = [r for r in elementos if len(r.pontos) >= 2]
            ordem = ordem_das_vigas([(r.id, cg_da_polilinha(r.pontos), viga_horizontal(r.pontos)) for r in com_linha],
                                    tol)
            ordem += [r.id for r in elementos if len(r.pontos) < 2]
        elif tipo == "Laje":
            elementos = [lj for lj in pav.lajes]
            com_contorno = [lj for lj in elementos if len(lj.contorno) >= 3]
            ordem = ordem_de_leitura([(lj.id, pg.centroide(lj.contorno)) for lj in com_contorno], tol)
            ordem += [lj.id for lj in elementos if len(lj.contorno) < 3]
        else:
            raise cm.ComandoRecusado(f"renumerar {tipo.lower()} ainda não existe")
    por_id = {e.id: e for e in elementos}
    numeros = None
    if somente is not None:
        escolhidos = set(somente)
        ordem = [i for i in ordem if i in escolhidos]
        ocupados = {e.nome for e in elementos if e.id not in escolhidos}
        numeros, n = [], padrao.inicio - 1
        while len(numeros) < len(ordem):
            n += 1
            if padrao.titulo(n) not in ocupados:
                numeros.append(n)
    entradas = []
    for k, ident in enumerate(ordem):
        n = numeros[k] if numeros is not None else padrao.inicio + k      # J.26: a partir do primeiro número
        novo = padrao.titulo(n)
        if por_id[ident].nome != novo:
            entradas.extend(cm.alterar(edificio, ident, nome=novo).alterados)
    onde = "selecionados" if somente is not None else ("do edifício" if tipo == "Pilar" else "do pavimento")
    return cm.Diferenca(f"Renumerar {padrao.prefixo.strip()} {onde} pelo CG", edificio.id, alterados=tuple(entradas))
