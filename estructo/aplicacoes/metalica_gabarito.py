"""O gabarito da ponta do tubo na prancha, em 1:1 (MET.34c): a fábrica recorta, enrola no tubo e risca. Sem Qt."""
from __future__ import annotations

from estructo.aco import gabarito_tubo as gt
from estructo.aplicacoes.metalica_folha import (
    CONJUNTOS,
    GABARITO,
    N_EIXO,
    N_PERFIL,
    N_QUADRO,
    N_SUBTITULO,
    SUBTITULO_MM,
    _documento,
    _Folha,
)
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_numero

ENTRE_PONTAS_MM = 22.0
NOTAS = {"TC": "Recorte na linha cheia e enrole por fora do tubo, com o texto para fora e a emenda {} {}, na posição do desenho {}.",
         "TR": "Recorte cada faixa e ponha pelo meio da face dela, com as bordas retas na mesma seção do tubo."}
CONFIRA = "Imprima sem ajuste de página e confira a cota antes de usar."


def nome(marca: str) -> str:
    return f"Gabarito {marca}"


def texto(marca, tubo=None) -> str:
    """`tubo`: o `pecas_exatas.PerfilExato`, na peça simples de um conjunto soldado."""
    if tubo is None:
        return f"{marca.quantidade}× {marca.peca.perfil}"
    return f"{marca.quantidade}× {tubo.nome}, {formatar_numero(tubo.comprimento, 0)} mm, do conjunto {marca.marca}"


def _nota(perfil: str, gabarito, no_conjunto: bool) -> str:
    da_peca = "da peça" if gabarito.emenda in (gt.CIMA, gt.BAIXO) else "do tubo"
    onde = {gt.CIMA: "em cima", gt.BAIXO: "embaixo", gt.FRENTE: "na frente", gt.TRAS: "atrás"}.get(gabarito.emenda, gabarito.emenda)
    return NOTAS[pf.perfil(perfil).forma].format(onde, da_peca, "do conjunto" if no_conjunto else "dela")


def documento(marca, nome_da_peca: str, tubo, gabaritos, ordem: int):
    perfil = tubo.nome if tubo is not None else marca.peca.perfil
    f = _Folha(1)
    f.texto(N_SUBTITULO, f"GABARITO {nome_da_peca}", (0.0, 20.0 * f.mm), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    f.texto(N_QUADRO, f"{texto(marca, tubo)} / Tamanho real (1:1)", (0.0, 14.5 * f.mm), alinhar="esquerda")
    y0 = 0.0
    for g in gabaritos:
        f.em(0.0, (y0 - g.altura) / 1000.0)
        f.texto(N_SUBTITULO, g.nome.upper(), (0.0, y0 / 1000.0 + 4.0 * f.mm), altura_mm=SUBTITULO_MM, alinhar="esquerda")
        for q in g.faixas:
            f.anel(N_PERFIL, [(q.x0, 0.0), *q.curva, (q.x1, 0.0)])
            for x, y, qual in q.geratrizes:
                f.reta(N_EIXO, (x, 0.0), (x, y))
                f.texto(N_QUADRO, qual.upper(), f.p((x - 2.0, 4.0)), angulo=1.5707963267948966, alinhar="esquerda")
        primeira = g.faixas[0]
        f.medida((primeira.x0, 0.0), (primeira.x1, 0.0), (0.0, -1.0), 3.5)
        f.medida((g.largura, 0.0), (g.largura, g.altura), (1.0, 0.0), 3.5)
        y0 -= g.altura + ENTRE_PONTAS_MM
    y = (y0 + ENTRE_PONTAS_MM) / 1000.0 - 13.0 * f.mm
    for k, t in enumerate((_nota(perfil, gabaritos[0], tubo is not None), CONFIRA)):
        f.texto(N_QUADRO, t, (0.0, y - 3.6 * k * f.mm), alinhar="esquerda")
    f.em(0.0, 0.0)
    return _documento(f, nome(nome_da_peca), CONJUNTOS, 1800 + ordem, marca=marca.marca, elementos=marca.elementos, pecas=[x.nome for x in marca.pecas],
                      quantidade=marca.quantidade, **{GABARITO: [g.ponta for g in gabaritos]})


