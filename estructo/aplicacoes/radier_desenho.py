"""SE.4b: pranchas do radier. Duas plantas no padrão das plantas de lajes (`laje_desenho`), a armadura inferior e a superior, com a malha e os
reforços de `fundacoes.radier_armacao`; o detalhe do reforço em volta de cada furo (D-2852), com as barras desenhadas fora da planta dele; o corte da borda com as camadas; e o detalhe de punção de cada pilar que pede armadura, o do CalcPunc
(`puncao_desenho`). Documentos «armadura_fundacao»: o radier vai com as fundações. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.ferros import aco_da_bitola
from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_armacao as rar
from estructo.lajes.painel import Apoio, Painel

TIPO = "radier"
TIPO_DOCUMENTO = "armadura_fundacao"
ROTULOS = {ra.INFERIOR: "Armadura inferior", ra.SUPERIOR: "Armadura superior"}
FOLHAS = {ra.INFERIOR: "radier_inferior", ra.SUPERIOR: "radier_superior"}      # `gerar_folhas.SUFIXOS_FOLHA`
ESCALA_CORTE = 25
ESCALA_FURO = 25                          # do detalhe do reforço dos furos, como o dos shafts das lajes
NIVEL_PILAR = 1                           # do detalhe de punção (`puncao_desenho.NIVEL_DA_CAMADA`)
TRACOS_DA_ESTACA = 20                     # do círculo tracejado
ESCALAS_PUNCAO, LADO_PUNCAO = (20, 25), 0.26      # m no papel: dois detalhes na altura da A1, e não um por folha


def _painel(r) -> Painel:
    xs, ys = [q[0] for q in r.contornos[0]], [q[1] for q in r.contornos[0]]
    return Painel(r.laje_id, r.nome, min(xs), min(ys), max(xs), max(ys), r.h, {z: Apoio(z, "", "", 0.0, r.cobrimento) for z in ("y0", "y1", "x0", "x1")})


def _marcas(ferros, marcas: dict) -> None:
    """Uma marca por barra igual: a mesma barra virada (dobra na outra ponta) não ganha outro número. `marcas` vale para as duas plantas do radier: o
    corte da borda cita as barras das duas."""
    for f in ferros:
        i = max(range(len(f.pontos) - 1), key=lambda k: math.dist(f.pontos[k], f.pontos[k + 1]))
        pontas = sorted((round(math.dist(*f.pontos[:2]), 2) if i else 0.0, round(math.dist(*f.pontos[-2:]), 2) if i < len(f.pontos) - 2 else 0.0))
        f.marca = marcas.setdefault((f.bitola, f.comprimento_cm, *pontas), len(marcas) + 1)


def _aplicacao(doc, pav, r, **dados) -> None:
    doc.tipo = TIPO_DOCUMENTO
    doc.pavimento_id = pav.id
    doc.aplicacao = {**(doc.aplicacao or {}), "tipo": TIPO, "laje_id": r.laje_id, "objetos": [o.id for o in doc.objetos], **dados}


def _no_lugar_da_media(f, faixa, k: int) -> None:
    """A planta de lajes afasta as barras umas das outras; a de comprimento variável volta à linha em que mede a média, dentro do concreto."""
    a, _b = _trecho(f)
    passo = faixa.eixo[0][k] - a[k]
    f.pontos = [tuple(c + passo * (i == k) for i, c in enumerate(q)) for q in f.pontos]


def _trecho(f) -> tuple:
    """O trecho reto da barra representativa: na barra com dobra nas duas pontas, o do meio, mesmo mais curto que as dobras."""
    return (tuple(f.pontos[1]), tuple(f.pontos[2])) if len(f.pontos) == 4 else ld._reta(f)


class _Encontros:
    """As linhas e as caixas dos textos de cada ferro da planta, para contar o que encosta em quê."""

    def __init__(self, objetos, escala: int):
        import numpy as np

        from estructo.desenho.fonte_romans import largura_do_texto
        self.mm, self.escala = escala / 1000.0, escala
        self.ferros = [o.ferro for o in objetos if o.ferro is not None and o.ferro.pontos]
        self.nomes = np.array([(*t.pontos[0], t.pontos[0][0] + largura_do_texto(t.texto, t.altura_texto) * self.mm, t.pontos[0][1] + t.altura_texto * self.mm)
                               for t in (o.anotacao for o in objetos) if t is not None and t.texto and not t.angulo], dtype=float).reshape(-1, 4)
        self.prontas = {id(f): self.geometria(f) for f in self.ferros}

    def geometria(self, f):
        import numpy as np
        segs, caixas = ld._geometria_desenhada(fd.representacao(f, self.escala, fd.FORMATO_LAJE), self.mm)
        return np.array([(*a, *b) for a, b in segs], dtype=float).reshape(-1, 4), np.array(caixas, dtype=float).reshape(-1, 4)

    def dos_outros(self, f):
        import numpy as np
        outros = [self.prontas[id(g)] for g in self.ferros if g is not f]
        return np.concatenate([g[0] for g in outros] + [np.zeros((0, 4))]), np.concatenate([g[1] for g in outros] + [self.nomes])

    @staticmethod
    def contar(f_segs, f_caixas, segs, caixas) -> int:
        import numpy as np
        return (int(ld._cortes_matriz(f_segs, caixas).sum()) + int(ld._cortes_matriz(np.concatenate([segs, f_segs]), f_caixas).sum())
                + int(ld._toques_matriz(f_caixas, caixas).sum()))


def _faixas_livres(objetos, escala: int, todas: bool = False) -> None:
    """As faixas da malha cruzam o radier inteiro: cada uma anda ao longo da barra dela até onde a linha e a cota menos encostam em textos e em
    barras paralelas; no empate, o mais perto de onde estava. `todas`: também as curtas, do radier com furos."""
    import numpy as np
    e = _Encontros(objetos, escala)
    for f in e.ferros:
        if not f.faixa or not todas and math.dist(f.faixa[0], f.faixa[1]) < 0.5 * max(math.dist(f.pontos[k], f.pontos[k + 1]) for k in range(len(f.pontos) - 1)):
            continue
        a, b = _trecho(f)
        k = 0 if abs(a[1] - b[1]) < abs(a[0] - b[0]) else 1
        segs, caixas = e.dos_outros(f)
        lo, hi = sorted((f.faixa[0][1 - k], f.faixa[1][1 - k]))
        juntas = segs[np.abs(segs[:, k] - segs[:, k + 2]) < 1e-6]
        juntas = juntas[(np.maximum(juntas[:, 1 - k], juntas[:, 3 - k]) > lo) & (np.minimum(juntas[:, 1 - k], juntas[:, 3 - k]) < hi)]
        u0, melhor = f.faixa[0][k], None
        for u in (u0, *(a[k] + fr * (b[k] - a[k]) for fr in np.arange(0.06, 0.95, 0.02))):
            q0, q1 = ld._faixa_cruzando_em(f, k, float(u))
            f.faixa = [q0, q1, *f.faixa[2:]]
            s_f, c_f = e.geometria(f)
            nota = (e.contar(s_f, c_f, segs, caixas) + 2 * int((np.abs(juntas[:, k] - u) < 1.5 * e.mm).sum()), abs(float(u) - u0))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, f.faixa, (s_f, c_f))
        f.faixa, e.prontas[id(f)] = melhor[1:]


def _barras_livres(objetos, escala: int, movem: list) -> None:
    """Radier com furos: cada barra de `movem` (inteira, de borda a borda ou até o furo) anda dentro da faixa dela até onde os textos e as linhas
    dela menos encostam nos outros; no empate, o mais perto de onde estava."""
    import numpy as np
    e = _Encontros(objetos, escala)
    for f in movem:
        a, b = _trecho(f)
        j = 1 if abs(a[1] - b[1]) < abs(a[0] - b[0]) else 0
        lo, hi = sorted((f.faixa[0][j], f.faixa[1][j]))
        if hi - lo < 0.05:
            continue
        segs, caixas = e.dos_outros(f)
        paralelas = segs[(np.abs(segs[:, j] - segs[:, j + 2]) < 1e-6) & (np.maximum(segs[:, 1 - j], segs[:, 3 - j]) > min(a[1 - j], b[1 - j]))
                         & (np.minimum(segs[:, 1 - j], segs[:, 3 - j]) < max(a[1 - j], b[1 - j]))]
        t0, pontos, melhor = a[j], f.pontos, None
        for t in (t0, *(lo + fr * (hi - lo) for fr in np.arange(0.0, 1.001, 0.05))):
            f.pontos = [tuple(c + (t - t0) * (i == j) for i, c in enumerate(q)) for q in pontos]
            s_f, c_f = e.geometria(f)
            nota = (e.contar(s_f, c_f, segs, caixas) + 2 * int((np.abs(paralelas[:, j] - t) < 1.5 * e.mm).sum()), abs(float(t) - t0))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, f.pontos, (s_f, c_f))
        f.pontos, e.prontas[id(f)] = melhor[1:]
        if melhor[0][0] and f.chamada_externa is None:
            _textos_ao_longo(e, f, segs, caixas)


def _textos_ao_longo(e: _Encontros, f, segs, caixas) -> None:
    """A chamada e o comprimento andam juntos ao longo da barra, de um lado ou do outro dela, até onde menos encostam; no empate, o mais perto
    do meio e do lado de sempre."""
    a, b = _trecho(f)
    melhor = None
    for lado in (0.0, 1.0, -1.0):
        for fr in (0.5, *(k / 20.0 for k in range(3, 18))):
            f.meio_chamada = f.meio_reta = [p + fr * (q - p) for p, q in zip(a, b, strict=True)]
            f.lado_chamada_laje = lado
            s_f, c_f = e.geometria(f)
            nota = (e.contar(s_f, c_f, segs, caixas), abs(fr - 0.5), abs(lado))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, f.meio_chamada, lado, (s_f, c_f))
    f.meio_chamada, f.lado_chamada_laje, e.prontas[id(f)] = melhor[1:]
    f.meio_reta = list(f.meio_chamada)


def _circulo_tracejado(x: float, y: float, diametro: float) -> list:
    passo = 2.0 * math.pi / TRACOS_DA_ESTACA
    return [Primitiva("Arco", [(x, y)], raio=diametro / 2.0, inicio=k * passo, varredura=0.6 * passo) for k in range(TRACOS_DA_ESTACA)]


def _estaca_no_detalhe(doc, diametro: float) -> None:
    """SE.5b: no detalhe de punção, a estaca como ela é, no lugar do quadrado de mesmo perímetro da conta."""
    quadrado = [o for o in doc.objetos if o.nivel == NIVEL_PILAR and o.primitiva is not None]
    doc.objetos = [o for o in doc.objetos if not any(o is q for q in quadrado)]
    doc.objetos += [dd.ObjetoDesenho(NIVEL_PILAR, primitiva=p) for p in _circulo_tracejado(0.0, 0.0, diametro)]


def _estacas(r, escala: int) -> list:
    """SE.5b: as estacas na planta de armação, o círculo tracejado sob o radier e o nome ao lado."""
    mm, saida = escala / 1000.0, []
    for e in r.estacas:
        m = e.mola
        saida += [dd.ObjetoDesenho(nivel=ld.N_FORMA, primitiva=ld._de_viga_ou_pilar(p)) for p in _circulo_tracejado(m.x, m.y, m.diametro)]
        a = 0.36 * m.diametro
        saida.append(ld._texto(ld.N_ROTULO, e.nome, (m.x + a + 0.8 * mm, m.y - a - 2.8 * mm), 2.0))
    return saida


def nomes_dos_furos(pav, r) -> dict:
    """{(x0, y0, x1, y1) do furo ou do conjunto: nome}: o do shaft, ou F1, F2..., da esquerda para a direita."""
    from estructo.fundacoes.radier_furos import caixa
    shafts = {tuple(round(v, 3) for v in caixa(a.contorno)): a.nome for a in pav.aberturas if len(a.contorno) > 2}
    furos = sorted({z.furo for z in r.reforcos_furos})
    livres = (n for n in (f"F{k}" for k in range(1, 10 ** 6)) if n not in shafts.values())
    return {f: shafts.get(tuple(round(v, 3) for v in f)) or next(livres) for f in furos}


def _nomes_nos_furos(objetos, pav, r, escala: int) -> list:
    """O nome de cada furo reforçado, dentro dele (acima ou abaixo do cruzamento das diagonais) ou junto de um canto, onde menos encosta no que já está
    desenhado. As barras estão no detalhe."""
    import numpy as np

    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.fundacoes.radier_furos import caixa
    alt = 2.0
    e, saida = _Encontros(objetos, escala), []
    segs, caixas = e.dos_outros(None)
    contornos = {z.furo: z.contornos for z in r.reforcos_furos}
    for furo, nome in nomes_dos_furos(pav, r).items():
        largura, altura, folga = largura_do_texto(nome, alt) * e.mm, alt * e.mm, 0.8 * e.mm
        for x0, y0, x1, y1 in map(caixa, contornos[furo]):
            cx, cy = (x0 + x1) / 2.0 - largura / 2.0, (y0 + y1) / 2.0
            lugares = [(cx, cy + 2.0 * e.mm), (cx, cy - 2.0 * e.mm - altura),
                       *((x, y) for y in (y1 + folga, y0 - folga - altura) for x in (x0 - folga - largura, x1 + folga))]

            def nota(q, larg=largura, alto=altura):
                c = np.array([(q[0], q[1], q[0] + larg, q[1] + alto)])
                return int(ld._cortes_matriz(segs, c).sum()) + 2 * int(ld._toques_matriz(c, caixas).sum())
            saida.append(ld._texto(ld.N_ROTULO, nome, min(lugares, key=nota), alt))
    return saida


def _chamada_do_toco(f, contorno, escala: int) -> None:
    """A barra entre o furo e a borda mais curta que a chamada dela: o texto vai para fora do radier, com linha de
    chamada."""
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = escala / 1000.0
    a, b = _trecho(f)
    k = 0 if abs(a[1] - b[1]) < abs(a[0] - b[0]) else 1
    lo, hi = sorted((a[k], b[k]))
    b0, b1 = min(q[k] for q in contorno), max(q[k] for q in contorno)
    alt = fd._altura("texto.corrente")
    if hi - lo > largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), alt) * mm or min(lo - b0, b1 - hi) > 0.10:
        return
    # paralelo à borda, além das medidas das dobras, com a ponta na linha da barra: não avança sobre o desenho vizinho
    perto = lo - b0 < b1 - hi
    if k == 0:
        f.chamada_externa = [b0 - 6.0 * mm if perto else b1 + (6.0 + alt) * mm, a[1] - 0.5 * mm]
    else:
        f.chamada_externa = [a[0] - 0.5 * mm, b0 - (6.0 + alt) * mm if perto else b1 + 6.0 * mm]
    f.alinhamento_chamada_externa, f.angulo_chamada_externa = 1.0, math.pi / 2.0 if k == 0 else 0.0


def _do_furo(r, furo, face: str) -> dict:
    """{(direção, lado): [(posição, faixa)]} do reforço de um furo numa face."""
    saida: dict = {}
    for p in r.posicoes:
        for f in p.faixas if p.papel == rar.REFORCO_DO_FURO and p.face == face else ():
            if f.reforco.furo == furo:
                saida.setdefault((p.direcao, f.reforco.lado), []).append((p, f))
    return saida


def _barra_fora(f, posicao, faixa, grupos: int, t: float, lado: float) -> Ferro:
    """A barra do reforço desenhada fora da planta, na linha `t` e na projeção dela, com os ganchos rebatidos para fora e as medidas."""
    k = 0 if posicao.direcao == "x" else 1
    a, b = sorted((faixa.eixo[0][k], faixa.eixo[-1][k]))
    g0, reta, g1 = posicao.trechos

    def pt(u, v):
        return (u, v) if k == 0 else (v, u)
    pts = [*([pt(a, t + lado * g0 / 100.0)] if g0 else []), pt(a, t), pt(b, t), *([pt(b, t + lado * g1 / 100.0)] if g1 else [])]
    alt = fd._altura("texto.corrente")
    # abaixo da barra em x e à direita da barra em y; do outro lado o sinal troca. Com gancho, a chamada fica do lado oposto a ele
    fora = (lado < 0) == (k == 0)
    if g0 or g1:
        fora = not fora
    ferro = Ferro(pontos=pts, bitola=posicao.bitola, aco=aco_da_bitola(posicao.bitola, "50A"), quantidade=faixa.quantidade * grupos, grupos=grupos,
                  comprimento_cm=posicao.comprimento_cm, espacamento_chamada=posicao.espacamento, arcos=[], chamada_trecho=1 if g0 else 0,
                  chamada_abaixo_mm=fd.AFASTAMENTO_TEXTO_MM + alt if fora else -fd.AFASTAMENTO_TEXTO_MM)
    if g0 or g1:
        ang = 0.0 if k == 0 else math.pi / 2.0
        f.texto(sd.N_COTA, str(reta), pt((a + b) / 2.0, t + lado * 1.2 * f.t), angulo=ang)
        for g, u, s in ((g0, a, -1.0), (g1, b, 1.0)):
            if g:
                f.texto(sd.N_COTA, str(g), pt(u + s * 1.2 * f.t, t + lado * g / 200.0), angulo=math.pi / 2.0 - ang)
    return ferro


def detalhe_do_furo(pav, r, furo, face: str, nome: str, escala: int = ESCALA_FURO) -> dd.DocumentoDesenho | None:
    """O reforço em volta do `furo` numa face: a planta com todas as barras dos dois lados e, fora dela, cada barra com a chamada e as medidas.
    Os lados iguais dividem uma barra («2x3 N5»)."""
    from shapely.geometry import LinearRing, box
    from shapely.ops import unary_union

    from estructo.fundacoes.radier_furos import caixa
    from estructo.lajes.furos import posicoes_na_faixa
    lados = _do_furo(r, furo, face)
    if not lados:
        return None
    f = sd._Folha(escala)
    t = f.t
    pts = [q for itens in lados.values() for _p, fx in itens for q in (*fx.eixo, fx.inicio, fx.fim)]
    x0, y0, x1, y1 = (g(q[i] for q in (*pts, furo[:2], furo[2:])) for g, i in ((min, 0), (min, 1), (max, 0), (max, 1)))
    # o que há de concreto na janela: a borda do radier e os furos
    linhas = unary_union([LinearRing(c) for c in r.contornos]).intersection(box(x0 - t, y0 - t, x1 + t, y1 + t))
    for g in getattr(linhas, "geoms", [linhas]):
        if not g.is_empty:
            f.prim(sd.N_FORMA, "Polilinha", list(g.coords))
    contornos = next(z.contornos for z in r.reforcos_furos if z.furo == furo)
    for a0, b0, a1, b1 in map(caixa, contornos):
        poli = min(contornos, key=lambda c: math.dist(caixa(c)[:2], (a0, b0)))
        k = 1.0 if len(poli) == 4 else math.sqrt(0.5)          # no furo redondo, as diagonais até a borda dele
        cx, cy, dx, dy = (a0 + a1) / 2.0, (b0 + b1) / 2.0, k * (a1 - a0) / 2.0, k * (b1 - b0) / 2.0
        f.prim(sd.N_FORMA, "Linha", [(cx - dx, cy - dy), (cx + dx, cy + dy)])
        f.prim(sd.N_FORMA, "Linha", [(cx - dx, cy + dy), (cx + dx, cy - dy)])
    for (d, _lado), itens in lados.items():
        k = 0 if d == "x" else 1
        for _p, fx in itens:
            for v in posicoes_na_faixa(fx):
                f.prim(sd.N_BARRA, "Linha", [(q[0], v) if k == 0 else (v, q[1]) for q in (fx.eixo[0], fx.eixo[-1])])
    beira = {("x", -1.0): y0, ("x", 1.0): y1, ("y", -1.0): x0, ("y", 1.0): x1}
    ferros = []
    for d in ("x", "y"):
        def forma(lado, d=d):
            return [(p.bitola, p.trechos, p.espacamento, fx.quantidade) for p, fx in lados.get((d, lado), ())]
        # os iguais embaixo (barras em x) e à direita (em y); as cotas do furo ficam em cima e à esquerda
        iguais = forma(-1.0) == forma(1.0)
        principal = -1.0 if d == "x" else 1.0
        for lado in ((principal,) if iguais else (-1.0, 1.0)):
            for n, (p, fx) in enumerate(lados.get((d, lado), ())):
                onde = beira[(d, lado)] + lado * (3.0 + 5.0 * n) * t
                ferros.append(_barra_fora(f, p, fx, 2 if iguais else 1, onde, lado))
                f.objetos.append(dd.ObjetoDesenho(nivel=sd.N_FERRO, ferro=ferros[-1]))
    ocupada = f.caixa()
    f.cota((furo[0], furo[3]), (furo[2], furo[3]), (0.0, 1.0), max(ocupada[3], y1) - furo[3] + 2.5 * t, furo[2] - furo[0])
    f.cota((furo[0], furo[1]), (furo[0], furo[3]), (-1.0, 0.0), furo[0] - min(ocupada[0], x0) + 2.5 * t, furo[3] - furo[1])
    cx = f.caixa()
    base = cx[3] + 3.0 * t
    f.texto(sd.N_CORTE, f"(ESCALA 1:{escala})", (cx[0], base), alinhar="esquerda", altura_mm=ld.ESCALA_MM)
    f.texto(sd.N_TITULO, f"RADIER {r.nome} - Reforço {'dos Furos' if ',' in nome else 'do Furo'} {nome} ({'Inferior' if face == ra.INFERIOR else 'Superior'})",
            (cx[0], base + 2.2 * ld.ESCALA_MM * f.mm), alinhar="esquerda", altura_mm=ld.TITULO_MM)
    doc = dd.DocumentoDesenho(tipo=TIPO_DOCUMENTO, nome=f"Radier {r.nome} - Furo {nome} ({'inf.' if face == ra.INFERIOR else 'sup.'})", escala=escala,
                              niveis=[dd.NivelDesenho(n, z) for n, z in sd.NIVEIS], objetos=list(f.objetos))
    _aplicacao(doc, pav, r, formato=fd.FORMATO_ESCRITORIO, escala=escala, face_do_furo=face, furos=nome.split(", "))
    return doc


def _detalhes_dos_furos(pav, r, face: str, marcas: dict) -> list:
    """Um detalhe por tipo de furo: os de mesmas medidas e mesmas barras saem juntos, com o multiplicador."""
    grupos: dict = {}
    for furo, nome in nomes_dos_furos(pav, r).items():
        barras = sorted((k, p.bitola, p.trechos, p.espacamento, fx.quantidade, round(fx.eixo[0][0] - furo[0], 2), round(fx.eixo[0][1] - furo[1], 2))
                        for k, itens in _do_furo(r, furo, face).items() for p, fx in itens)
        contornos = next(z.contornos for z in r.reforcos_furos if z.furo == furo)
        forma = [[(round(x - furo[0], 2), round(y - furo[1], 2)) for x, y in sorted(c)] for c in contornos]
        grupos.setdefault(repr((forma, barras)), []).append((furo, nome))
    docs = []
    for grupo in grupos.values():
        doc = detalhe_do_furo(pav, r, grupo[0][0], face, ", ".join(n for _f, n in grupo))
        if doc is not None:
            _marcas([o.ferro for o in doc.objetos if o.ferro is not None], marcas)
            doc.multiplicador = len(grupo)
            docs.append(doc)
    return docs


def planta(edificio, pav, r, face: str, escala: int = ld.E, marcas: dict | None = None) -> dd.DocumentoDesenho:
    """A planta de armação da `face` do radier `r` (`fundacoes.radier.Radier`)."""
    posicoes = [p for p in r.posicoes if p.face == face and p.papel != rar.REFORCO_DO_FURO]        # estas, no detalhe do furo
    lp = SimpleNamespace(laje_id=r.laje_id, nome=r.nome, painel=_painel(r),
                         armacao=SimpleNamespace(posicoes=posicoes, da_face=lambda f: posicoes if f == face else []))
    doc = ld.documento(edificio, pav, [lp], face, escala, True, ld.janela_das_lajes(pav))
    faixas = [(p, f) for p in posicoes for f in p.faixas]
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    _marcas(ferros, {} if marcas is None else marcas)
    malhas: dict = {"x": [], "y": []}
    for (p, faixa), f in zip(faixas, ferros, strict=True):
        if getattr(faixa, "variavel", False):
            f.comprimento_variavel = True
            if p.trechos[0] and p.trechos[2]:              # a emendada fica onde a planta a afastou das vizinhas
                _no_lugar_da_media(f, faixa, 1 if p.direcao == "x" else 0)
        if p.papel == rar.MALHA and f.marca not in malhas[p.direcao]:
            malhas[p.direcao].append(f.marca)
    doc.objetos += _estacas(r, doc.escala)
    if r.reforcos_furos:
        inteiras = [f for (p, fx), f in zip(faixas, ferros, strict=True)
                    if p.papel == rar.MALHA and p.trechos[0] and p.trechos[2] and not getattr(fx, "variavel", False)]
        for f in inteiras:
            _chamada_do_toco(f, r.contornos[0], doc.escala)
        for _volta in range(2):
            _barras_livres(doc.objetos, doc.escala, inteiras)
            _faixas_livres(doc.objetos, doc.escala, True)
            for f in inteiras:
                _chamada_do_toco(f, r.contornos[0], doc.escala)
        doc.objetos += _nomes_nos_furos(doc.objetos, pav, r, doc.escala)
    else:
        _faixas_livres(doc.objetos, doc.escala)
    doc.nome = f"{pav.nome} - Radier {r.nome} - {ROTULOS[face]}"
    for o in doc.objetos:
        if o.nivel == ld.N_TITULO:
            o.anotacao.texto = f"RADIER {r.nome} - {ROTULOS[face].title()}"
    doc.aplicacao = {}
    _aplicacao(doc, pav, r, formato=ld.FORMATO_LAJE, escala=escala, face=face, malhas=malhas)
    return doc


def _seguidas(marcas) -> str:
    """«N1, N2, N5 a N9»: três ou mais marcas seguidas viram um intervalo."""
    partes: list = []
    for n in sorted(marcas):
        if partes and partes[-1][1] == n - 1:
            partes[-1][1] = n
        else:
            partes.append([n, n])
    return ", ".join(f"N{a} a N{b}" if b - a > 1 else ", ".join(f"N{n}" for n in range(a, b + 1)) for a, b in partes)


def _camada(r, face: str, direcao: str, marcas) -> str:
    m = r.malha(face, direcao)
    return f"{_seguidas(marcas)}  ø {m.bitola:g} C/{round(m.espacamento * 100, 1):g} (em {direcao})" + (
        f", emenda {m.emenda}" if m.emenda else "")


def corte(pav, r, malhas: dict, escala: int = ESCALA_CORTE) -> dd.DocumentoDesenho:
    """O corte típico da borda, paralelo a x: as duas malhas nas camadas do cálculo (x por fora) e as dobras que fecham a borda. As barras são
    primitivas: a relação de aço sai das plantas. `malhas`: face → direção → marcas."""
    f = sd._Folha(escala)
    t, h, c = f.t, r.h, r.cobrimento
    comp = max(1.2, 2.0 * h)
    zig = 0.8 * t
    f.prim(sd.N_SECAO, "Polilinha", [(comp, h), (0.0, h), (0.0, 0.0), (comp, 0.0)])
    f.prim(sd.N_COTA, "Polilinha", [(comp, h + t), (comp, h / 2 + zig), (comp - zig, h / 2 + zig / 2), (comp + zig, h / 2 - zig / 2),
                                   (comp, h / 2 - zig), (comp, -sd.MAGRO_PADRAO - t)])
    lm = sd.MAGRO_PADRAO
    f.prim(sd.N_MAGRO, "Polilinha", [(comp, -lm), (-lm, -lm), (-lm, 0.0), (0.0, 0.0)])
    x = -2 * lm
    while x < comp:
        a, b = max(-lm, x), min(comp, x + lm)
        if b > a:
            f.prim(sd.N_MAGRO, "Linha", [(a, -lm + a - x), (b, -lm + b - x)])
        x += 1.2 * lm
    dobra = rar.dobra_da_borda(h, c) / 100.0
    for face, sinal in ((ra.INFERIOR, 1.0), (ra.SUPERIOR, -1.0)):
        fx, fy = (r.malha(face, d).bitola / 1000.0 for d in ("x", "y"))
        borda = c if sinal > 0 else h - c
        zx = borda + sinal * fx / 2.0
        # as duas dobras lado a lado: a de cima por dentro da de baixo
        u = c + fx / 2.0 + (0.0 if sinal > 0 else r.malha(ra.INFERIOR, "x").bitola / 1000.0)
        f.prim(sd.N_BARRA, "Polilinha", [(u, borda + sinal * dobra), (u, zx), (comp - 0.3 * t, zx)])
        zy, passo = borda + sinal * (fx + fy / 2.0), r.malha(face, "y").espacamento
        y0 = c + 0.001 * (r.malha(ra.INFERIOR, "x").bitola + r.malha(ra.SUPERIOR, "x").bitola) + fy / 2.0
        for k in range(int((comp - 0.5 * t - y0) / passo) + 1):
            f.prim(sd.N_BARRA_CORTE, "Círculo", [(y0 + k * passo, zy)], raio=fy / 2.0)
        # chamadas à direita da linha de interrupção, uma linha por camada, a de fora por fora
        for k, d in enumerate(("x", "y")):
            zt = zx + sinal * k * 1.8 * t
            f.prim(sd.N_COTA, "Polilinha", [(comp - 1.2 * t, zx if d == "x" else zy), (comp + 1.2 * t, zt), (comp + 1.8 * t, zt)])
            f.texto(sd.N_CORTE, _camada(r, face, d, malhas[face][d]), (comp + 2.2 * t, zt), alinhar="esquerda")
    f.cota((0.0, 0.0), (0.0, h), (-1.0, 0.0), 3.5 * t, h)
    f.cota((c, h - c - dobra), (c, h - c), (1.0, 0.0), 3.0 * t, dobra)
    f.texto(sd.N_CORTE, f"Cobrimento {sd.texto_cm(c)} cm", (0.0, -lm - 2.0 * t), alinhar="esquerda")
    f.texto(sd.N_CORTE, "Concreto magro 5 cm", (0.0, -lm - 3.8 * t), alinhar="esquerda")
    base = h + 3.5 * t
    f.texto(sd.N_CORTE, f"(ESCALA 1:{escala})", (0.0, base), alinhar="esquerda", altura_mm=ld.ESCALA_MM)
    titulo = f"RADIER {r.nome} - Corte da Borda"
    f.texto(sd.N_TITULO, titulo, (0.0, base + 2.2 * ld.ESCALA_MM * f.mm), alinhar="esquerda", altura_mm=ld.TITULO_MM)
    doc = dd.DocumentoDesenho(tipo=TIPO_DOCUMENTO, nome=f"{pav.nome} - Radier {r.nome} - Corte da borda", escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in sd.NIVEIS], objetos=list(f.objetos))
    _aplicacao(doc, pav, r, formato=sd.FORMATO, escala=escala, corte=True)
    return doc


def _puncoes(r) -> list:
    return [*r.puncao, *(e.puncao for e in r.estacas if e.puncao is not None)]


def _pilares_iguais(r) -> list[list]:
    """Os pilares e as estacas com armadura de punção, juntos os do mesmo detalhe (a pior solicitação não muda o desenho). O que não atende
    fica sozinho: sai sem armadura, com a tarja «IMPOSSÍVEL DIMENSIONAR»."""
    from estructo.aplicacoes import puncao_desenho as pd
    grupos: dict = {}
    diametros = {e.mola.id: e.mola.diametro for e in r.estacas}
    for p in _puncoes(r):
        if not p.ok:
            grupos[id(p)] = [p]
        elif p.detalhamento is not None:
            grupos.setdefault(repr((pd.dados(p), round(p.angulo or 0.0, 4), diametros.get(p.pilar_id))), []).append(p)
    return list(grupos.values())


def _escala_da_puncao(proc, escala: int) -> int:
    """Uma escala só para os detalhes de punção dos radiers (pedido de 22/11/2026): a do critério, ou a primeira menor em que nenhum toma a folha
    inteira (no radier alto as linhas de estribos vão longe)."""
    from estructo.aplicacoes import puncao_desenho as pd
    armados = [p for r in proc.radiers.values() for p in _puncoes(r) if p.ok and p.detalhamento is not None]

    def cabe(p, e: int) -> bool:
        x0, y0, x1, y1 = dd.caixa(pd.documento(p, e, p.nome))
        return max(x1 - x0, y1 - y0) / e <= LADO_PUNCAO
    return next((e for e in (escala, *(x for x in ESCALAS_PUNCAO if x > escala)) if all(cabe(p, e) for p in armados)), ESCALAS_PUNCAO[-1])


def documentos(projeto, edificio, proc) -> tuple[list, list[str]]:
    """Os desenhos dos radiers de `proc` (`radier.ProcessamentoRadiers`), marcados para as folhas da armadura inferior e da superior."""
    from estructo import criterios as cr
    from estructo.aplicacoes import puncao_desenho as pd
    from estructo.desenho.montagem import chave_natural
    pavs = {p.id: p for p in edificio.pavimentos}
    crit = getattr(projeto, "criterios", ()) or ()
    escala_puncao = int(str(cr.valor_efetivo("puncao_escala", crit, edificio.norma, edificio=edificio.id).valor).split(":")[1])
    escala_puncao = _escala_da_puncao(proc, escala_puncao)
    docs, avisos = [], [f"{nome}: radier não detalhado ({erro})" for nome, _pav, erro in proc.erros.values()]
    for r in sorted(proc.radiers.values(), key=lambda z: chave_natural(z.nome)):
        pav = pavs[r.pavimento_id]
        escala = int(str(cr.valor_efetivo("lajes_escala_planta", crit, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor).split(":")[1])
        plantas, marcas = _que_cabem(edificio, pav, r, escala)
        if plantas[0].escala != escala:
            avisos.append(f"{r.nome}: plantas do radier em 1:{plantas[0].escala} (em 1:{escala} não cabem na folha)")
        dos_furos = {face: _detalhes_dos_furos(pav, r, face, marcas) for face in ra.FACES}
        inferiores = [plantas[0], *dos_furos[ra.INFERIOR], corte(pav, r, {d.aplicacao["face"]: d.aplicacao["malhas"] for d in plantas})]
        for grupo in _pilares_iguais(r):
            nomes = ", ".join(p.nome for p in grupo)
            desenhar = pd.documento if grupo[0].ok else pd.documento_recusado
            doc = desenhar(replace(grupo[0], nome=nomes), escala_puncao, f"{r.nome} - Punção {nomes}")
            estaca = next((e.mola for e in r.estacas if e.mola.id == grupo[0].pilar_id), None)
            if estaca is not None:
                _estaca_no_detalhe(doc, estaca.diametro)
            _aplicacao(doc, pav, r, pilares=[p.pilar_id for p in grupo])
            if len(grupo) > 1:
                doc.multiplicador = len(grupo)
            inferiores.append(doc)
        for k, d in enumerate(inferiores):
            td.marcar_folha(d, FOLHAS[ra.INFERIOR], k)
        superiores = [plantas[1], *dos_furos[ra.SUPERIOR]]
        for k, d in enumerate(superiores):
            td.marcar_folha(d, FOLHAS[ra.SUPERIOR], k)
        docs += [*inferiores, *superiores]
        avisos += [f"{r.nome}: {a}" for a in r.avisos]
    return docs, avisos


def _que_cabem(edificio, pav, r, escala: int) -> tuple[list, dict]:
    """(plantas, marcas): as duas na menor escala pedida em que cabem na folha, como as das lajes (D-1478)."""
    for n in (escala, *(x for x in ld.ESCALAS_PLANTA_LAJES if x > escala)):
        marcas: dict = {}
        plantas = [planta(edificio, pav, r, face, n, marcas) for face in ra.FACES]
        if all(ld._cabe_na_folha(d) for d in plantas):
            return plantas, marcas
    marcas = {}
    return [planta(edificio, pav, r, face, escala, marcas) for face in ra.FACES], marcas


__all__ = ["FOLHAS", "ROTULOS", "TIPO", "corte", "detalhe_do_furo", "documentos", "nomes_dos_furos", "planta"]
