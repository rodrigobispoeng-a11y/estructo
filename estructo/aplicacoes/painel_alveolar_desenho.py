"""PRE.8: desenho de fábrica do painel alveolar, um por posição (LA1, LA2…). Sem Qt.

Planta com os cortes e os recortes cotados, a seção com a capa no dobro ou mais da escala e o quadro com a quantidade por
pavimento, o volume e o peso, no formato das outras peças pré-moldadas (`peca_pre_moldada_desenho`). Coordenadas em m do
comprimento do painel; a seção sai multiplicada pela razão entre as duas escalas, com a cota na medida real.
"""
from __future__ import annotations

import itertools
import math
from types import SimpleNamespace

from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo import pecas_alveolares as pal
from estructo.modelo import pecas_pre_moldadas as pc

APLICACAO = "painel_alveolar"
FOLGA_DO_NUMERO_MM = 1.0             # entre o número e as linhas de chamada da cota
NIVEIS = ((N_SECAO, "Peça"), (pd.N_AUXILIAR, "Alvéolos e capa"), (N_COTA, "Cotas e níveis"), (pd.N_DADOS, "Quadro da peça"),
          (pd.N_SUBTITULO, "Títulos das vistas"), (N_TITULO, "Título"))


def documentos(edificio, criterios=(), posicoes=None) -> list[dd.DocumentoDesenho]:
    """`posicoes`: as do edifício, já verificadas; None: lidas agora."""
    escala = round(pc._criterio("pre_moldados_alveolar_escala", edificio, criterios))
    da_secao = round(pc._criterio("pre_moldados_escala_secao", edificio, criterios))
    repeticoes = {p.id: len(edificio.instancias_de(p.id)) for p in edificio.pavimentos}
    pavimentos = {p.id: p.nome + (f" ({repeticoes[p.id]}×)" if repeticoes[p.id] > 1 else "") for p in edificio.pavimentos}
    return [_documento(p, escala, da_secao, pavimentos, k) for k, p in enumerate(pal.posicoes(edificio) if posicoes is None else posicoes)]


def _documento(posicao, escala: int, da_secao: int, pavimentos: dict, ordem: int) -> dd.DocumentoDesenho:
    f = sd._Folha(escala)
    base = _planta(f, posicao)
    _secao(f, posicao, base - 5.0 * f.t, escala / da_secao)
    pd._quadro(f, _grupo(posicao), pavimentos, _notas(posicao), x0=0.0)
    _titulo(f, posicao, escala, da_secao)
    doc = dd.DocumentoDesenho(tipo=pd.TIPO, nome=posicao.nome, escala=escala, niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS],
                              objetos=list(f.objetos))
    doc.pasta = pd.PASTA
    doc.aplicacao = {"tipo": APLICACAO, "peca": posicao.nome, "marca": posicao.nome, "pecas": [posicao.nome],
                     "quantidade": posicao.quantidade, "ordem_na_folha": ordem, "comprimento": round(posicao.comprimento, 6),
                     "volume": round(posicao.volume, 6), "peso": round(posicao.peso, 6), "objetos": [o.id for o in doc.objetos]}
    return doc


def _grupo(posicao):
    """A posição no formato que o quadro das peças lê; as peças de cada pavimento são as lajes, com quantos painéis levam."""
    pecas = [SimpleNamespace(pavimento_id=pav, nome=f"{laje} ({n}×)", quantidade=n)
             for (pav, laje), n in posicao.lajes.items()]
    return SimpleNamespace(peca=SimpleNamespace(elemento=pc.VIGA, volume=posicao.volume, peso=posicao.peso), pecas=pecas,
                           quantidade=posicao.quantidade)


def _titulo(f, posicao, escala: int, da_secao: int) -> None:
    t = f.t
    x0, y1 = 0.0, f.caixa()[3]
    f.texto(N_COTA, f"(ESCALA 1:{escala}, SEÇÃO 1:{da_secao})", (x0, y1 + 1.8 * t), alinhar="esquerda")
    s = posicao.secao
    f.texto(N_COTA, f"PAINEL {s.nome} {s.fabricante}".strip(), (x0, y1 + 4.1 * t), altura_mm=pd.SUBTITULO_MM, alinhar="esquerda")
    y = y1 + 6.7 * t
    f.texto(N_TITULO, posicao.nome, (x0, y), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    if posicao.quantidade > 1:
        f.texto(pd.N_SUBTITULO, f"{posicao.quantidade}X",
                (x0 + (len(posicao.nome) + 1) * sd.LARGURA_LETRA * TITULO_DETALHE_MM * f.mm, y), altura_mm=TITULO_DETALHE_MM,
                alinhar="esquerda")


def _planta(f, posicao, xs=(), ys=()) -> float:
    """O painel visto de cima; em cima a cadeia do comprimento e à direita a da largura, cada uma com o total por fora.
    `xs` e `ys`: outros pontos das cadeias. Devolve o fundo dela."""
    t, planta = f.t, posicao.planta
    c, b = posicao.comprimento, posicao.largura
    aneis = [planta.exterior, *planta.interiors]
    for anel in aneis:
        f.prim(N_SECAO, "Polilinha", list(anel.coords)[:-1], fechada=True)
    for furo in planta.interiors:
        x0, y0, x1, y1 = furo.bounds
        for p, q in (((x0, y0), (x1, y1)), ((x0, y1), (x1, y0))):
            f.prim(pd.N_AUXILIAR, "Linha", [p, q])
    pontos = [p for anel in aneis for p in anel.coords]
    for total, valores, ponto, lado in ((c, pd._unicos([*(x for x, _y in pontos), *xs]), lambda v: (v, b), (0.0, 1.0)),
                                        (b, pd._unicos([*(y for _x, y in pontos), *ys]), lambda v: (c, v), (1.0, 0.0))):
        cadeia = len(valores) > 2
        if cadeia:
            for v0, v1 in itertools.pairwise(valores):
                _cota_da_cadeia(f, ponto(v0), ponto(v1), lado, v1 - v0, ponta=-1 if v0 < pc.TOL else 1 if v1 > total - pc.TOL else 0)
        f.cota(ponto(0.0), ponto(total), lado, (pd.COTA_2 if cadeia else pd.COTA_1) * t, total)
    pd._titulo_da_vista(f, "PLANTA", f.caixa()[3] + 2.6 * t)
    return 0.0


def _cota_da_cadeia(f, p, q, lado, valor: float, ponta: int = 0) -> None:
    """O trecho da `ponta` (−1 ou 1) curto demais para o número leva ele para fora da peça, no alinhamento da cadeia."""
    t, texto = f.t, pd._cm(valor)
    no_papel = math.hypot(q[0] - p[0], q[1] - p[1])
    if no_papel > (len(texto) * sd.LARGURA_LETRA * sd.TEXTO_MM + FOLGA_DO_NUMERO_MM) * f.mm or not ponta:
        f.cota(p, q, lado, pd.COTA_1 * t, valor)
        return
    f.cota(p, q, lado, pd.COTA_1 * t, valor, texto=" ")
    a, alinhar = (p, "direita") if ponta < 0 else (q, "esquerda")
    if lado[0] > 0:                                          # de pé, o número fica do lado de fora da linha, como na cota comum
        f.texto(N_COTA, texto, (a[0] + (pd.COTA_1 + 0.8) * t, a[1] + ponta * t), angulo=math.pi / 2, alinhar=alinhar)
    else:
        f.texto(N_COTA, texto, (a[0] + ponta * 0.8 * t, a[1] + (pd.COTA_1 + 0.8) * t), alinhar=alinhar)


def _secao(f, posicao, topo: float, k: float) -> None:
    """A seção do painel, já cortada no comprimento, com a capa em cima."""
    t, s = f.t, posicao.secao
    pd._titulo_da_vista(f, "SEÇÃO", topo)
    capa = min(posicao.capas)
    b, h = posicao.largura, s.altura
    y0 = topo - (pd.COTA_1 + 3.4) * t - (h + capa) * k
    for parte in posicao.secao_cortada():
        for anel, nivel in ((parte.exterior, N_SECAO), *((a, pd.N_AUXILIAR) for a in parte.interiors)):
            f.prim(nivel, "Polilinha", [(x * k, y0 + y * k) for x, y in list(anel.coords)[:-1]], fechada=True)
    if capa > 0.0:
        xs = [(0.0, h), (0.0, h + capa), (b, h + capa), (b, h)]
        f.prim(pd.N_AUXILIAR, "Polilinha", [(x * k, y0 + y * k) for x, y in xs])
    f.cota((0.0, y0 + (h + capa) * k), (b * k, y0 + (h + capa) * k), (0.0, 1.0), pd.COTA_1 * t, b)
    for v0, v1 in ((0.0, h), *(((h, h + capa),) if capa > 0.0 else ())):
        _cota_da_cadeia(f, (b * k, y0 + v0 * k), (b * k, y0 + v1 * k), (1.0, 0.0), v1 - v0, ponta=1 if v0 else 0)
    if capa > 0.0:
        f.cota((b * k, y0), (b * k, y0 + (h + capa) * k), (1.0, 0.0), pd.COTA_2 * t, h + capa)


def nota_da_capa(capas) -> str:
    com = " e ".join(f"{pd._cm(c)} cm" for c in sorted(capas) if c > 0.0)
    if not com:
        return "Painel sem capa: a face de cima é a da laje."
    return f"Capa de {com} concretada no local, fora do volume e do peso do painel." + (" Em parte das lajes, sem capa." if min(capas) <= 0.0 else "")


def _notas(posicao) -> list[str]:
    notas = [nota_da_capa(posicao.capas)]
    corte = posicao.secao.largura - posicao.largura
    if corte > 1e-3:
        notas.append(f"Painel cortado no comprimento: {pd._cm(posicao.largura)} cm dos {pd._cm(posicao.secao.largura)} cm da seção.")
    return notas + _da_tabela(posicao)


def _da_tabela(posicao) -> list[str]:
    """PRE.8b: a armação e o resultado do painel mais desfavorável da posição."""
    laje, motivo, v = posicao.pior
    if motivo:
        return [f"PAINEL NÃO VERIFICADO: {motivo}."]
    notas = [f"Armação: {posicao.armacao}, tabela {posicao.tabela}."]
    curto = next((x for _l, _m, x in posicao.verificacoes if x is not None and x.apoio_curto), None)
    if curto is not None:
        notas.append(f"ATENÇÃO: {pal.texto_do_apoio(curto)}.")
    if v.motivo:
        return [*notas, f"PAINEL NÃO VERIFICADO na {laje}: {v.motivo}."]
    if not v.ok:
        return [*notas, f"PAINEL NÃO ATENDE na {laje}: {pal.texto_da_falta(v)}."]
    if any(x is not None and x.concentradas > 0 for _l, _m, x in posicao.verificacoes):
        notas.append("Parede ou carga concentrada no piso: conferir com o fabricante a punção e a chave entre os painéis.")
    if posicao.secao.largura - posicao.largura > 1e-3:
        notas.append("Conferir com o fabricante os fios que ficam no painel cortado.")
    return [*notas, f"Verificado pela tabela: {pal.kgf(v.sobrecarga)} de {pal.kgf(v.limite)} kgf/m² no vão de {pc._numero(v.vao)} m "
                    f"({laje}, {100 * v.aproveitamento:.0f} %)."]
