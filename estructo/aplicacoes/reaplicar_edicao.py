"""A edição à mão reaplicada no detalhe refeito pelo cálculo (decisão do Eng. Rodrigo, 27/11/2026: «ser reaplicada»).

Uma ação no modelo feita do editor de armaduras (apagar ou juntar barra da viga, grampo, corte, furo...) refaz o
detalhe pelo cálculo. Antes a edição à mão se perdia sem aviso. Agora ela é reaplicada nos objetos que o cálculo não
mudou, objeto a objeto, numa comparação a três:

- `base`: o detalhe como o cálculo o desenhou antes da ação (sem a edição à mão);
- `editado`: o detalhe com a edição à mão;
- `novo`: o detalhe que o cálculo desenha depois da ação.

Cada objeto da base é casado com um objeto do novo de mesmo conteúdo (a mesma posição, o mesmo trecho e o mesmo texto;
só os ids, que cada geração sorteia, não contam); o que não casa assim casa com o objeto do novo que é ele mesmo
deslocado (o cálculo tirou uma fila de barras e as de baixo subiram: a mesma posição, a mesma forma, em outro lugar), e a
edição vai junto com o mesmo deslocamento. Casado, o que o engenheiro fez com ele vale no novo: alterado, entra
a versão editada (com o id do novo); apagado, sai. Sem par no novo (o cálculo mudou aquela barra ou texto), a edição
dele não se reaplica e vira aviso, com a posição. O desenhado à mão (objeto que não vem da base) entra como está.
Sem Qt.
"""
from __future__ import annotations

import copy
import dataclasses
import re
from dataclasses import dataclass, field

from estructo.desenho import documento as dd


@dataclass
class Reaplicacao:
    objetos: list
    niveis: list
    escala: int
    reaplicadas: int = 0                       # edições reaplicadas (alterados, apagados e desenhados à mão)
    avisos: list = field(default_factory=list)

    @property
    def editado(self) -> bool:
        return self.reaplicadas > 0


def _sem_ids(v):
    if isinstance(v, dict):
        return {k: _sem_ids(x) for k, x in v.items() if k not in ("id", "vinculo")}
    if isinstance(v, (list, tuple)):
        return [_sem_ids(x) for x in v]
    if isinstance(v, float):
        return round(v, 6) + 0.0
    return v


def chave(o: dd.ObjetoDesenho) -> str:
    """O conteúdo do objeto sem os ids e sem o vínculo (que aponta para um id)."""
    return repr(_sem_ids(dataclasses.asdict(o)))


def _referencia(o):
    """O primeiro ponto do objeto (ferro, anotação ou primitiva); None se não tem."""
    for pts in ((o.ferro.pontos if o.ferro is not None else None),
                (getattr(o.anotacao, "pontos", None) if o.anotacao is not None else None),
                (getattr(o.primitiva, "pontos", None) if o.primitiva is not None else None)):
        if pts:
            return float(pts[0][0]), float(pts[0][1])
    return None


def _assinatura(o) -> tuple:
    """O que não muda quando o objeto só se desloca: o tipo, o nível, o conjunto, a marca e o texto."""
    tipo = "ferro" if o.ferro is not None else "anotacao" if o.anotacao is not None else "outro"
    return (tipo, o.nivel, o.conjunto, o.ferro.marca if o.ferro is not None else None,
            getattr(o.anotacao, "texto", None) if o.anotacao is not None else None)


def _deslocado(o, d):
    """Cópia de `o` deslocada de d (os mesmos passos do comando «Mover» do editor)."""
    from estructo.desenho import comandos_documento as cd
    from estructo.modelo.comandos import _transladar
    dx, dy = float(d[0]), float(d[1])
    c = copy.deepcopy(o)
    cd._transformar(c, lambda p: cd._no_ponto(p, lambda q: (q[0] + dx, q[1] + dy)), lambda a: _transladar(a, dx, dy),
                    lambda q: (q[0] + dx, q[1] + dy))
    return c


def nome_do_objeto(o: dd.ObjetoDesenho) -> str:
    if o.ferro is not None:
        return f"N{o.ferro.marca}" if o.ferro.marca else "ferro"
    if o.anotacao is not None and getattr(o.anotacao, "texto", ""):
        return f"«{o.anotacao.texto}»"
    marcas = re.findall(r"N\d+", o.conjunto or "")
    return f"desenho de {marcas[0]}" if marcas else "desenho"


def _renumerado(o, marcas: dict):
    """Cópia de `o` com as posições trocadas por `marcas` ({N antiga: N nova}) na marca, no conjunto e no texto."""
    c = copy.deepcopy(o)
    if not marcas:
        return c
    troca = lambda t: re.sub(r"(?<![A-Za-z0-9])N(\d+)(?![0-9])",                      # noqa: E731
                             lambda m: f"N{marcas.get(int(m.group(1)), int(m.group(1)))}", t)
    if c.ferro is not None and c.ferro.marca in marcas:
        c.ferro.marca = marcas[c.ferro.marca]
    if c.conjunto:
        c.conjunto = troca(c.conjunto)
    if c.anotacao is not None and getattr(c.anotacao, "texto", ""):
        c.anotacao.texto = troca(c.anotacao.texto)
    return c


def _sem_marca(o):
    c = copy.deepcopy(o)
    c.ferro.marca, c.conjunto = 0, ""
    return chave(c)


def _desvio(a, b) -> tuple:
    ra, rb = _referencia(a), _referencia(b)
    return (rb[0] - ra[0], rb[1] - ra[1])


def _casar(bases, novos, chave_de, assinatura_de, preferido=lambda b, d: abs(d[0]) + abs(d[1])):
    """{id da base: (objeto do novo, desvio)}: primeiro o de mesmo conteúdo no mesmo lugar, depois o mesmo deslocado
    (entre os candidatos, o de menor `preferido(base, desvio)`)."""
    livres: dict[str, list] = {}
    for n in novos:
        livres.setdefault(chave_de(n), []).append(n)
    pares, usados = {}, set()
    for b in bases:
        lista = livres.get(chave_de(b))
        if lista:
            n = lista.pop(0)
            pares[b.id] = (n, (0.0, 0.0))
            usados.add(id(n))
    soltos: dict = {}
    for n in novos:
        if id(n) not in usados and _referencia(n) is not None:
            soltos.setdefault(assinatura_de(n), []).append(n)
    for b in bases:
        if b.id in pares or _referencia(b) is None:
            continue
        melhor = None
        for n in soltos.get(assinatura_de(b), ()):
            d = _desvio(b, n)
            try:
                igual = chave_de(_deslocado(b, d)) == chave_de(n)
            except ValueError:                         # o deslocado não é um ferro válido: não é o par
                igual = False
            if igual and (melhor is None or preferido(b, d) < melhor[0]):
                melhor = (preferido(b, d), n, d)
        if melhor is not None:
            pares[b.id] = (melhor[1], melhor[2])
            soltos[assinatura_de(b)].remove(melhor[1])
    return pares


def reaplicar(base, editado, novo) -> Reaplicacao:
    """Os objetos, os níveis e a escala do `novo` com a edição de `editado` sobre `base` (documentos)."""
    # 1. os ferros, pela forma (sem a marca: o cálculo pode ter renumerado as posições) e pelo lugar
    fb = [o for o in base.objetos if o.ferro is not None]
    fn = [o for o in novo.objetos if o.ferro is not None]
    sig_f = lambda o: (o.nivel, o.ferro.tipo, round(float(o.ferro.bitola), 3), o.ferro.aco,     # noqa: E731
                       len(o.ferro.pontos), bool(o.ferro.fechada))
    pares = _casar(fb, fn, _sem_marca, sig_f)
    por_base = {o.id: o for o in base.objetos}
    marcas, desvio_do_conjunto = {}, {}
    for bid, (n, d) in pares.items():
        b = por_base[bid]
        if b.ferro.marca and n.ferro.marca:
            marcas.setdefault(int(b.ferro.marca), int(n.ferro.marca))
        if n.conjunto:
            desvio_do_conjunto.setdefault(n.conjunto, d)
    # 2. o resto (textos, cotas, linhas) com as posições renumeradas, perto do deslocamento do ferro do conjunto
    renumerados = {o.id: _renumerado(o, marcas) for o in base.objetos if o.ferro is None}
    usados = {id(n) for n, _d in pares.values()}
    resto_n = [o for o in novo.objetos if o.ferro is None and id(o) not in usados]

    def preferido(b, d):
        alvo = desvio_do_conjunto.get(b.conjunto, (0.0, 0.0))
        return abs(d[0] - alvo[0]) + abs(d[1] - alvo[1])
    pares.update(_casar(list(renumerados.values()), resto_n, chave, _assinatura, preferido))

    resultado = {o.id: copy.deepcopy(o) for o in novo.objetos}
    mapa = {b: n.id for b, (n, _d) in pares.items()}                    # id da base → id do novo
    por_id = {o.id: o for o in editado.objetos}
    feitas, avisos, sem_par = 0, [], []
    for b in base.objetos:
        e = por_id.get(b.id)
        if e is not None and chave(e) == chave(b):
            continue                                                        # sem edição
        if b.id not in pares:
            sem_par.append(nome_do_objeto(e if e is not None else b))
            continue
        n, d = pares[b.id]
        if e is None:
            resultado.pop(n.id, None)
            feitas += 1
            continue
        try:
            novo_obj = _deslocado(_renumerado(e, marcas), d)
        except ValueError:
            sem_par.append(nome_do_objeto(e))
            continue
        novo_obj.id = n.id
        resultado[n.id] = novo_obj
        feitas += 1
    ids_base = {b.id for b in base.objetos}
    for e in editado.objetos:
        if e.id in ids_base:
            continue
        feitas += 1
        novo_obj = copy.deepcopy(e)
        if novo_obj.id in resultado:
            novo_obj.id = dd._novo_id()
        resultado[novo_obj.id] = novo_obj
    for o in resultado.values():                                            # o vínculo segue o par no novo
        if o.ferro is not None and o.ferro.vinculo in mapa:
            o.ferro.vinculo = mapa[o.ferro.vinculo]
    if sem_par:
        nomes = ", ".join(dict.fromkeys(sem_par))
        avisos.append(f"edição à mão não reaplicada onde o cálculo mudou o desenho: {nomes}")
    niveis = copy.deepcopy(novo.niveis)
    numeros = {n.numero for n in niveis}
    niveis += [copy.deepcopy(n) for n in editado.niveis if n.numero not in numeros]     # «Desenho do usuário» etc.
    escala = editado.escala if editado.escala != base.escala else novo.escala
    return Reaplicacao(list(resultado.values()), niveis, escala, feitas, avisos)
