"""As ligações do modelo do Tekla no edifício (TK.5, D-3331): chapas, parafusos, chumbadores e soldas. Sem Qt.

Entram como peças soltas, também as que uma macro do Tekla fez: a macro não diz os parâmetros da ligação do Estructo que faria o mesmo. O nome e
o número dela vão na lista do que entrou, com o tipo daqui que corresponde (`componentes`).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np
from shapely.geometry import Polygon

from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import perfis as tp
from estructo.tekla.componentes import equivalente
from estructo.tekla.vinculo import chave_da_peca

RETANGULAR = 0.0005       # m: dois pontos seguidos do contorno mais perto que isto são um só
ARCO = 4                  # lados de cada canto arredondado
CLASSES = (("490", "ASTM A490"), ("10.9", "ASTM A490"), ("307", "ASTM A307"), ("325", "ASTM A325"), ("8.8", "ASTM A325"))
TOTAL, PARCIAL = ("BEVEL", "V_BUTT", "J_BUTT", "U_BUTT", "SQUARE_BUTT"), ("PARTIAL", "BROAD_ROOT")


def montar(r) -> None:
    donos = {p.dados["guid"]: i for i, pecas in r.origem.items() for p in pecas if p.dados.get("guid")}
    r.de_quem = donos
    for p in r.chapas:
        c = _chapa(r, p)
        if c is None:
            r.fora["chapas de aço que não são planas"] += 1
            continue
        r.origem[c.id] = [p]
        if p.dados.get("guid"):
            donos[p.dados["guid"]] = c.id
        r.e.chapas_metalicas.append(c)
    _chumbadores(r)
    _parafusos(r)
    _soldas(r)
    for campo, prefixo in ps.PREFIXOS.items():
        _numerar(getattr(r.e, campo), prefixo)
    _componentes(r)


def _numerar(lista, prefixo: str) -> None:
    usados, repetidos, k = set(), [], 1
    for x in lista:
        if not x.nome.strip() or x.nome in usados:
            repetidos.append(x)
        else:
            usados.add(x.nome)
    for x in repetidos:
        while f"{prefixo}{k}" in usados:
            k += 1
        x.nome = f"{prefixo}{k}"
        usados.add(x.nome)


# --- chapas -------------------------------------------------------------------------------------------------------------
def _m(p) -> np.ndarray:
    return np.array(p, float) / 1000.0


def _chapa(r, p) -> ps.ChapaMetalica | None:
    d = p.dados
    if d.get("classe") == "ContourPlate":
        pontos = _cantos(d.get("contorno", ()))
        t = float(d.get("height") or 0.0) or _espessura(d.get("perfil"))
    else:                                                                # a chapa lançada como barra: o comprimento e o maior lado da seção
        a, b = (_m(q) for q in (d["linha"][0], d["linha"][-1]))
        lados = [float(d.get(k) or 0.0) for k in ("height", "width")]
        t, largura = min(lados), max(lados) / 1000.0
        x = (b - a) / np.linalg.norm(b - a)
        y = np.array(d["eixo_y"], float)
        v = y if lados[0] >= lados[1] else np.cross(x, y)
        pontos = [a - v * largura / 2, b - v * largura / 2, b + v * largura / 2, a + v * largura / 2]
    if len(pontos) < 3 or t <= 0:
        return None
    n = sum(np.cross(q - pontos[0], s - pontos[0]) for q, s in zip(pontos[1:], pontos[2:]))
    if np.linalg.norm(n) < 1e-7:
        return None
    n = n / np.linalg.norm(n)
    if max(abs(float((q - pontos[0]) @ n)) for q in pontos) > 0.001:
        return None
    u = max((b - a for a, b in zip(pontos, (*pontos[1:], pontos[0]))), key=lambda q: round(float(np.linalg.norm(q)), 4))
    u = u / np.linalg.norm(u)
    v, o = np.cross(n, u), pontos[0]
    contorno = [(round(float((q - o) @ u), 6) + 0.0, round(float((q - o) @ v), 6) + 0.0) for q in pontos]
    # o plano do contorno pode estar no meio ou numa das faces
    fora = float((_m(d["centro"]) - o) @ n) if d.get("centro") and any(d["centro"]) else 0.0
    posicao = ps.CENTRADA if abs(fora) < t / 4000.0 else ps.FRENTE if fora > 0 else ps.ATRAS
    furos = []
    for c in d.get("cortes", ()):
        if c.get("classe") == "Beam" and (c.get("tipo_perfil") or "").upper() == "RU" and len(c.get("linha", ())) > 1:
            a, b = (_m(q) for q in (c["linha"][0], c["linha"][-1]))
            if np.linalg.norm(np.cross(b - a, n)) < 0.01 * np.linalg.norm(b - a):
                q = (a + b) / 2 - o
                furos.append((round(float(q @ u), 6) + 0.0, round(float(q @ v), 6) + 0.0, float(c.get("height") or c.get("width") or 0.0)))
                continue
        if c.get("classe") == "ContourPlate" and (novo := _recortada(contorno, c, o, u, v)):
            contorno = novo
        else:
            r.avisos.append(f"{p.nome}: um corte da chapa não veio.")
    c = ps.ChapaMetalica(p.nome or "", origem=_t(o), u=_t(u), v=_t(v), contorno=contorno, espessura=round(t, 2), aco=_aco(r, d.get("material", "")),
                         furos=furos, posicao=posicao)
    if list(ps._erros_da_chapa(c)):  # noqa: SLF001
        return None
    return c


def _t(v) -> tuple:
    return tuple(round(float(c), 9) + 0.0 for c in v)


def _espessura(perfil) -> float:
    digitos = "".join(c if c.isdigit() or c == "." else " " for c in str(perfil or "")).split()
    return float(digitos[0]) if digitos else 0.0


def _cantos(contorno) -> list[np.ndarray]:
    """Os vértices, com os cantos chanfrados ou arredondados desenhados."""
    p = [_m(q["p"]) for q in contorno]
    saida = []
    for k, q in enumerate(contorno):
        antes, depois = p[k - 1] - p[k], p[(k + 1) % len(p)] - p[k]
        a, b = (float(np.linalg.norm(w)) for w in (antes, depois))
        x, y, tipo = float(q.get("x") or 0.0) / 1000.0, float(q.get("y") or 0.0) / 1000.0, str(q.get("chanfro") or "")
        if min(a, b) < RETANGULAR:
            continue
        if tipo == "CHAMFER_LINE" and x > 0:
            saida += [p[k] + antes / a * min(x, a), p[k] + depois / b * min(y or x, b)]
        elif tipo == "CHAMFER_ROUNDING" and x > 0:
            meio = math.acos(max(-1.0, min(1.0, float(antes @ depois) / a / b))) / 2
            recuo = min(x / math.tan(meio), a, b)
            raio = recuo * math.tan(meio)
            bissetriz = antes / a + depois / b
            c = p[k] + bissetriz / np.linalg.norm(bissetriz) * raio / math.sin(meio)
            i, j = p[k] + antes / a * recuo - c, p[k] + depois / b * recuo - c
            abre = math.pi - 2 * meio
            saida += [c + (math.sin((1 - s) * abre) * i + math.sin(s * abre) * j) / math.sin(abre) for s in np.linspace(0.0, 1.0, ARCO + 1)]
        else:
            saida.append(p[k])
    return saida


def _recortada(contorno, corte, o, u, v) -> list | None:
    """O contorno sem o recorte da borda; None se ele abre um furo ou divide a chapa."""
    q = [(float((_m(c["p"]) - o) @ u), float((_m(c["p"]) - o) @ v)) for c in corte.get("contorno", ())]
    n = np.cross(u, v)
    if len(q) < 3 or max(abs(float((_m(c["p"]) - o) @ n)) for c in corte["contorno"]) > float(corte.get("height") or 0.0) / 2000.0 + 0.001:
        return None
    resta = Polygon(contorno).difference(Polygon(q).buffer(0))
    if resta.geom_type != "Polygon" or resta.is_empty or resta.interiors:
        return None
    return [(round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y in resta.exterior.coords[:-1]]


def _aco(r, material: str) -> str:
    from estructo.aco.materiais import ACOS
    from estructo.modelo.ligacoes_modelo import ACOS as DAS_CHAPAS
    chave = tp._chave(material)  # noqa: SLF001
    for a in (*DAS_CHAPAS, *(a.nome for a in ACOS)):
        if chave in (tp._chave(a), tp._chave(tp.aco_no_tekla(a, None))):  # noqa: SLF001
            return a
    r.trocados[material or "sem material"] = "ASTM A36"
    return "ASTM A36"


# --- parafusos e chumbadores --------------------------------------------------------------------------------------------
def _diametro(r, mm: float) -> str:
    from estructo.aco.fabricacao import PARAFUSOS
    nome = min(PARAFUSOS, key=lambda n: abs(PARAFUSOS[n][0] - mm))
    if abs(PARAFUSOS[nome][0] - mm) > 0.3:
        r.trocados[f"parafuso de {mm:g} mm"] = nome
    return nome


def _chumbadores(r) -> None:
    grupos = defaultdict(list)
    for p in r.chumbadores:
        grupos[p.elemento or p.dados.get("guid")].append(p)
    for pecas in grupos.values():
        pontas = []
        for p in pecas:
            d = p.dados
            pontos = [_m(q["p"]) for q in d["contorno"]] if d.get("contorno") else [_m(d["linha"][0]), _m(d["linha"][-1])]
            pontas.append((pontos[0], pontos[1], len(pontos) > 2))
        desce = pontas[0][1] - pontas[0][0]
        w = desce / np.linalg.norm(desce)
        diametro = float(pecas[0].dados.get("height") or 0.0) or _espessura(pecas[0].dados.get("perfil"))
        gancho = pontas[0][2]
        g = ps.ParafusosMetalicos(pecas[0].nome or "", lugares=[_t(a) for a, _b, _g in pontas], direcao=_t(w), diametro=_diametro(r, diametro),
                                  classe=_aco(r, pecas[0].dados.get("material", "")), tipo=ps.GANCHO if gancho else ps.QUIMICO,
                                  embutimento=round(1000.0 * float(np.linalg.norm(desce)), 1))
        _na_chapa(r, g)
        r.origem[g.id] = pecas
        r.e.parafusos_metalicos.append(g)


def _na_chapa(r, g) -> None:
    """O lugar do chumbador é na chapa que ele prende, e o embutimento conta dela para baixo: a peça não diz a espessura do graute."""
    w = np.array(g.direcao)
    for c in r.e.chapas_metalicas:
        if abs(float(w @ np.array(c.normal))) < 0.99:
            continue
        forma = Polygon(c.contorno)
        from shapely.geometry import Point
        if all(forma.contains(Point(c.no_plano(q)[:2])) for q in g.lugares):
            meio = sum(c.faixa) / 2
            novos = [np.array(c.ponto(*c.no_plano(q)[:2], meio)) for q in g.lugares]
            desce = float((novos[0] - np.array(g.lugares[0])) @ w) + c.espessura / 2000.0
            if 0.0 < 1000.0 * desce < g.embutimento:
                g.lugares, g.embutimento = [_t(q) for q in novos], round(g.embutimento - 1000.0 * desce, 1)
                return


def _parafusos(r) -> None:
    grupos: dict[str, ps.ParafusosMetalicos] = {}
    for b in r.dados.get("parafusos", ()):
        if b.get("so_furo") or not b.get("pontos"):
            r.fora["grupos de furos sem parafuso"] += 1
            continue
        elemento = chave_da_peca(b.get("id"))[0]
        lugares = [_t(_m(q)) for q in b["pontos"]]
        g = grupos.get(elemento) if elemento else None
        if g is not None:
            g.lugares += lugares
            r.grupos[g.id].append(b)
            continue
        norma = str(b.get("norma") or "").upper()
        classe = next((c for texto, c in CLASSES if texto in norma), "")
        if not classe:
            r.trocados[f"parafuso {b.get('norma') or 'sem norma'}"] = classe = "ASTM A325"
        w = np.array(b["direcao"], float)
        g = ps.ParafusosMetalicos(str(b.get("nome") or ""), lugares=lugares, direcao=_t(w / np.linalg.norm(w)), diametro=_diametro(r, float(b["diametro"])),
                                  classe=classe)
        r.grupos[g.id] = [b]
        if elemento:
            grupos[elemento] = g
        r.e.parafusos_metalicos.append(g)


# --- soldas -------------------------------------------------------------------------------------------------------------
def _soldas(r) -> None:
    grupos: dict[str, ps.SoldaMetalica] = {}
    for w in r.dados.get("soldas", ()):
        a, b = r.de_quem.get(w.get("principal")), r.de_quem.get(w.get("secundaria"))
        if not a or not b:
            r.fora["soldas em peças que não entraram"] += 1
            continue
        if a == b:
            continue                                                     # dois trechos do mesmo elemento
        elemento = chave_da_peca(w.get("id"))[0]
        s = grupos.get(elemento) if elemento else None
        if s is not None and s.principal == a:
            if b not in s.secundarias:
                s.secundarias.append(b)
            r.grupos[s.id].append(w)
            continue
        tipo = str(w.get("tipo") or "")
        s = ps.SoldaMetalica(str(w.get("nome") or ""), principal=a, secundarias=[b], uniao=ps.OBRA if w.get("obra") else ps.FABRICA, tipo=_tipo(tipo),
                             perna=min(50.0, round(float(w.get("perna") or 0.0), 2)),
                             lados=ps.CONTORNO if w.get("contorno") else ps.DOIS_LADOS if float(w.get("perna_embaixo") or 0.0) > 0 else ps.UM_LADO,
                             eletrodo=next((e for e in ps.ELETRODOS if e in str(w.get("eletrodo"))), ps.ELETRODOS[0]))
        r.grupos[s.id] = [w]
        if elemento:
            grupos[elemento] = s
        r.e.soldas_metalicas.append(s)


def _tipo(tipo: str) -> str:
    if any(t in tipo for t in PARCIAL):
        return ps.PARCIAL
    return ps.TOTAL if any(t in tipo for t in TOTAL) else ps.FILETE


# --- as macros do Tekla -------------------------------------------------------------------------------------------------
def _componentes(r) -> None:
    feitas = {}
    for d in (*r.dados.get("pecas", ()), *r.dados.get("parafusos", ()), *r.dados.get("soldas", ())):
        c = d.get("componente")
        if c and c.get("guid"):
            feitas[c["guid"]] = (int(c.get("numero") or 0), str(c.get("nome") or ""))
    if not feitas:
        return
    itens = []
    for (numero, nome), n in sorted(Counter(feitas.values()).items(), key=lambda q: (-q[1], q[0])):
        tipo = equivalente(numero, nome)
        rotulo = f"{nome} ({numero})" if numero > 0 else nome or "sem nome"
        itens.append(f"{n} × {rotulo}" + (f", aqui «{tipo}»" if tipo else ""))
    r.avisos.append("Ligações feitas com componentes do Tekla, que entraram como chapas, parafusos e soldas soltas: " + "; ".join(itens[:20])
                    + (f" e mais {len(itens) - 20}" if len(itens) > 20 else "") + ".")
