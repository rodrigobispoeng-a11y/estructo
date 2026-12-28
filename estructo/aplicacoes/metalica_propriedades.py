"""As propriedades de uma vista do desenho da peça metálica: a moldura, o título, a escala e o que ela mostra (MET.30d, 25/12/2026). Sem Qt.

A vista gerada pela folha muda de escala no próprio desenho: o contorno da peça cresce ou diminui e o que está em volta dele (cotas, marcas,
títulos) mantém a distância e o tamanho de papel. A ampliação fica em `aplicacao["ampliadas"]` ({nome: [k, k da folha, âncoras]}) para o refazer do modelo a repetir.
A vista criada no editor é desenhada de novo do modelo, pela definição dela em `aplicacao["criadas"]`."""
from __future__ import annotations

import copy
import dataclasses
import math
import re
from dataclasses import dataclass
from types import SimpleNamespace

from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_vistas_da_peca as vp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import N_CORTE, N_COTA, N_QUADRO, N_SUBTITULO, SUBTITULO_MM
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import projecao_metalica as pj
from estructo.modelo.elementos import DesenhoPlanta

FOLGA_DA_MOLDURA_MM = 3.0                                   # de papel, entre o que é da vista e a moldura
ENTRE_VISTAS_MM = 12.0
VAO_MIN, VAO_MAX = 1.0, 100.0             # mm de papel, da interrupção
SEM_MODELO = "abra o desenho da peça pelo projeto: a vista é desenhada de novo do modelo"
DO_MODELO = "Propriedades da vista, refeita do modelo"
_ESCALA = re.compile(r"ESCALA 1:([\d.,]+)")

Caixa = tuple[float, float, float, float]
Ponto = tuple[float, float]


@dataclass(frozen=True)
class Propriedades:
    nome: str
    tipo: str                                               # vp.CORTE, VISTA, PERSPECTIVA ou DETALHE
    titulo: str
    escala: float
    escala_escrita: bool
    criada: bool
    cotas: bool = True
    ocultas: bool = True
    vao: float | None = None                                # mm de papel, da interrupção da peça comprida; None: a vista não tem
    mostrada: float = 0.0                                   # mm da peça que aparecem; 0: automático; `metalica_conjuntos.INTEIRA`
    aparece: float = 0.0                                    # mm da peça que se veem agora
    comprimento: float = 0.0                                # mm, da peça
    vinculadas: int = 0                                     # quantas outras vistas da peça mudam de escala com esta (MET.30f)
    ve: float = 0.0                                         # mm, do corte criado; 0: a peça toda


# --- a moldura --------------------------------------------------------------------------------------------------------------
def _caixa_do(doc, o) -> Caixa | None:
    from estructo.aplicacoes import metalica_editor as me
    from estructo.desenho.fonte_romans import largura_do_texto
    d, mm = o.anotacao, doc.escala / 1000.0
    if d is None or not d.pontos:
        return dd.caixa_objeto(o)
    if d.tipo in ("Marca", "Solda"):
        c = me.caixa_da_marca(d, mm)
        xs, ys = [q[0] for q in d.pontos], [q[1] for q in d.pontos]
        return min(c[0], *xs), min(c[1], *ys), max(c[2], *xs), max(c[3], *ys)
    if d.tipo != "Texto":
        return dd.caixa_objeto(o)
    linhas = (d.texto or "").split("\n")                     # o ponto é o canto de baixo à esquerda da primeira linha
    w, h, baixo = max(largura_do_texto(t, d.altura_texto) for t in linhas) * mm, d.altura_texto * mm, 1.5 * (len(linhas) - 1) * d.altura_texto * mm
    c, s, (x, y) = math.cos(d.angulo), math.sin(d.angulo), d.pontos[0]
    cantos = [(x + a * c - b * s, y + a * s + b * c) for a in (0.0, w) for b in (-baixo, h)]
    return min(p[0] for p in cantos), min(p[1] for p in cantos), max(p[0] for p in cantos), max(p[1] for p in cantos)


def _uniao(caixas) -> Caixa | None:
    cs = [c for c in caixas if c is not None]
    return (min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs)) if cs else None


def moldura(doc, nome: str, soldas: bool = False) -> Caixa | None:
    """A caixa em volta da vista com as cotas, as marcas e o título dela. O símbolo de solda da folha (MET.25b), posto onde há lugar, sai para o
    lado das outras vistas: só conta com `soldas`."""
    ids = set(pj.da_vista(doc, nome))
    if not soldas:
        ids -= {o.id for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Solda"} & set(pj.objetos_da_vista(doc, nome))
    c = _uniao(_caixa_do(doc, o) for o in doc.objetos if o.id in ids)
    f = FOLGA_DA_MOLDURA_MM * doc.escala / 1000.0
    return None if c is None else (c[0] - f, c[1] - f, c[2] + f, c[3] + f)


def molduras(doc) -> dict[str, Caixa]:
    if not vp.e_de_peca(doc):
        return {}
    return {v["nome"]: c for v in pj.projecoes(doc) if not v.get("apagada") and (c := moldura(doc, v["nome"])) is not None}


def vista_no_ponto(caixas: dict[str, Caixa], p) -> str:
    """A menor moldura em que o ponto cai; vazio fora delas."""
    return min((((c[2] - c[0]) * (c[3] - c[1]), n) for n, c in caixas.items() if c[0] <= p[0] <= c[2] and c[1] <= p[1] <= c[3]), default=(0.0, ""))[1]


# --- ler --------------------------------------------------------------------------------------------------------------------
def _projecao(doc, nome: str) -> dict:
    v = next((v for v in pj.projecoes(doc) if v["nome"] == nome and not v.get("apagada")), None)
    if v is None:
        raise cd.ComandoRecusado("esta vista não está mais no desenho")
    return v


def _definicao(doc, nome: str) -> dict | None:
    return next((c for c in pj.criadas(doc) if pj.CRIADA + c["id"] == nome), None)


def _textos(doc, nome: str) -> tuple[object, object]:
    """(o título da vista, a escala escrita nela)."""
    ids, c = set(pj.da_vista(doc, nome)), _definicao(doc, nome) or {}
    meus = [o for o in doc.objetos if o.id in ids and o.anotacao is not None and o.anotacao.tipo in ("Texto", "Marca") and o.anotacao.texto]
    titulo = next((o for o in meus if o.nivel == N_SUBTITULO or c and o.id in c["objetos"] and o.anotacao.altura_texto == SUBTITULO_MM), None)
    return titulo, next((o for o in meus if _ESCALA.fullmatch(o.anotacao.texto)), None)


def ler(doc, nome: str) -> Propriedades:
    v, c = _projecao(doc, nome), _definicao(doc, nome)
    titulo, escala = _textos(doc, nome)
    tipo = c["tipo"] if c else vp.CORTE if "plano" in v else vp.VISTA
    escolhida = doc.aplicacao.get("interrupcao")
    interrompe = tipo in (vp.CORTE, vp.VISTA) and v["eixo"] and (len(pj.passos_da_peca(v)) > 2 or escolhida)
    vao, mostrada = (escolhida or (mj.VAO_MM, 0.0)) if interrompe else (None, 0.0)
    aparece, comprimento = pj.mostrado(doc) if interrompe else (0.0, 0.0)
    return Propriedades(nome, tipo, titulo.anotacao.texto if titulo is not None else "", pj.escala_inteira(doc.escala / v["k"]), escala is not None, c is not None, vao=vao,
                        mostrada=mostrada, aparece=aparece, comprimento=comprimento, vinculadas=len(pj.vinculadas(doc, nome)) - 1,
                        **({"cotas": c.get("cotas", True), "ocultas": c.get("ocultas", True), "ve": float(c.get("ve") or 0.0)} if c else {}))


def como_se_chama(doc, nome: str) -> str:
    from estructo.aplicacoes import metalica_refazer as mr
    return mr._nome_da_vista(doc, _projecao(doc, nome))


def pede_modelo(p: Propriedades, r: dict) -> bool:
    """O que se mudou precisa da peça do modelo: a interrupção e, na vista criada, tudo menos o título."""
    if any(r.get(k) is not None and r[k] != getattr(p, k) for k in ("vao", "mostrada")):
        return True
    return p.criada and any(v is not None and v != getattr(p, k) for k, v in r.items() if k != "titulo")


# --- a escala da vista gerada ---------------------------------------------------------------------------------------------------
class _MapaDaVista:
    """Leva os pontos de uma vista à mesma vista noutra ampliação, com o papel em volta do contorno como está (`metalica_refazer._Mapa`)."""
    fator = 1.0

    def __init__(self, velho, v: dict, w: dict) -> None:
        self.velho, self.v, self.w, self.ancoras = velho, v, w, SimpleNamespace(nomes={})
        self.r = w["k"] / v["k"]

    def vista(self, _p) -> dict:
        return self.v

    def leva(self, p, _v=None) -> tuple[tuple[float, float], bool]:
        a, b, saida = self.v["caixa"], self.w["caixa"], []
        for n in (0, 1):
            dentro = min(max(p[n], a[n]), a[n + 2])
            saida.append(b[n] + (dentro - a[n]) * self.r + p[n] - dentro)
        return (saida[0], saida[1]), False

    def desvio(self, p, _v=None) -> tuple[float, float]:
        q, _s = self.leva(p)
        return q[0] - p[0], q[1] - p[1]


def _centro(doc, o) -> tuple[float, float]:
    c = _caixa_do(doc, o)
    return (c[0] + c[2]) / 2, (c[1] + c[3]) / 2


def _ancoras(doc, v: dict, objetos) -> dict[str, tuple[float, float]]:
    """{id: ponto que manda no lugar} do que não se deforma quando a vista muda de escala: textos, setas, traços de cota e marcas de corte. Sai do
    desenho como a folha o fez e fica guardado em `ampliadas`, para a escala poder ir e voltar sem nada mudar de lugar."""
    mm, saida, chamadas = doc.escala / 1000.0, {}, {}
    n = 1 if v["eixo"] == "y" else 0
    planos = [pj.da_peca(v, (float(x["plano"]), 0.0, 0.0))[n] for x in (doc.aplicacao or {}).get("projecoes") or () if "plano" in x]
    for o in objetos:
        q, d = o.primitiva, o.anotacao
        if o.conjunto.startswith(cm.MARCA):
            if d is not None:                                # a seta, pela ponta dela
                saida[o.id] = tuple(d.pontos[0]) if d.tipo == "Hachura" else _centro(doc, o)
                chamadas.setdefault(o.conjunto, {})[d.tipo] = o.id
        elif d is not None and d.tipo == "Solda":             # MET.25b: o símbolo anda inteiro com a ponta da seta
            saida[o.id] = tuple(d.pontos[0])
        elif o.nivel == N_CORTE:                             # a marca do corte anda com o plano dele
            c = list(_centro(doc, o))
            perto = min(planos, key=lambda x: abs(x - c[n]), default=c[n])
            c[n] = perto if abs(perto - c[n]) <= 10.0 * mm else c[n]
            saida[o.id] = tuple(c)
        elif q is not None and o.nivel == N_COTA and all(abs(a - b) > 1e-9 for a, b in zip(*q.pontos[:2])) or d is not None and d.tipo == "Texto":
            saida[o.id] = d.pontos[0] if o.nivel == N_SUBTITULO else _centro(doc, o)                    # o título, pela ponta esquerda, seja qual for o texto
    caixa = v["caixa"]
    for partes in chamadas.values():                         # o texto fora do contorno continua fora; o de dentro anda com a ponta
        if len(partes) == 2:
            t, p = saida[partes["Texto"]], saida[partes["Hachura"]]
            saida[partes["Texto"]] = tuple(p[i] if caixa[i] <= t[i] <= caixa[i + 2] else t[i] for i in (0, 1))
    return {i: (float(x), float(y)) for i, (x, y) in saida.items()}


def _guardadas(aplicacao, nome: str) -> dict:
    return (((aplicacao or {}).get("ampliadas") or {}).get(nome) or [0.0, 0.0, {}])[2]


def levar_gerados(doc, v: dict, w: dict, objetos, depois: dict | None = None) -> dict:
    """{id: objeto} do que a folha gerou para a vista `v`, na projeção `w`. Setas, traços de cota e textos não se deformam. `depois`: os dados do
    desenho já com a vista em `w`, com as âncoras dela."""
    m, volta, saida = _MapaDaVista(doc, v, w), _MapaDaVista(doc, w, v), {}
    ancoras = _ancoras(doc, v, objetos) | {i: volta.leva(p)[0] for i, p in _guardadas(depois, w["nome"]).items()} | _guardadas(doc.aplicacao, v["nome"])
    pontas, textos, dobras = {}, {}, {}
    for o in objetos:
        if not o.conjunto.startswith(cm.MARCA):
            continue
        if o.anotacao is not None and o.id in ancoras:
            (pontas if o.anotacao.tipo == "Hachura" else textos)[o.conjunto] = m.desvio(ancoras[o.id])
        elif o.primitiva is not None and not _deitada(o):
            dobras[o.conjunto] = o.primitiva.pontos[0]
    for o in objetos:
        q = o.primitiva
        if o.conjunto in pontas:
            saida[o.id] = _da_chamada(o, pontas[o.conjunto], textos.get(o.conjunto, pontas[o.conjunto]), dobras.get(o.conjunto))
        elif o.id in ancoras:
            saida[o.id] = pj.deslocado(o, *m.desvio(ancoras[o.id]))
        else:
            novo = copy.deepcopy(o)
            alvo = novo.primitiva or novo.anotacao
            alvo.pontos = [m.leva(p)[0] for p in alvo.pontos]
            if q is not None and q.raio:
                novo.primitiva.raio = q.raio * m.r
            saida[o.id] = novo
    return saida


def _deitada(o) -> bool:
    return abs(o.primitiva.pontos[0][1] - o.primitiva.pontos[-1][1]) < 1e-9


def _da_chamada(o, da_ponta, do_texto, dobra):
    """Uma parte da chamada da folha: o texto e o traço embaixo dele andam `do_texto`; a ponta, `da_ponta`; a linha entre eles e a seta se viram."""
    if da_ponta == do_texto:
        return pj.deslocado(o, *da_ponta)
    if o.primitiva is None and o.anotacao.tipo != "Hachura":
        return pj.deslocado(o, *do_texto)
    novo = copy.deepcopy(o)
    if o.primitiva is None:
        (x0, y0), dx, dy = o.anotacao.pontos[0], *(b - a for a, b in zip(da_ponta, do_texto))
        giro = 0.0 if dobra is None else math.atan2(dobra[1] + dy - y0, dobra[0] + dx - x0) - math.atan2(dobra[1] - y0, dobra[0] - x0)
        c, s = math.cos(giro), math.sin(giro)
        novo.anotacao.pontos = [(x0 + da_ponta[0] + (x - x0) * c - (y - y0) * s, y0 + da_ponta[1] + (x - x0) * s + (y - y0) * c) for x, y in o.anotacao.pontos]
    elif _deitada(o):
        return pj.deslocado(o, *do_texto)
    else:
        (a, b), (c, d) = o.primitiva.pontos[0], o.primitiva.pontos[-1]
        novo.primitiva.pontos = [(a + do_texto[0], b + do_texto[1]), (c + da_ponta[0], d + da_ponta[1])]
    return novo


def _na_ampliacao(v: dict, k: float) -> dict:
    """A projeção com a ampliação `k`, sem sair do canto de cima à esquerda do contorno."""
    r, w = k / v["k"], copy.deepcopy(v)
    x0, y1 = v["caixa"][0], v["caixa"][3]

    def leva(p) -> list[float]:
        return [x0 + (p[0] - x0) * r, y1 + (p[1] - y1) * r]
    w["caixa"] = [*leva(v["caixa"][:2]), *leva(v["caixa"][2:])]
    w["o"], w["k"] = leva(v["o"]), k
    n = 1 if v["eixo"] == "y" else 0
    w["passos"] = [[leva((c, c))[n], s] for c, s in v["passos"]]
    return w


def ampliar(doc, nome: str, k: float) -> dict:
    """Põe a vista gerada na ampliação `k`, no próprio `doc`; devolve a projeção nova."""
    from estructo.aplicacoes import metalica_refazer as mr
    v = _projecao(doc, nome)
    w, ids = _na_ampliacao(v, k), set(pj.da_vista(doc, nome))
    gerados = set(pj.objetos_da_vista(doc, nome))
    antes, depois = doc.aplicacao, copy.deepcopy(doc.aplicacao)
    mapa = _MapaDaVista(copy.copy(doc), v, w)
    da_folha = {o.id: o for o in doc.objetos if o.id in gerados} | {o.id: o for o in pj.de_dicts(antes.get("originais") or ()) if o.id in gerados}
    ancoras = _guardadas(antes, nome) or _ancoras(doc, v, list(da_folha.values()))
    guarda = {"ampliadas": {nome: [k, 0.0, {i: mapa.leva(p)[0] for i, p in ancoras.items()}]}}
    novos = levar_gerados(doc, v, w, [o for o in doc.objetos if o.id in gerados], guarda)
    depois["projecoes"] = [w if x["nome"] == nome else x for x in depois["projecoes"]]
    if depois.get("vistas"):
        depois["vistas"] = [x for x in depois["vistas"] if pj._dona(antes, x) != nome]
    depois["vistas"] = pj.todas_as_vistas(depois)
    if depois.get("pecas_no_desenho"):
        depois["pecas_no_desenho"] = [{**x, "caixa": [*mapa.leva(x["caixa"][:2])[0], *mapa.leva(x["caixa"][2:])[0]]} if pj._dona(antes, x) == nome else x
                                      for x in depois["pecas_no_desenho"]]
    if depois.get("originais"):
        dela = levar_gerados(doc, v, w, [o for o in pj.de_dicts(depois["originais"]) if o.id in gerados], guarda)
        depois["originais"] = [pj.para_dict(dela[x["id"]]) if x["id"] in dela else x for x in depois["originais"]]
    circulos: set[str] = set()
    for c in depois.get("criadas") or ():                    # a linha do corte e o centro do detalhe andam com a vista mãe
        if c.get("mae") == nome:
            for campo in ("linha", "centro"):
                if campo in c:
                    c[campo] = [list(mapa.leva(q)[0]) for q in c[campo]]
            if c["tipo"] == vp.DETALHE:                      # o círculo cresce com a vista; o detalhe fica na escala dele
                c["raio"], c["k"] = c["raio"] * mapa.r, c["k"] / mapa.r
                circulos |= set(c["marcas"])
    outras = {n: x for n, x in (depois.pop("ampliadas", None) or {}).items() if n != nome}
    k_da_folha = float(((antes.get("ampliadas") or {}).get(nome) or [0.0, v["k"]])[1])
    if abs(k - k_da_folha) > 1e-9:
        outras[nome] = [k, k_da_folha, {i: [round(x, 7), round(y, 7)] for i, (x, y) in guarda["ampliadas"][nome][2].items()}]
    if outras:
        depois["ampliadas"] = outras
    doc.aplicacao = depois
    mao, grupos = mr._Mao(mapa, doc), {}
    a_mao = [o for o in doc.objetos if o.id in ids and o.id not in gerados]
    for o in a_mao:
        if o.conjunto.startswith(cm.ACUMULADAS):
            grupos.setdefault(o.conjunto, []).append(o)
    refeitos = {g: x for g, os in grupos.items() if (x := mao.acumuladas(os)) is not None}
    saida = []
    for o in doc.objetos:
        if o.id in novos:
            saida.append(novos[o.id])
        elif o.id not in ids:
            saida.append(o)
        elif o.conjunto in refeitos:
            saida += refeitos[o.conjunto]
            refeitos[o.conjunto] = []
        else:
            x = mao.objeto(o)
            if x.primitiva is not None and x.primitiva.raio and (not x.conjunto or x.id in circulos):
                x.primitiva.raio *= mapa.r
            saida.append(x)
    doc.objetos = saida
    return w


# --- mudar ------------------------------------------------------------------------------------------------------------------
def _texto(doc, texto: str, ponto, titulo: bool):
    return dd.ObjetoDesenho(N_SUBTITULO if titulo else N_QUADRO,
                            anotacao=DesenhoPlanta(tipo="Texto", pontos=[ponto], texto=texto, altura_texto=SUBTITULO_MM if titulo else sd.TEXTO_MM, fonte=sd.FONTE_FERRO))


def _escrever(doc, nome: str, titulo: str | None, escala: float | None, escrever_escala: bool) -> None:
    """O título e a escala da vista, no próprio `doc`. `titulo` None: como está; vazio: sai."""
    t, e = _textos(doc, nome)
    mm, saem = doc.escala / 1000.0, set()
    if titulo is not None:
        titulo = titulo.strip()
        if t is not None and titulo:
            t.anotacao.texto = titulo
        elif t is not None:
            saem.add(t.id)
            t = None
    texto = f"ESCALA 1:{cm.escrever(escala)}" if escala is not None else e.anotacao.texto if e is not None else ""
    if e is not None and escrever_escala:
        e.anotacao.texto = texto
    elif e is not None:
        saem.add(e.id)
    doc.objetos = [o for o in doc.objetos if o.id not in saem]
    por_titulo, por_escala = bool(titulo) and t is None, escrever_escala and e is None
    if not por_titulo and not por_escala:
        return
    if t is not None:
        x, y = t.anotacao.pontos[0]
    else:
        c, v = moldura(doc, nome, soldas=True), _projecao(doc, nome)["caixa"]
        x, y = v[0], c[3] + (5.0 if por_titulo else 1.0) * mm
        largura = _caixa_do(doc, _texto(doc, titulo or texto, (x, y), por_titulo))
        dela = set(pj.da_vista(doc, nome))
        ocupado = (x, c[3], largura[2], y + 3.0 * mm)
        if any(_cruzam(q, ocupado) for o in doc.objetos if o.id not in dela and (q := _caixa_do(doc, o)) is not None):       # o cabeçalho da peça ou outra vista
            y = c[1] - 4.0 * mm
    novos = [_texto(doc, titulo, (x, y), True)] if por_titulo else []
    if por_escala:
        novos.append(_texto(doc, texto, (x, y - (3.6 * mm if por_titulo or t is not None else 0.0)), False))
    doc.objetos = [*doc.objetos, *novos]
    doc.aplicacao = {**doc.aplicacao, "textos_das_vistas": {**(doc.aplicacao.get("textos_das_vistas") or {}), **{o.id: nome for o in novos}}}


def _cruzam(a: Caixa, b: Caixa) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _embaixo(doc, nomes) -> tuple[list[Caixa], list[Caixa]]:
    """(as molduras das vistas, as caixas do que não é delas)."""
    ids = {i for n in nomes for i in pj.da_vista(doc, n)}
    return [c for n in nomes if (c := moldura(doc, n)) is not None], [q for o in doc.objetos if o.id not in ids and (q := _caixa_do(doc, o)) is not None]


def _por_baixo(doc, nome: str) -> int:
    """Quantos objetos que não são da vista nem das vinculadas caem nas molduras delas."""
    molduras, outras = _embaixo(doc, pj.vinculadas(doc, nome))
    return sum(any(_cruzam(c, q) for c in molduras) for q in outras)


def _ao_lado(doc, nome: str, antes: int) -> None:
    """A vista que cresceu por cima do que não é dela (`antes`: quantos objetos já estavam) vai para a direita do desenho, na mesma altura, com
    as vinculadas."""
    nomes = pj.vinculadas(doc, nome)
    molduras, outras = _embaixo(doc, nomes)
    if sum(any(_cruzam(c, q) for c in molduras) for q in outras) <= antes:
        return
    dx = max(q[2] for q in outras) + ENTRE_VISTAS_MM * doc.escala / 1000.0 - min(c[0] for c in molduras)
    dela = {n: pj.da_vista(doc, n) for n in nomes}
    for n in nomes:
        cd.aplicar(doc, pj.mover_vista(doc, n, dx, 0.0, dela[n]))


def _mudar_a_escala(doc, nome: str, escala: float, escrita: bool) -> None:
    """MET.30f: a vista gerada e as vinculadas na escala nova, no próprio `doc`, começando no mesmo lugar ao longo da peça e com a distância de
    papel que havia entre elas. O que está à direita e embaixo delas (cortes, notas) abre ou fecha o espaço."""
    nomes, antes = pj.vinculadas(doc, nome), molduras(doc)
    v = _projecao(doc, nome)
    em_pe, era, contorno = v["eixo"] == "y", _uniao(antes[n] for n in nomes), _uniao(_projecao(doc, n)["caixa"] for n in nomes)
    longe, dela = 10.0 + _uniao(_caixa_do(doc, o) for o in doc.objetos)[2], {n: pj.da_vista(doc, n) for n in nomes}
    for k, n in enumerate(nomes):                            # cada uma sozinha, para nada feito à mão trocar de vista nem medir pela do lado
        cd.aplicar(doc, pj.mover_vista(doc, n, round(longe * (k + 1) * 10.0), 0.0, dela[n]))
        ampliar(doc, n, doc.escala / escala)
        _escrever(doc, n, None, escala, escrita)
    ms, cs = {n: moldura(doc, n) for n in nomes}, {n: _projecao(doc, n)["caixa"] for n in nomes}
    sobe = max(ms[n][3] - cs[n][3] for n in nomes)
    alto, borda = era[3] - sobe, (era[0] if em_pe else era[3])                    # o texto novo não sobe no cabeçalho
    dela = {n: pj.da_vista(doc, n) for n in nomes}
    for k, n in enumerate(nomes):
        m, c, a = ms[n], cs[n], nomes[k - 1]
        if k:
            borda += antes[n][0] - antes[a][2] if em_pe else antes[n][3] - antes[a][1]
        passo = (borda - m[0], alto - c[3]) if em_pe else (v["caixa"][0] - c[0], borda - m[3])
        cd.aplicar(doc, pj.mover_vista(doc, n, *(round(float(x), 6) for x in passo), dela[n]))            # como `deslocadas` o guarda
        borda += m[2] - m[0] if em_pe else m[1] - m[3]
    if v["eixo"] and "plano" not in v:                       # o corte ampliado vai para o lado (`_ao_lado`)
        _abrir_espaco(doc, nomes, era, contorno, _uniao(_projecao(doc, n)["caixa"] for n in nomes))


def _abrir_espaco(doc, nomes, era: Caixa, antes: Caixa, agora: Caixa) -> None:
    """O que está à direita das vistas (`era`: a moldura delas) anda com a borda direita do contorno; o que está embaixo, com a de baixo.
    O que não tem como andar sem cair numa delas fica, e o passo que lhe falta vai em `aplicacao["passos_devidos"]` ({vista ou objeto: [dx, dy, e
    onde ele ficou]}): soma-se ao da próxima escala, para ela poder ir e voltar."""
    dx, dy, folga = round(float(agora[2] - antes[2]), 6), round(float(agora[1] - antes[1]), 6), (FOLGA_DA_MOLDURA_MM + 0.1) * doc.escala / 1000.0
    donas = {v["nome"]: pj.da_vista(doc, v["nome"]) for v in pj.projecoes(doc) if not v.get("apagada")}
    de_vista, dessas = {i for ids in donas.values() for i in ids}, {i for n in nomes for i in donas[n]}
    fixas = [q for o in doc.objetos if o.id in dessas and (q := _caixa_do(doc, o)) is not None]

    devidos, ficam = (doc.aplicacao or {}).get("passos_devidos") or {}, {}

    def passo(quem: str, c: Caixa) -> Ponto | None:
        p = (dx, 0.0) if c[0] >= era[2] - folga else (0.0, dy) if c[3] <= era[1] + folga else None
        if p is None or abs(p[0]) + abs(p[1]) < 1e-9:
            return None
        d = devidos.get(quem)
        if d and abs(d[2] - c[0]) + abs(d[3] - c[3]) < 1e-4:  # ninguém mexeu nele desde então
            p = (p[0] + d[0], p[1] + d[1])
        ida = (c[0] + p[0], c[1] + p[1], c[2] + p[0], c[3] + p[1])
        if any(_cruzam(ida, q) for q in fixas) and not any(_cruzam(c, q) for q in fixas):
            ficam[quem] = [round(float(x), 7) for x in (*p, c[0], c[3])]
            return None
        return p
    for n, ids in donas.items():
        if n not in nomes and (c := moldura(doc, n)) is not None and (p := passo(n, c)):
            cd.aplicar(doc, pj.mover_vista(doc, n, *p, ids))
    for o in [o for o in doc.objetos if o.id not in de_vista]:
        if (c := _caixa_do(doc, o)) is not None and (p := passo(o.id, c)):
            cd.aplicar(doc, cd.mover(doc, [o.id], *p))
    if devidos or ficam:
        doc.aplicacao = {k: v for k, v in doc.aplicacao.items() if k != "passos_devidos"} | ({"passos_devidos": ficam} if ficam else {})


def alterar(doc, nome: str, titulo: str | None = None, escala: float | None = None, escala_escrita: bool | None = None, refazer=None,
            vao: float | None = None, mostrada: float | None = None, **mostra) -> cd.DiferencaDocumento:
    """As propriedades novas da vista num passo de desfazer. `mostra`: `cotas`, `ocultas` e `ve` (mm), só da vista criada no editor;
    `vao` (mm de papel) e `mostrada` (mm da peça que aparecem; 0: automático; `INTEIRA`): a interrupção, que vale para todas as vistas dela.
    `refazer(documento, {id da vista: campos da definição}, interrupcao=None, antes=())`: a diferença que a desenha de novo do modelo
    (`metalica_refazer.refazer`), depois das diferenças `antes`."""
    from estructo.aplicacoes import metalica_refazer as mr
    p, novo = ler(doc, nome), copy.deepcopy(doc)
    interrupcao = (p.vao if vao is None else float(vao), p.mostrada if mostrada is None else float(mostrada))
    if mostrada is not None and interrupcao[1] >= p.comprimento - 0.5 > 0 and interrupcao[1] != p.mostrada:
        interrupcao = (interrupcao[0], mj.INTEIRA)
    if interrupcao != (p.vao, p.mostrada):
        if p.vao is None:
            raise cd.ComandoRecusado("esta vista não tem trecho interrompido")
        if not VAO_MIN <= interrupcao[0] <= VAO_MAX:
            raise cd.ComandoRecusado(f"interrupção de {VAO_MIN:g} a {VAO_MAX:g} mm")
        if interrupcao[1] < 0 and interrupcao[1] != mj.INTEIRA:
            raise cd.ComandoRecusado("o comprimento mostrado da peça é maior que zero")
        if refazer is None:
            raise cd.ComandoRecusado(SEM_MODELO)
        feitas = []
        if (titulo is not None and titulo.strip() != p.titulo) or escala not in (None, p.escala) or escala_escrita not in (None, p.escala_escrita) or \
                any(v is not None and v != getattr(p, k) for k, v in mostra.items()):
            feitas.append(alterar(doc, nome, titulo, escala, escala_escrita, refazer, **mostra))
            cd.aplicar(novo, feitas[0])
        r = refazer(novo, {}, interrupcao=interrupcao, antes=feitas)
        cd.aplicar(novo, getattr(r, "diferenca", r))
        for outra in [*(novo.aplicacao.get("ampliadas") or {}), *(pj.CRIADA + c["id"] for c in pj.criadas(novo))]:
            _ao_lado(novo, outra, _por_baixo(doc, outra) if any(v["nome"] == outra for v in pj.projecoes(doc)) else 0)       # a peça mais comprida pode chegar a ela
        return dataclasses.replace(mr._diferenca(doc, novo), descricao=DO_MODELO)
    trocas = {k: v for k, v in mostra.items() if v is not None and v != getattr(p, k)}
    outra_escala = escala is not None and any(abs(float(escala) - doc.escala / v["k"]) > 1e-9 for v in pj.projecoes(doc) if v["nome"] in pj.vinculadas(doc, nome))
    if outra_escala and not dd.ESCALA_MIN <= float(escala) <= dd.ESCALA_MAX:
        raise cd.ComandoRecusado(f"escala de 1:{dd.ESCALA_MIN} a 1:{dd.ESCALA_MAX}")
    if trocas and not p.criada:
        raise cd.ComandoRecusado("cotas, linhas encobertas e profundidade mudam só nas vistas criadas no editor")
    escrita = p.escala_escrita if escala_escrita is None else bool(escala_escrita)
    if outra_escala and escala_escrita is None:              # fora da escala do desenho, a vista diz a dela
        escrita = escrita or abs(float(escala) - doc.escala) > 1e-9
    outro_titulo = None if titulo is None or titulo.strip() == p.titulo else titulo
    if p.criada and escala_escrita is not None and (outra_escala or escrita != p.escala_escrita):
        sozinha = p.tipo != vp.CORTE or abs(float(escala if outra_escala else p.escala) - doc.escala) > 1e-9
        trocas["escala_escrita"] = None if escrita == sozinha else escrita           # na definição, para o refazer do modelo a respeitar
    if outro_titulo is not None:
        _escrever(novo, nome, outro_titulo, None, p.escala_escrita)
    if outra_escala or trocas:
        if p.criada:
            if refazer is None:
                raise cd.ComandoRecusado(SEM_MODELO)
            if outra_escala:
                trocas |= {"k": doc.escala / float(escala) / _da_mae(doc, nome)} if p.tipo == vp.DETALHE else {"escala": pj.escala_inteira(float(escala))}
            r = refazer(novo, {_definicao(doc, nome)["id"]: trocas})
            cd.aplicar(novo, getattr(r, "diferenca", r))
        else:
            _mudar_a_escala(novo, nome, float(escala), escrita)
    if not p.criada and not outra_escala and escrita != p.escala_escrita:
        _escrever(novo, nome, None, p.escala, escrita)
    if outra_escala and (p.criada or p.tipo != vp.VISTA):    # em volta das vistas ao longo da peça, o resto já abriu espaço
        _ao_lado(novo, nome, _por_baixo(doc, nome))
    dif = dataclasses.replace(mr._diferenca(doc, novo), descricao=DO_MODELO if p.criada and (outra_escala or trocas) else "Propriedades da vista")
    if not (dif.criados or dif.alterados or dif.apagados):
        raise cd.ComandoRecusado("nada mudou na vista")
    return dif


def _da_mae(doc, nome: str) -> float:
    c = _definicao(doc, nome)
    return next((float(v["k"]) for v in pj.projecoes(doc) if v["nome"] == c["mae"]), 1.0)
