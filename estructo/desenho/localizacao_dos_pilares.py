"""AS.2y: o esquema «LOCALIZAÇÃO» uma vez em cada folha com pilares metálicos, no pé, encostado à esquerda do carimbo. Sem Qt.

O desenho de cada pilar traz os dados do esquema (`metalica_pilar.LOCALIZACAO`); a montagem guarda o canto dele na folha em que entra um pilar, e no fim
sai um só desenho, com todos os pilares que a folha detalha em traço cheio.
"""
from __future__ import annotations

from estructo.aplicacoes import metalica_pilar as mpl
from estructo.desenho import folha as fl

NAO_CABE = object()                    # o canto já tem outro desenho: o pilar vai para a folha seguinte


def _do_pilar(doc) -> dict | None:
    return doc.aplicacao.get(mpl.LOCALIZACAO) if isinstance(doc.aplicacao, dict) else None


def _tamanho(doc) -> tuple[float, float]:
    c = fl.caixa_ocupada(doc)
    return (c[2] - c[0]) * 1000.0 / doc.escala, (c[3] - c[1]) * 1000.0 / doc.escala


def _canto(folha, largura: float, altura: float, c) -> tuple:
    p = fl.papel_da_folha(folha, c)
    x, y = p.carimbo[0] - c.espacamento_horizontal - largura, p.moldura[1] + c.afastamento_moldura
    return x, y, x + largura, y + altura


def _na_folha(edificio, folha) -> list[tuple]:
    docs = fl.documentos_por_id(edificio)
    return [(v, docs[v.documento_id]) for v in fl.vistas_da_folha(edificio, folha.id) if v.documento_id in docs]


_TAMANHOS: dict = {}


def reserva(edificio, folha, doc, c):
    """Os retângulos (mm) que `doc` evita: o canto do esquema, na folha que tem pilar ou passa a ter com ele. `NAO_CABE`: o canto já está tomado."""
    d, postos = _do_pilar(doc), None
    if d is None:
        if not isinstance(doc.aplicacao, dict) or doc.aplicacao.get("tipo") != mpl.APLICACAO:
            return []
        postos = _na_folha(edificio, folha)
        d = next((x for _v, q in postos if (x := _do_pilar(q)) is not None), None)
        if d is None:
            return []
    postos = _na_folha(edificio, folha) if postos is None else postos
    if any(mpl.NA_FOLHA in (q.aplicacao or {}) for _v, q in postos):       # já desenhado: a vista dele ocupa o lugar
        return []
    chave = repr(d)
    if chave not in _TAMANHOS:
        _TAMANHOS.clear()
        _TAMANHOS[chave] = _tamanho(mpl.documento(d, list(dict.fromkeys(p[5] for p in d["pilares"])), 1))
    canto = _canto(folha, *_TAMANHOS[chave], c)
    if canto[0] < fl.papel_da_folha(folha, c).moldura[0] or not postos and not _cabe_com(doc, folha, canto, c):
        return []                                                             # na folha pequena, o pilar entra e o esquema procura outro lugar
    if any((r := fl.caixa_no_papel(v, q)) is not None and fl._cruza(r, canto) for v, q in postos):
        return [] if any(_do_pilar(q) is not None for _v, q in postos) else NAO_CABE
    return [canto]


def _cabe_com(doc, folha, canto, c) -> bool:
    """O desenho sozinho na folha cabe acima ou à esquerda do canto."""
    m, a, (w, h) = fl.papel_da_folha(folha, c).moldura, c.afastamento_moldura, _tamanho(doc)
    return w <= canto[0] - c.espacamento_horizontal - m[0] - a and h <= m[3] - m[1] - 2 * a or \
        w <= m[2] - m[0] - 2 * a and h <= m[3] - a - canto[3] - c.espacamento_vertical


def nas_folhas(edificio, folhas, criterios, criados) -> None:
    """Um esquema em cada uma das `folhas` com pilares; o que ela já tinha se refaz com os pilares de agora. As diferenças vão para `criados`."""
    from estructo.aplicacoes.detalhar import _entradas_apagar
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()

    def fazer(dif) -> None:
        cm.aplicar(edificio, dif)
        criados.append(dif)
    for folha in folhas:
        postos = _na_folha(edificio, folha)
        pilares = [q for _v, q in postos if _do_pilar(q) is not None]
        marcas = list(dict.fromkeys(q.aplicacao["marca"] for q in pilares))
        ja = next((q for _v, q in postos if mpl.NA_FOLHA in (q.aplicacao or {})), None)
        if not pilares or ja is not None and ja.aplicacao[mpl.NA_FOLHA] == marcas:
            continue
        if ja is not None:
            fazer(cm.Diferenca("Localização dos pilares", edificio.id, apagados=tuple(_entradas_apagar(edificio, ja))))
        numeros = {mpl.numero_de(q) for q in edificio.documentos if mpl.NA_FOLHA in (q.aplicacao or {})}
        doc = mpl.documento(_do_pilar(pilares[0]), marcas, next(n for n in range(1, len(numeros) + 2) if n not in numeros))
        largura, altura = _tamanho(doc)
        canto = _canto(folha, largura, altura, c)
        livre = canto[0] >= fl.papel_da_folha(folha, c).moldura[0] and not any(
            (r := fl.caixa_no_papel(v, q)) is not None and fl._cruza(r, canto) for v, q in _na_folha(edificio, folha))
        posicao = canto[:2] if livre else fl.lugar_no_pe(edificio, folha, largura, altura, c)
        if posicao is None:
            continue                                                          # a locação dos pilares também os mostra
        fazer(fl.documento_no_projeto(edificio, doc))
        fazer(fl.inserir_vista(edificio, folha.id, doc.id, posicao=posicao, criterios=c))


__all__ = ["NAO_CABE", "nas_folhas", "reserva"]
