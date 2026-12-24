"""CT.10 (D-2546, D-2547): os estribos junto dos shafts da laje treliçada na planta de cisalhamento (D-2615). Sem Qt.

Como o desenho de cisalhamento de lajes do TQS (ART####.DWG): tudo na planta, na escala dela. Cada trecho leva o hexágono com o número do
detalhe e «x3», a quantidade de estribos dele («2x3» com duas linhas na largura); embaixo da planta, cada detalhe com o estribo e
«17 N1 ø 5.0 C/18 C=45», o total do pavimento. Os trechos têm de 6 a 40 cm e ficam uns ao lado dos outros em volta do shaft: o símbolo vai
para o lugar livre mais perto, com linha de chamada. Os ferros da relação são os da planta (`so_relacao`).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.detalhes_tipicos import Primitiva

RAIO_LIVRE_MM = 14.0                # até esta distância o símbolo procura lugar sem linha de bloco por baixo
RAIO_MAX_MM = 22.0                  # além dela, a linha de chamada pode cruzar outra


def estribos_no_lugar(fe, cobrimento: float) -> list[tuple]:
    """[(a, b)] m: cada estribo da faixa, atravessado nela."""
    e, c = fe.estribo, fe.coords[0]
    sg = 1.0 if e.fim >= e.inicio else -1.0
    meia = max(fe.faixa / 2 - cobrimento, 0.01)
    us = [e.inicio + sg * (i + 0.5) * e.s for i in range(e.quantidade)]
    return [((u, c - meia), (u, c + meia)) if fe.direcao == "x" else ((c - meia, u), (c + meia, u)) for u in us]


def _das_lajes(processadas):
    return [(lp, fe) for lp in processadas for fe in getattr(lp, "estribos_do_shaft", ()) or () if fe.estribo.quantidade > 0]


def _corta(a, b, caixa) -> bool:
    return ld._seg_no_retangulo(a, b, caixa)


def _cruzam(a, b, c, d) -> bool:
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return lado(a, b, c) * lado(a, b, d) < 0 and lado(c, d, a) * lado(c, d, b) < 0


def _dentro(seg, caixa) -> bool:
    return all(caixa[0] - 1e-6 <= x <= caixa[2] + 1e-6 and caixa[1] - 1e-6 <= y <= caixa[3] + 1e-6 for x, y in seg)


def _simbolos(itens, linhas, fundo, vazios, objetos, alt: float, mm: float) -> list:
    """O hexágono e o «x3» de cada trecho no lugar livre mais perto dele: fora dos estribos, dos shafts, dos outros símbolos e,
    se houver perto, das linhas do `fundo` (os blocos). Devolve as caixas dos símbolos. Longe do trecho, ou perto de outro também, com linha de chamada até o meio dele. Os com menos lugar em
    volta primeiro."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    postas: list = [(min(q[0] for q in v), min(q[1] for q in v), max(q[0] for q in v), max(q[1] for q in v)) for v in vazios]
    n_vazios = len(postas)
    guias: list = []
    folga, r_h = 0.6 * mm, fd.raio_hexagono_mm() * mm
    alto = math.sqrt(3.0) * r_h

    def candidatos(c, w, h):
        (x0, y0, x1, y1) = c["caixa"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for raio in [0.0, *(0.5 * i * mm for i in range(1, 80))]:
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

    def livre(q, w, h, com_fundo, cruzando=False):
        caixa = (q[0] - folga, q[1] - folga, q[0] + w + folga, q[1] + h + folga)
        return (not any(_corta(a, b, caixa) for a, b in linhas) and (cruzando or not any(_corta(a, b, caixa) for a, b in guias))
                and not (com_fundo and any(_corta(a, b, caixa) for a, b in fundo))
                and not any(caixa[0] < p[2] and p[0] < caixa[2] and caixa[1] < p[3] and p[1] < caixa[3] for p in postas))

    def lugar(c, w, h, com_fundo, cruzando=False):
        for q, raio in candidatos(c, w, h):
            if raio > (RAIO_LIVRE_MM if com_fundo else RAIO_MAX_MM if not cruzando else math.inf) * mm:
                return None
            if not livre(q, w, h, com_fundo, cruzando):
                continue
            caixa = (q[0], q[1], q[0] + w, q[1] + h)
            minha = entre(caixa, c["caixa"])
            if raio <= 1.0 * mm and not any(entre(caixa, o["caixa"]) < minha + 0.8 * mm for o in itens if o is not c):
                return q, None
            centro = (q[0] + r_h, q[1] + alto / 2)
            dist = math.dist(centro, c["meio"])
            if dist <= r_h:
                continue
            guia = (c["meio"], tuple(o + (m - o) * r_h / dist for o, m in zip(centro, c["meio"])))
            texto = (q[0] + 2 * r_h, q[1], q[0] + w, q[1] + h)
            outros = [s for s in linhas if not _dentro(s, c["caixa"])]
            if not any(_corta(*guia, p) for p in (*postas[n_vazios:], texto)) and (
                    cruzando or not any(_cruzam(*guia, *g) for g in (*guias, *outros))):
                return q, guia
        return None
    for c in sorted(itens, key=lambda c: -sum(1 for o in itens if math.dist(o["meio"], c["meio"]) < 20 * mm)):
        w, h = 2 * r_h + folga + largura_do_texto(c["texto"], alt) * mm, alto
        q, guia = (lugar(c, w, h, True) or lugar(c, w, h, False) or lugar(c, w, h, False, True)
                   or ((c["caixa"][2] + folga, c["meio"][1]), None))
        postas.append((q[0], q[1], q[0] + w, q[1] + h))
        if guia is not None:
            guias.append(guia)
            objetos.append(dd.ObjetoDesenho(nivel=ld.N_NUMERO, primitiva=Primitiva("Linha", list(guia))))
        cx = q[0] + r_h
        objetos.append(dd.ObjetoDesenho(nivel=ld.N_NUMERO, primitiva=fd.simbolo_hexagono(cx, q[1] + h, mm)))
        n = str(c["numero"])
        y = q[1] + h / 2 - alt * mm / 2
        objetos.append(ld._texto(ld.N_NUMERO, n, (cx - largura_do_texto(n, alt) * mm / 2, y), alt))
        objetos.append(ld._texto(ld.N_NUMERO, c["texto"], (q[0] + 2 * r_h + folga, y), alt))
    return postas[n_vazios:]


def _juntar_no_vizinho(itens: list, novo: dict) -> None:
    """D-2549: os jogos iguais e alinhados de duas peças encostadas (a tira e a vigota ao lado) levam um símbolo só, com a soma das linhas."""
    k = 0 if novo["junta"] and novo["junta"][1] == "x" else 1
    for o in itens:
        if (novo["junta"] and all(o[c] == novo[c] for c in ("junta", "numero", "quantidade"))
                and max(abs(o["caixa"][i] - novo["caixa"][i]) for i in (k, k + 2)) < 0.005
                and max(o["peca"][0] - novo["peca"][1], novo["peca"][0] - o["peca"][1]) < 0.01):
            a, b = o["caixa"], novo["caixa"]
            o["linhas"] += novo["linhas"]
            o["caixa"] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
            o["peca"] = (min(o["peca"][0], novo["peca"][0]), max(o["peca"][1], novo["peca"][1]))
            return
    itens.append(novo)


def na_planta(processadas, escala: int, proxima: int = 0, croquis: dict | None = None,
              marcas: dict | None = None) -> tuple[list, int, list]:
    """(objetos, última marca, caixas dos símbolos): os blocos, os estribos no lugar, o símbolo de cada trecho e os ferros da relação. Os detalhes entram em `croquis`
    ({número: (estribo, descrição, onde)}, os de `laje_desenho.detalhes_dos_estribos`): um por forma, bitola e espaçamento, como no TQS."""
    from estructo.desenho import ferro_desenho as fd
    mm, alt = escala / 1000.0, fd._altura("texto.corrente")
    croquis = {} if croquis is None else croquis
    marcas = {} if marcas is None else marcas             # {forma: posição} dos estribos já desenhados no pavimento
    objetos, itens, linhas, numeros, totais = [], [], [], {}, {}
    caixas: list = []
    for lp, fe in _das_lajes(processadas):
        e = fe.estribo
        ls = estribos_no_lugar(fe, lp.dimensionamento.parametros.cobrimento)
        objetos += [dd.ObjetoDesenho(nivel=ld.N_FERRO, primitiva=Primitiva("Linha", [a, b])) for a, b in ls]
        linhas += ls
        forma = ld._chave_estribo(e)
        if forma not in marcas:
            proxima += 1
            marcas[forma] = proxima
        num = numeros.setdefault((forma, round(e.s, 3)), len(croquis) + 1)
        totais[num] = totais.get(num, 0) + fe.quantidade
        croquis[num] = (e, f"{totais[num]} N{marcas[forma]} ø {e.phi:.1f} C/{e.s * 100:.0f} C={e.comprimento_cm}", {ONDE})
        p = [q for s in ls for q in s]
        meios = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in ls]
        caixa = (min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p))
        _juntar_no_vizinho(itens, {"numero": num, "linhas": e.linhas, "quantidade": e.quantidade, "meio": meios[len(ls) // 2], "caixa": caixa,
                                   "junta": (lp.laje_id, fe.direcao) if e.simples else None,
                                   "peca": (fe.coords[0] - fe.faixa / 2, fe.coords[0] + fe.faixa / 2)})
        ao_longo = [meios[0], meios[-1]] if len(ls) > 1 else list(ls[0])        # um só: o próprio estribo (a faixa pede dois pontos)
        objetos.append(dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=Ferro(
            pontos=ao_longo, bitola=e.phi, aco="60A" if e.phi <= 5.0 else "50A", uso="estribo", marca=marcas[forma],
            faixa=[*ao_longo, e.s, e.quantidade], tipo="estribo", comprimento_cm=e.comprimento_cm, arcos=[],
            grupos=fe.nervuras * e.linhas, forma_desenhada=False, esquematico=True, so_relacao=True)))
    for c in itens:
        c["texto"] = f"{c['linhas'] if c['linhas'] > 1 else ''}x{c['quantidade']}"
    if itens:
        blocos = [[tuple(map(float, q)) for q in c.contorno] for lp in processadas
                  if getattr(lp, "trelicada", None) is not None for c in getattr(lp, "cubetas", ()) or ()]
        objetos[:0] = [dd.ObjetoDesenho(nivel=ld.N_ENCHIMENTO, primitiva=Primitiva("Polilinha", b, fechada=True)) for b in blocos]
        fundo = [(a, b) for q in blocos for a, b in zip(q, [*q[1:], q[0]])]
        vazios = [v for lp in processadas for v in getattr(lp, "vazios_laje", ()) or () if len(v) >= 3]
        caixas = _simbolos(itens, linhas, fundo, vazios, objetos, alt, mm)
    return objetos, proxima, caixas


ONDE = "shaft"                      # em `croquis`: os detalhes de junto dos shafts
