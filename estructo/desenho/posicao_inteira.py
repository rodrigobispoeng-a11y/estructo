"""TK.4c: mudar uma posição inteira de um detalhe (todos os ferros «N3» e os textos dela) quando a mudança vem de fora do editor. Sem Qt.

As funções mudam o `doc` recebido, que é uma cópia. Se algum texto da posição não puder acompanhar, recusam: a chamada nunca fica diferente do ferro.
"""
from __future__ import annotations

import copy
import re
import uuid
from collections import defaultdict

from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe
from estructo.desenho import pecas_do_ferro as pf

_BITOLA = re.compile(r"([øØφ⌀]\s*)(\d+(?:[.,]\d+)?)")
_ESPACO = re.compile(r"(C/\s*)(\d+(?:[.,]\d+)?)")
_QUANTOS = re.compile(r"^(\d+)(?=$|\s*N\d+\b)")
_POSICOES = re.compile(r"\bN\d+\b")
_SO_BARRA = re.compile(r"^(?:[øØφ⌀]|C/)\s*[\d.,]+$")


def ferros_da_posicao(doc, marca: int) -> list:
    return [o for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca]


class ChamadaComum(cd.ComandoRecusado):
    """A chamada da posição também é de `outras`, que não mudam junto."""

    def __init__(self, marca, outras):
        super().__init__(f"a chamada de {marca} no desenho também é de {', '.join(sorted(outras))}")
        self.outras = {int(n[1:]) for n in outras}


def trocar_bitola(doc, marcas: set[int], antes: float, bitola: float, aco: str) -> bool:
    """Todos os ferros das posições com outra bitola, no mesmo eixo, e as chamadas delas. False se nenhuma está neste desenho."""
    if not any(abs(b - bitola) < 1e-6 for b in fe.BITOLAS.get(aco, ())):
        raise cd.ComandoRecusado(f"ø {bitola:g} não é bitola do CA-{aco[:2]}")
    achou = False
    for i, o in enumerate(doc.objetos):
        if o.ferro is None or o.ferro.marca not in marcas:
            continue
        if abs(float(o.ferro.bitola) - antes) > 0.05:
            raise cd.ComandoRecusado(f"no desenho a posição tem ø {o.ferro.bitola:g}; refaça o detalhe")
        achou, novo = True, copy.deepcopy(o)
        novo.ferro.bitola, novo.ferro.aco, novo.ferro.pino = float(bitola), aco, None
        erros = fdz.validar_ferro(novo.ferro)
        if erros:
            raise cd.ComandoRecusado("; ".join(erros))
        for ident, texto in pf.textos_do_comprimento(doc, o, novo).items():
            next(q for q in doc.objetos if q.id == ident).anotacao.texto = texto.anotacao.texto
        doc.objetos[i] = novo
    if achou:
        _reescrever(doc, marcas, _BITOLA, antes, float(bitola))
    return achou


def trocar_distribuicao(doc, marca: int, quantidade: int, espacamento: float, limites: tuple[float, float] = (0.0, 0.0), levadas: dict | None = None) -> None:
    """A faixa da posição com outra quantidade e outro espaçamento (m). `limites`: quanto as pontas dela andaram (m);
    `levadas`: de `posicao_forma.mover_limites`."""
    contam = [o for o in ferros_da_posicao(doc, marca) if not o.ferro.vinculo]
    if len(contam) != 1:
        raise cd.ComandoRecusado("a posição não está no desenho" if not contam else "a posição aparece em mais de um lugar do desenho")
    o = contam[0]
    f = o.ferro
    if f.faixa is None or f.grupos != 1 or f.por_nervura:
        raise cd.ComandoRecusado("a posição não tem uma faixa simples no desenho")
    fx = fdz.faixa_de(f)
    antes = int(fx.quantidade), float(fx.espacamento)
    if any(limites):
        from estructo.desenho.posicao_forma import mover_limites
        mover_limites(doc, o.id, *limites, levadas)
        f = next(q for q in doc.objetos if q.id == o.id).ferro
        movida = fdz.faixa_de(f)
        contada = int(movida.quantidade), float(movida.espacamento)     # o estribo é contado de novo quando a faixa anda
    else:
        contada = antes
    for _ in range(2):                                      # o editor conta os estribos pela faixa; a 2ª vez põe os que são de fato
        cd.HistoricoDocumento(doc).executar(cd.editar_ferro(doc, o.id, faixa=[f.faixa[0], f.faixa[1], float(espacamento), int(quantidade)]))
    f = next(q for q in doc.objetos if q.id == o.id).ferro
    if fdz.quantidade_total(f) != quantidade:
        raise cd.ComandoRecusado("a faixa do desenho não aceita essa quantidade")
    _reescrever(doc, {marca}, _ESPACO, contada[1] * 100, espacamento * 100)
    _reescrever(doc, {marca}, _QUANTOS, contada[0], quantidade)
    if not any(q.ferro is not None and q.ferro.marca != marca and fdz.quantidade_total(q.ferro) == antes[0] for q in doc.objetos):
        _barras_em_corte(doc, antes, quantidade, limites)


def _barras_em_corte(doc, antes: tuple[int, float], quantidade: int, limites: tuple[float, float]) -> None:
    """Os círculos que mostram as barras da faixa num corte, na quantidade nova e entre os extremos dela. Eles não dizem de que posição são: vale a
    fila com a quantidade e o espaçamento de antes."""
    filas = defaultdict(list)
    for o in doc.objetos:
        if o.primitiva is not None and o.primitiva.tipo == "Círculo":
            for eixo in (0, 1):
                filas[o.nivel, round(o.primitiva.raio, 5), eixo, round(o.primitiva.pontos[0][1 - eixo], 4)].append(o)
    for (*_n, eixo, _c), fila in filas.items():
        fila.sort(key=lambda o: o.primitiva.pontos[0][eixo])
        a, b = (fila[k].primitiva.pontos[0][eixo] for k in (0, -1))
        passo = (b - a) / max(len(fila) - 1, 1)
        regular = all(abs(o.primitiva.pontos[0][eixo] - a - k * passo) < 0.1 * passo for k, o in enumerate(fila))
        if len(fila) != antes[0] or not regular or abs(passo - antes[1]) > 0.1 * antes[1]:
            continue
        a, b = a + limites[0], b + limites[1]
        novas = []
        for k in range(quantidade):
            o = copy.deepcopy(fila[min(k, len(fila) - 1)])
            o.id = o.id if k < len(fila) else uuid.uuid4().hex[:12]
            p = list(o.primitiva.pontos[0])
            p[eixo] = a + (b - a) * k / max(quantidade - 1, 1)
            o.primitiva.pontos = [tuple(p)]
            novas.append(o)
        saem = {id(o) for o in fila}
        onde = next(k for k, o in enumerate(doc.objetos) if id(o) in saem)
        resto = [o for o in doc.objetos if id(o) not in saem]
        doc.objetos = [*resto[:onde], *novas, *resto[onde:]]


def _reescrever(doc, marcas: set[int], padrao, antes: float, depois: float) -> None:
    """O número `antes` das chamadas das posições passa a `depois`; a chamada que também é de outra posição é recusada."""
    if abs(antes - depois) < 1e-6:
        return
    chaves, feitos = {f"N{m}" for m in marcas}, set()
    por_id = {o.id: o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.texto}

    def trocar(m):
        prefixo, numero = m.groups() if len(m.groups()) == 2 else ("", m.group(1))
        if abs(float(numero.replace(",", ".")) - antes) > 0.051:
            return m.group(0)
        novo = f"{round(depois, 1):g}"
        return prefixo + (novo.replace(".", ",") if "," in numero or "Ø" in prefixo else novo)

    def reescrever(q, donas):
        novo = padrao.sub(trocar, q.anotacao.texto)
        if q.id in feitos or novo == q.anotacao.texto:
            return
        if donas - chaves:
            raise ChamadaComum(", ".join(sorted(chaves)), donas - chaves)
        q.anotacao.texto = novo
        feitos.add(q.id)

    for o in list(por_id.values()):
        if not chaves & set(_POSICOES.findall(o.anotacao.texto)):
            continue
        bloco = [por_id[i] for i in cd.bloco_do_texto(doc, o.id) if i in por_id]
        donas = {n for q in bloco for n in _POSICOES.findall(q.anotacao.texto)}
        for q in bloco:                                     # o texto que diz a posição dele só vale para ela
            reescrever(q, set(_POSICOES.findall(q.anotacao.texto)) or donas)
    for q in por_id.values():                               # a palavra solta da chamada, longe do «N3»
        donas = set(cd.chaves_do_conjunto(q))
        if donas & chaves and _SO_BARRA.match(q.anotacao.texto.strip()) and padrao is not _QUANTOS:
            reescrever(q, donas)
