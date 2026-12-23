"""CT.10 (D-2546): os estribos junto dos shafts da laje treliçada na planta de cisalhamento (D-2615). Sem Qt.

Os trechos têm de 6 a 40 cm e ficam uns ao lado dos outros em volta do shaft: na planta sai cada estribo no lugar dele, e as
informações ficam no detalhe ampliado de cada shaft, um documento em 1:25 com os blocos, os estribos e a chamada de cada trecho («3
N1 C/7»; com mais de uma linha de grampos na largura, «2x3 N1 C/7»), e o croqui de cada posição com o total dela. Os ferros da
relação são os do detalhe (`so_relacao`).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.detalhes_tipicos import Primitiva

ESCALA_DETALHE = 25                 # no máximo 1:25 (Eng. Rodrigo, 23/12/2026), como o reforço do shaft
MARGEM = 0.12                       # m de laje em volta dos estribos no detalhe
TITULO = "ESTRIBOS DO SHAFT"
TITULO_CROQUIS = "POSIÇÕES DOS ESTRIBOS"


def estribos_no_lugar(fe, cobrimento: float) -> list[tuple]:
    """[(a, b)] m: cada estribo da faixa, atravessado nela."""
    e, c = fe.estribo, fe.coords[0]
    sg = 1.0 if e.fim >= e.inicio else -1.0
    meia = max(fe.faixa / 2 - cobrimento, 0.01)
    us = [e.inicio + sg * (i + 0.5) * e.s for i in range(e.quantidade)]
    return [((u, c - meia), (u, c + meia)) if fe.direcao == "x" else ((c - meia, u), (c + meia, u)) for u in us]


def _das_lajes(processadas):
    return [(lp, fe) for lp in processadas for fe in getattr(lp, "estribos_do_shaft", ()) or () if fe.estribo.quantidade > 0]


def na_planta(processadas) -> list:
    """Os estribos desenhados no lugar deles, sem texto: as chamadas e os ferros são do detalhe de cada shaft."""
    return [dd.ObjetoDesenho(nivel=ld.N_FERRO, primitiva=Primitiva("Linha", [a, b])) for lp, fe in _das_lajes(processadas)
            for a, b in estribos_no_lugar(fe, lp.dimensionamento.parametros.cobrimento)]


def _do_shaft(fe, vazios) -> int:
    """O shaft mais perto do meio da faixa."""
    e, c = fe.estribo, fe.coords[0]
    u = (e.inicio + e.fim) / 2
    x, y = (u, c) if fe.direcao == "x" else (c, u)

    def longe(v):
        (x0, x1), (y0, y1) = ((min(q[k] for q in v), max(q[k] for q in v)) for k in (0, 1))
        return math.hypot(max(x0 - x, x - x1, 0.0), max(y0 - y, y - y1, 0.0))
    return min(range(len(vazios)), key=lambda i: longe(vazios[i]))


def _blocos(lp, janela) -> list:
    """Os contornos dos blocos da laje, cortados na `janela`."""
    from shapely.geometry import Polygon, box
    caixa, saida = box(*janela), []
    for c in getattr(lp, "cubetas", ()) or ():
        corte = Polygon([tuple(q) for q in c.contorno]).intersection(caixa)
        if corte.geom_type == "Polygon" and corte.area > 1e-6:
            saida.append([tuple(map(float, q)) for q in list(corte.exterior.coords)[:-1]])
    return saida


def _corta(a, b, caixa) -> bool:
    return ld._seg_no_retangulo(a, b, caixa)


def _por_chamadas(chamadas, linhas, fundo, objetos, alt: float, mm: float, janela) -> None:
    """Cada chamada no lugar livre mais perto do trecho dela: fora dos estribos, das outras chamadas e das linhas do
    `fundo` (blocos e shaft). Longe do trecho, ou perto
    de outro também, com linha de chamada até a ponta do estribo do meio. As com menos lugar em volta primeiro."""
    from estructo.desenho.fonte_romans import largura_do_texto
    postas: list = []
    guias: list = []
    folga = 0.7 * mm

    def candidatos(c, w, h):
        (x0, y0, x1, y1) = c["caixa"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for raio in [0.0, *(0.5 * i * mm for i in range(1, 60))]:
            r = raio + folga
            passo = max(1, int(raio / (2.0 * mm)))
            for j in range(-passo, passo + 1):
                f = j / passo
                yield (x1 + r, cy - h / 2 + f * r), raio
                yield (x0 - r - w, cy - h / 2 + f * r), raio
                yield (cx - w / 2 + f * (r + w / 2), y1 + r), raio
                yield (cx - w / 2 + f * (r + w / 2), y0 - r - h), raio

    def entre(a, b):                             # distância entre duas caixas
        return math.hypot(max(a[0] - b[2], b[0] - a[2], 0.0), max(a[1] - b[3], b[1] - a[3], 0.0))

    def livre(q, w, h):
        caixa = (q[0] - folga, q[1] - folga, q[0] + w + folga, q[1] + h + folga)
        return (not any(_corta(a, b, caixa) for a, b in linhas) and not any(_corta(a, b, caixa) for a, b in fundo)
                and not any(_corta(a, b, caixa) for a, b in guias)
                and not any(caixa[0] < p[2] and p[0] < caixa[2] and caixa[1] < p[3] and p[1] < caixa[3] for p in postas))
    for c in sorted(chamadas, key=lambda c: -sum(1 for o in chamadas if math.dist(o["meio"], c["meio"]) < 20 * mm)):
        w, h = largura_do_texto(c["texto"], alt) * mm, alt * mm
        escolhido = None
        for q, raio in candidatos(c, w, h):
            if not livre(q, w, h):
                continue
            guia = None
            caixa = (q[0], q[1], q[0] + w, q[1] + h)
            minha = entre(caixa, c["caixa"])
            if raio > 1.0 * mm or any(entre(caixa, o["caixa"]) < minha + 0.8 * mm for o in chamadas if o is not c):
                alvo = (min(max(c["meio"][0], caixa[0]), caixa[2]), min(max(c["meio"][1], caixa[1]), caixa[3]))
                guia = (c["meio"], alvo)
                if any(_corta(*guia, p) for p in postas):
                    continue
            escolhido = (q, guia)
            break
        if escolhido is None:
            escolhido = ((c["caixa"][2] + folga, c["meio"][1]), None)
        q, guia = escolhido
        postas.append((q[0], q[1], q[0] + w, q[1] + h))
        if guia is not None:
            guias.append(guia)
            objetos.append(dd.ObjetoDesenho(nivel=ld.N_NUMERO, primitiva=Primitiva("Linha", list(guia))))
        objetos.append(ld._texto(ld.N_FERRO, c["texto"], q, alt))
    janela[:] = [min([janela[0]] + [p[0] for p in postas]), min([janela[1]] + [p[1] for p in postas]),
                 max([janela[2]] + [p[2] for p in postas]), max([janela[3]] + [p[3] for p in postas])]


def documentos(pavimento, processadas) -> list:
    """Um documento por shaft com estribos, em 1:25: a laje em volta dele com os blocos, cada estribo no lugar e a chamada de cada
    trecho; embaixo, o croqui de cada posição com o total dela. As posições são numeradas em cada detalhe."""
    from estructo.desenho import ferro_desenho as fd
    mm = ESCALA_DETALHE / 1000.0
    alt = fd._altura("texto.corrente")
    nomes = {tuple(map(tuple, a.contorno)): a.nome for a in getattr(pavimento, "aberturas", ())}
    saida: list = []
    for lp in processadas:
        vazios = [v for v in getattr(lp, "vazios_laje", ()) or () if len(v) >= 3]
        grupos: dict = {}
        for _lp, fe in _das_lajes([lp]):
            if vazios:
                grupos.setdefault(_do_shaft(fe, vazios), []).append(fe)
        for i, faixas in sorted(grupos.items()):
            v = [tuple(q) for q in vazios[i]]
            linhas = [(fe, estribos_no_lugar(fe, lp.dimensionamento.parametros.cobrimento)) for fe in faixas]
            pts = [q for _fe, ls in linhas for s in ls for q in s] + v
            caixa = [f(q[k] for q in pts) + m for f, m in ((min, -MARGEM), (max, MARGEM)) for k in (0, 1)]
            objetos: list = []

            def poli(q, nivel, objetos=objetos):
                objetos.append(dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Polilinha" if len(q) > 2 else "Linha", list(q),
                                                                                 fechada=len(q) > 2)))
            for b in _blocos(lp, caixa):
                poli(b, ld.N_ENCHIMENTO)
            (vx0, vx1), (vy0, vy1) = ((min(q[k] for q in v), max(q[k] for q in v)) for k in (0, 1))
            poli(v, ld.N_FORMA)
            poli([(vx0, vy0), (vx1, vy1)], ld.N_FORMA)
            poli([(vx0, vy1), (vx1, vy0)], ld.N_FORMA)
            fundo = [(p, q) for o in objetos for p, q in zip(
                o.primitiva.pontos, [*o.primitiva.pontos[1:], *(o.primitiva.pontos[:1] if o.primitiva.fechada else ())])]
            marcas, totais, croquis, chamadas, ferros = {}, {}, {}, [], []
            for fe, ls in linhas:
                e = fe.estribo
                n = marcas.setdefault(ld._chave_estribo(e), len(marcas) + 1)
                totais[n], croquis[n] = totais.get(n, 0) + fe.quantidade, e
                for a, b in ls:
                    poli((a, b), ld.N_FERRO)
                p = [q for s in ls for q in s]
                meios = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in ls]
                chamadas.append({"texto": f"{f'{e.linhas}x' if e.linhas > 1 else ''}{e.quantidade} N{n} C/{e.s * 100:.0f}",
                                 "caixa": (min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)),
                                 "meio": meios[len(ls) // 2]})
                ferros.append(dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=Ferro(
                    pontos=[meios[0], meios[-1]], bitola=e.phi, aco="60A" if e.phi <= 5.0 else "50A", uso="estribo", marca=n,
                    faixa=[meios[0], meios[-1], e.s, e.quantidade], tipo="estribo", comprimento_cm=e.comprimento_cm, arcos=[],
                    grupos=fe.nervuras * e.linhas, forma_desenhada=False, esquematico=True, so_relacao=True)))
            _por_chamadas(chamadas, [s for _fe, ls in linhas for s in ls], fundo, objetos, alt, mm, caixa)
            nome = nomes.get(tuple(map(tuple, vazios[i])), "FURO")
            x, y = caixa[0], caixa[3] + ld.ESPACO_TITULO_MM * mm
            objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{ESCALA_DETALHE})", (x, y), ld.ESCALA_MM))
            objetos.append(ld._texto(ld.N_TITULO, f"{TITULO} {nome} ({lp.nome})", (x, y + 2.2 * ld.ESCALA_MM * mm), ld.TITULO_MM))
            ld.detalhes_dos_estribos(objetos, {n: (e, f"{totais[n]} N{n} ø {e.phi:.1f} C={e.comprimento_cm}", set())
                                               for n, e in croquis.items()},
                                     ESCALA_DETALHE, caixa[1] - ld.AFASTA_DETALHE_MM * mm, x, TITULO_CROQUIS, ESCALA_DETALHE)
            objetos += ferros
            doc = dd.DocumentoDesenho(
                tipo="armadura_laje", nome=f"{pavimento.nome} - Estribos do shaft {nome} ({lp.nome})", escala=ESCALA_DETALHE,
                niveis=[dd.NivelDesenho(n, t) for n, t in ld.NIVEIS] + [dd.NivelDesenho(ld.N_ENCHIMENTO, "Enchimentos")], objetos=objetos)
            doc.aplicacao = {"tipo": ld.TIPO, "formato": ld.FORMATO_LAJE, "escala": ESCALA_DETALHE, "face": ld.CISALHAMENTO,
                             "lajes": [lp.laje_id], "objetos": [o.id for o in objetos], "detalhe_shaft": nome,
                             "estribos": ld.resumo_dos_estribos([lp])}
            saida.append(doc)
    return saida
