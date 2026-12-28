"""As macros da viga em assento e da viga por cima do apoio no 3D (MET.14k3), com viga de nível ou inclinada. Sem Qt.

A ligação é a mesma da calculadora: `aco.ligacao_assento` sugere as medidas e monta as peças num sistema próprio, com o eixo da viga em Z = 0 na face do pilar ou
no eixo do apoio. Aqui se lê o encontro no modelo, monta-se a ligação com os perfis e a inclinação dele e leva-se o resultado ao lugar. O pilar que apoia a viga por
baixo acaba na tampa, e a viga passa ou acaba em cima dela.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_tipos as lt
from estructo.aco import materiais as mt
from estructo.aco.fabricacao import PARAFUSOS
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.ligacoes_metalicas import ALEM, ESQUADRO, Feito, Vista, _conferir_furos, _Obra, _retangulo, _uni
from estructo.geometria.solidos_metalicos import ALCANCE, ESTICA
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

VIGA, PILAR = "Viga", "Pilar"                               # os nomes das barras dentro da montagem
ENCAIXE = 0.0015                                            # m: da viga ao que está embaixo dela, e entre as duas vigas do mesmo apoio
NO_EIXO = 0.005                                             # m, do eixo da viga ao do pilar, em planta
FURO_PADRAO = 2.5                                           # mm além do parafuso; acima disto, e do furo que o 3D faz para o diâmetro, ele é alargado
FORA_DO_EIXO = "não passa por cima do eixo"
SEGUE = 0.50                                                # m além do eixo do apoio, para a viga continuar do outro lado
IGUAL = 0.0002                                              # m: diferença que não é diferença
DE_NIVEL = 0.05                                             # graus: abaixo disto a viga é horizontal
MESMA_CANTONEIRA = 0.25                                     # mm: a de 1/4" se calcula com 6,3 mm
PARALELAS = 0.99995                                         # cosseno

COMO = {lm.NA_CANTONEIRA: ass.CANTONEIRA, lm.NO_CONSOLE: ass.CONSOLE, lm.NA_CHAPA: ass.CHAPA}
TRAVAS = {lm.TRAVA_PARAFUSADA: ass.PARAFUSADA, lm.TRAVA_SOLDADA: ass.SOLDADA, lm.SEM_TRAVA: ass.SEM}
# o parâmetro da macro, de quem é a medida (p: `Parametros`, q: `Assento`) e qual
DOS_DOIS = (("espessura", "p", "t_chapa"), ("t_enrijecer_viga", "q", "enrijecedor"), ("x_enrijecer_viga", "q", "enrijecedor_x"), ("t_enrijecedor", "p", "enrijecedores"),
            ("chanfro_enrijecedor", "p", "chanfro"))
MEDIDAS = {
    lm.ASSENTO: (("folga", "p", "folga"), ("largura", "q", "largura"), ("projecao", "q", "projecao"), ("altura", "q", "altura"), ("t_nervura", "q", "nervura"),
                 ("entre_nervuras", "q", "entre_nervuras"), ("ponta", "q", "ponta"), ("t_mesa_baixo", "q", "mesa_baixo"), ("trava_aba", "q", "trava_aba"),
                 ("trava_t", "q", "trava_t"), ("trava_largura", "q", "trava_largura"), ("trava_furo", "q", "trava_furo"), ("trava_gabarito", "q", "trava_gabarito"), *DOS_DOIS),
    lm.SOBRE: (("comprimento", "p", "placa_x"), ("largura", "p", "placa_y"), ("sobra", "q", "sobra"), ("entre_vigas", "q", "entre_vigas"), *DOS_DOIS)}
PERNAS = (("perna_mesa", "solda_mesa"), ("perna", "solda_alma"))
SIGLAS = ((ass.TAMPA, "CH"), (ass.CALCO, "CH"), (ass.CHAPA_DO_ASSENTO, "CH"), (ass.NERVURA, "NV"), (ass.MESA_DO_CONSOLE, "MB"), (ass.DA_VIGA, "EV"), (ass.DO_APOIO, "EA"))


# --- da macro à calculadora -----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Encontro:
    """O que o modelo diz da ligação: perfis, onde a viga se apoia e a inclinação dela."""
    viga: str
    apoio: str
    onde: str                                               # lt.MESA, lt.ALMA, lt.NO_TOPO ou lt.NA_MESA_DA_VIGA
    inclinacao: float = 0.0                                 # graus, como em `Assento`
    segue: bool = True
    duas: bool = False
    outra: str = ""                                         # o perfil da segunda viga, quando não é o mesmo
    girado: bool = False
    vao: float = 0.0                                        # mm, entre a viga de cima e a de apoio, que é o calço


def _barra(nome: str, perfil: str) -> lt.Barra:
    return lt.barra_do_perfil(nome, perfil, mt.aco("ASTM A572 Gr. 50"))


def medidas(tipo: str, v: dict, e: Encontro, auto: dict | None = None) -> lt.Parametros:
    """Os `Parametros` da calculadora com o que o usuário pediu; em `auto`, o que ele deixou em aberto."""
    vale, auto = lm.valendo(tipo, v), {} if auto is None else auto
    tem = lambda c: c in vale and bool(v[c])  # noqa: E731
    d = PARAFUSOS[v["diametro"]][0] if v["diametro"] != lm.AUTOMATICO else 22.2
    enrijecer = 1.0 if tem("enrijecer_viga") else 0.0       # a espessura sai com as medidas usuais
    if tipo == lm.ASSENTO:
        q = ass.Assento(COMO[v["como"]], soldada="prender" in vale and v["prender"] == lm.SOLDADA, nervuras=int(v["nervuras"]), mesa_baixo=float(tem("mesa_baixo")),
                        nas_mesas=e.onde == lt.ALMA and v["nas_mesas"], trava=TRAVAS[v["trava"]], enrijecedor=enrijecer, inclinacao=e.inclinacao)
        if e.inclinacao and q.como == ass.CANTONEIRA:
            raise LigacaoInvalida("a cantoneira tem as abas em esquadro e não acompanha a viga inclinada: use o console ou a chapa grossa")
    else:
        q = ass.Assento(enrijecedor=enrijecer, inclinacao=e.inclinacao, segue=e.segue, duas=e.duas, outra=e.outra, girado=e.girado, calco=e.vao > 1000 * ENCAIXE,
                        entre_vigas=10.0 if v["entre_vigas"] is None else v["entre_vigas"])
    p = lt.sugerir(lt.ASSENTO if tipo == lm.ASSENTO else lt.SOBRE, _barra(VIGA, e.viga), _barra(PILAR, e.apoio), d_max=d, apoio=e.onde, assento=q)
    q = p.assento
    p.casos = {"Geometria": (0.0,) * 6}
    if tipo == lm.ASSENTO and v["folga"] is not None:
        p = ass.com_folga(p, float(v["folga"]))
        q = p.assento
    if tipo == lm.ASSENTO or e.onde != lt.NA_MESA_DA_VIGA:
        p.enrijecedores = lt._chapa(p.t_chapa) if tem("enrijecer") else 0.0  # noqa: SLF001
    elif not tem("enrijecer"):
        p.enrijecedores = 0.0
    if q.calco:
        p.t_chapa = e.vao
    for chave, dono, campo in MEDIDAS[tipo]:
        if chave in vale:
            dela = p if dono == "p" else q
            auto[chave] = getattr(dela, campo)
            if v[chave] is not None:
                setattr(dela, campo, float(v[chave]))
    if q.como == ass.CANTONEIRA and tipo == lm.ASSENTO:     # o catálogo tem as de abas iguais
        if v["projecao"] is None:
            pede = max(q.altura, q.projecao)                # a folga maior afasta os furos: passa à aba comercial seguinte
            q.projecao = next((a for a in lt.ABAS_COMERCIAIS if a >= pede - 0.05), pede)
        q.altura = q.projecao
        auto["projecao"] = q.projecao
    if q.calco and abs(p.t_chapa - e.vao) > 1000 * ENCAIXE:
        raise LigacaoInvalida(f"entre as duas vigas há {e.vao:.1f} mm, e o calço pedido tem {p.t_chapa:.1f} mm: mude a altura da viga ou deixe a espessura vazia".replace(".", ","))
    for chave, campo in PERNAS:
        auto[chave] = round(2 ** 0.5 * getattr(p, campo), 1)
        if v[chave] is not None:
            setattr(p, campo, v[chave] / 2 ** 0.5)
    _furos(tipo, p, v, vale, auto)
    return p


def _filas(v: dict, linhas: str, passos: str, atuais: list[float]) -> list[float]:
    """Os espaçamentos entre as filas pedidas; sem pedido, os das medidas usuais."""
    n = v[linhas] or (len(v[passos].split(";")) + 1 if v[passos] else len(atuais))
    if v[passos]:
        return lm.passos(v[passos], n - 1)
    vaos = [b - a for a, b in zip(atuais, atuais[1:])]
    return vaos if n == len(atuais) else [vaos[0] if vaos else 75.0] * (n - 1)


def _texto(vaos) -> str:
    return "; ".join(f"{x:g}".replace(".", ",") for x in vaos)


def _furos(tipo: str, p: lt.Parametros, v: dict, vale: set, auto: dict) -> None:
    diametro = v["diametro"] if v["diametro"] != lm.AUTOMATICO else min(PARAFUSOS, key=lambda k: abs(PARAFUSOS[k][0] - p.furos.d))
    d, furo = PARAFUSOS[diametro][:2]
    auto["diametro"] = diametro
    xs, ys = (sorted({q[k] for q in p.furos.posicoes}) for k in (0, 1))
    vaos = _filas(v, "linhas", "passos", xs)
    borda = v.get("borda")
    if tipo == lm.ASSENTO:
        comeco = xs[0] if borda is None else borda
        auto["borda"] = xs[0]
    else:
        comeco = -sum(vaos) / 2                             # de um lado e do outro do eixo do apoio
    xs = [comeco + sum(vaos[:k]) for k in range(len(vaos) + 1)]
    auto.update(linhas=len(xs), gabarito=ys[-1] - ys[0], **({"passos": _texto(vaos)} if vaos else {}))
    y = (v["gabarito"] or auto["gabarito"]) / 2
    comum = {"d": d, "classe": v["classe"], "folga": furo - d}
    p.furos = replace(p.furos, posicoes=[(x, k * y) for x in xs for k in (-1, 1)], **comum)
    if tipo != lm.ASSENTO or not p.furos_mesa.posicoes:
        return
    zs, ys = sorted({q[1] for q in p.furos_mesa.posicoes}), sorted({q[0] for q in p.furos_mesa.posicoes})
    vaos = _filas(v, "linhas_no_pilar", "passos_no_pilar", zs)
    auto.update(furo_no_pilar=zs[0], gabarito_no_pilar=ys[-1] - ys[0], linhas_no_pilar=len(vaos) + 1, **({"passos_no_pilar": _texto(vaos)} if vaos else {}))
    z, y = v["furo_no_pilar"] or zs[0], (v["gabarito_no_pilar"] or ys[-1] - ys[0]) / 2
    p.furos_mesa = replace(p.furos_mesa, posicoes=[(k * y, z + sum(vaos[:i])) for i in range(len(vaos) + 1) for k in (-1, 1)], **comum)


def montar(tipo: str, v: dict, e: Encontro, auto: dict | None = None) -> tuple[lt.Parametros, mef.Ligacao]:
    try:
        p = medidas(tipo, v, e, auto)
        return p, lt.montar(p)
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None


def _alargado(d: float, folga: float) -> bool:
    """O 3D só faz o furo padrão, que no parafuso de 1 1/2" tem 3,9 mm de folga."""
    return folga > max([FURO_PADRAO, *(furo - x + 0.1 for x, furo, *_r in PARAFUSOS.values() if abs(x - d) < 0.5)])


def difere(p: lt.Parametros, v: dict, e: Encontro) -> str:
    """O que a macro com os parâmetros `v`, no encontro `e`, montaria diferente da ligação calculada `p`; vazio quando é a mesma."""
    if abs(e.inclinacao - p.assento.inclinacao) > DE_NIVEL:
        de = lambda a: f"está inclinada {a:.2f}°".replace(".", ",") if a else "está de nível"  # noqa: E731
        return f"a viga {de(e.inclinacao)} no modelo, e a do cálculo {de(p.assento.inclinacao)}"
    try:
        g, h = lt.montar(p), montar(lm.ASSENTO if p.tipo == lt.ASSENTO else lm.SOBRE, v, e)[1]
        if p.tipo == lt.ASSENTO and p.assento.como == ass.CANTONEIRA:
            perfil_da_cantoneira(p.assento.projecao, p.assento.altura, p.t_chapa)
        if ass.tem_trava(p.assento):
            perfil_da_cantoneira(p.assento.trava_aba, p.assento.trava_aba, p.assento.trava_t)
    except (LigacaoInvalida, mef.LigacaoInvalida) as erro:
        return str(erro)
    peca = lambda x: (x.nome, np.vstack([*x.poligonos, [[x.t] * 3]]))  # noqa: E731
    parafuso = lambda b: ((b.pecas, b.classe, b.atrito, _alargado(b.d, b.folga)), np.array([*b.centro, b.d / 1000]))  # noqa: E731
    for o_que, a, b in (("as chapas", map(peca, g.pecas), map(peca, h.pecas)),
                        ("os parafusos", map(parafuso, g.parafusos), map(parafuso, h.parafusos)),
                        ("as soldas", [((w.de, w.na), np.array([w.perna / 1000])) for w in g.soldas], [((w.de, w.na), np.array([w.perna / 1000])) for w in h.soldas])):
        a, b = list(a), list(b)
        if len(a) != len(b) or any(m != n or x.shape != y.shape or np.abs(x - y).max() > IGUAL for (m, x), (n, y) in zip(a, b)):
            return f"{o_que} sairiam diferentes das calculadas" if o_que != "os parafusos" else "os parafusos sairiam diferentes dos calculados"
    return ""


# --- da montagem ao modelo --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Lugar:
    """Do sistema da montagem ao edifício: gira com os eixos e leva o ponto `de` ao ponto `para`."""
    E: np.ndarray                                           # colunas: X, Y e Z da montagem
    de: np.ndarray
    para: np.ndarray

    def ponto(self, p) -> np.ndarray:
        return self.para + self.E @ (np.asarray(p, float) - self.de)


def _sigla(nome: str, usadas: set[str]) -> str:
    sigla, k = next((s for n, s in SIGLAS if nome.startswith(n)), "EN"), 1
    while (chave := f"{sigla}{k if sigla != 'CH' or k > 1 else ''}") in usadas:
        k += 1
    usadas.add(chave)
    return chave


def _chapa(f: Feito, chave: str, x: mef.Peca, lugar: _Lugar, aco: str) -> None:
    n = x.normal
    v = lt.Z - float(lt.Z @ n) * n                          # v sobe ou, na chapa deitada, sai do apoio: no desenho ela aparece como se vê
    v = _uni(v) if np.linalg.norm(v) > 0.6 else _uni(lt.X - float(lt.X @ n) * n)
    u = np.cross(v, n)
    pontos = x.poligonos[0]
    origem = pontos.mean(0)
    contorno = [(round(1000 * float((p - origem) @ u), 3), round(1000 * float((p - origem) @ v), 3)) for p in pontos]
    if ps._area(contorno) < 0:  # noqa: SLF001
        contorno.reverse()
    f.chapa(chave, lugar.ponto(origem), lugar.E @ u, lugar.E @ v, contorno, 1000 * x.t, aco)


def perfil_da_cantoneira(aba: float, outra: float, t: float) -> str:
    """O nome no catálogo da cantoneira de abas iguais com estas medidas, em mm: a de 5/8" se calcula com 16 mm."""
    achada = next((n for n, c in pf.catalogo().items() if c.forma == "L" and max(abs(c.b - aba), abs(c.b - outra), abs(c.tw - t)) < MESMA_CANTONEIRA), "")
    if not achada:
        medida = " × ".join(f"{x:.4g}" for x in (aba, outra, t)).replace(".", ",")
        raise LigacaoInvalida(f"a cantoneira de {medida} mm não está no catálogo, que tem as de abas iguais")
    return achada


def _cantoneira(f: Feito, chave: str, qual: str, p: lt.Parametros, lugar: _Lugar, aco: str) -> None:
    q, k = p.assento, -1 if qual == ass.ASSENTO else 1
    nome = perfil_da_cantoneira(q.projecao, q.altura, p.t_chapa) if k < 0 else perfil_da_cantoneira(q.trava_aba, q.trava_aba, q.trava_t)
    c = pf.perfil(nome)
    centro = (lt._face(p) + c.b / 2000) * lt.X + k * (p.viga.secao.h + c.b / 1000) / 2 * lt.Z  # noqa: SLF001
    f.chapa(chave, lugar.ponto(centro), lugar.E @ lt.X, lugar.E @ (k * lt.Z), [(1000 * a, 1000 * b) for a, b in pf.contorno(c)], q.largura if k < 0 else q.trava_largura, aco, perfil=nome)


def _parafusos(obra: _Obra, f: Feito, g: mef.Ligacao, lugar: _Lugar, v: dict, s: str) -> None:
    antes = Feito(parafusos=dict(f.parafusos))              # os da outra ponta da viga no mesmo pilar
    grupos = defaultdict(list)
    for b in g.parafusos:
        grupos[b.pecas].append(b)
    for k, dele in enumerate(grupos.values(), 1):
        try:
            lugares = [lugar.ponto(mef.pontas_do_parafuso(g, b)[0]) for b in dele]
        except mef.LigacaoInvalida as erro:
            raise LigacaoInvalida(str(erro)) from None
        eixo = lugar.E @ dele[0].eixo
        if any(g.peca(n).barra == PILAR for n in dele[0].pecas):          # na alma do pilar, entre duas vigas, o parafuso é um só
            lugares = gl._a_furar(obra, antes, lugares, eixo, gl._d(f.auto)[1])  # noqa: SLF001
        f.parafusar(f"PF{k if k > 1 else ''}{s}", lugares, eixo, {**v, "diametro": f.auto["diametro"]})


def _soldas(f: Feito, g: mef.Ligacao, dono, v: dict, ids: set[str], s: str) -> None:
    """Uma solda do modelo por peça que encosta em outra, com a perna do maior filete entre as duas; as iguais na mesma peça vão juntas. `dono`: nome da peça da
    montagem → id do perfil ou chave da chapa."""
    de_cada: dict[tuple, list] = {}
    tampa = any(x.nome == ass.TAMPA for x in g.pecas)
    for w in g.soldas:
        de, na = dono(w.de), dono(w.na)
        par = (de, na) if de in ids else (na, de)
        x = de_cada.setdefault(par, [0.0, set()])
        x[0] = max(x[0], round(w.perna, 1))
        x[1].add(tuple(np.round(w.lado, 3)))
    grupos: dict[tuple, list[str]] = {}
    for (principal, outra), (perna, lados) in de_cada.items():
        # a tampa leva o cordão em toda a volta do pilar, e a chapa de assento do console, só o de baixo
        como = ps.CONTORNO if outra.startswith("CH") and tampa or outra.startswith(("EV", "EN", "EA")) else ps.UM_LADO if len(lados) == 1 else ps.DOIS_LADOS
        # a trava só entra depois da viga no lugar
        grupos.setdefault((principal, perna, como, ps.OBRA if outra.startswith("CT") else ps.FABRICA), []).append(outra)
    for k, ((principal, perna, lados, uniao), outras) in enumerate(grupos.items(), 1):
        f.soldar(f"S{k}{s}", principal, outras, {"solda": ps.FILETE, "perna": perna, "lados": lados}, uniao)


def _levar(obra: _Obra, f: Feito, v: dict, p: lt.Parametros, g: mef.Ligacao, lugar: _Lugar, ids: dict[str, str], s: str) -> None:
    """As chapas, os parafusos e as soldas da montagem no edifício. `ids`: o nome da barra na montagem → a peça do modelo."""
    usadas: set[str] = set()
    chaves: dict[str, str] = {}
    for x in g.pecas:
        if x.barra in ids:
            continue
        if x.barra:                                         # as duas abas da cantoneira são um pedaço de perfil só
            if x.barra not in chaves:
                chaves[x.barra] = ("CL" if x.barra == ass.ASSENTO else "CT") + s
                _cantoneira(f, chaves[x.barra], x.barra, p, lugar, v["aco"])
            chaves[x.nome] = chaves[x.barra]
            continue
        chaves[x.nome] = _sigla(x.nome, usadas) + s
        _chapa(f, chaves[x.nome], x, lugar, v["aco"])
    _parafusos(obra, f, g, lugar, v, s)
    _soldas(f, g, lambda n: ids.get(g.peca(n).barra) or chaves[n], v, set(ids.values()), s)


# --- a viga em assento --------------------------------------------------------------------------------------------------------
def _de_i(obra: _Obra, *pecas: str) -> None:
    for i in pecas:
        if pf.perfil(obra.de[i][0].nome).forma != "I":
            raise LigacaoInvalida(f"{obra.nome(i)} não é um perfil I ou H: o assento é ligação deles")


def _graus(tan: float) -> float:
    a = round(math.degrees(math.atan(tan)), 4)
    return a if abs(a) > DE_NIVEL else 0.0


def _para_cima(e):
    """A barra girada de 180° no eixo dela tem o Z do encontro para baixo; o assento é sempre embaixo."""
    return e if e.Z[2] > 0 else replace(e, Y=-e.Y, Z=-e.Z, tan=-e.tan)


def do_assento(e) -> Encontro:
    """`e`: o `_Encontro` da ponta da viga na face do pilar."""
    if not e.em_pe:
        raise LigacaoInvalida("o assento vai num pilar; em cima de outra viga, use «Viga sobre o apoio»")
    na_alma = gl._extensao(e.w, e, e.X)[1] > 1.0  # noqa: SLF001
    return Encontro(e.q.nome, e.w.nome, lt.ALMA if na_alma else lt.MESA, _graus(e.tan))


def encontros(edificio, pecas) -> list[Encontro]:
    """Os da viga com o pilar, sem lançar a macro."""
    obra = _Obra(edificio, lm.LigacaoMetalica(tipo=lm.ASSENTO, pecas=list(pecas)))
    return [do_assento(_para_cima(e)) for e in gl._encontros(obra, *pecas[:2])]  # noqa: SLF001


def em_assento(obra: _Obra, v: dict, f: Feito) -> None:
    viga, pilar = obra.x.pecas[:2]
    _de_i(obra, viga, pilar)
    for k, e in enumerate(gl._encontros(obra, viga, pilar)):  # noqa: SLF001
        s, e = gl._numero(k), _para_cima(e)  # noqa: SLF001
        p, g = montar(lm.ASSENTO, v, do_assento(e), f.auto)
        lugar = _Lugar(np.column_stack([e.X, np.cross(e.Z, e.X), e.Z]), lt._face(p) * lt.X, e.o)  # noqa: SLF001
        _levar(obra, f, v, p, g, lugar, {VIGA: viga, PILAR: pilar}, s)
        f.cortar(viga, *e.corte(p.folga), -e.X)
        q = p.assento
        if v["trava"] != lm.SEM_TRAVA and not ass.tem_trava(q):
            f.avisar("A cantoneira de trava não acompanha a viga inclinada e não entrou: a viga precisa de outra contenção à torção no apoio.")
        if f.vista is None:
            contorno = _retangulo(-q.largura / 2, q.largura / 2, 0.0, q.projecao)
            furos = [(y, x, p.furos.d + p.furos.folga) for x, y in p.furos.posicoes]
            if not (q.nas_mesas and p.apoio == lt.ALMA):
                _conferir_furos(f, contorno, furos, p.furos.d)
            b, larga = pf.perfil(e.q.nome).b, max(q.largura, pf.perfil(e.w.nome).b) / 2 + 20
            f.vista = Vista(contorno, furos, [_retangulo(-b / 2, b / 2, p.folga, q.projecao + 80), _retangulo(-larga, larga, -30.0, 0.0)], "Assento, visto de cima")


# --- a viga por cima do apoio ---------------------------------------------------------------------------------------------------
@dataclass
class _Reta:
    """Uma peça do modelo como uma reta só, com os trechos em linha juntos."""
    q: object
    a: np.ndarray                                           # um ponto do eixo
    d: np.ndarray
    s0: float
    s1: float

    def em(self, s: float) -> np.ndarray:
        return self.a + s * self.d


def _retas(obra: _Obra, ident: str) -> list[_Reta]:
    """A viga lançada de um lado ao outro do pilar chega aqui em dois trechos, e o pilar, em lances."""
    saida: list[_Reta] = []
    for q in obra.de[ident]:
        d = q.R[:, 0]
        for r in saida:
            w = q.origem - r.a
            if abs(float(d @ r.d)) > PARALELAS and np.linalg.norm(w - float(w @ r.d) * r.d) < NO_EIXO:
                ss = [float((q.origem + s * d - r.a) @ r.d) for s in (q.s0, q.s1)]
                r.s0, r.s1 = min(r.s0, *ss), max(r.s1, *ss)
                break
        else:
            saida.append(_Reta(q, q.origem, d, q.s0, q.s1))
    return saida


@dataclass
class NoTopo:
    """A viga, ou as duas, em cima de um apoio."""
    encontro: Encontro
    viga: _Reta
    apoio: _Reta
    outra: _Reta | None
    O: np.ndarray                                           # no eixo da viga, na vertical do eixo do apoio
    X: np.ndarray                                           # na horizontal, para o lado em que a viga segue
    alem: float                                             # m que a viga tem lançados para o outro lado do eixo


def _cruza(r: _Reta, ap: _Reta) -> tuple[np.ndarray, float] | None:
    """(o ponto do eixo da viga na vertical do eixo do apoio, o parâmetro dele) ou None, quando as duas não se cruzam em planta."""
    h = np.linalg.norm(r.d[:2])
    if h < 0.5:
        return None
    d = r.d[:2] / h
    if abs(ap.d[2]) > 0.9999:
        w = ap.a[:2] - r.a[:2]
        if abs(float(w[0] * d[1] - w[1] * d[0])) > NO_EIXO:
            return None
        s = float(w @ d) / h
    else:
        c = ap.d[:2]
        den = float(d[0] * c[1] - d[1] * c[0])
        if abs(ap.d[2]) > ESQUADRO or abs(float(d @ c)) > ESQUADRO:
            return None
        w = ap.a[:2] - r.a[:2]
        s = float(w[0] * c[1] - w[1] * c[0]) / den / h
        no_apoio = float((r.em(s) - ap.a) @ ap.d)
        if not ap.s0 - ALEM <= no_apoio <= ap.s1 + ALEM:
            return None
    if not r.s0 - ALEM <= s <= r.s1 + ALEM:
        return None
    return r.em(s), s


def no_topo(obra: _Obra, viga: str, apoio: str, outra: str = "") -> list[NoTopo]:
    """Cada lugar em que a viga passa por cima do apoio ou acaba nele."""
    _de_i(obra, viga, apoio, *([outra] if outra else []))
    saida, motivo = [], ""
    for r in _retas(obra, viga):
        for ap in _retas(obra, apoio):
            if (achado := _cruza(r, ap)) is None:
                continue
            try:
                saida.append(_no_topo(obra, r, ap, achado, viga, apoio, outra))
            except LigacaoInvalida as erro:
                motivo = motivo or str(erro)
    if not saida:
        raise LigacaoInvalida(motivo or f"{obra.nome(viga)} {FORA_DO_EIXO} de {obra.nome(apoio)}, em esquadro com ele")
    return sorted(saida, key=lambda n: tuple(np.round(n.O[[2, 0, 1]], 3)))


def _no_topo(obra: _Obra, r: _Reta, ap: _Reta, achado, viga: str, apoio: str, outra: str) -> NoTopo:
    O, s = achado
    h = float(np.linalg.norm(r.d[:2]))
    if abs(float(r.q.R[2, 1])) > ESQUADRO:
        raise LigacaoInvalida(f"{obra.nome(viga)} está deitada ou girada: ela se apoia pela mesa de baixo")
    depois, antes = r.s1 - s, s - r.s0                      # m de viga de cada lado do apoio
    k = 1.0 if depois >= antes else -1.0
    alem = min(depois, antes)
    X = k * np.array([r.d[0], r.d[1], 0.0]) / h
    tan = k * float(r.d[2]) / h
    p, w = pf.perfil(r.q.nome), pf.perfil(ap.q.nome)
    embaixo = float(O[2]) - p.h / 2000 * math.hypot(1.0, tan)          # a face de baixo da viga no eixo do apoio
    onde, vao, girado = lt.NO_TOPO, 0.0, False
    if abs(ap.d[2]) > 0.9999:
        topo = max(float(ap.em(t)[2]) for t in (ap.s0, ap.s1))
        fundo = min(float(ap.em(t)[2]) for t in (ap.s0, ap.s1))
        if topo > embaixo + p.h / 1000 + SEGUE:
            raise LigacaoInvalida(f"{obra.nome(apoio)} segue para cima de {obra.nome(viga)}: ela não passa por cima dele")
        if fundo > embaixo - 0.10 or embaixo - topo > ESTICA - 0.05:
            raise LigacaoInvalida(f"{obra.nome(apoio)} não chega à face de baixo de {obra.nome(viga)}")
        alma = abs(float(ap.q.R[:, 2] @ X))
        if ESQUADRO < alma < math.sqrt(1 - ESQUADRO ** 2):
            raise LigacaoInvalida(f"{obra.nome(apoio)} está girado em relação a {obra.nome(viga)}: a alma dele tem de ficar no plano da alma dela ou atravessada")
        girado = alma < 0.5
    else:
        onde = lt.NA_MESA_DA_VIGA
        if abs(float(ap.q.R[2, 1])) > ESQUADRO:
            raise LigacaoInvalida(f"{obra.nome(apoio)} está deitada ou girada: a viga se apoia na mesa de cima dela")
        vao = 1000 * (embaixo - float((ap.a + float((O - ap.a) @ ap.d) * ap.d)[2])) - w.h / 2
        if vao < -1000 * ENCAIXE:
            raise LigacaoInvalida(f"{obra.nome(viga)} entra {-vao:.0f} mm em {obra.nome(apoio)}: as faces têm de se encostar ou deixar o vão do calço" if vao > -p.h - w.h else
                                  f"{obra.nome(viga)} passa por baixo de {obra.nome(apoio)}")
        if vao > ps.ESPESSURA_MAXIMA:
            raise LigacaoInvalida(f"{obra.nome(viga)} passa {vao:.0f} mm acima de {obra.nome(apoio)}")
        vao = vao if vao > 1000 * ENCAIXE else 0.0
    segunda = _a_outra(obra, O, X, tan, embaixo, viga, outra) if outra else None
    if segunda is not None and alem > SEGUE:
        raise LigacaoInvalida(f"{obra.nome(viga)} já segue para o outro lado do apoio: não cabe outra viga ali")
    dela = segunda.q.nome if segunda is not None and segunda.q.nome != r.q.nome else ""
    e = Encontro(r.q.nome, ap.q.nome, onde, _graus(tan), bool(segunda is not None or alem > SEGUE), segunda is not None, dela, girado, round(vao, 2))
    return NoTopo(e, r, ap, segunda, O, X, alem)


def _a_outra(obra: _Obra, O, X, tan: float, embaixo: float, viga: str, outra: str) -> _Reta:
    for r in _retas(obra, outra):
        h = float(np.linalg.norm(r.d[:2]))
        if h < 0.5:
            continue
        s = float((O - r.a)[:2] @ r.d[:2]) / h ** 2
        aqui = r.em(s)
        if np.linalg.norm((aqui - O)[:2]) > NO_EIXO or abs(float(r.d[:2] @ X[:2])) / h < PARALELAS or abs(aqui[2] - O[2]) > 1.0:
            continue
        onde = [float((r.em(t) - O) @ X) for t in (r.s0, r.s1)]
        if min(onde) > -SEGUE or max(onde) < -ALEM or max(onde) > SEGUE:
            continue
        k = math.copysign(1.0, float(r.d[:2] @ X[:2]))
        if abs(math.atan(k * float(r.d[2]) / h) - math.atan(tan)) > math.radians(DE_NIVEL):
            raise LigacaoInvalida(f"{obra.nome(viga)} e {obra.nome(outra)} não têm a mesma inclinação: a tampa é uma chapa só")
        dela = float(aqui[2]) - pf.perfil(r.q.nome).h / 2000 * math.hypot(1.0, tan)
        if abs(dela - embaixo) > ENCAIXE:
            raise LigacaoInvalida(f"a face de baixo de {obra.nome(outra)} está {1000 * abs(dela - embaixo):.0f} mm {'acima' if dela > embaixo else 'abaixo'} da de {obra.nome(viga)}: "
                                  "as duas têm de se apoiar no mesmo plano")
        return r
    raise LigacaoInvalida(f"{obra.nome(outra)} não chega ao apoio do outro lado, em linha com {obra.nome(viga)}")


def por_cima(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria import terca_no_apoio as tn
    viga, apoio, *resto = obra.x.pecas[:3]
    if tn.cuida(obra, viga, apoio):
        tn.apoiar(obra, v, f)
        return
    outra = resto[0] if resto else ""
    for k, n in enumerate(no_topo(obra, viga, apoio, outra)):
        s, e = gl._numero(k), n.encontro  # noqa: SLF001
        if not e.segue and v["sobra"] is None:              # a sobra que já foi lançada, quando os parafusos cabem nela
            usual = medidas_ou_erro(v, e).assento.sobra
            p, g = montar(lm.SOBRE, {**v, "sobra": max(usual, round(1000 * n.alem, 1))}, e, f.auto)
            f.auto["sobra"] = p.assento.sobra
        else:
            p, g = montar(lm.SOBRE, v, e, f.auto)
        E = np.column_stack([n.X, np.cross(lt.Z, n.X), lt.Z])
        lugar = _Lugar(E, np.zeros(3), n.O)
        _levar(obra, f, v, p, g, lugar, {VIGA: viga, PILAR: apoio, **({VIGA + lt.OUTRO: outra} if outra else {})}, s)
        r = ass._Rampa(0.0, *ass._subida(p.assento))  # noqa: SLF001
        if e.duas:
            meia = p.assento.entre_vigas / 2000
            for ident, reta, lado in ((viga, n.viga, 1), (outra, n.outra, -1)):
                sobe = (pf.perfil(reta.q.nome).h - pf.perfil(e.viga).h) / 2000 / r.cos
                _acabar(obra, f, ident, reta, lugar.ponto(r.eixo(lado * meia) + sobe * lt.Z), -lado * n.X)
        elif not e.segue:
            _acabar(obra, f, viga, n.viga, lugar.ponto(r.eixo(-p.assento.sobra / 1000)), -n.X)
        if e.onde == lt.NO_TOPO:
            _baixar_o_pilar(obra, f, apoio, n.apoio, lugar.ponto(-(pf.perfil(e.viga).h + 2 * p.t_chapa) / 2000 / r.cos * lt.Z), E @ r.n)
        if f.vista is None:
            _vista(f, p, e)


def medidas_ou_erro(v: dict, e: Encontro) -> lt.Parametros:
    try:
        return medidas(lm.SOBRE, v, e)
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None


def _acabar(obra: _Obra, f: Feito, ident: str, r: _Reta, a: np.ndarray, fora: np.ndarray) -> None:
    """A viga acaba a prumo em `a`, cortada ou esticada; `fora`, na horizontal, é o lado sem viga."""
    ponta = max((r.em(r.s0), r.em(r.s1)), key=lambda c: float((c - a) @ fora))
    u = r.d if float(r.d @ fora) > 0 else -r.d
    falta = float((a - ponta) @ u)
    if falta > (ALCANCE if obra.tipo(ident) == ps.VIGA else ESTICA) - 0.05:
        raise LigacaoInvalida(f"a ponta de {obra.nome(ident)} está a {1000 * falta:.0f} mm do lugar dela em cima do apoio: leve-a até lá")
    f.cortar(ident, a, (ponta if falta < 0 else a) + 0.005 * u, fora)


def _baixar_o_pilar(obra: _Obra, f: Feito, ident: str, r: _Reta, a: np.ndarray, n: np.ndarray) -> None:
    """O pilar acaba na face de baixo da tampa."""
    if n[2] < 0.99999 and obra.tipo(ident) == ps.PILAR:
        raise LigacaoInvalida(f"{obra.nome(ident)} acabaria num corte inclinado, que o pilar não tem: lance-o como barra")
    topo = max((r.em(r.s0), r.em(r.s1)), key=lambda c: c[2])
    f.cortar(ident, a, (topo if topo[2] > a[2] else a) + 0.005 * lt.Z, n)
    if chegam := _que_chegam(obra, a, float(topo[2])):
        nomes = " e ".join(q for q in (", ".join(chegam[:-1]), chegam[-1]) if q)
        f.avisar(f"{nomes} {'chega' if len(chegam) == 1 else 'chegam'} ao trecho que {obra.nome(ident)} deixa de ter: ligue {'a peça' if len(chegam) == 1 else 'as peças'} à viga que passa.")


def _que_chegam(obra: _Obra, a: np.ndarray, topo: float) -> list[str]:
    """Os nomes das outras peças que se ligavam ao pilar da tampa para cima."""
    from estructo.geometria.pecas_de_aco import prismas
    pontas = {i: [p[:2] for p in (o.pontos if t == ps.VIGA else (o.inicio, o.fim))] for i, (t, o) in obra.todas.items() if t in (ps.VIGA, ps.BARRA) and i not in obra.x.pecas}
    vigas = {obra.x.pecas[0], *obra.x.pecas[2:3]}            # a que já se ligou à viga que passa está resolvida
    ligadas = {i for y in obra.e.ligacoes_metalicas if y.id != obra.x.id and vigas & set(y.pecas) for i in y.pecas}
    perto = {i for i, ps_ in pontas.items() if i not in ligadas and any(math.dist(p, a[:2]) < 0.30 for p in ps_)}
    achadas = {q.id for q in prismas(obra.e, perto, inteiras=True) for p, _fora in gl._pontas(q)  # noqa: SLF001
               if math.dist(p[:2], a[:2]) < 0.50 and a[2] < p[2] < topo + 0.05} if perto else set()
    return sorted(obra.nome(i) for i in achadas)


def _vista(f: Feito, p: lt.Parametros, e: Encontro) -> None:
    """A tampa ou o calço de cima, com o apoio e a viga."""
    q, w = p.assento, pf.perfil(e.apoio)
    furos = [(x, y, p.furos.d + p.furos.folga) for x, y in p.furos.posicoes]
    b = pf.perfil(e.viga).b / 2
    fim = max(p.placa_x / 2, w.b / 2) + 80
    if e.onde == lt.NO_TOPO:
        c = [(x, y) if e.girado else (y, x) for x, y in ((1000 * a, 1000 * b) for a, b in pf.contorno(w))]
        contorno = _retangulo(-p.placa_x / 2, p.placa_x / 2, -p.placa_y / 2, p.placa_y / 2)
    else:
        c = _retangulo(-w.b / 2, w.b / 2, -max(p.placa_y / 2, b) - 40, max(p.placa_y / 2, b) + 40)
        contorno = _retangulo(-p.placa_x / 2, p.placa_x / 2, -p.placa_y / 2, p.placa_y / 2) if q.calco else _retangulo(-w.b / 2, w.b / 2, -b, b)
    _conferir_furos(f, contorno, furos, p.furos.d)
    m = q.entre_vigas / 2
    vigas = [_retangulo(m, fim, -b, b), _retangulo(-fim, -m, -b, b)] if e.duas else [_retangulo(-fim if e.segue else -q.sobra, fim, -b, b)]
    f.vista = Vista(contorno, furos, [c, *vigas], f"{'Tampa' if e.onde == lt.NO_TOPO else 'Calço' if q.calco else 'Mesa da viga de apoio'}, de cima")


# --- que ligações a escolha dá ---------------------------------------------------------------------------------------------------
def pares(edificio, ids) -> list[list[str]]:
    """[viga, apoio] ou [viga, apoio, a outra viga] das peças escolhidas em que uma passa por cima da outra, sem ligação entre elas."""
    ja = {tuple(x.pecas[:2]) for x in edificio.ligacoes_metalicas if x.tipo == lm.SOBRE} | {(x.pecas[2], x.pecas[1]) for x in edificio.ligacoes_metalicas if x.tipo == lm.SOBRE and len(x.pecas) > 2}
    from estructo.geometria import terca_no_apoio as tn
    todas, achados, recusadas = ps.pecas(edificio), defaultdict(list), []
    em_i = {i for i in ids if tn.e_terca_em_i(*todas[i])}    # sobre viga ou banzo, elas têm a leitura delas
    with gl.muitas(edificio, len(ids)):
        for i in ids:
            for j in ids:
                if i == j or todas[i][0] == ps.PILAR or (i, j) in ja or not gl._perto(todas[i], todas[j]):  # noqa: SLF001
                    continue
                obra = _Obra(edificio, lm.LigacaoMetalica(tipo=lm.SOBRE, pecas=[i, j]))
                if i in em_i and tn.cuida(obra, i, j):
                    continue
                try:
                    achados[j] += [(i, n) for n in no_topo(obra, i, j)]
                except LigacaoInvalida as erro:
                    if FORA_DO_EIXO not in str(erro):
                        recusadas.append([i, j])
    if not any(achados.values()):
        return recusadas[:1]                                # elas se cruzam: a macro diz por que não cabe
    saida = []
    for j, dele in achados.items():
        vistos: set[str] = set()
        for i, n in dele:
            if i in vistos:
                continue
            vistos.add(i)
            oposta = next((a for a, m in dele if a not in vistos and not n.encontro.segue and not m.encontro.segue and float(m.X @ n.X) < -0.99 and
                           np.linalg.norm((m.O - n.O)[:2]) < 2 * NO_EIXO), None)
            if oposta is not None:                          # se as duas não couberem na mesma tampa, a macro diz por quê
                vistos.add(oposta)
            saida.append([i, j, *([oposta] if oposta is not None else [])])
    return saida
