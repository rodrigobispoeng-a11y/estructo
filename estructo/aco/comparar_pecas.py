"""O que muda de uma peça de aço para outra (AS.2): duas peças do modelo, ou a peça de agora contra a que foi numerada. Sem Qt.

A `ficha` é a peça em números, nos eixos dela, simples de gravar no projeto. `comparar` vira a segunda peça nas posições em que ela se monta e
fica com a que dá menos diferenças. Tudo em mm e kg.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import pecas_exatas as px
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps

TOLERANCIA = 1.0                 # mm: as medidas das marcas arredondam ao milímetro
MESMA_CHAPA = 150.0              # mm: até esta distância, as duas chapas no mesmo plano são a mesma, que mudou
PAREDE = 40.0                    # mm: dois furos no mesmo eixo, mais perto do que isto, furam a mesma chapa do perfil
GIROS = ((1, 1, 1), (-1, -1, 1), (1, -1, -1), (-1, 1, -1))
SO_AQUI = "—"


@dataclass(frozen=True)
class Diferenca:
    o_que: str
    a: str
    b: str


# --- a ficha ------------------------------------------------------------------------------------------------------------
def _dec(v) -> float:
    return round(float(v), 1) + 0.0


def _parte(tipo: str, nome: str, aco: str, pontos, furos, t: float = 0.0, medidas=()) -> dict:
    p = np.asarray(pontos, float).reshape(-1, 3)
    return {"tipo": tipo, "nome": nome, "aco": aco, "t": _dec(t), "medidas": [_dec(x) for x in medidas],
            "caixa": [_dec(x) for par in zip(p.min(0), p.max(0)) for x in par],
            "furos": sorted([*(_dec(x) for x in f[0]), int(np.argmax(np.abs(f[1]))), _dec(f[2])] for f in furos)}


def _da_trelica(x) -> list[dict]:
    """As barras no plano da peça: a distância em planta à ponta mais baixa e a altura sobre ela."""
    o = min((p for _k, b in x.barras for p in (b.inicio, b.fim)), key=lambda p: (round(p[2], 3), round(p[0], 3), round(p[1], 3)))

    def no_plano(p):
        return 1000 * float(np.hypot(p[0] - o[0], p[1] - o[1])), 0.0, 1000 * (p[2] - o[2])
    saida = [_parte(pd.PERFIL, b.perfil, "", [no_plano(b.inicio), no_plano(b.fim)], (), medidas=(1000 * b.comprimento,)) for _k, b in x.barras]
    return saida + [_parte(pd.CHAPA, "", c.aco, [no_plano(v / 1000.0) for f in c.faces for v in f], (), c.espessura, (c.chapa.largura, c.chapa.altura))
                    for c in x.chapas]


def _do_conjunto(c) -> list[dict]:
    eixos = np.eye(3)

    def furos(lista):
        return [((f.s, f.u, f.v), eixos["suv".index(f.eixo)], f.d) for f in lista]
    return [_parte(pd.PERFIL, c.perfil, c.aco, np.concatenate(cs.faces_do_perfil(c)), furos(c.furos), medidas=(c.comprimento,)),
            *(_parte(pd.CHAPA, "", q.aco, np.concatenate(cs.faces_da_parte(q)), furos(q.furos), q.chapa.t, (q.chapa.largura, q.chapa.altura))
              for q in c.partes)]


def _da_geometria(g: px.Geometria) -> list[dict]:
    medidas = {id(p): (c.largura, c.altura) for p, c in g.chapas} | {id(p): (q.comprimento,) for p, q in g.perfis}
    return [_parte(p.tipo, p.nome if p.tipo == pd.PERFIL else "", p.aco, [v for f in p.faces for v in f], [(f[:3], f[3:6], f[6]) for f in p.furos],
                   p.espessura if p.tipo == pd.CHAPA else 0.0, medidas.get(id(p), ()))
            for p in g.peca.partes if p.faces]


def ficha(x, funcao: str) -> dict:
    """De uma peça de `aco.fabricacao` (conjunto pelos critérios, soldado no modelo, já detalhado, treliça) ou de uma chapa."""
    if hasattr(x, "contorno") and hasattr(x, "prefixo"):
        return {"funcao": funcao, "peso": _dec(x.peso), "chapa": [_dec(x.largura), _dec(x.altura), _dec(x.t)], "aco": x.aco,
                "furos": sorted([_dec(a), _dec(b), _dec(d)] for a, b, d in x.furos), "contorno": [[_dec(a), _dec(b)] for a, b in x.contorno]}
    recortes = getattr(x, "recortes", ())
    if isinstance(x, cs.Soldado):
        recortes = [r for p in x.partes for r in p.recortes]
        g = x.geometria()
        partes, peso, soldas = _da_geometria(g), g.peso, x.soldas
    elif isinstance(x, px.Exata):
        partes, peso, soldas = _da_geometria(x.geometria), x.peso, x.soldas
    elif hasattr(x, "barras"):
        partes, peso, soldas = _da_trelica(x), x.peso, ()
    else:
        from estructo.aco.fabricacao import pernas_dos_criterios
        partes, peso, soldas = _do_conjunto(x), x.peso, [cs.SoldaNoDetalhe(*p) for p in pernas_dos_criterios(x)]
    return {"funcao": funcao, "peso": _dec(peso), "partes": partes, "recortes": [[_dec(v) for v in r] for r in recortes],
            "soldas": sorted(_solda(s) for s in soldas)}


def _solda(s: cs.SoldaNoDetalhe) -> str:
    nome = s.peca if isinstance(s.peca, str) else f"Ch {_medidas((s.peca.largura, s.peca.altura, s.peca.t))}"
    return f"{nome}: {s.tipo.lower()}{f' de {_mm(s.perna)} mm' if s.tipo == ps.FILETE else ''}, {s.lados.lower()}, {f'{_mm(s.trecho)} mm a cada {_mm(s.passo)} mm, ' if s.passo else ''}{s.eletrodo}"


# --- a comparação -------------------------------------------------------------------------------------------------------
def _mm(v: float) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, 1 if abs(v - round(v)) > 0.05 else 0)


def _medidas(v) -> str:
    return " × ".join(map(_mm, v))


def _virada(partes: list[dict], giro) -> list[dict]:
    """A peça girada meia volta, com o começo do perfil principal em s = 0."""
    saida = []
    for p in partes:
        caixa = [v for k in range(3) for v in sorted(giro[k] * c for c in p["caixa"][2 * k:2 * k + 2])]
        saida.append({**p, "caixa": caixa, "furos": [[*(giro[k] * f[k] for k in range(3)), *f[3:]] for f in p["furos"]]})
    s0 = saida[0]["caixa"][0] if saida else 0.0
    for p in saida:
        p["caixa"] = [p["caixa"][0] - s0, p["caixa"][1] - s0, *p["caixa"][2:]]
        p["furos"] = [[f[0] - s0, *f[1:]] for f in p["furos"]]
    return saida


def _nome(p: dict) -> str:
    return f"Ch {_medidas((*p['medidas'], p['t']))}" if p["tipo"] == pd.CHAPA else p["nome"] or p["tipo"]


def _lugar(p: dict, total: float) -> str:
    s = (p["caixa"][0] + p["caixa"][1]) / 2
    return "na ponta do começo" if s <= 0 else "na outra ponta" if s >= total else f"a {_mm(s)} mm do começo"


def _meio(p: dict) -> np.ndarray:
    c = p["caixa"]
    return np.array([(c[0] + c[1]) / 2, (c[2] + c[3]) / 2, (c[4] + c[5]) / 2])


def _perto(a, b, sobra: float) -> bool:
    """O mesmo lugar, medido do começo ou da outra ponta da peça, que pode ter mudado de comprimento (`sobra`)."""
    d = np.abs(np.asarray(a, float) - np.asarray(b, float))
    return bool((d[1:] <= TOLERANCIA).all()) and (d[0] <= TOLERANCIA or abs(float(b[0]) - float(a[0]) - sobra) <= TOLERANCIA)


def _casar(a: list, b: list, iguais) -> tuple[list, list]:
    """O que sobra de cada lista depois de tirar os pares iguais."""
    b, sobram = list(b), []
    for x in a:
        k = next((k for k, y in enumerate(b) if iguais(x, y)), None)
        if k is None:
            sobram.append(x)
        else:
            b.pop(k)
    return sobram, b


def _dos_furos(furos) -> str:
    if not furos:
        return SO_AQUI
    por: dict[tuple, list] = {}
    for f in furos:
        por.setdefault((f[4], f[3]), []).append(f)
    textos = []
    for (d, _eixo), fs in sorted(por.items()):
        ss = list(dict.fromkeys(_mm(s) for s in sorted(round(f[0], 1) for f in fs)))
        textos.append(f"{len(fs)} × ø{_mm(d)} a " + ", ".join(ss[:4]) + ("…" if len(ss) > 4 else "") + " mm")
    return "; ".join(textos)


def _furos_iguais(sobra: float):
    def iguais(f, g) -> bool:
        if f[3] != g[3] or abs(f[4] - g[4]) > 0.5:
            return False
        p, q = list(f[:3]), list(g[:3])
        if abs(p[f[3]] - q[f[3]]) < PAREDE:                       # a mesma alma ou mesa, por qualquer das faces dela
            q[f[3]] = p[f[3]]
        return _perto(p, q, sobra)
    return iguais


def _entre(a: list[dict], b: list[dict]) -> list[Diferenca]:
    """As diferenças entre as partes, na mesma posição de montagem. A primeira de cada lista é a principal."""
    pa, pb = a[0], b[0]
    saida = []
    if _nome(pa) != _nome(pb):
        saida.append(Diferenca("Perfil principal" if pa["tipo"] == pd.PERFIL else "Chapa principal", _nome(pa), _nome(pb)))
    if pa["aco"] != pb["aco"]:
        saida.append(Diferenca("Aço", pa["aco"] or SO_AQUI, pb["aco"] or SO_AQUI))
    sobra = pb["caixa"][1] - pa["caixa"][1]
    if pa["tipo"] == pb["tipo"] == pd.PERFIL and abs(sobra) > TOLERANCIA / 2:
        saida.append(Diferenca("Comprimento", *(f"{_mm((p['medidas'] or p['caixa'][1:])[0])} mm" for p in (pa, pb))))

    def igual(x, y) -> bool:
        return (x["tipo"], x["nome"], x["aco"]) == (y["tipo"], y["nome"], y["aco"]) and len(x["furos"]) == len(y["furos"]) and \
            abs(x["t"] - y["t"]) < 0.05 and _mesmas(x, y) and _perto(_meio(x), _meio(y), sobra) and not any(_casar(x["furos"], y["furos"], _furos_iguais(sobra)))

    def _mesmas(x, y) -> bool:
        lados = [[p["caixa"][2 * k + 1] - p["caixa"][2 * k] for k in range(3)] for p in (x, y)]
        return all(abs(m - n) <= TOLERANCIA for m, n in zip(*lados))
    ra, rb = _casar(a[1:], b[1:], igual)
    for x in ra:
        # a mesma peça que mudou: do mesmo tipo e a mais perto, contando de qualquer das pontas
        def longe(y, x=x) -> float:
            d = _meio(y) - _meio(x)
            return float(min(np.linalg.norm(d), np.linalg.norm(d - (sobra, 0, 0))))
        par = min((y for y in rb if y["tipo"] == x["tipo"] and longe(y) < MESMA_CHAPA), key=longe, default=None)
        if par is None:
            saida.append(Diferenca(f"{x['tipo']} a mais na primeira", f"{_nome(x)}, {_lugar(x, pa["caixa"][1])}", SO_AQUI))
            continue
        rb.remove(par)
        antes = len(saida)
        if _nome(x) != _nome(par):
            saida.append(Diferenca(f"{x['tipo']} {_lugar(x, pa["caixa"][1])}", _nome(x), _nome(par)))
        if x["aco"] != par["aco"]:
            saida.append(Diferenca(f"Aço: {_nome(x)}", x["aco"] or SO_AQUI, par["aco"] or SO_AQUI))
        if len(saida) == antes and not _perto(_meio(x), _meio(par), sobra):
            saida.append(Diferenca(f"Posição: {_nome(x)}", _onde(x), _onde(par)))
        elif len(saida) == antes:
            fa, fb = _casar(x["furos"], par["furos"], _furos_iguais(sobra))
            saida.append(Diferenca(f"Furos: {_nome(x)}", _dos_furos(fa), _dos_furos(fb)))
    saida += [Diferenca(f"{y['tipo']} a mais na segunda", SO_AQUI, f"{_nome(y)}, {_lugar(y, pb["caixa"][1])}") for y in rb]
    fa, fb = _casar(pa["furos"], pb["furos"], _furos_iguais(sobra))
    if fa or fb:
        saida.append(Diferenca("Furos da peça principal", _dos_furos(fa), _dos_furos(fb)))
    return saida


def _onde(p: dict) -> str:
    s, u, v = _meio(p)
    return f"a {_mm(round(s, 1))} mm do começo, {_mm(round(u, 1))} mm na largura e {_mm(round(v, 1))} mm na altura"


def _das_chapas(a: dict, b: dict) -> list[Diferenca]:
    saida = []
    if any(abs(x - y) > 0.05 for x, y in zip(a["chapa"], b["chapa"])):
        saida.append(Diferenca("Medidas", _medidas(a["chapa"]), _medidas(b["chapa"])))
    if a["aco"] != b["aco"]:
        saida.append(Diferenca("Aço", a["aco"], b["aco"]))
    largura, altura, _t = b["chapa"]
    melhor = None
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        q = [[x if sx > 0 else round(largura - x, 1), y if sy > 0 else round(altura - y, 1), d] for x, y, d in b["furos"]]
        fa, fb = _casar(a["furos"], q, lambda f, g: all(abs(m - n) <= TOLERANCIA for m, n in zip(f, g)))
        melhor = min((x for x in (melhor, (len(fa) + len(fb), fa, fb)) if x), key=lambda x: x[0])
    if melhor[0]:
        def texto(fs):
            return "; ".join(f"ø{_mm(d)} em ({_mm(x)}; {_mm(y)})" for x, y, d in sorted(fs)[:6]) + ("…" if len(fs) > 6 else "") if fs else SO_AQUI
        saida.append(Diferenca("Furos", texto(melhor[1]), texto(melhor[2])))
    if not saida:
        def perto(p, q):
            return all(abs(m - n) <= TOLERANCIA for m, n in zip(p, q))
        giros = [_casar(a["contorno"], [[x if sx > 0 else largura - x, y if sy > 0 else altura - y] for x, y in b["contorno"]], perto)
                 for sx in (1, -1) for sy in (1, -1)]
        ca, cb = min(giros, key=lambda g: len(g[0]) + len(g[1]))
        if ca or cb:
            saida.append(Diferenca("Contorno", *("cantos em " + "; ".join(f"({_mm(x)}; {_mm(y)})" for x, y in c[:6]) if c else SO_AQUI for c in (ca, cb))))
    return saida


def _do_recorte(r) -> tuple[float, float, float]:
    """Comprimento, altura e raio do canto, ao milímetro. A ficha de antes da MET.29g não tem o raio: a peça dela saiu com o canto vivo."""
    return round(r[1] - r[0], 0), round(r[3] - r[2], 0), round(r[4], 0) if len(r) > 4 else 0.0


def _texto_do_recorte(r, com_raio: bool) -> str:
    return _medidas(r[:2]) + ("" if not com_raio else f", raio de {_mm(r[2])} mm" if r[2] else ", canto vivo")


def comparar(a: dict, b: dict) -> list[Diferenca]:
    """O que a segunda ficha tem de diferente da primeira; vazia quando os números das duas são os mesmos."""
    saida = [Diferenca("Função", a["funcao"], b["funcao"])] if a.get("funcao") != b.get("funcao") else []
    if ("chapa" in a) != ("chapa" in b):
        return [*saida, Diferenca("Tipo", *("chapa" if "chapa" in x else "peça ou conjunto" for x in (a, b)))]
    if "chapa" in a:
        saida += _das_chapas(a, b)
    elif a.get("partes") and b.get("partes"):
        fixa = _virada(a["partes"], GIROS[0])
        saida += min((_entre(fixa, _virada(b["partes"], g)) for g in GIROS), key=len)
        ra, rb = (sorted(map(_do_recorte, x.get("recortes", ()))) for x in (a, b))
        if ra != rb:
            com_raio = any(r[2] for r in (*ra, *rb))
            saida.append(Diferenca("Recortes", *("; ".join(_texto_do_recorte(r, com_raio) for r in rs) or SO_AQUI for rs in (ra, rb))))
        sa, sb = Counter(a.get("soldas", ())), Counter(b.get("soldas", ()))
        if sa != sb:
            saida.append(Diferenca("Soldas", *("; ".join(f"{n}× {t}" for t, n in (x - y).items()) or SO_AQUI for x, y in ((sa, sb), (sb, sa)))))
    if abs(a.get("peso", 0.0) - b.get("peso", 0.0)) > 0.05:
        saida.append(Diferenca("Peso", f"{_mm(a['peso'])} kg", f"{_mm(b['peso'])} kg"))
    return saida


def resumo(diferencas: list[Diferenca], maximo: int = 2) -> str:
    """«Comprimento: 5.980 mm → 6.180 mm», para uma linha de tabela."""
    if not diferencas:
        return "medidas iguais ao milímetro; muda a posição de furo, recorte ou corte de ponta"
    textos = [f"{d.o_que}: {d.a} → {d.b}" for d in diferencas[:maximo]]
    return "; ".join(textos) + (f" e mais {len(diferencas) - maximo}" if len(diferencas) > maximo else "")
