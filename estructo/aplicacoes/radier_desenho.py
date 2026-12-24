"""SE.4b: pranchas do radier. Duas plantas no padrão das plantas de lajes (`laje_desenho`), a armadura inferior e a superior, com a malha e os
reforços de `fundacoes.radier_armacao`; o corte da borda com as camadas; e o detalhe de punção de cada pilar que pede armadura, o do CalcPunc
(`puncao_desenho`). Documentos «armadura_fundacao»: o radier vai com as fundações. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_armacao as rar
from estructo.lajes.painel import Apoio, Painel

TIPO = "radier"
TIPO_DOCUMENTO = "armadura_fundacao"
ROTULOS = {ra.INFERIOR: "Armadura inferior", ra.SUPERIOR: "Armadura superior"}
FOLHAS = {ra.INFERIOR: "radier_inferior", ra.SUPERIOR: "radier_superior"}      # `gerar_folhas.SUFIXOS_FOLHA`
ESCALA_CORTE = 25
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
    a, _b = ld._reta(f)
    passo = faixa.eixo[0][k] - a[k]
    f.pontos = [tuple(c + passo * (i == k) for i, c in enumerate(q)) for q in f.pontos]


def _faixas_livres(objetos, escala: int) -> None:
    """As faixas da malha cruzam o radier inteiro: cada uma anda ao longo da barra dela até onde a linha e a cota menos encostam em textos e em
    barras paralelas; no empate, o mais perto de onde estava."""
    import numpy as np

    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = escala / 1000.0
    ferros = [o.ferro for o in objetos if o.ferro is not None and o.ferro.pontos]
    nomes = np.array([(*t.pontos[0], t.pontos[0][0] + largura_do_texto(t.texto, t.altura_texto) * mm, t.pontos[0][1] + t.altura_texto * mm)
                      for t in (o.anotacao for o in objetos) if t is not None and t.texto and not t.angulo], dtype=float).reshape(-1, 4)

    def geometria(f):
        segs, caixas = ld._geometria_desenhada(fd.representacao(f, escala, fd.FORMATO_LAJE), mm)
        return np.array([(*a, *b) for a, b in segs], dtype=float).reshape(-1, 4), np.array(caixas, dtype=float).reshape(-1, 4)

    prontas = {id(f): geometria(f) for f in ferros}
    for f in ferros:
        if not f.faixa or math.dist(f.faixa[0], f.faixa[1]) < 0.5 * max(math.dist(f.pontos[k], f.pontos[k + 1]) for k in range(len(f.pontos) - 1)):
            continue
        a, b = ld._reta(f)
        k = 0 if abs(a[1] - b[1]) < abs(a[0] - b[0]) else 1
        outros = [prontas[id(g)] for g in ferros if g is not f]
        segs = np.concatenate([g[0] for g in outros] + [np.zeros((0, 4))])
        caixas = np.concatenate([g[1] for g in outros] + [nomes])
        lo, hi = sorted((f.faixa[0][1 - k], f.faixa[1][1 - k]))
        juntas = segs[np.abs(segs[:, k] - segs[:, k + 2]) < 1e-6]
        juntas = juntas[(np.maximum(juntas[:, 1 - k], juntas[:, 3 - k]) > lo) & (np.minimum(juntas[:, 1 - k], juntas[:, 3 - k]) < hi)]
        u0, melhor = f.faixa[0][k], None
        for u in (u0, *(a[k] + fr * (b[k] - a[k]) for fr in np.arange(0.06, 0.95, 0.02))):
            q0, q1 = ld._faixa_cruzando_em(f, k, float(u))
            f.faixa = [q0, q1, *f.faixa[2:]]
            s_f, c_f = geometria(f)
            nota = (int(ld._cortes_matriz(s_f, caixas).sum()) + int(ld._cortes_matriz(np.concatenate([segs, s_f]), c_f).sum())
                    + int(ld._toques_matriz(c_f, caixas).sum()) + 2 * int((np.abs(juntas[:, k] - u) < 1.5 * mm).sum()), abs(float(u) - u0))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, f.faixa, (s_f, c_f))
        f.faixa, prontas[id(f)] = melhor[1:]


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


def planta(edificio, pav, r, face: str, escala: int = ld.E, marcas: dict | None = None) -> dd.DocumentoDesenho:
    """A planta de armação da `face` do radier `r` (`fundacoes.radier.Radier`)."""
    posicoes = [p for p in r.posicoes if p.face == face]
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
    _faixas_livres(doc.objetos, doc.escala)
    doc.nome = f"{pav.nome} - Radier {r.nome} - {ROTULOS[face]}"
    for o in doc.objetos:
        if o.nivel == ld.N_TITULO:
            o.anotacao.texto = f"RADIER {r.nome} - {ROTULOS[face].title()}"
    doc.aplicacao = {}
    _aplicacao(doc, pav, r, formato=ld.FORMATO_LAJE, escala=escala, face=face, malhas=malhas)
    return doc


def _camada(r, face: str, direcao: str, marcas) -> str:
    m = r.malha(face, direcao)
    return f"{', '.join(f'N{n}' for n in sorted(marcas))}  ø {m.bitola:g} C/{round(m.espacamento * 100, 1):g} (em {direcao})" + (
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
        plantas = _que_cabem(edificio, pav, r, escala)
        if plantas[0].escala != escala:
            avisos.append(f"{r.nome}: plantas do radier em 1:{plantas[0].escala} (em 1:{escala} não cabem na folha)")
        inferiores = [plantas[0], corte(pav, r, {d.aplicacao["face"]: d.aplicacao["malhas"] for d in plantas})]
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
        td.marcar_folha(plantas[1], FOLHAS[ra.SUPERIOR], 0)
        docs += [*inferiores, plantas[1]]
        avisos += [f"{r.nome}: {a}" for a in r.avisos]
    return docs, avisos


def _que_cabem(edificio, pav, r, escala: int) -> list:
    """As duas plantas na menor escala pedida em que cabem na folha, como as das lajes (D-1478)."""
    for n in (escala, *(x for x in ld.ESCALAS_PLANTA_LAJES if x > escala)):
        marcas: dict = {}
        plantas = [planta(edificio, pav, r, face, n, marcas) for face in ra.FACES]
        if all(ld._cabe_na_folha(d) for d in plantas):
            return plantas
    marcas = {}
    return [planta(edificio, pav, r, face, escala, marcas) for face in ra.FACES]


__all__ = ["FOLHAS", "ROTULOS", "TIPO", "corte", "documentos", "planta"]
