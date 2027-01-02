"""Detalhes das ligações parafusadas da estrutura metálica (MET.22d): o nó no pilar em planta, cortado acima das mesas, e os encontros de vigas,
de poste e de emenda em vista, com os parafusos e as chamadas. Sem Qt."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import replace

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_nos as mn
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    LIGACOES,
    N_PERFIL,
    N_SUBTITULO,
    _documento,
    _Folha,
    _largura,
    _mm,
)
from estructo.aplicacoes.sapata_desenho import N_COTA
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd

DO_CABO = 170.0                  # mm do terminal do cabo mostrados depois da chapa de olhal
DA_REDONDA = 70.0                # mm de barra redonda mostrados depois da chapa de ponta
ALEM_DOS_PARAFUSOS = 260.0       # mm de viga mostrados depois da ligação


def eixos_do_no(n: mc.No) -> tuple[np.ndarray, np.ndarray]:
    """Direita e para cima da vista do nó."""
    if n.tipo == mc.NO_PILAR:
        x, y = n.apoio.R[:, 1].copy(), n.apoio.R[:, 2].copy()
        if np.cross(x, y)[2] < 0:
            x = -x
        return x, y
    if n.funcoes:
        s, lado, altura = n.no_apoio.T
        return lado, altura
    if n.tipo == mc.DE_TERCA:                                # ao longo da viga, com a terça na horizontal e por cima; na longarina, para fora do pilar
        a, t = n.eixo_do_apoio, n.vigas[0].R[:, 0]
        x = t - (t @ a) * a
        x *= (1.0 if (round(float(x[0]), 3), float(x[1])) > (0.0, 0.0) else -1.0) / np.linalg.norm(x)
        y = np.cross(a, x)
        return x, y if float((np.mean([b.meio for b in n.parafusos], 0) - n.ponto) @ y) > 0 else -y
    if n.tipo in mc.DAS_BARRAS:                              # de frente para a chapa
        para = n.parafusos[0].d.copy()
        if abs(para[2]) > 0.7:                               # a da cobertura, vista por cima, com o banzo na horizontal
            para *= math.copysign(1.0, para[2])
            x = n.eixo_do_apoio - (n.eixo_do_apoio @ para) * para
            x *= 1.0 if (round(float(x[0]), 3), float(x[1])) > (0.0, 0.0) else -1.0
        else:
            x = np.cross(mv.Z, para)
            x *= 1.0 if (round(float(x[0]), 3), float(x[1])) > (0.0, 0.0) else -1.0
            para = np.cross(x, mv.Z) if abs(para[2]) < 1e-6 else para * math.copysign(1.0, float(np.cross(x, mv.Z) @ para))
        x /= np.linalg.norm(x)
        return x, np.cross(para, x)
    if n.tipo == mc.NO_POSTE:
        s = n.vigas[0].R[:, 0]
    elif n.tipo == mc.EMENDA:
        s = np.cross(n.parafusos[0].d, mv.Z)                 # os parafusos deitados na vista
    else:
        s = n.apoio.R[:, 0]
    para = np.array([s[0], s[1], 0.0])
    para /= np.linalg.norm(para)
    return np.cross(mv.Z, para), mv.Z


def _saida(n: mc.No, v: mc.Peca) -> np.ndarray:
    """A direção da viga que chega, do nó para a ponta de lá."""
    perfis = [c for c in v.corpos if c.tipo == pd.PERFIL]
    c = min(perfis, key=lambda c: _afastado(c, n.ponto)) if len(perfis) > 1 else None        # a viga dobrada: o trecho junto do nó
    if c is not None and max(c.caixa[1] - c.caixa[0]) > 1000.0:
        ps = np.vstack(c.faces)
        d = np.linalg.svd(ps - ps.mean(0), full_matrices=False)[2][0].copy()
        d *= 1.0 if (ps.mean(0) - n.ponto) @ d > 0 else -1.0
    else:
        a, b = v.pontas
        d = (a if np.linalg.norm(a - n.ponto) > np.linalg.norm(b - n.ponto) else b) - n.ponto
    d[2] = 0.0
    return d / (np.linalg.norm(d) or 1.0)


def _afastado(c: vs.Corpo, p) -> float:
    return float(np.linalg.norm(np.maximum(np.maximum(c.caixa[0] - p, p - c.caixa[1]), 0.0)))


def detalhes(nos, primeiro: int = 1) -> list[mn.Tipo]:
    """Um detalhe para cada nome de nó (MET.28): só os de mesma ligação ficam no mesmo. `primeiro`: depois dos detalhes das torres."""
    return mn.tipos(nos, primeiro)


def nome_do_desenho(d: mn.Tipo) -> str:
    return f"Detalhe {d.numero:02d}"


def desenhos(o, ds: list[mn.Tipo], verificada=None) -> list:
    """`verificada`: {«DET. 03»: a linha embaixo do título, da ligação dimensionada} (MET.22c)."""
    return [_detalhe(o, d, 300 + d.numero, (verificada or {}).get(d.nome, "")) for d in ds]


# --- o desenho --------------------------------------------------------------------------------------------------------------
def _detalhe(o, d: mn.Tipo, ordem: int, verificada: str = ""):
    n = d.nos[0]
    nome = nome_do_desenho(d)
    f = _Folha(o.escala(nome, min(o.escala_tipica("ligacao"), ESCALA_DO_TRAVEJAMENTO) if n.tipo == mc.TRAVEJAMENTO else o.escala_tipica("ligacao")))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    if n.tipo == mc.DE_TERCA:
        _suporte(o, f, oc, n)
    elif n.tipo == mc.TRAVEJAMENTO:
        _travejamento(o, f, oc, n)
    elif n.tipo == mc.DE_BARRA or n.em_tubo:
        _contraventamento(o, f, oc, n)
    elif n.tipo == mc.CRUZAMENTO:
        _cruzamento(o, f, oc, n)
    else:
        {mc.NO_PILAR: _no_pilar}.get(n.tipo, _em_vista)(f, oc, n)
    x0, y0, x1, _y1 = f.caixa()
    texto, espelhados = mn.titulo(d)
    mv.titulo(f, texto, ((x0 + x1) / 2 - _largura(texto, TITULO_DETALHE_MM) / 2 * f.mm, y0 - 5.0 * f.mm), sob="; ".join(x for x in (espelhados, verificada) if x))
    return _documento(f, nome, LIGACOES, ordem, no=d.nome, quantidade=d.quantidade, espelhados=d.espelhados)


def _parafusadas(corpos, bs) -> list:
    """Os corpos por onde passa algum destes parafusos."""
    hastes = [(np.minimum(b.p, b.p + b.d * b.mm), np.maximum(b.p, b.p + b.d * b.mm)) for b in bs]
    return [c for c in corpos if any((c.caixa[0] < z).all() and (a < c.caixa[1]).all() for a, z in hastes)]


def cortado(corpos, planos) -> list:
    """Os corpos aparados pelos planos, sem desenhar o corte."""
    saida = []
    for c in corpos:
        for p, q in planos:
            c = vs._fatia(c, np.asarray(p, float), np.asarray(q, float), False)[0]
            if c is None:
                break
        if c is not None:
            saida.append(c)
    return saida


def _quebra(f: _Folha, oc, a, b, sobra: float = 22.0) -> None:
    """A linha de interrupção, tracejada, um pouco para fora da peça."""
    a, b = np.array(a, float), np.array(b, float)
    if np.linalg.norm(b - a) < 1e-6:                 # a peça vista de ponta não tem o que interromper
        return
    e = (b - a) / np.linalg.norm(b - a) * sobra
    mv.reta_tracejada(f, N_PERFIL, tuple(a - e), tuple(b + e), mv.TRACO_CURTO)
    oc.reta(f.p(a - e), f.p(b + e))


def _linhas(f, oc, corpos, n, x, y, planos=(), ocultas=None) -> list:
    ls = mv.linhas(f, corpos, n.ponto, x, y, planos, ocultas)
    mv.desenhar(f, ls)
    for q in ls:
        if not q.oculta:
            oc.reta(f.p(q.a), f.p(q.b))
    _cobrir(f, oc, corpos, n, x, y)
    return ls


def _cobrir(f, oc, corpos, n, x, y, passo: float = 30.0) -> None:
    """O que as peças ocupam na vista, em quadrados: as chamadas ficam fora delas."""
    from shapely.geometry import Point, Polygon
    para, celas = np.cross(x, y), set()
    for c in corpos:
        for fa in c.faces:
            if abs(float(vs.normal(fa) @ para)) < 0.3:
                continue
            p = Polygon([((q - n.ponto) @ x, (q - n.ponto) @ y) for q in fa]).buffer(0)
            (x0, y0, x1, y1) = p.bounds if not p.is_empty else (0, 0, -1, -1)
            if x1 - x0 > 3000 or y1 - y0 > 3000:
                continue
            for i in range(math.floor(x0 / passo), math.ceil(x1 / passo) + 1):
                for j in range(math.floor(y0 / passo), math.ceil(y1 / passo) + 1):
                    if (i, j) not in celas and p.contains(Point(i * passo, j * passo)):
                        celas.add((i, j))
    for i, j in celas:
        a, b = f.p(((i - 0.4) * passo, (j - 0.4) * passo)), f.p(((i + 0.4) * passo, (j + 0.4) * passo))
        oc.caixa(*a, *b)


def _parafusos_da_vista(f, n, bs, x, y) -> None:
    vistos = set()
    for b in bs:
        if isinstance(b, mc.SoldaDaBarra):
            continue
        p = b.p - n.ponto
        q = b.p + b.d * b.mm - n.ponto
        k = tuple(round(float(v) / 4) for v in (p @ x, p @ y, q @ x, q @ y))
        if k not in vistos:
            vistos.add(k)
            mv.parafuso(f, b, n.ponto, x, y)


def _textos(bs) -> list:
    if soldas := [b for b in bs if isinstance(b, mc.SoldaDaBarra)]:
        return ["TUBO RASGADO", "SOLDA DE OBRA" if soldas[0].de_obra else "SOLDA DE FÁBRICA", f"{_mm(soldas[0].perna)} mm, 4 CORDÕES DE {_mm(round(soldas[0].cobre))}"]
    c = Counter((b.nome, b.comprimento) for b in bs)
    return [t for (nome, comp), q in sorted(c.items()) for t in (f"{q:02d}x PARAFUSO{'S' if q > 1 else ''}", f"ø{mc.em_polegadas(nome)}x{mc.em_polegadas(comp)}")]


def _no_pilar(f: _Folha, oc, n: mc.No) -> None:
    x, y = eixos_do_no(n)
    ds = [_saida(n, v) for v in n.vigas]
    if sum(float(d @ y) for d in ds) < -0.5 or abs(sum(float(d @ y) for d in ds)) <= 0.5 and sum(float(d @ x) for d in ds) < 0:
        x, y = -x, -y                                       # a viga sem par para cima
    perfis = [_na_ligacao(n, v) for v in n.vigas]
    topo = max(float(c.caixa[1][2]) for c in perfis) + 1.0
    fundo = min(float(c.caixa[0][2]) for c in perfis) - 60.0
    eixo = n.apoio.ponto(0.0)[:2]
    # a tampa do pilar esconderia o nó
    corpos = cortado([c for c in n.do_apoio if c.caixa[1][2] > fundo and not (c.tipo == pd.CHAPA and np.ptp(c.caixa, 0)[2] < 60 and
                                                                                c.caixa[0][2] > topo - 80 and (c.caixa[0][:2] < eixo).all() and
                                                                                (c.caixa[1][:2] > eixo).all())], [((0, 0, fundo), mv.Z)])
    fim = []
    for v, d, perfil in zip(n.vigas, ds, perfis):
        bs = n.dos(v)
        alcance = max(float(np.dot(p - n.ponto, d)) for b in bs for p in (b.p, b.p + b.d * b.mm)) + ALEM_DOS_PARAFUSOS
        q = n.ponto + d * alcance
        corpos += cortado(v.corpos, [(q, -d)])
        lado = np.cross(mv.Z, d)
        fim.append((alcance, d, _meia_largura(v) if perfil is v.corpos[0] else max(abs(float((q - n.ponto) @ lado)) for fa in perfil.faces for q in fa), bs))
    _linhas(f, oc, corpos, n, x, y, [((0, 0, topo), (0, 0, -1.0))],
            ocultas=lambda c: c.tipo == pd.PERFIL and c.dono is not n.apoio)
    _parafusos_da_vista(f, n, n.todos, x, y)
    centro = np.zeros(2)
    chamadas = []
    for alcance, d, w, bs in fim:
        e = np.array([d @ x, d @ y])
        g = np.array([-e[1], e[0]])
        m = centro + e * alcance
        _quebra(f, oc, m - g * w, m + g * w)
        # a marca de um lado, os parafusos do outro: por fora do nó
        lado = 1.0 if g[1] < -0.2 or abs(g[1]) <= 0.2 and g[0] < 0 else -1.0
        chamadas.append((["VIGA"], centro + e * (alcance - 0.45 * ALEM_DOS_PARAFUSOS) + g * lado * w, g * lado))
        b = max(bs, key=lambda b: float(((b.p - n.ponto) @ x) * -g[0] * lado + ((b.p - n.ponto) @ y) * -g[1] * lado))
        q = b.p - n.ponto
        chamadas.append((_textos([*bs, *n.da_alma(v)]), np.array([q @ x, q @ y]) - g * lado * 0.8 * b.ø - 0 * e, -g * lado))
    cs = [np.array([(q - n.ponto) @ x, (q - n.ponto) @ y]) for c in n.apoio.corpos if c.tipo == pd.PERFIL for fa in c.faces for q in fa]
    baixo = min(cs, key=lambda q: (round(q[1]), abs(q[0])))
    livres = [d for d in ds if float(d @ y) < -0.7]
    if not livres:
        chamadas.append((["PILAR"], np.array([0.0, baixo[1]]), np.array([-0.35, -0.93])))
    else:
        canto = max(cs, key=lambda q: q[0] + 0.2 * q[1])
        chamadas.append((["PILAR"], canto, np.array([0.8, 0.6 if canto[1] > 0 else -0.6])))
    _chamar(f, oc, chamadas)


def _chamar(f, oc, chamadas) -> None:
    for textos, alvo, para in chamadas:
        mv.chamada_livre(f, oc, textos, f.p(alvo), nivel=mv.N_MARCA, preferir=(float(para[0]) * 1.4, float(para[1]) * 1.4),
                         distancias=(6.0, 9.0, 12.0, 16.0, 20.0, 25.0))


def _na_ligacao(n: mc.No, v: mc.Peca) -> vs.Corpo:
    """O perfil da peça que chega ao nó: do pilar com a viga soldada nele, a viga."""
    return v.corpos[0] if v.elemento != pd.PILAR else min((c for c in v.corpos if c.tipo == pd.PERFIL), key=lambda c: _afastado(c, n.ponto))


def _meia_largura(v: mc.Peca) -> float:
    ps = [v.local(q) for c in v.corpos[:1] for fa in c.faces for q in fa]
    return max(abs(p[1]) for p in ps)


def _em_vista(f: _Folha, oc, n: mc.No) -> None:
    """Viga em viga, poste sob a viga e emenda: olhando ao longo da que apoia (ou de lado, na emenda)."""
    x, y = eixos_do_no(n)
    para = np.cross(x, y)
    bs = n.parafusos
    m = np.array([[(p - n.ponto) @ x, (p - n.ponto) @ y, (p - n.ponto) @ para] for b in bs for p in (b.p, b.p + b.d * b.mm)])
    corpos, quebras, chamadas = [], [], []
    passa = n.vigas[0] if n.tipo == mc.NO_POSTE else n.apoio if n.tipo == mc.NA_VIGA else None
    perto = float(m[:, 2].max()) + 45.0
    longe = float(m[:, 2].min()) - 400.0
    if n.tipo == mc.NO_POSTE:
        p = n.apoio
        z = float(m[:, 1].min()) - 230.0
        corpos += cortado(p.corpos, [((0, 0, n.ponto[2] + z), mv.Z)])
        xs = [(q - n.ponto) @ x for c in p.corpos[:1] for fa in c.faces for q in fa]
        quebras.append(((min(xs), z), (max(xs), z)))
        chamadas.append((["PILAR"], np.array([max(xs), z + 0.55 * 230.0]), np.array([1.0, 0.2])))
    chegam = [n.apoio, *n.vigas] if n.tipo == mc.EMENDA else n.vigas if n.tipo == mc.NA_VIGA else []
    for v in chegam:
        d = _saida(n, v)
        s = 1.0 if float(d @ x) >= 0 else -1.0
        meus = m if n.tipo == mc.EMENDA else np.array([[(p - n.ponto) @ x] for b in n.dos(v) for p in (b.p, b.p + b.d * b.mm)])
        alcance = max(s * meus[:, 0]) + (ALEM_DOS_PARAFUSOS if n.tipo == mc.EMENDA else 220.0)
        corpos += cortado(v.corpos, [(n.ponto + s * alcance * x, -s * x)])
        zs = [(q - n.ponto) @ y for c in v.corpos[:1] for fa in c.faces for q in fa]
        if alcance > _fim(n, v, s, x) - 5.0:
            alcance = _fim(n, v, s, x)                      # a peça acaba antes
        else:
            quebras.append(((s * alcance, min(zs)), (s * alcance, max(zs))))
        chamadas.append(([_o_que_e(n, v)], np.array([s * (alcance - 95.0), max(zs)]), np.array([-0.3 * s, 1.0])))
    if passa is not None:
        corte = [(n.ponto + perto * para, -para), (n.ponto + longe * para, para)]
        corpos += [c for c in passa.corpos if _alcanca(c, corte)]
        zs = [(q - n.ponto) @ y for c in passa.corpos[:1] for fa in c.faces for q in fa]
        chamadas.append(([_o_que_e(n, passa)], np.array([0.0 if n.tipo == mc.NA_VIGA else _eixo_x(passa, n, x), max(zs)]), np.array([-0.3, 1.0])))
    else:
        corte = []
    corpos += [c for p in n.soltas for c in p.corpos]
    # a chapa que os parafusos de frente prendem fica por trás da alma: tracejada
    de_frente = n.tipo == mc.NA_VIGA and any(abs(float(b.d @ para)) > 0.7 for b in bs)
    _linhas(f, oc, corpos, n, x, y, corte, ocultas=lambda c: c.tipo == pd.CHAPA and de_frente)
    _parafusos_da_vista(f, n, n.todos, x, y)
    for a, b in quebras:
        _quebra(f, oc, a, b)
    if n.tipo in (mc.NA_VIGA, mc.EMENDA):
        s_ = 1.0 if float(_saida(n, n.vigas[0]) @ x) >= 0 else -1.0           # para onde sai a peça que chega
        for c in n.soltas:
            q = np.vstack([fa for k in c.corpos for fa in k.faces]) - n.ponto
            chamadas.append(([c.marca], np.array([s_ * (max(s_ * (q @ x)) - 10.0), min(q @ y) + 10.0]), np.array([0.3 * s_, -1.0])))
        for v in (*([n.apoio] if n.soltas else []), *n.vigas):
            seus = n.dos(v)
            s = 1.0 if float(_saida(n, v) @ x) >= 0 else -1.0
            b = min(seus, key=lambda b: (round(float((b.p - n.ponto) @ y)), -s * float((b.p - n.ponto) @ x)))
            q = b.p + (b.d * mv.pega(b) / 2 if abs(float(b.d @ para)) > 0.7 else 0) - n.ponto
            para_onde = np.array([0.45 * s, -1.0]) if not n.soltas else np.array([1.4 * s_, -1.0]) if v is not n.apoio else np.array([-s_, -0.5])
            chamadas.append((_textos([*seus, *n.da_alma(v)]), np.array([q @ x, q @ y - 0.7 * b.ø]), para_onde))
    else:
        b = min(bs, key=lambda b: float((b.p - n.ponto) @ y))
        q = b.p - n.ponto
        s = -1.0 if float(b.d @ x) > 0 else 1.0
        chamadas.append((_textos(bs), np.array([q @ x + s * 0.6 * b.ø, q @ y]), np.array([s, -0.6])))
    _chamar(f, oc, chamadas)


def _o_que_e(n: mc.No, v: mc.Peca) -> str:
    return n.funcoes.get(v.elemento_id, "Viga").upper()


ALEM_DA_CHAPA = 110.0            # mm do perfil que recebe a chapa, mostrados de cada lado dela
ENTRE_AS_VISTAS = 34.0           # mm no papel
BARRA_ALEM = 170.0               # mm da barra depois do último parafuso


def _porcas_da_base(o, n: mc.No, chapas, a) -> list:
    """MET.22b5: as porcas e as arruelas em cima da chapa de base do nó no pé do pilar, das quais a chapa de nó e a barra se afastam."""
    saida = []
    for c in chapas:
        if abs(float((n.ponto - (c.caixa[0] + c.caixa[1]) / 2) @ a)) > ALEM_DA_CHAPA:
            continue
        saida += [q for q in (*o.cena.porcas, *o.cena.arruelas) if np.all((q.caixa[0] + q.caixa[1])[:2] / 2 > c.caixa[0][:2])
                  and np.all((q.caixa[0] + q.caixa[1])[:2] / 2 < c.caixa[1][:2]) and c.caixa[1][2] - 1 < q.caixa[0][2] < c.caixa[1][2] + 200]
    return saida


def _contraventamento(o, f: _Folha, oc, n: mc.No, com_corte: bool = True) -> None:
    """MET.22b: a chapa de nó do contraventamento, de frente, com as medidas dos furos e da ponta de cada barra, e olhando ao longo do perfil que a
    recebe."""
    x, y = eixos_do_no(n)
    para, a = np.cross(x, y), n.eixo_do_apoio
    chapas = n.chapas
    pts = np.vstack([q for c in chapas for q in c.faces] + [np.array([b.p, b.p + b.d * b.mm]) for b in n.parafusos])
    s = (pts - n.ponto) @ a
    lo, hi = min(0.0, float(s.min())) - ALEM_DA_CHAPA, max(0.0, float(s.max())) + ALEM_DA_CHAPA
    do_apoio = [(n.ponto + lo * a, a), (n.ponto + hi * a, -a)]
    recebe = n.perfil_do_apoio
    # no pé do pilar aparecem também a placa de base e as outras chapas dele
    outras = [c for c in n.apoio.corpos if c.tipo == pd.CHAPA and not any(c is q for q in chapas)] if n.apoio.elemento == pd.PILAR else []
    corpos = [*cortado([recebe, *outras], do_apoio), *chapas, *_porcas_da_base(o, n, outras, a)]
    barras = []
    for v in n.vigas:
        d, bs = _para_fora(n, v), n.dos(v)
        # o ponto de trabalho de cada barra: a que chega por baixo da viga vai ao eixo dela, a de cima ao topo (D-3403)
        dela = mc.no_eixo_do_apoio(n.apoio, v, np.mean([b.meio for b in bs], 0), bs[0].d) if len(n.vigas) > 1 else n.ponto
        longe = max(float((b.p - dela) @ d) for b in bs) + BARRA_ALEM
        perfil = [c for c in v.corpos if c.tipo == pd.PERFIL]
        if mc.flexivel(v):                                   # MET.39b: a chapa de ponta inteira e o começo da barra
            de_ponta = mc.terminal_no_no(v, n.ponto)
            longe = max([longe, *(float((q - dela) @ d) + (DO_CABO if v.terminais else DA_REDONDA) for c in _parafusadas(de_ponta, bs) for fa in c.faces for q in fa)])
            corpos += cortado(de_ponta, [(dela + longe * d, -d)])
        corpos += cortado(perfil, [(dela + longe * d, -d)])
        barras.append((v, d, bs, longe, perfil, dela))
    # a chapa que passa por trás da aba da barra fica tracejada
    _linhas(f, oc, corpos, n, x, y, ocultas=lambda c: c.tipo == pd.CHAPA)
    _parafusos_da_vista(f, n, n.parafusos, x, y)
    chamadas = []
    rs = np.vstack(cortado([recebe], do_apoio)[0].faces) - n.ponto
    e = np.array([a @ x, a @ y])
    g = np.array([-e[1], e[0]])
    ws = [float(r @ x * g[0] + r @ y * g[1]) for r in rs]
    k = np.array([a @ x, a @ y])
    dele = (np.vstack(recebe.faces) - n.ponto) @ a
    ate = [max(lo, float(dele.min())), min(hi, float(dele.max()))]
    for t in (t for t in (lo, hi) if float(dele.min()) < t - 1.0 < t + 1.0 < float(dele.max())):         # só onde o perfil continua
        _quebra(f, oc, k * t + g * min(ws), k * t + g * max(ws))
    pontas = tuple(k * (min(ate[0], 0.0) - 40)), tuple(k * (max(ate[1], 0.0) + 40))
    mv.reta_tracejada(f, mv.N_EIXO, *pontas, mv.EIXO_LONGO)
    oc.reta(f.p(pontas[0]), f.p(pontas[1]))
    for k_, (v, d, bs, longe, perfil, dela) in enumerate(barras):
        c0 = np.array([(dela - n.ponto) @ x, (dela - n.ponto) @ y])
        e = np.array([d @ x, d @ y])
        g = np.array([-e[1], e[0]])
        q = np.vstack([fa for c in perfil for fa in c.faces]) - dela
        w = [float(p @ x * g[0] + p @ y * g[1]) for p in q]
        encosta = mc.terminal_no_no(v, n.ponto) if mc.flexivel(v) else perfil
        inicio = min(float((p - dela) @ d) for c in encosta for fa in c.faces for p in fa)
        _quebra(f, oc, c0 + e * longe + g * min(w), c0 + e * longe + g * max(w))
        mv.reta_tracejada(f, mv.N_EIXO, tuple(c0), tuple(c0 + e * (longe + 40)), mv.EIXO_LONGO)
        lado = _lado_livre(e, barras, x, y)
        borda = max(w) if lado > 0 else -min(w)
        furos = sorted(float((b.p - dela) @ d) for b in bs)
        marcos = [0.0, inicio, *furos]
        base = c0 + g * lado * (borda + 7.0 * f.mm * 1000)
        for p, q_ in zip(marcos, marcos[1:]):
            if q_ - p > 1.0:
                acima = 4.5 if n.requadro and q_ - p < 2.0 * f.mm * 1000 else 0.0            # a folga da ponta: o número não cabe ao lado do outro
                f.cota(f.p(c0 + e * p + g * lado * borda), f.p(c0 + e * q_ + g * lado * borda), tuple(g * lado), (7.0 + acima) * f.mm, 0.0, texto=f"{q_ - p:.0f}")
        oc.caixa(*_caixa(f, [base, base + e * furos[-1], base + g * lado * 3.0 * f.mm * 1000]))
        if n.em_tubo and k_:                                 # as duas metades da mesma barra: as chamadas de uma valem para a outra
            continue
        alvo = c0 + e * (longe - 0.35 * BARRA_ALEM) - g * lado * (-min(w) if lado > 0 else max(w))
        chamadas.append((["REQUADRO" if n.requadro else "CONTRAVENTAMENTO", v.perfil], alvo, e * 0.5 - g * lado))
        for c in mc.terminal_no_no(v, n.ponto) if mc.flexivel(v) else ():
            fim = max(float((q - dela) @ d) for fa in c.faces for q in fa)
            largo = max(float((q - dela) @ x * g[0] + (q - dela) @ y * g[1]) * -lado for fa in c.faces for q in fa)
            if not v.terminais:                              # a borda de fora, junto do rasgo
                chamadas.append((_texto_da_chapa(o, n, c), c0 + e * (longe - DA_REDONDA - 15.0) - g * lado * largo, -g * lado + e * 0.2))
            elif _parafusadas([c], bs):
                chamadas.append((_texto_da_chapa(o, n, c), c0 + e * 0.5 * (inicio + fim) - g * lado * largo, -g * lado + e * 0.2))
            elif (comeca := min(float((q - dela) @ d) for fa in c.faces for q in fa)) < longe - 60.0:             # a peça comprada, do lado das cotas
                chamadas.append((_texto_da_chapa(o, n, c), c0 + e * (0.35 * comeca + 0.65 * min(fim, longe)) - g * lado * largo * (0.0 if fim > longe else 1.0), g * lado + e * 0.6))
        b = max(bs, key=lambda b: float((b.p - dela) @ d))
        q = b.p - n.ponto
        chamadas.append((_textos(bs), np.array([q @ x, q @ y]) - g * lado * 0.7 * b.ø, -g * lado - e * 0.4))
    for c in chapas:
        q = np.vstack(c.faces) - n.ponto
        q = np.column_stack([q @ x, q @ y])
        alvo = min(q, key=lambda p: min(float(np.linalg.norm(p - np.array([(b.p - n.ponto) @ x, (b.p - n.ponto) @ y]))) for b in n.parafusos) * -1
                   + 0.5 * abs(float(p @ g)))
        chamadas.insert(0, ([*_texto_da_chapa(o, n, c), *([f"PASSANTE, RASGO NO TUBO DE {_mm(_rasgo(n, q))} mm"] if n.tubo_rasgado else [])], alvo, alvo / (np.linalg.norm(alvo) or 1.0)))
    r = max(((k * t + np.array([-k[1], k[0]]) * w_) for t in (0.8 * ate[0], 0.8 * ate[1]) for w_ in (min(ws), max(ws))),
            key=lambda p: min(float(np.linalg.norm(p - np.array([d @ x, d @ y]) * 150)) for _v, d, *_r in barras))
    chamadas.append(([_nome_do_apoio(n), mn.perfil_do_apoio(n)], r, r / (np.linalg.norm(r) or 1.0)))
    _chamar(f, oc, chamadas)
    if com_corte:
        _ao_longo(f, n, corpos, para, a)


def _cruzamento(o, f: _Folha, oc, n: mc.No) -> None:
    """MET.22b2: o meio do X, de frente: as duas barras interrompidas dos dois lados, o calço entre elas e o parafuso que atravessa os três."""
    x, y = eixos_do_no(n)
    corpos = list(n.chapas)
    barras = []
    for v in n.vigas:
        d = v.R[:, 0] if v.R[:, 0] @ y >= 0 else -v.R[:, 0]
        perfil = [c for c in v.corpos if c.tipo == pd.PERFIL]
        corpos += cortado(perfil, [(n.ponto - BARRA_ALEM * d, d), (n.ponto + BARRA_ALEM * d, -d)])
        barras.append((v, d, perfil))
    _linhas(f, oc, corpos, n, x, y, ocultas=lambda c: c.tipo == pd.CHAPA)
    _parafusos_da_vista(f, n, n.parafusos, x, y)
    chamadas = []
    for v, d, perfil in barras:
        e = np.array([d @ x, d @ y])
        g = np.array([-e[1], e[0]])
        w = [float((q @ x) * g[0] + (q @ y) * g[1]) for c in perfil for fa in c.faces for q in fa - n.ponto]
        for t in (-BARRA_ALEM, BARRA_ALEM):
            _quebra(f, oc, e * t + g * min(w), e * t + g * max(w))
        fora = min(w) if g[0] > 0 else max(w)                # a borda da esquerda
        alvo = e * 0.75 * BARRA_ALEM + g * fora
        chamadas.append((["CONTRAVENTAMENTO", v.perfil], alvo, (alvo[0] / BARRA_ALEM, 0.6)))
    for c in n.chapas:
        q = np.vstack(c.faces) - n.ponto
        baixo = min(((p @ x, p @ y) for p in q), key=lambda p: p[1])
        chamadas.append((["CALÇO", *_texto_da_chapa(o, n, c)], np.array(baixo), (-0.6, -1.0)))
    b = n.parafusos[0]
    q = b.p - n.ponto
    chamadas.append((_textos(n.parafusos), np.array([q @ x + 0.7 * b.ø, q @ y]), (1.0, -0.2)))
    _chamar(f, oc, chamadas)


def _suporte(o, f: _Folha, oc, n: mc.No, com_corte: bool = True) -> None:
    """MET.22h: o suporte da terça ou da longarina, olhando ao longo do perfil que o recebe, que aparece em corte: a chapa, os furos e as pontas das
    terças; ao lado, a vista ao longo da terça."""
    x, y = eixos_do_no(n)
    para, a, recebe, chapas, nervuras = np.cross(x, y), n.eixo_do_apoio, n.perfil_do_apoio, n.chapas, n.nervuras

    def em(c, e) -> tuple[float, float]:
        q = (np.vstack(c.faces) - n.ponto) @ e
        return float(q.min()), float(q.max())
    placas = [*chapas, *nervuras]
    corte = max(em(c, para)[1] for c in placas) + 20.0
    inteiro, linhas = vs._fatia(recebe, n.ponto + corte * para, -para, False)
    cortada = replace(inteiro, arestas=linhas) if len(linhas) else inteiro
    furos = [((b.meio - n.ponto) @ x, (b.meio - n.ponto) @ y) for b in n.todos]
    esquerda, direita = min(p[0] for p in furos) - BARRA_ALEM, max(p[0] for p in furos) + BARRA_ALEM
    tercas, pontas, quebras = [], [], []
    for v in n.vigas:
        perfil = [c for c in v.corpos if c.tipo == pd.PERFIL]
        u0, u1 = min(em(c, x)[0] for c in perfil), max(em(c, x)[1] for c in perfil)
        w = min(em(c, y)[0] for c in perfil), max(em(c, y)[1] for c in perfil)
        for u, limite in ((u0, esquerda), (u1, direita)):
            if esquerda < u < direita:
                pontas.append(u)
            else:
                quebras.append(((limite, w[0]), (limite, w[1])))
        tercas += cortado(perfil, [(n.ponto + max(esquerda, u0 - 1.0) * x, x), (n.ponto + min(direita, u1 + 1.0) * x, -x)])
    _linhas(f, oc, [cortada, *placas, *tercas], n, x, y, ocultas=lambda c: c.tipo == pd.CHAPA)
    _hachurar_o_apoio(f, n, x, y)
    _parafusos_da_vista(f, n, n.todos, x, y)
    for p, q in quebras:
        _quebra(f, oc, p, q)
    baixo, alto = min(em(c, y)[0] for c in tercas), max(em(c, y)[1] for c in tercas)
    c0 = max(chapas, key=lambda c: em(c, y)[1])
    (cx0, cx1), (cy0, cy1) = em(c0, x), em(c0, y)
    fim = max(em(c, x)[1] for c in tercas), min(em(c, x)[0] for c in tercas)
    # à direita, a folga e a altura da terça; à esquerda, os furos na chapa; em cima, os furos e as pontas ao longo da terça
    tombada = abs(float(n.parafusos[0].d @ y)) > TOMBADA      # aqui sairia encurtada: as alturas vão para a vista ao longo da terça
    if not tombada:
        _cadeia(f, oc, [(fim[0], v) for v in (cy0, baixo, alto)], (1.0, 0.0), 9.0)
        _cadeia(f, oc, [(fim[1], v) for v in (cy0, *sorted({round(float((b.meio - n.ponto) @ y), 1) for b in n.parafusos}), cy1)], (-1.0, 0.0), 9.0)
    _cadeia(f, oc, [(u, alto) for u in sorted({round(u, 1) for u in (0.0, *pontas, *(p[0] for p in furos))})], (0.0, 1.0), 8.0)
    # os parafusos e a terça primeiro: são os que têm menos lugares livres
    b = max(n.parafusos, key=lambda b: float((b.meio - n.ponto) @ (x + y)))
    chamadas = [(_textos(n.parafusos), np.array([(b.meio - n.ponto) @ x, (b.meio - n.ponto) @ y + 0.7 * b.ø]), (0.7, 1.0))]
    for perfil in dict.fromkeys(v.perfil for v in n.vigas):
        chamadas.append(([n.funcao.upper(), perfil], np.array([cx1 + 0.6 * (fim[0] - cx1), baixo]), (0.8, -1.0)))
    for c in placas:
        e_nervura = any(c is q for q in nervuras)
        alvo = np.array([sum(em(c, x)) / 2 if e_nervura else em(c, x)[0], cy0 + 0.35 * max(baixo - cy0, 20.0)])
        chamadas.append(([*_texto_da_chapa(o, n, c), *(["NERVURA"] if e_nervura else [])], alvo, (1.0 if e_nervura and alvo[0] > 0 else -1.0, -0.8)))
    largo = max(em(cortada, x)[1], 1.0)
    chamadas.append(([_nome_do_apoio(n), mn.perfil_do_apoio(n)], np.array([-largo, em(cortada, y)[0] + 4.0]), (-1.0, -0.6)))
    if n.na_alma:
        b = min(n.na_alma, key=lambda b: float((b.meio - n.ponto) @ (x + y)))
        chamadas.append(([*_textos(n.na_alma), "NO TRANSPASSE"], np.array([(b.meio - n.ponto) @ x, (b.meio - n.ponto) @ y - 0.7 * b.ø]), (-0.4, -1.0)))
    _chamar(f, oc, chamadas)
    if com_corte:
        _ao_longo_da_terca(f, n, placas, x, y, a, max(cx1, *(p[0] for p in furos[:len(n.parafusos)])) + 40.0, c0 if tombada else None)


TOMBADA = 0.05                    # seno do ângulo entre a chapa do suporte e a perpendicular da viga
COTA_AO_LADO = 12.0               # mm de papel
CABE_O_TEXTO_MM = 3.5


ALEM_DO_TRAVEJAMENTO = 90.0       # mm de perfil mostrados de cada lado da chapa
ESCALA_DO_TRAVEJAMENTO = 5        # a peça tem de 60 a 300 mm: na de 1/10 as cotas não cabem


def _travejamento(o, f: _Folha, oc, n: mc.No, com_corte: bool = True) -> None:
    """MET.14l2h: a chapa ou a cantoneira dobrada de frente, com os furos cotados, e o corte pelos parafusos, com os dois perfis e a distância deles."""
    a = n.eixo_do_apoio
    x, y = eixos_do_no(n)
    para = np.cross(x, y)

    def faixa(corpos, e) -> tuple[float, float]:
        q = (np.vstack([fa for c in corpos for fa in c.faces]) - n.ponto) @ e
        return float(q.min()), float(q.max())
    # de frente só as do lado de quem olha: as da outra face são iguais
    da_frente = max((faixa(p.corpos, para)[1] for p in n.soltas), default=0.0)
    vistas = [p for p in n.soltas if faixa(p.corpos, para)[1] > da_frente - 1.0]
    meus = [b for b in n.parafusos if any(p is q for p in b.pecas for q in vistas)]
    chapas = [c for p in vistas for c in p.corpos]
    perfis = [c for v in {id(v): v for v in (n.apoio, *n.vigas)}.values() for c in v.corpos if c.tipo == pd.PERFIL]
    (x0, x1), (y0, y1) = faixa(chapas, x), faixa(chapas, y)
    lo, hi = x0 - ALEM_DO_TRAVEJAMENTO, x1 + ALEM_DO_TRAVEJAMENTO
    aparados = cortado(perfis, [(n.ponto + lo * x, x), (n.ponto + hi * x, -x)])
    _linhas(f, oc, [*aparados, *chapas], n, x, y, ocultas=lambda c: c.tipo == pd.CHAPA)
    _parafusos_da_vista(f, n, meus, x, y)
    dele = faixa(perfis, x)
    comeca = max(lo, dele[0])
    for v in {id(v): v for v in (n.apoio, *n.vigas)}.values():
        w = faixa([c for c in v.corpos if c.tipo == pd.PERFIL], y)
        for t in (lo, hi):
            if dele[0] < t - 1.0 < t + 1.0 < dele[1]:
                _quebra(f, oc, (t, w[0]), (t, w[1]))
    (_p, _q), (w0, w1) = faixa(aparados, x), faixa(aparados, y)
    furos = [((b.meio - n.ponto) @ x, (b.meio - n.ponto) @ y) for b in meus]
    us, vs_ = (sorted({round(float(p[k]), 1) for p in furos}) for k in (0, 1))
    _cadeia(f, oc, [(u, max(w1, y1)) for u in (x0, *us, x1)], (0.0, 1.0), 8.0)
    _cadeia(f, oc, [(max(hi, x1), v) for v in (y0, *vs_, y1)], (1.0, 0.0), 8.0)
    c = vistas[0]
    b = max(meus, key=lambda b: float((b.meio - n.ponto) @ (y - x)))
    chamadas = [(_textos(n.parafusos), np.array([(b.meio - n.ponto) @ x - 0.7 * b.ø, (b.meio - n.ponto) @ y]), (-1.0, 1.0)),
                ([c.marca, ("" if c.perfil.startswith("L ") else "Ch ") + c.perfil], np.array([x0 + 0.3 * (x1 - x0), y0]), (-0.4, -1.0)),
                (list(dict.fromkeys(v.perfil for v in (n.apoio, *n.vigas))), np.array([comeca + 0.2 * ((x0 if x0 - comeca > 20.0 else x1) - comeca), w0]), (-1.0, -1.0))]
    _chamar(f, oc, chamadas)
    if com_corte:
        _corte_do_travejamento(f, n, perfis, a, para, max((b.meio - n.ponto) @ a for b in meus))


def _corte_do_travejamento(f: _Folha, n: mc.No, perfis, a, para, s: float) -> None:
    """À direita da vista: a seção dos dois perfis na linha de parafusos, e as chapas das duas faces."""
    from estructo.aplicacoes.metalica_conjuntos import hachurar
    from estructo.modelo import perfis_metalicos as pf
    if s < np.mean([c.caixa for p in n.soltas for c in p.corpos], (0, 1)) @ a - n.ponto @ a:          # de onde a aba dobrada se vê atrás do corte
        a, s = -a, max(float((b.meio - n.ponto) @ -a) for b in n.parafusos)
    y = np.array(mv.Z, float) - float(a[2]) * a              # a seção em pé; na barra vertical, com a face das chapas para cima
    y = para if np.linalg.norm(y) < 0.3 else y / np.linalg.norm(y)
    x = np.cross(y, a)
    plano = n.ponto + s * a
    corpos = []
    for c in (*perfis, *(c for p in n.soltas for c in p.corpos)):
        inteiro, linhas = vs._fatia(c, plano, -a, False)
        if inteiro is not None and len(linhas):
            corpos.append(replace(inteiro, arestas=linhas) if c.tipo == pd.PERFIL else inteiro)
    ls = mv.linhas(f, corpos, n.ponto, x, y)
    q = np.array([p for linha in ls for p in (linha.a, linha.b)])
    _x0, y0, x1, y1 = f.caixa()
    f.em(x1 + ENTRE_AS_VISTAS * f.mm - float(q[:, 0].min()) / 1000, (y0 + y1) / 2 - float(q[:, 1].min() + q[:, 1].max()) / 2000)
    for v in {id(v): v for v in (n.apoio, *n.vigas)}.values():
        p = pf.catalogo().get(v.perfil)
        forma = [(k.contorno, k.vazio) for k in pf.contornos(p)] if p is not None else []
        for anel, furo in forma:
            no_papel = [[(float(r @ x), float(r @ y)) for r in (v.T + 1000 * (u * v.R[:, 1] + w * v.R[:, 2]) - n.ponto for u, w in k)] for k in (anel, furo) if len(k)]
            hachurar(f, next(c for c in v.corpos if c.tipo == pd.PERFIL), no_papel[0], no_papel[1:])
    mv.desenhar(f, ls)
    _parafusos_da_vista(f, n, n.parafusos, x, y)
    oc = mv.Ocupado()
    meio = sorted({round(float((b.meio - n.ponto) @ x), 1) for b in n.parafusos})
    if len(meio) > 1:
        _cadeia(f, oc, [(u, float(q[:, 1].max())) for u in meio], (0.0, 1.0), 8.0)
    pe = f.p((float(q[:, 0].min()), float(q[:, 1].min())))
    f.em(0.0, 0.0)
    f.texto(N_SUBTITULO, "CORTE NOS PARAFUSOS", (pe[0], pe[1] - 6.0 * f.mm), alinhar="esquerda")


def _alturas(f: _Folha, oc, n: mc.No, chapa, perfis, x, direita, y) -> None:
    """As alturas em verdadeira grandeza na chapa inclinada: de um lado os furos, do outro a folga e a terça."""
    d = n.parafusos[0].d
    w = np.cross(x, d)
    w *= np.sign(w @ y) / np.linalg.norm(w)

    def faixa(corpos, e):
        q = (np.vstack([p for c in corpos for p in c.faces]) - n.ponto) @ e
        return float(q.min()), float(q.max())
    if np.mean(faixa(perfis, d)) < np.mean(faixa([chapa], d)):
        d = -d                                               # do lado da terça
    (pe, topo), (baixo, alto) = faixa([chapa], w), faixa(perfis, w)
    furos = sorted({round(float((b.meio - n.ponto) @ w), 1) for b in n.parafusos})
    no_papel = lambda v, s: (float((v * w + s * d) @ direita), float((v * w + s * d) @ y))          # noqa: E731
    for s, vs_, sinal in ((faixa(perfis, d)[1], (pe, baixo, alto), 1.0), (faixa([chapa], d)[0], (pe, *furos, topo), -1.0)):
        _cadeia(f, oc, [no_papel(v, s) for v in vs_], (sinal * float(d @ direita), sinal * float(d @ y)), 7.0)


def _cadeia(f: _Folha, oc, pontos, normal, longe: float) -> None:
    """As cotas entre pontos seguidos, em mm, a `longe` mm de papel deles."""
    for p, q in zip(pontos, pontos[1:]):
        d = math.dist(p, q)
        if d <= 0.6:
            continue
        curta = d / 1000 < CABE_O_TEXTO_MM * f.mm
        f.cota(f.p(p), f.p(q), normal, longe * f.mm, 0.0, texto=" " if curta else _mm(round(d, 1)))
        if curta:                                            # ao lado da linha, onde ele cabe
            de_lado = abs(normal[0]) > 0.5
            meio = np.array(f.p((np.array(p) + q) / 2)) + np.array(normal) * (longe + (1.4 if de_lado else 5.2)) * f.mm
            f.texto(N_COTA, _mm(round(d, 1)), (meio[0], meio[1] - 0.9 * f.mm), alinhar="centro" if not de_lado else "esquerda" if normal[0] > 0 else "direita")
            do_texto = meio + np.array([3.0 * f.mm * np.sign(normal[0]) if de_lado else 0.0, 0.0])
            oc.caixa(*(do_texto - np.array([3.0, 1.5]) * f.mm), *(do_texto + np.array([3.0, 1.5]) * f.mm))
    k = np.array(normal) * (longe + 5.0) * f.mm * 1000
    oc.caixa(*_caixa(f, [np.array(p) + j * k for p in (pontos[0], pontos[-1]) for j in ((longe - 1.0) / (longe + 5.0), 1)]))


def _hachurar_o_apoio(f: _Folha, n: mc.No, x, y) -> None:
    from estructo.aplicacoes.metalica_conjuntos import hachurar
    from estructo.modelo import perfis_metalicos as pf
    p = pf.catalogo().get(mn.perfil_do_apoio(n))
    if p is None:
        return
    o = n.perfil_do_apoio.dados.origem if n.apoio.elemento == mc.fb.TRELICA else (n.apoio.T, *n.apoio.R.T)
    T, u, v = (np.array(o[k], float) for k in (0, 2, 3))

    def no_papel(anel):
        ps = [T + 1000 * (r * u + s * v) - n.ponto for r, s in anel]
        return [(float(q @ x), float(q @ y)) for q in ps]
    vazio = pf.vazio(p)
    hachurar(f, n.perfil_do_apoio, no_papel(pf.contorno(p)), [no_papel(vazio)] if vazio else [])


def _ao_longo_da_terca(f: _Folha, n: mc.No, placas, x, y, a, corte: float, cotar=None) -> None:
    """À direita da primeira vista: a viga de lado, a espessura da chapa e a seção da terça encostada nela. `cotar`: a chapa inclinada, com as alturas
    medidas ao longo dela."""
    direita = np.cross(y, x)                                 # olhando de +x para o nó
    recebe = cortado([n.perfil_do_apoio], [(n.ponto - 1.6 * ALEM_DA_CHAPA * a, a), (n.ponto + 1.6 * ALEM_DA_CHAPA * a, -a)])
    tercas = []
    for c in (c for v in n.vigas for c in v.corpos if c.tipo == pd.PERFIL):
        inteiro, linhas = vs._fatia(c, n.ponto + corte * x, -x, False)
        if inteiro is not None:
            tercas.append(replace(inteiro, arestas=linhas) if len(linhas) else inteiro)
    corpos = [*recebe, *placas, *tercas]
    ls = mv.linhas(f, corpos, n.ponto, direita, y)
    q = np.array([p for linha in ls for p in (linha.a, linha.b)])
    _x0, y0, x1, y1 = f.caixa()
    f.em(x1 + (ENTRE_AS_VISTAS / 2 + (0.0 if cotar is None else COTA_AO_LADO)) * f.mm - float(q[:, 0].min()) / 1000, 0.0)
    oc = mv.Ocupado()
    mv.desenhar(f, ls)
    _parafusos_da_vista(f, n, n.parafusos, direita, y)
    if cotar is not None:
        _alturas(f, oc, n, cotar, [c for v in n.vigas for c in v.corpos if c.tipo == pd.PERFIL], x, direita, y)
    r = (np.vstack(recebe[0].faces) - n.ponto) @ y
    dele = (np.vstack(n.perfil_do_apoio.faces) - n.ponto) @ direita
    for t in (-1.6 * ALEM_DA_CHAPA, 1.6 * ALEM_DA_CHAPA):
        if float(dele.min()) < t - 1.0 < t + 1.0 < float(dele.max()):
            _quebra(f, oc, (t, float(r.min())), (t, float(r.max())))
    pe = f.p((float(q[:, 0].min()), float(q[:, 1].min())))
    f.em(0.0, 0.0)
    f.texto(N_SUBTITULO, f"VISTA AO LONGO DA {n.funcao.upper()}", (pe[0], pe[1] - 6.0 * f.mm), alinhar="esquerda")


def _ao_longo(f: _Folha, n: mc.No, corpos, para, a) -> None:
    """A segunda vista, à direita da primeira: o perfil que recebe em corte, a chapa de canto e a barra encostada nela."""
    d = sum(_para_fora(n, v) for v in n.vigas)
    d = d - (d @ a) * a
    if np.linalg.norm(d) < 0.2:                              # uma barra para cada lado: vale a primeira
        d = _para_fora(n, n.vigas[0])
        d = d - (d @ a) * a
    x = d / np.linalg.norm(d)
    y = para if abs(para[2]) > 0.7 else np.cross(a if a[2] >= 0 else -a, x)
    if n.em_tubo:                                            # o tubo que passa inteiro aparece em corte
        t = np.cross(x, y)
        fim = max(float(((c.caixa[0] + c.caixa[1]) / 2 - n.ponto) @ t) + ALEM_DA_CHAPA for c in n.chapas)
        inteiro, corte = vs._fatia(n.perfil_do_apoio, n.ponto + fim * t, -t, False)
        corpos = [replace(inteiro, arestas=corte), *corpos[1:]]
    ls = mv.linhas(f, corpos, n.ponto, x, y)
    q = np.array([p for linha in ls for p in (linha.a, linha.b)])
    _x0, y0, x1, y1 = f.caixa()
    f.em(x1 + ENTRE_AS_VISTAS * f.mm - float(q[:, 0].min()) / 1000, (y0 + y1) / 2 - float(q[:, 1].min() + q[:, 1].max()) / 2000)
    oc = mv.Ocupado()
    mv.desenhar(f, ls)
    for r in ls:
        oc.reta(f.p(r.a), f.p(r.b))
    _parafusos_da_vista(f, n, n.parafusos, x, y)
    pe = f.p((float(q[:, 0].min()), float(q[:, 1].min())))
    f.em(0.0, 0.0)
    f.texto(N_SUBTITULO, ("VISTA AO LONGO DA " if n.apoio.elemento == pd.VIGA else "VISTA AO LONGO DO ") + _nome_do_apoio(n), (pe[0], pe[1] - 5.0 * f.mm), alinhar="esquerda")


def _rasgo(n: mc.No, q) -> float:
    """mm do rasgo do tubo que passa inteiro: a largura da chapa, `q` de frente, medida ao longo dele."""
    x, y = eixos_do_no(n)
    d, a = _para_fora(n, n.vigas[0]), n.eixo_do_apoio
    g = np.array([-(d @ y), d @ x])
    return round(float(np.ptp(q @ g)) / abs(float(np.array([a @ x, a @ y]) @ g)))


def _nome_do_apoio(n: mc.No) -> str:
    if n.tipo == mc.DE_TERCA and n.apoio.elemento == mc.fb.BARRA:
        return "MONTANTE" if abs(float(n.eixo_do_apoio[2])) > 0.7 else "VIGA"
    return {pd.PILAR: "PILAR", pd.VIGA: "VIGA", mc.fb.TRELICA: "BANZO", mc.fb.BARRA: "PERFIL" if n.requadro else "CONTRAVENTAMENTO"}.get(n.apoio.elemento, "PERFIL")


def _para_fora(n: mc.No, v: mc.Peca) -> np.ndarray:
    """A direção da barra, do nó para a outra ponta."""
    d = v.R[:, 0]
    return d if float((np.mean([b.meio for b in n.dos(v)], 0) - n.ponto) @ d) > 0 else -d


def _perna(o, n: mc.No, forma) -> float:
    """A perna do filete da chapa no perfil: a do conjunto soldado ou, no banzo, a mínima da NBR 8800:2024, 6.2.6.2.1."""
    if n.apoio.elemento == mc.fb.TRELICA:
        return mc.fb.perna_no_banzo(forma, n.perfil_do_apoio.dados.perfil)
    return next((s.perna for m in o.f.marcas for s in getattr(m.peca, "soldas", ()) if s.peca == forma and s.perna), 0.0)


def _texto_da_chapa(o, n: mc.No, c) -> list:
    """«CH2», «Ch 129 × 218 × 9,5» e a solda."""
    dados = c.dados
    forma = getattr(dados, "chapa", None)                    # a da tesoura; a do conjunto soldado traz a marca
    marca = o.f.chapas.get(forma, "") if forma is not None else getattr(dados, "marca", "")
    forma = forma or next((k for k, m in o.f.chapas.items() if m == marca), None)
    if forma is None:
        return [marca] if marca else []
    if getattr(forma, "esticador", ""):                      # MET.39c: a peça comprada do cabo
        return [marca, *forma.texto().split(": ")]
    perna = _perna(o, n, forma)
    return [marca, f"Ch {_mm(forma.largura)} × {_mm(forma.altura)} × {_mm(forma.t)}", *([f"SOLDA {_mm(perna)} mm, 2 LADOS"] if perna else [])]


def _lado_livre(e, barras, x, y) -> float:
    """O lado das cotas da barra: o das outras barras do nó, não; com uma só, o de cima."""
    g = np.array([-e[1], e[0]])
    outras = sum((float(np.array([d @ x, d @ y]) @ g) for _v, d, *_r in barras), 0.0)
    if abs(outras) > 0.05:
        return -math.copysign(1.0, outras)
    return 1.0 if g[1] > 0 else -1.0


def _caixa(f: _Folha, pontos) -> tuple:
    ps = [f.p(p) for p in pontos]
    return min(p[0] for p in ps), min(p[1] for p in ps), max(p[0] for p in ps), max(p[1] for p in ps)


def _fim(n: mc.No, v: mc.Peca, s: float, x) -> float:
    """Até onde o perfil vai para o lado dele."""
    return max(s * float((q - n.ponto) @ x) for c in v.corpos if c.tipo == pd.PERFIL for fa in c.faces for q in fa)


def _eixo_x(p: mc.Peca, n: mc.No, x) -> float:
    s = p.local(n.ponto)[0]
    return float((p.ponto(s) - n.ponto) @ x)


def _alcanca(c: vs.Corpo, planos) -> bool:
    lo, hi = c.caixa
    meio, meia = (lo + hi) / 2, (hi - lo) / 2
    return all(float((meio - p) @ q) > -float(np.abs(q) @ meia) for p, q in planos)
