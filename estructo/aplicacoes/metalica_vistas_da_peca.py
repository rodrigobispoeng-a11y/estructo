"""Vistas e cortes novos da peça metálica, tirados do modelo dentro do editor (MET.30b, 25/12/2026). Sem Qt.

«Criar corte» recebe a linha clicada numa vista e corta a peça por ela; «Criar vista» a mostra de outro lado ou em perspectiva. A definição fica
em `aplicacao["criadas"]`, nas medidas da peça (s, u, v em mm), e o refazer do modelo desenha a vista de novo com a peça de agora:

{"id", "tipo": «corte», «vista», «3d» ou «detalhe», "letra", "titulo", "para": para onde está quem olha, "ponto": um ponto do plano, "ve": até onde
ela vê (mm; 0: a peça toda), "limites": [direção, de, até] do pedaço mostrado, "escala", "cotas", "ocultas", "mae": a vista em que se clicou,
"linha": os três cliques do corte (m do documento), "escala_doc": a do desenho quando a vista foi feita, "objetos" e "marcas": os ids do que foi desenhado, na vista e na mãe}. A vista de detalhe leva
"centro", "raio" e "k" no lugar dos planos.

O desenho é o mesmo dos cortes e vistas que o detalhamento gera (`metalica_conjuntos`); noutra escala, os textos ficam no tamanho do papel."""
from __future__ import annotations

import copy
import math
import uuid
from dataclasses import dataclass, field
from types import SimpleNamespace

import numpy as np

from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_conjuntos import ES, EU, EV
from estructo.aplicacoes.metalica_folha import CHAPAS, CONJUNTOS, N_CORTE, N_QUADRO, N_SUBTITULO, SUBTITULO_MM, _Folha
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import projecao_metalica as pj
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd

CORTE, VISTA, PERSPECTIVA, DETALHE = "corte", "vista", "3d", "detalhe"
ESCALAS = (1, 2, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100)
RETO = math.cos(math.radians(3.0))                          # a linha a menos disto do eixo da peça sai no eixo
FOLGA = 1.0                                                 # mm
PERSPECTIVA_MM = 300.0                                      # mm de papel


# --- a peça no modelo ---------------------------------------------------------------------------------------------------
@dataclass
class Peca:
    """A peça do desenho como o modelo a dá agora."""
    marca: str
    desenho: mj.Desenho
    chapa: bool = False
    ancoras: dict = field(default_factory=dict)


def _folha_do(doc) -> str:
    from estructo.aplicacoes import trelicada_desenho as td
    return (doc.aplicacao or {}).get(td.FOLHA_LAJES) or ""


def e_de_peca(doc) -> bool:
    """O desenho é de um conjunto, de uma peça simples ou de uma chapa, e guarda as projeções das vistas."""
    return cm.da_metalica(doc) and _folha_do(doc) in (CONJUNTOS, CHAPAS) and bool(pj.projecoes(doc))


def _exigir_peca(doc) -> None:
    if cm.da_metalica(doc) and _folha_do(doc) in (CONJUNTOS, CHAPAS) and not pj.projecoes(doc):
        raise cd.ComandoRecusado("desenho de uma versão anterior: feche o editor e refaça-o pelo cálculo para criar vistas dele")
    if not e_de_peca(doc):
        raise cd.ComandoRecusado("vistas e cortes da peça saem no desenho dela (conjunto, peça simples ou chapa); nas plantas, elevações e detalhes de "
                                 "ligação, use «Vistas da prancha»")


def da_chapa(c) -> mj.Desenho:
    corpo = vs.prisma(c.contorno, 0.0, c.t, tipo=pd.CHAPA)
    vazios = {0: [np.array([(x, y, 0.0) for x, y in v]) for v in getattr(c, "vazios", ())], 1: [np.array([(x, y, c.t) for x, y in v]) for v in getattr(c, "vazios", ())]}
    if vazios[0]:
        corpo = vs.Corpo(corpo.faces, corpo.arestas, corpo.tipo, vazios=vazios)
    return mj.Desenho([corpo], [""], [(np.array([x, y, c.t / 2]), EV, d, 0) for x, y, d in c.furos], (0.0, c.largura), (0.0, c.largura), False)


def na_fabricacao(o, marca: str, simples: bool = False, chapa: bool = False) -> Peca:
    """`o`: a obra de `metalica_desenho._obra`. Recusa quando a marca não existe mais."""
    if chapa:
        c = next((c for c, m in o.f.chapas.items() if m == marca), None)
        if c is None:
            raise cd.ComandoRecusado(f"a chapa {marca} não existe mais no modelo")
        return Peca(marca, da_chapa(c), True, mj.ancoras_da_chapa(c, marca))
    m = next((m for m in (*(o.f.perfis if simples else ()), *o.f.pilares, *o.f.vigas, *o.f.barras) if m.marca == marca), None)
    if m is None:
        raise cd.ComandoRecusado(f"a peça {marca} não existe mais no modelo")
    d = mj.da_peca(o, m.peca)
    d = mj.so_o_perfil(d) if simples else d
    return Peca(marca, d, False, mj.ancoras(d))


def peca_do_documento(edificio, criterios, doc) -> Peca:
    """A peça para o editor. Recusa o desenho que não é de peça, e aquele cuja peça mudou depois de desenhada."""
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import metalica_desenho as md
    _exigir_peca(doc)
    o, chapa = md._obra(edificio, criterios, fb.fabricacao(edificio, criterios)), _folha_do(doc) == CHAPAS
    return conferida(com_a_interrupcao(na_fabricacao(o, md.marca_da_chapa(o, doc) if chapa else md.marca_do_conjunto(o, doc).marca, bool(doc.aplicacao.get("peca_simples")), chapa), doc), doc)


def com_a_interrupcao(p: Peca, doc) -> Peca:
    """A peça com a interrupção escolhida no desenho (MET.30e), para as vistas criadas saírem como as da folha."""
    x = (doc.aplicacao or {}).get("interrupcao")
    p.desenho.interrupcao = tuple(x) if x else None
    return p


def conferida(p: Peca, doc) -> Peca:
    if p.ancoras != doc.aplicacao.get("ancoras"):
        raise cd.ComandoRecusado(f"{p.marca} mudou no modelo depois deste desenho: use «Refazer do modelo» antes de criar a vista")
    return p


# --- os eixos da vista ----------------------------------------------------------------------------------------------------
def eixos(para, em_pe: bool) -> tuple[np.ndarray, np.ndarray]:
    """(direita, cima) de quem olha a partir de `para`, como nas vistas geradas: a viga deitada, com o começo à esquerda, e o pilar em pé."""
    para = np.asarray(para, float)
    if abs(float(para @ ES)) > 1.0 - 1e-9:
        return np.cross(EV, para), EV
    ao_longo = ES - para * float(ES @ para)
    ao_longo /= np.linalg.norm(ao_longo)
    if em_pe:
        return np.cross(ao_longo, para), ao_longo
    cima = np.cross(para, ao_longo)
    return (-ao_longo, -cima) if float(cima @ EV) < -1e-6 else (ao_longo, cima)


def olhares(peca: Peca) -> dict[str, np.ndarray]:
    """{nome: para onde está quem olha} das vistas inteiras da peça."""
    if peca.chapa:
        return {"De frente": EV, "De trás": -EV, "De lado": -EU, "De topo": -ES}
    if peca.desenho.vertical:
        return {"Mesa da frente": EV, "Mesa de trás": -EV, "Alma": EU, "Outro lado da alma": -EU, "Topo": ES, "Base": -ES}
    return {"De cima": EV, "De frente": -EU, "De baixo": -EV, "De trás": EU, "Ponta do começo": -ES, "Ponta do fim": ES}


def escala_sugerida(peca: Peca, olhar: str, escala_doc: int) -> int:
    """A do desenho; na perspectiva, que não interrompe a peça, a primeira em que ela cabe em `PERSPECTIVA_MM` de papel."""
    if olhar not in isometricas():
        return int(escala_doc)
    pontos = np.vstack([np.asarray(x[2:8], float).reshape(2, 3) for x in peca.ancoras["corpos"]])
    maior = float((pontos.max(axis=0) - pontos.min(axis=0)).max())
    return max(int(escala_doc), next((e for e in ESCALAS if maior / e <= PERSPECTIVA_MM), ESCALAS[-1]))


def isometricas() -> dict[str, tuple[float, float]]:
    from estructo.modelo.vistas_desenho import ISOMETRICAS
    return dict(ISOMETRICAS)


# --- o pedaço da peça -------------------------------------------------------------------------------------------------------
def fatiado(d: mj.Desenho, planos, para, corta: bool = False) -> tuple[mj.Desenho | None, list]:
    """(a peça do lado dos `planos`, [(corpo inteiro, seções)] do primeiro plano se ele `corta`). `planos`: [(ponto, direção que fica)]."""
    corpos, nomes, novo, secoes = [], [], {}, []
    for k, (c, nome) in enumerate(zip(d.corpos, d.nomes)):
        q, mais = c.visto_de(np.asarray(para, float)), []
        for n, (ponto, fica) in enumerate(planos):
            q, segs = vs._fatia(q, np.asarray(ponto, float), np.asarray(fica, float), True)
            mais = [z for x in mais if len(z := vs._aparar(x, ponto, fica))]
            if corta and n == 0 and len(segs):
                mais.append(segs)
                secoes.append((c, vs._tampas(segs, np.asarray(fica, float))))
            if q is None:
                break
        if q is None:
            continue
        if mais:
            q = vs.Corpo(q.faces, np.concatenate([q.arestas, *mais]), q.tipo, q.dono, q.dados)
        novo[k] = len(corpos)
        corpos.append(q)
        nomes.append(nome)
    if not corpos:
        return None, []
    furos = [(p, dire, ø, novo[k]) for p, dire, ø, k in d.furos if k in novo and
             all(float((p - np.asarray(o, float)) @ np.asarray(n, float)) > (-ø / 2 if abs(float(dire @ np.asarray(n, float))) < 0.1 else -FOLGA) for o, n in planos)]
    a, b = min(float(c.caixa[0][0]) for c in corpos), max(float(c.caixa[1][0]) for c in corpos)

    def dentro(z) -> tuple[float, float]:
        return min(max(z[0], a), b), max(min(z[1], b), a)
    perfil = dentro(d.do_perfil)
    if perfil[1] - perfil[0] < 1.0:
        perfil = dentro(d.acabado)
    return mj.Desenho(corpos, nomes, furos, dentro(d.acabado), perfil, d.vertical, d.simples, d.escada, zero=d.do_perfil[0], interrupcao=d.interrupcao), secoes


# --- desenhar ---------------------------------------------------------------------------------------------------------------
@dataclass
class Desenhada:
    """A vista pronta, com o zero dela em `projecao["o"]` do documento."""
    objetos: list
    projecao: dict
    pecas: list

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        cs = [c for o in self.objetos if (c := dd.caixa_objeto(o)) is not None]
        return min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs)

    def movida(self, dx: float, dy: float) -> Desenhada:
        return Desenhada([pj.deslocado(o, dx, dy) for o in self.objetos], pj.movida(self.projecao, dx, dy), [pj.movida(x, dx, dy) for x in self.pecas])


def desenhar(peca: Peca, c: dict, escala_doc: int) -> Desenhada:
    """A vista `c`, com o zero dela na origem do documento."""
    f = _Folha(c["escala"])
    f.com_meio = True
    f.em(0.0, 0.0)
    f.diz_escala = c.get("escala_escrita")                   # a escolhida nas propriedades (MET.30d)
    if f.diz_escala is None:                                 # o corte na escala do desenho sai como os da folha, sem a repetir
        f.diz_escala = c["tipo"] != CORTE or abs(f.escala - escala_doc) > 1e-9
    feita = (_perspectiva if c["tipo"] == PERSPECTIVA else _plana)(f, peca, c)
    if not f.objetos:
        raise cd.ComandoRecusado("não há peça nessa vista")
    k = float(escala_doc) / f.escala                         # os textos em mm de papel ficam; só o lugar deles é ampliado
    for o in f.objetos:
        _ampliar(o, k)
    nome = c["id"][:8]
    for o in f.objetos:
        if o.conjunto:
            o.conjunto += f" {nome}"
    v, pecas = feita

    def amplia(x: dict) -> dict:
        x = {**x, "caixa": [round(z * k, 6) for z in x["caixa"]]}
        if "o" in x:
            x |= {"o": [round(z * k, 6) for z in x["o"]], "k": k, "passos": [[round(q * k, 6), s] for q, s in x["passos"]]}
        return x
    saida = Desenhada(f.objetos, {**amplia(v), "nome": pj.CRIADA + c["id"], "faixas": []}, [amplia(x) for x in pecas])
    return saida.movida(-saida.projecao["o"][0], -saida.projecao["o"][1])


def _ampliar(o, k: float) -> None:
    if o.primitiva is not None:
        o.primitiva.pontos = [(float(x) * k, float(y) * k) for x, y in o.primitiva.pontos]
        o.primitiva.raio = o.primitiva.raio * k if o.primitiva.raio else o.primitiva.raio
    else:
        o.anotacao.pontos = [(float(x) * k, float(y) * k) for x, y in o.anotacao.pontos]


def _planos(c: dict) -> tuple[list, list]:
    """(o do corte e o do fundo, os dos lados)."""
    para, ponto = np.array(c["para"], float), np.array(c["ponto"], float)
    corte = [(ponto, -para)] if c["tipo"] == CORTE else []
    fundo = [(ponto - para * c["ve"], para)] if c.get("ve") else []
    lados = []
    if c.get("limites"):
        d, a, b = np.array(c["limites"][0], float), *c["limites"][1:]
        lados = [(d * a, d), (d * b, -d)]
    return corte + fundo, lados


def _titulo(f: _Folha, c: dict, x: float, y: float) -> None:
    f.texto(N_SUBTITULO, c["titulo"], (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")


def _escrever_escala(f: _Folha, c: dict, x: float, y: float) -> None:
    if f.diz_escala:
        f.texto(N_QUADRO, f"ESCALA 1:{cm.escrever(f.escala)}", (x, y - 4.0 * f.mm), alinhar="esquerda")


def _plana(f: _Folha, peca: Peca, c: dict) -> tuple[dict, list]:
    d, para = peca.desenho, np.array(c["para"], float)
    direita, cima = eixos(para, d.vertical)
    corte, lados = _planos(c)
    ao_longo = not peca.chapa and max(abs(float(direita @ ES)), abs(float(cima @ ES))) > 1.0 - 1e-9
    d, secoes = fatiado(d, [*corte, *lados] if ao_longo else lados, para, ao_longo and c["tipo"] == CORTE)
    if d is None:
        raise cd.ComandoRecusado("não há peça nessa vista")
    if ao_longo:
        return _ao_longo(f, peca.desenho, d, secoes, c, direita, cima)
    ponto = np.array(c["ponto"], float) if c["tipo"] == CORTE else para * (max(float((np.vstack(x.faces) @ para).max()) for x in d.corpos) + 10.0)
    ve = float(c.get("ve") or 0.0)
    perto = float(ponto @ para)
    meus = [x for x in d.corpos if float((np.vstack(x.faces) @ para).min()) < perto - 0.1 and (not ve or float((np.vstack(x.faces) @ para).max()) > perto - ve + 0.1)]
    x = mj.Corte(c["letra"], 0.0, 1.0, 0.0, [q for q in meus if not d.principal(q)], [], eixos=(ponto, direita, cima, ve), titulo=c["titulo"], ocultas=c["ocultas"])
    x.furos = [q for q in d.furos if c["tipo"] == CORTE and d.principal(d.corpos[q[3]]) and -(ve or 1e9) < float((q[0] - ponto) @ para) < 0]
    mj._corte(None, f, d, x, 0.0, 0.0)
    if x.projecao is None:
        raise cd.ComandoRecusado("não há peça nessa vista")
    _escrever_escala(f, c, 0.0, 0.0)
    if not c["cotas"]:
        f.objetos = [o for o in f.objetos if not o.conjunto.startswith((cm.COTA, cm.ACUMULADAS, cm.MARCA))]
    pecas = []
    for q, nome in zip(d.corpos, d.nomes):
        if nome and any(q is z for z in meus):
            (a, b), (g, h) = mj._projetado(q, direita, cima)
            (x0, y0), (x1, y1) = (pj.no_desenho(x.projecao, *z) for z in ((a, b), (g, h)))
            pecas.append({"marca": nome, "tipo": "Chapa" if q.tipo == pd.CHAPA else "Perfil", "caixa": [round(z, 5) for z in (x0, y0, x1, y1)]})
    return x.projecao, _sem_repetir(pecas)


def _sem_repetir(pecas) -> list:
    vistas, saida = set(), []
    for x in pecas:
        if (chave := (x["marca"], *x["caixa"])) not in vistas:
            vistas.add(chave)
            saida.append(x)
    return saida


def _ao_longo(f: _Folha, inteira: mj.Desenho, d: mj.Desenho, secoes, c: dict, direita, cima) -> tuple[dict, list]:
    """A peça deitada ou em pé, com os trechos lisos interrompidos, como nas vistas do conjunto."""
    tr = mj.trechos(d, f.escala, inteira=inteira)
    for m in (24.0, 34.0, 48.0):
        if tr.curta(f.escala):
            tr = mj.trechos(d, f.escala, m, inteira)
    outro = direita if d.vertical else cima
    v = mj.Vista(f, d, tr, outro, 0.0, 0.0, por_tras=not d.vertical and float(direita @ ES) < 0)
    v.com_ocultas = v.com_ocultas and c["ocultas"]
    v.desenhar()
    for corpo, faces in secoes:
        planas = [[(float(q @ ES), float(q @ outro)) for q in face] for face in faces]
        planas = mj.sem_furos(inteira, corpo, planas, np.array(c["ponto"], float), ES, outro)
        for face in planas:
            for s0, s1 in tr.fica:
                for pedaco in _entre(face, s0, s1):
                    _hachurar(f, corpo, [v.p(*q) for q in pedaco])
    w0, w1 = v.largura()
    pe0, pe1 = (v.x0 + w0 / 1000, v.x0 + w1 / 1000) if d.vertical else (v.y0 + w1 / 1000, v.y0 + w0 / 1000)
    mesmo = abs(d.acabado[0] - inteira.acabado[0]) < FOLGA and abs(d.acabado[1] - inteira.acabado[1]) < FOLGA
    if c["cotas"]:
        refs, furos = mj.o_que_cotar(v, abs(float(outro @ EV)) > 0.9)
        mj.cotar(v, refs, furos, pe0, pe1, inteira=mesmo)
        _da_altura(v, w0, w1)
        mj._marcas(v, False)
    x0, _y0, _x1, y1 = f.caixa()
    y = y1 + 9.0 * f.mm
    _titulo(f, c, x0, y)
    _escrever_escala(f, c, x0, y)
    return v.projecao(c["titulo"], ()), v.pecas({})


def _entre(face, s0: float, s1: float) -> list:
    from shapely.geometry import Polygon, box
    p = Polygon(face).buffer(0)
    z = p.intersection(box(s0, p.bounds[1] - 1.0, s1, p.bounds[3] + 1.0))
    return [list(g.exterior.coords)[:-1] for g in getattr(z, "geoms", [z]) if g.geom_type == "Polygon" and g.area > 0.5]


def _hachurar(f: _Folha, corpo, face_na_folha) -> None:
    """`metalica_conjuntos.hachurar` com o contorno já em m da folha."""
    x0, y0, k = f.x0, f.y0, f.k
    f.x0, f.y0, f.k = 0.0, 0.0, 1000.0
    mj.hachurar(f, corpo, face_na_folha)
    f.x0, f.y0, f.k = x0, y0, k


def _da_altura(v: mj.Vista, w0: float, w1: float) -> None:
    """A altura do perfil e, se passa dele, a total, na ponta do começo."""
    f, mm = v.f, v.f.mm
    p0, p1 = v.largura(v.d.perfis)
    ws = mj._unicos([w0, p0, p1, w1])
    a = v.p(v.tr.a if v.sentido > 0 else v.tr.b, 0.0)
    onde = (a[1] if v.em_pe else a[0]) - mj.FILA_MM * mm
    pos = {v.p(0.0, w)[0 if v.em_pe else 1]: w for w in ws}
    pe = (a[1] if v.em_pe else a[0]) - 0.8 * mm
    mv.corrente(f, list(pos), onde, em_pe=not v.em_pe, pes={q: pe for q in pos}, oc=v.oc, medidas=pos)


def _perspectiva(f: _Folha, peca: Peca, c: dict) -> tuple[dict, list]:
    """A peça de um canto; na de pilar, o comprimento fica em pé."""
    from estructo.aplicacoes import metalica_cena as mc
    from estructo.aplicacoes import metalica_plantas as mp
    d = peca.desenho
    M = np.array([EU, EV, ES] if d.vertical else [ES, EU, EV])
    x, y = (M.T @ z for z in mp.olhar(*c["angulos"]))
    furos = mc.aneis_dos_furos(SimpleNamespace(furados=[(d.corpos[k], p, dire, ø) for p, dire, ø, k in d.furos]))
    mp.linhas_da_perspectiva(f, d.corpos, x, y, furos)
    if not f.objetos:
        raise cd.ComandoRecusado("não há peça nessa vista")
    lo, hi = mp.extensao(d.corpos, x, y)
    meio = (lo + hi) / 2 / 1000.0
    x0, y0, x1, y1 = f.caixa()
    _titulo(f, c, x0, y1 + 9.0 * f.mm)
    _escrever_escala(f, c, x0, y1 + 9.0 * f.mm)
    return mj.projecao(c["titulo"], x, y, (-float(meio[0]), -float(meio[1])), (x0, y0, x1, y1)), []


# --- o que os cliques pedem ---------------------------------------------------------------------------------------------------
def corte_pela_linha(doc, peca: Peca, a, b, lado, letra: str, escala: int, ve: float = 0.0, cotas: bool = True, ocultas: bool = True) -> dict:
    """A definição do corte pela linha `a`–`b` clicada numa vista, olhando para o ponto `lado`. `ve`: mm; negativo: até o ponto `lado`."""
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    mae = pj.projecao_no_ponto(doc, meio)
    if mae is None:
        raise cd.ComandoRecusado("a linha de corte tem de passar por uma vista da peça")
    if mae["nome"].startswith(pj.CRIADA) and next((c["tipo"] for c in pj.criadas(doc) if pj.CRIADA + c["id"] == mae["nome"]), "") == PERSPECTIVA:
        raise cd.ComandoRecusado("a linha de corte não pode ser na vista 3D; use uma vista de lado")
    p, q, r = (np.array(pj.na_vista(mae, z)) for z in (a, b, lado))
    n = float(np.linalg.norm(q - p))
    if n < 1.0:
        raise cd.ComandoRecusado("a linha de corte precisa de dois pontos separados")
    u = (q - p) / n
    for e in (np.array([1.0, 0.0]), np.array([0.0, 1.0])):
        if abs(float(u @ e)) > RETO:                         # quase reta: no eixo, pelo meio da linha
            m = (p + q) / 2
            u = e * math.copysign(1.0, float(u @ e))
            p, q = m - u * n / 2, m + u * n / 2
    normal = np.array([-u[1], u[0]])
    fundura = float((r - p) @ normal)
    if abs(fundura) < 0.5:
        raise cd.ComandoRecusado("clique fora da linha, do lado para onde o corte olha")
    direita, cima = (np.array(mae[k], float) for k in ("direita", "cima"))

    def na_peca(z) -> np.ndarray:
        return z[0] * direita + z[1] * cima
    para = -math.copysign(1.0, fundura) * na_peca(normal)    # quem olha fica do outro lado
    ao_longo = na_peca(u)
    todos = np.concatenate([np.vstack(c.faces) @ ao_longo for c in peca.desenho.corpos])
    de, ate = sorted((float(na_peca(p) @ ao_longo), float(na_peca(q) @ ao_longo)))
    limites = None
    if de > todos.min() + FOLGA or ate < todos.max() - FOLGA:
        limites = [_lista(ao_longo), round(max(de, float(todos.min()) - 10.0), 1), round(min(ate, float(todos.max()) + 10.0), 1)]
        if limites[2] - limites[1] < 1.0:
            raise cd.ComandoRecusado("a linha de corte não passa pela peça")
    c = {"id": uuid.uuid4().hex, "tipo": CORTE, "letra": letra, "titulo": f"CORTE {letra}-{letra}", "para": _lista(para), "ponto": _lista(na_peca(p), 1),
         "ve": round(abs(fundura) if ve < 0 else ve, 1), "limites": limites, "escala": int(escala), "cotas": bool(cotas), "ocultas": bool(ocultas), "mae": mae["nome"], "linha": [_lista(z, 6) for z in (a, b, lado)]}
    antes = [float((np.vstack(x.faces) @ para).max()) for x in peca.desenho.corpos], [float((np.vstack(x.faces) @ para).min()) for x in peca.desenho.corpos]
    onde = float(na_peca(p) @ para)
    if not min(antes[1]) < onde < max(antes[0]):
        raise cd.ComandoRecusado("a linha de corte não passa pela peça")
    return c


def _lista(v, casas: int = 9) -> list[float]:
    return [round(float(x), casas) + 0.0 for x in v]


def vista_inteira(peca: Peca, nome: str, escala: int, cotas: bool = True, ocultas: bool = True) -> dict:
    """`nome`: de `olhares` ou de `isometricas`."""
    c = {"id": uuid.uuid4().hex, "letra": "", "escala": int(escala), "cotas": bool(cotas), "ocultas": bool(ocultas), "limites": None, "ve": 0.0, "ponto": [0.0, 0.0, 0.0],
         "mae": ""}
    if nome in (iso := isometricas()):
        return {**c, "tipo": PERSPECTIVA, "titulo": "VISTA 3D", "angulos": list(iso[nome]), "para": [0.0, 0.0, 0.0]}
    para = olhares(peca).get(nome)
    if para is None:
        raise cd.ComandoRecusado(f"vista desconhecida: {nome}")
    return {**c, "tipo": VISTA, "titulo": f"VISTA {nome}".upper(), "para": _lista(para)}


def marca_do_corte(doc, a, b, lado, letra: str) -> list:
    """A linha de corte com as setas e a letra na vista mãe, editável como a da ferramenta «Marca de corte»."""
    from estructo.desenho.ferramentas_metalica import MarcaDeCorte
    return MarcaDeCorte(N_CORTE, texto=letra)._feito(doc, tuple(a), tuple(b), tuple(lado))


def inserir(doc, c: dict, feita: Desenhada, marcas=(), descricao: str = "") -> cd.DiferencaDocumento:
    """A vista no documento, num passo de desfazer: os objetos, a marca na mãe e a definição."""
    marcas = list(marcas)
    dif = cd.criar(doc, [*feita.objetos, *marcas])
    antes = copy.deepcopy(doc.aplicacao)
    depois = acrescentada(doc.aplicacao, {**c, "escala_doc": int(doc.escala), "objetos": [o.id for o in feita.objetos], "marcas": [o.id for o in marcas]}, feita)
    return cd.DiferencaDocumento(descricao or c["titulo"].capitalize(), doc.id, criados=dif.criados, propriedades=(("aplicacao", antes, depois),))


def acrescentada(aplicacao: dict, c: dict, feita: Desenhada) -> dict:
    a = copy.deepcopy(aplicacao)
    a["criadas"] = [*(a.get("criadas") or ()), c]
    a["projecoes"] = [*a["projecoes"], feita.projecao]
    a["vistas"] = pj.todas_as_vistas(a)
    if feita.pecas:
        a["pecas_no_desenho"] = [*(a.get("pecas_no_desenho") or ()), *feita.pecas]
    return a
