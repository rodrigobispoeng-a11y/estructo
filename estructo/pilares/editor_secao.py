"""Ferros em corte, distribuição polar e estribo circular na seção do pilar, no editor de armaduras (pedidos do Eng.
Rodrigo, 22/11/2026). Sem Qt.

- Ferro em corte: o símbolo da barra na seção e, sozinho, o croqui do ferro vencendo o lance na elevação: a cópia do
  ferro longitudinal do lance (o mesmo comprimento e traspasse), à direita dos que já estão lá, com a chamada.
- Distribuição polar: n barras iguais no círculo de centro e raio dados, a primeira no ponto clicado (regular em seção
  circular: ângulo 2π/n entre elas).
- Estribo circular: o círculo pela face externa clicada, com as pontas como no P22 do escritório
  (`pilar_detalhe.estribo_circular`) e o comprimento da armação (`armacao._comprimento_estribo_circular_cm`).

A seção está ampliada no documento: medida real (m) × E/S, com E a escala do documento e S a da seção.
"""
from __future__ import annotations

import copy
import math

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo.elementos import DesenhoPlanta


def ampliacao(doc) -> float:
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    s = ap.get("escala_secao")
    return float(doc.escala) / float(s) if s else 1.0


def pontos_polares(centro, ponto, n: int) -> list[tuple[float, float]]:
    """n pontos iguais no círculo de centro `centro` que passa por `ponto`, o primeiro nele, no sentido anti-horário."""
    if n < 1:
        raise ValueError("a quantidade de barras precisa ser pelo menos 1")
    r = math.dist(centro, ponto)
    if r <= 1e-9:
        raise ValueError("o raio da distribuição precisa ser positivo")
    a0 = math.atan2(ponto[1] - centro[1], ponto[0] - centro[0])
    return [(centro[0] + r * math.cos(a0 + 2 * math.pi * k / n), centro[1] + r * math.sin(a0 + 2 * math.pi * k / n))
            for k in range(n)]


def lance_no_ponto(doc, ponto):
    """A entrada de `aplicacao["barras_secao"]` (lance, cotas) do símbolo de barra mais perto do ponto; None sem seção."""
    mapa = (doc.aplicacao or {}).get("barras_secao") if isinstance(doc.aplicacao, dict) else None
    melhor = None
    for o in doc.objetos:
        if not mapa or o.id not in mapa:
            continue
        g = dd.geometria(o)
        if g is None or not g.pontos:
            continue
        dist = math.dist(g.pontos[0], ponto)
        if melhor is None or dist < melhor[0]:
            melhor = (dist, mapa[o.id])
    return melhor[1] if melhor else None


def _longitudinais_do_lance(doc, base: float, topo: float) -> list:
    """Os ferros longitudinais em pé na elevação que atravessam o meio do lance (y do documento = cota, m)."""
    meio = (base + topo) / 2
    out = []
    for o in doc.objetos:
        f = o.ferro
        if f is None or f.tipo in ("estribo", "grampo") or getattr(f, "uso", "") == "estribo" or len(f.pontos) < 2:
            continue
        xs = [p[0] for p in f.pontos]
        ys = [p[1] for p in f.pontos]
        if max(ys) - min(ys) > 2.0 * (max(xs) - min(xs)) and min(ys) <= meio <= max(ys):
            out.append(o)
    return out


def _afastar_a_direita(doc, x_lim: float, dx: float) -> list:
    """Diferença «alterar» (cópias) que leva `dx` para a direita tudo o que está à direita de `x_lim` (a faixa, os
    textos dela, a escala) e estica o que atravessa (as linhas dos níveis e a moldura): abre a coluna do croqui novo."""
    alterados = []
    for o in doc.objetos:
        novo = copy.deepcopy(o)
        mudou = False
        for alvo in (novo.primitiva, novo.anotacao, novo.ferro):
            if alvo is None or not getattr(alvo, "pontos", None):
                continue
            pts = [tuple(p) for p in alvo.pontos]
            if alvo is novo.anotacao:                     # texto: anda inteiro se a inserção está à direita
                if pts[0][0] > x_lim:
                    alvo.pontos = [(x + dx, y) for x, y in pts]
                    mudou = True
                continue
            if any(x > x_lim for x, _y in pts):
                alvo.pontos = [(x + dx, y) if x > x_lim else (x, y) for x, y in pts]
                mudou = True
        f = novo.ferro
        if f is not None and getattr(f, "faixa", None):
            a, b, *resto = f.faixa
            if a[0] > x_lim:
                f.faixa = [(a[0] + dx, a[1]), (b[0] + dx, b[1]), *resto]
                mudou = True
        if mudou:
            alterados.append((o, novo))
    return alterados


def ferros_em_corte(doc, pontos, lance: dict, *, nivel_simbolo: int, nivel_texto: int, raio_simbolo: float,
                    passo: float, chamada: float, altura_texto: float, bitola: float | None = None):
    """(novos, alterados): um símbolo por ponto na seção e um croqui só (quantidade = nº de pontos) do ferro vencendo o
    lance, copiado do longitudinal mais à direita do lance, `passo` (m do documento) à direita dele, com a chamada em pé
    a `chamada` do ferro; o que está à direita (a faixa e os textos dela) anda `passo` para abrir a coluna."""
    from estructo.desenho.ferramentas_ferro import marca_automatica
    from estructo.desenho.ferros import texto_bitola
    novos = [dd.ObjetoDesenho(nivel_simbolo, primitiva=Primitiva("Círculo", [tuple(p)], raio=raio_simbolo))
             for p in pontos]
    refs = _longitudinais_do_lance(doc, lance["base"], lance["topo"])
    if not refs:
        raise ValueError("o lance não tem ferro longitudinal na elevação para servir de croqui")
    ref = max(refs, key=lambda o: max(p[0] for p in o.ferro.pontos))
    x_ref = max(p[0] for p in ref.ferro.pontos)
    alterados = _afastar_a_direita(doc, x_ref + chamada + 0.1 * passo, passo)
    f = copy.deepcopy(ref.ferro)
    f.pontos = [(x + passo, y) for x, y in f.pontos]
    if bitola:
        f.bitola = float(bitola)
    f.quantidade = len(pontos)
    f.marca = marca_automatica(doc, f)
    f.vinculo = ""                      # a cópia não fica presa ao ferro de origem (o vínculo é texto; "" = nenhum)
    novos.append(dd.ObjetoDesenho(ref.nivel, ferro=f))
    ys = [p[1] for p in f.pontos]
    c = getattr(f, "comprimento_cm", None)
    texto = f"{len(pontos)} N{f.marca} ø {texto_bitola(f.bitola)}" + (f" C={c}" if c else "")
    novos.append(dd.ObjetoDesenho(nivel_texto, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[(x_ref + passo + chamada, min(ys) + 0.25 * (max(ys) - min(ys)))], texto=texto,
        altura_texto=altura_texto, angulo=math.pi / 2, fonte="Romans")))
    return novos, alterados


def estribo_circular(doc, centro, ponto_face, bitola: float, aco: str = "CA-50"):
    """O Ferro do estribo circular de face externa no ponto clicado (desenho ampliado E/S), com o comprimento da
    armação e a sobreposição das pontas do P22."""
    from estructo.aplicacoes.pilar_detalhe import ACO_FERRO, estribo_circular as eixo, gancho_cm, raio_dobra_cm
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.pilares.armacao import _comprimento_estribo_circular_cm
    k = ampliacao(doc)
    R = math.dist(centro, ponto_face)
    if R <= 1e-9:
        raise ValueError("o raio do estribo precisa ser positivo")
    d_real = 2 * R / k
    re = R - bitola / 2000.0 * k
    pts = eixo(centro[0], centro[1], re, raio_dobra_cm(bitola) / 100.0 * k, gancho_cm(bitola) / 100.0 * k)
    aco_f = ACO_FERRO.get(aco, aco)
    return Ferro(pontos=pts, bitola=bitola, aco=aco_f, uso="estribo", tipo="estribo", quantidade=1,
                 comprimento_cm=_comprimento_estribo_circular_cm(d_real, bitola, aco_f), arcos=[], esquematico=True,
                 ampliacao=k)


# --- as ferramentas de seção gravadas no pilar (Eng. Rodrigo, 22/11/2026: «sim, faça isso») ---------------------------
def ajuste_da_secao(doc, lance_id: str):
    """(origem, k) da seção desenhada do lance: ponto do documento = origem + k·(dx, dy), pelos símbolos do detalhe
    (`aplicacao["barras_secao"]`, mesma escala nos dois eixos, como em `pilares.verificar_secao`); None sem dois."""
    mapa = (doc.aplicacao or {}).get("barras_secao") if isinstance(doc.aplicacao, dict) else None
    if not mapa:
        return None
    por_id = {o.id: o for o in doc.objetos}
    ref = [(dd.geometria(por_id[k]).pontos[0], (v["dx"], v["dy"])) for k, v in mapa.items()
           if v.get("lance") == lance_id and "dx" in v and k in por_id]
    if len(ref) < 2:
        return None
    (p0, q0), (p1, q1) = max(((a, b) for a in ref for b in ref), key=lambda ab: math.dist(ab[0][1], ab[1][1]))
    if math.dist(q0, q1) < 1e-12:
        return None
    k = math.dist(p0, p1) / math.dist(q0, q1)
    return (p0[0] - k * q0[0], p0[1] - k * q0[1]), k


def para_secao(ajuste, p) -> list[float]:
    (ox, oy), k = ajuste
    return [(p[0] - ox) / k, (p[1] - oy) / k]


def para_documento(ajuste, q) -> tuple[float, float]:
    (ox, oy), k = ajuste
    return ox + k * q[0], oy + k * q[1]


def operacao(doc, tipo: str, pontos, centro, **extra) -> tuple[str, dict] | None:
    """(lance, operação nos eixos da seção) do que a ferramenta fez no documento, para gravar no pilar."""
    lance = lance_no_ponto(doc, centro)
    if lance is None:
        return None
    aj = ajuste_da_secao(doc, lance["lance"])
    if aj is None:
        return None
    op = {"tipo": tipo, "centro": para_secao(aj, centro)}
    if tipo == "barras":
        op["pontos"] = [para_secao(aj, p) for p in pontos]
    else:
        op["raio"] = extra["raio_doc"] / aj[1]
        op.update({k: v for k, v in extra.items() if k != "raio_doc"})
    return lance["lance"], op


def reaplicar(doc, operacoes: dict) -> list[str]:
    """Refaz no documento recém-detalhado as operações gravadas no pilar (`Pilar.secao_editor`), pelas mesmas funções
    das ferramentas; devolve os avisos das que não couberam (seção que mudou)."""
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho.ferramentas_ferro import _corte_no_documento, marca_automatica
    avisos = []
    for lance_id, ops in (operacoes or {}).items():
        aj = ajuste_da_secao(doc, lance_id)
        if aj is None:
            continue
        for op in ops:
            try:
                c = para_documento(aj, op["centro"])
                if op["tipo"] == "barras":
                    cd.aplicar(doc, _corte_no_documento(doc, [para_documento(aj, q) for q in op["pontos"]], c))
                elif op["tipo"] == "estribo_circular":
                    from estructo.aplicacoes import pilar_detalhe as pdt
                    face = (c[0] + op["raio"] * aj[1], c[1])
                    f = estribo_circular(doc, c, face, float(op["bitola"]), op.get("aco", "CA-50"))
                    f.marca = marca_automatica(doc, f)
                    cd.aplicar(doc, cd.criar(doc, [dd.ObjetoDesenho(int(op.get("nivel", pdt.N_FERRO)), ferro=f)]))
            except (ValueError, cd.ComandoRecusado, KeyError) as erro:
                avisos.append(f"ferramenta de seção do lance {lance_id} não refeita: {erro}")
    return avisos
