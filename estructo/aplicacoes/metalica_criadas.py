"""Os desenhos que o projetista pede da estrutura metálica (MET.22g e MET.22e): as vistas criadas (elevação, corte, planta e 3D, com a caixa de
escopo) e a ligação escolhida com as vistas dela. Sem Qt.

A cena de `metalica_cena` é recortada pela caixa e pelos elementos da vista; o que passa do limite fica com a face do corte. As cotas, marcas e
níveis são os das elevações e plantas de montagem. Medidas em mm, nos eixos do edifício; as de `VistaDesenho`, em m.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_elevacoes as me
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import LIGACOES, MONTAGEM, N_SUBTITULO, SUBTITULO_MM, _documento, _escala, _Folha, _largura
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import vistas_desenho as vd

VISTA_MM = (700.0, 430.0)                   # o que a vista pode ocupar no papel
ESCALAS = tuple(e for e in vd.ESCALAS if e >= 10)
ORDEM_DA_VISTA, ORDEM_DA_LIGACAO = 700, 800
MESMO_LUGAR = 300.0                         # mm: a ligação da vista é o nó mais perto do lugar guardado
EM_VOLTA_DO_NO = 300.0                      # mm de peça além dos parafusos
ENTRE_VISTAS_MM = 22.0
SOBRE_O_CORTE = 30.0                        # mm do parafuso mais alto ao plano da vista superior


# --- recorte ------------------------------------------------------------------------------------------------------------
def aparado(c: vs.Corpo, planos) -> vs.Corpo | None:
    """O corpo dentro dos planos, com as faces e o contorno de cada corte. None: ficou todo fora."""
    cortes = []
    for p, n in planos:
        p, n = np.asarray(p, float), np.asarray(n, float)
        c, contorno = vs._fatia(c, p, n, True)
        if c is None:
            return None
        cortes = [q for s in cortes if (q := _segmento(s, p, n)) is not None]
        cortes += list(contorno)
    return replace(c, arestas=np.concatenate([c.arestas, np.array(cortes)]) if len(c.arestas) else np.array(cortes)) if cortes else c


def _segmento(s, p, n):
    """O trecho do segmento do lado de n."""
    h = (s - p) @ n
    if (h <= 1e-6).all():
        return None
    s = np.array(s, float)
    for k in (0, 1):
        if h[k] < 0:
            s[k] = s[1 - k] + (s[k] - s[1 - k]) * h[1 - k] / (h[1 - k] - h[k])
    return s


@dataclass
class Janela:
    """A caixa de escopo em mm."""
    centro: np.ndarray
    u: np.ndarray
    v: np.ndarray
    meia: tuple                                # (largura, altura, profundidade) / 2

    @classmethod
    def da_vista(cls, vista: vd.VistaDesenho) -> Janela:
        return cls(np.array(vista.centro) * 1000, np.array(vista.u), np.array(vista.v),
                   (500 * vista.largura, 500 * vista.altura, 500 * vista.profundidade))

    @property
    def planos(self) -> list:
        return mv.janela(self.centro, self.u, self.v, self.meia[:2], self.meia[2], self.meia[2])

    @property
    def caixa(self) -> tuple:
        return mv.caixa_da_janela(self.centro, self.u, self.v, self.meia[:2], self.meia[2], self.meia[2])

    def tem(self, p) -> bool:
        w = np.asarray(p, float) - self.centro
        return all(abs(float(w @ e)) <= m for e, m in zip((self.u, self.v, np.cross(self.u, self.v)), self.meia))

    def corpos(self, lista) -> list:
        return [x for c in mv.na_caixa(lista, *self.caixa) if (x := aparado(c, self.planos)) is not None]


def _da_peca(p: mc.Peca, ids) -> bool:
    return ids is None or p.elemento_id in ids or any(i in ids for i in (*p.elementos, *p.outros))


def com_principais(edificio, ids) -> frozenset | None:
    """Com a peça principal do conjunto soldado: a chapa escolhida se vê no conjunto dela."""
    if ids is None:
        return None
    ids = set(ids)
    while novas := {s.principal for s in edificio.soldas_metalicas if s.principal not in ids and ids & set(s.secundarias)}:
        ids |= novas
    return frozenset(ids)


def recortada(cena: mc.Cena, janela: Janela | None, ids=None) -> mc.Cena:
    """A cena só com os elementos `ids` (None: todos), aparados pela caixa."""
    saida, novas = mc.Cena(prefixo=cena.prefixo), {}
    for p in cena.pecas:
        if not _da_peca(p, ids):
            continue
        corpos = p.corpos if janela is None else mv.na_caixa(p.corpos, *janela.caixa)
        pares = [(c, c if janela is None else aparado(c, janela.planos)) for c in corpos]
        pares = [(c, replace(x)) for c, x in pares if x is not None]
        if not pares:
            continue
        s = (np.vstack([fa for c, x in pares if c is p.corpos[0] for fa in x.faces] or [fa for _c, x in pares for fa in x.faces]) - p.T) @ p.R[:, 0]
        de = {id(c): x for c, x in pares}
        q = replace(p, corpos=[x for _c, x in pares], s0=max(p.s0, float(s.min())), s1=min(p.s1, float(s.max())),
                    furados=[(de[id(f[0])], *f[1:]) for f in p.furados if id(f[0]) in de and (janela is None or janela.tem(f[1]))])
        if q.s1 <= q.s0:                                   # do elemento só ficaram as chapas
            q.s0, q.s1 = float(s.min()), float(s.max())
        for x in q.corpos:
            x.dono = q
        novas[id(p)] = q
        saida.pecas.append(q)

    def fica(p) -> bool:
        return janela is None or janela.tem(p)
    ficam = [(b, replace(b, pecas=[novas[id(p)] for p in b.pecas if id(p) in novas])) for b in cena.parafusos
             if fica(b.meio) and any(id(p) in novas for p in b.pecas)]
    saida.parafusos = [x for _b, x in ficam]
    das_soldas = [(b, replace(b, pecas=[novas[id(p)] for p in b.pecas], chapa=next((c for c in novas[id(b.pecas[0])].corpos if c.dados is b.chapa.dados), b.chapa)))
                  for b in cena.soldas if fica(b.meio) and all(id(p) in novas for p in b.pecas)]
    saida.soldas = [x for _b, x in das_soldas]
    if cena.nomes:                                          # o nome do nó (MET.28) fica com cada parafuso dele que aparece
        do_no = {id(b): cena.nomes[n.chave] for n in mc.nos(cena) if n.chave in cena.nomes for b in n.parafusos}
        saida.nomes = {id(x): do_no[id(b)] for b, x in (*ficam, *das_soldas) if id(b) in do_no}
    pes = [p.ponto(p.s0) for p in cena.pilares if id(p) in novas]

    def sob(c) -> bool:
        if ids is None:
            return True
        lo, hi = c.caixa
        return any((lo[:2] - 400 < q[:2]).all() and (q[:2] < hi[:2] + 400).all() and lo[2] - 400 < q[2] < hi[2] + 600 for q in pes)
    for nome in ("blocos", "grouts", "arruelas", "porcas"):
        lista = [c for c in getattr(cena, nome) if sob(c)]
        setattr(saida, nome, lista if janela is None else janela.corpos(lista))
    saida.chumbadores = [c for c in cena.chumbadores if fica(c.eixo[0]) and (ids is None or any(math.dist(c.eixo[0][:2], q[:2]) < 1000 for q in pes))]
    saida.lajes = [] if ids is not None else list(cena.lajes) if janela is None else janela.corpos(cena.lajes)
    return saida


# --- medidas da vista -----------------------------------------------------------------------------------------------------
def ajustada(edificio, cena: mc.Cena, vista: vd.VistaDesenho) -> vd.VistaDesenho:
    """A vista com a caixa que acompanha os elementos posta em volta deles agora."""
    if vista.tipo == vd.LIGACAO or not vista.acompanha:
        return vista
    ids = com_principais(edificio, vd.os_da_vista(edificio, vista))
    pontos = [q / 1000 for p in cena.pecas if _da_peca(p, ids) for c in p.corpos for q in _cantos(c)]
    return vd.em_volta(vista, pontos)


def _cantos(c: vs.Corpo) -> np.ndarray:
    return np.array(np.meshgrid(*zip(*c.caixa))).T.reshape(-1, 3)


# --- as vistas criadas ----------------------------------------------------------------------------------------------------
def documento(o, cena: mc.Cena, vista: vd.VistaDesenho, nome: str = "", ordem: int = ORDEM_DA_VISTA):
    """(o desenho da vista, aviso). Sem nada dentro da caixa, (None, o motivo)."""
    ids = com_principais(o.edificio, vd.os_da_vista(o.edificio, vista))
    if ids is not None and not ids:
        return None, f"{vista.nome}: o grupo da vista não tem mais elementos" if vista.grupo_id else f"{vista.nome}: sem elementos"
    vista = ajustada(o.edificio, cena, vista)
    parte = recortada(cena, Janela.da_vista(vista), ids)
    if not parte.pecas:
        return None, f"{vista.nome}: nenhuma peça de aço dentro da caixa da vista"
    nome = nome or vista.nome
    titulo = vista.nome.upper()
    dados = {"vista_id": vista.id, "elementos": sorted({i for p in parte.pecas for i in (p.elemento_id, *p.elementos, *p.outros) if i})}
    if vista.tipo == vd.PERSPECTIVA:
        corpos = mp.da_perspectiva(parte)
        d = mp.perspectiva(o, corpos, titulo, ordem, VISTA_MM, mp.dos_furos(parte.pecas), (vista.azimute, vista.elevacao), vista.escala, nome, ESCALAS, **dados)
        return d, ""
    f = (_em_planta if vista.tipo == vd.PLANTA else _de_lado)(o, parte, vista, titulo)
    return _documento(f, nome, MONTAGEM, ordem, **dados), ""


def _tamanho(parte: mc.Cena, vista) -> tuple[float, float]:
    lo, hi = mp.extensao([c for p in parte.pecas for c in p.corpos], np.array(vista.u), np.array(vista.v))
    return float(hi[0] - lo[0]), float(hi[1] - lo[1])


def _de_lado(o, parte: mc.Cena, vista, titulo: str) -> _Folha:
    """A elevação ou o corte, com os eixos que atravessam, as cotas, os níveis e as marcas."""
    direita, centro = np.array(vista.u), np.array(vista.centro) * 1000
    largura, altura = _tamanho(parte, vista)
    f = _Folha(vista.escala or _escala(ESCALAS, (largura, VISTA_MM[0] - 60), (altura, VISTA_MM[1] - 90)))
    pl = me.Plano(centro, direita, parte.pecas, _eixos_que_passam(o, parte, vista), terreno=bool(parte.blocos),
                  ligacoes=f.escala <= 20, lajes=parte.lajes if vista.tipo == vd.CORTE else [])
    u0, _u1, zp, zt, _fundo, oc = me.vista(f, o, parte, pl, (0.0, 0.0))
    _marcas_das_deitadas(f, oc, parte, direita, centro, zp)
    me._cotas_de_cima(f, parte, pl, zt, zp)
    me._niveis(f, pl, o.edificio, u0, zp)
    me._nomes_dos_nos(f, parte, pl, oc, (u0, zp, zt))
    _titulo(f, titulo, f.p((u0, 0))[0], f.caixa()[1] - 7.0 * f.mm, parte)
    return f


def _marcas_das_deitadas(f: _Folha, oc, parte: mc.Cena, direita, centro, zp: float) -> None:
    """As terças, correntes e escoras ao longo da vista, que `me.vista` deixa sem marca."""
    vistos = set()
    for p in parte.pecas:
        if p.elemento in (pd.PILAR, pd.VIGA) or np.ptp(np.array(p.caixa), 0)[2] >= 500:
            continue
        a, b = (((q - centro) @ direita, q[2] - zp) for q in p.pontas)
        k = (cena_nome := parte.nome(p.marca), round(float(a[0]) / 300), round(float(b[0]) / 300), round(float(a[1]) / 100))
        if abs(float(b[0] - a[0])) / 1000 < _largura(cena_nome, 2.0) * f.mm or k in vistos:
            continue
        vistos.add(k)
        mp.marca_ao_longo(f, oc, cena_nome, f.p(a), f.p(b), me._meia_altura(p) / 1000)


def _eixos_que_passam(o, parte: mc.Cena, vista) -> list:
    """[(mm da origem da vista, nome)] dos eixos de locação que cruzam o plano dela entre as peças."""
    direita, centro = np.array(vista.u), np.array(vista.centro) * 1000
    normal = np.cross(direita, mv.Z)
    us = [float((q - centro) @ direita) for p in parte.pecas for c in p.corpos for q in _cantos(c)]
    saida = []
    for nome, p, d in o.eixos:
        den = float(np.dot((d[0], d[1], 0.0), normal))
        if abs(den) < 0.5:
            continue
        p = np.array([p[0], p[1], 0.0]) * 1000
        t = float((centro - p) @ normal) / den
        u = float((p + t * np.array([d[0], d[1], 0.0]) - centro) @ direita)
        if min(us) - 300 < u < max(us) + 300:
            saida.append((u, nome))
    return sorted(saida)


def _em_planta(o, parte: mc.Cena, vista, titulo: str) -> _Folha:
    """Vista de cima, com a caixa cortando o que está acima dela."""
    u, v, centro = np.array(vista.u), np.array(vista.v), np.array(vista.centro) * 1000
    largura, altura = _tamanho(parte, vista)
    f = _Folha(vista.escala or _escala(ESCALAS, (largura, VISTA_MM[0] - 60), (altura, VISTA_MM[1] - 90)))
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    corpos = [c for p in parte.pecas for c in p.corpos if max(c.caixa[1] - c.caixa[0]) > 0.7 * f.escala]
    ls = mv.sem_coladas(mv.linhas(f, corpos, centro, u, v), 0.3 * f.escala, True)
    mv.desenhar(f, ls)
    for x in ls:
        oc.reta(f.p(x.a), f.p(x.b))
    vistos = set()
    for b in parte.parafusos:
        w = b.meio - centro
        if len(b.pecas) > 1 and (k := (round(float(w @ u) / 10), round(float(w @ v) / 10))) not in vistos:
            vistos.add(k)
            mv.parafuso(f, b, centro, u, v, simples=True)
    lo, hi = mp.extensao(corpos, u, v)
    d = np.array([centro @ u, centro @ v])
    x0, y0, x1, y1 = (float(q) / 1000 for q in (*(lo - d), *(hi - d)))
    eixos = [(nome, _no_plano(p, centro, u, v), (float(np.dot((e[0], e[1], 0.0), u)), float(np.dot((e[0], e[1], 0.0), v)))) for nome, p, e in o.eixos]
    exs, eys = mv.ortogonais(eixos)
    exs, eys = [e for e in exs if x0 - 0.3 < e[0] < x1 + 0.3], [e for e in eys if y0 - 0.3 < e[0] < y1 + 0.3]
    nomes = {n for _v, n in (*exs, *eys)}
    caixa = (x0, y0, x1, y1)
    mv.eixos(f, [e for e in eixos if e[0] in nomes], caixa, (27.0 * f.mm,) * 4, oc)
    mp.cotas_dos_eixos(f, [q for q, _n in exs], [q for q, _n in eys], caixa, oc)
    marcados = set()
    for p in sorted(parte.pecas, key=lambda p: abs(p.s1 - p.s0)):
        a, b = (((q - centro) @ u, (q - centro) @ v) for q in p.pontas)
        a, b = np.array(a, float) / 1000, np.array(b, float) / 1000
        deitada = np.ptp(np.array(p.caixa), 0)[2] < 1500    # o contraventamento em pé fica sob a viga
        if p.elemento == pd.PILAR or not deitada or np.linalg.norm(b - a) < _largura(parte.nome(p.marca), 2.0) * f.mm:
            continue
        k = (parte.nome(p.marca), *np.round((a + b) / 2, 1))
        if k not in marcados:
            marcados.add(k)
            mp.marca_ao_longo(f, oc, parte.nome(p.marca), a, b, _meia_em_planta(p, u, v))
    for p in parte.pecas:
        if p.elemento == pd.PILAR:
            q = p.ponto(p.s0)
            c = (float((q - centro) @ u) / 1000, float((q - centro) @ v) / 1000)
            mv.chamada_livre(f, oc, [parte.nome(p.marca)], c, ml._meia_largura(p) / 1000)
    mp.etiquetas(f, oc, parte, [(n, _no_plano(n.ponto / 1000, centro, u, v)) for n in mc.nos(parte)])
    bx0, by0, *_ = f.caixa()
    _titulo(f, titulo, bx0, by0 - 6.0 * f.mm, parte)
    return f


def _no_plano(p, centro, u, v) -> tuple[float, float]:
    w = np.array([p[0], p[1], centro[2] / 1000]) - centro / 1000
    return float(w @ u), float(w @ v)


def _meia_em_planta(p: mc.Peca, u, v) -> float:
    a, b = p.pontas
    d = np.array([(b - a) @ u, (b - a) @ v])
    d /= np.linalg.norm(d) or 1.0
    g = -d[1] * u + d[0] * v
    return max(abs(float((q - a) @ g)) for c in p.corpos[:1] for fa in c.faces for q in fa) / 1000


def _titulo(f: _Folha, texto: str, x: float, y: float, cena: mc.Cena) -> None:
    mv.titulo(f, texto, (x, y))
    if cena.prefixo:
        w = (_largura(f"* = {cena.prefixo}", 2.5) + 8) * f.mm
        mv.legenda(f, cena.prefixo, (max(f.caixa()[2] - w, x + (_largura(texto, TITULO_DETALHE_MM) + 12) * f.mm), y + 3.0 * f.mm))


# --- as ligações ------------------------------------------------------------------------------------------------------------
@dataclass(eq=False)
class Lugar:
    """Um nó da estrutura: o encontro parafusado ou a base de um pilar."""
    tipo: str
    ponto: np.ndarray                          # mm
    detalhe: str                               # o nome do detalhe típico dele: «DET. 03», «Base 01»
    onde: str                                  # «P3 com V12 e V14, nível +3,00»
    elementos: tuple = ()
    no: mc.No | None = None
    base: mb.Base | None = None


def lugares(edificio, ligacoes, bases) -> list[Lugar]:
    """Todos os nós, com o detalhe típico de que cada um faz parte. `ligacoes`: os `Tipo` de `metalica_nos`."""
    nomes = {x.id: x.nome for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas), *edificio.barras_metalicas)}

    def nome(p: mc.Peca) -> str:
        return nomes.get(p.elemento_id) or p.marca
    saida = [Lugar(vd.BASE, np.array(b.centro, float), nome_da_base(b), "Base de " + _lista([nome(p) for p in b.pilares]),
                   tuple(p.elemento_id for p in b.pilares), base=b) for b in bases]
    for d in ligacoes:
        for n in d.nos:
            z = f"{max((v.topo for v in n.vigas), default=n.ponto[2]) / 1000:+.2f}".replace(".", ",")
            saida.append(Lugar(n.tipo, np.array(n.lugar if n.tipo == mc.DE_TERCA else n.ponto, float), d.nome, f"{nomes.get(n.apoio_id) or n.apoio.marca} com {_lista([nome(v) for v in n.vigas])}, nível {z}",
                               (n.apoio_id, *(p.elemento_id for p in n.vigas)), no=n))
    return saida


def nome_da_base(b: mb.Base) -> str:
    return mb.nome_do_desenho(b.numero)


def _lista(nomes) -> str:
    nomes = list(dict.fromkeys(nomes))
    return nomes[0] if len(nomes) == 1 else f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def achar(vista: vd.VistaDesenho, todos: list[Lugar]) -> Lugar | None:
    """O nó da vista: o do mesmo tipo mais perto do lugar guardado."""
    p = np.array(vista.centro) * 1000
    perto = [(float(np.linalg.norm(x.ponto - p)), k) for k, x in enumerate(todos) if x.tipo == vista.no]
    d, k = min(perto, default=(math.inf, 0))
    return todos[k] if d <= MESMO_LUGAR else None


def da_ligacao(lugar: Lugar, nome: str, vistas=None) -> vd.VistaDesenho:
    """A vista nova de um nó, com o conjunto padrão do tipo dele."""
    az, el = de_onde_olhar(lugar)
    v = vd.VistaDesenho(nome=nome, tipo=vd.LIGACAO, centro=tuple(round(float(c) / 1000, 4) for c in lugar.ponto), no=lugar.tipo,
                           vistas=list(vistas or vd.padrao_da_ligacao(lugar.tipo)), azimute=az, elevacao=el, acompanha=True)
    largura, altura, profundidade = (round(float(m) / 500, 2) for m in _janela_do_no(v, lugar, horizontais(lugar)[0]).meia)
    return replace(v, largura=largura, altura=altura, profundidade=profundidade)          # o ponto de partida de quem solta a caixa


def titulo_do_lugar(lugar: Lugar) -> str:
    return lugar.onde if lugar.tipo == vd.BASE else f"Ligação {lugar.onde}"


def _direcoes(lugar: Lugar) -> list:
    if lugar.no is None:
        return []
    n = lugar.no
    ds = [ml._saida(n, v) for v in n.vigas]
    if n.tipo in (mc.NA_VIGA, mc.NO_POSTE):
        passa = n.apoio if n.tipo == mc.NA_VIGA else n.vigas[0]
        ds += [passa.R[:, 0], -passa.R[:, 0]]
    return [d for d in ds if np.linalg.norm(d[:2]) > 1e-6]


def de_onde_olhar(lugar: Lugar) -> tuple[float, float]:
    """O canto isométrico com menos viga vindo na direção de quem olha."""
    def tapa(az: float) -> float:
        a = math.radians(az)
        return sum(max(0.0, float(d[0]) * math.cos(a) + float(d[1]) * math.sin(a)) ** 2 for d in _direcoes(lugar))
    return min(vd.ISOMETRICAS.values(), key=lambda i: round(tapa(i[0]), 3))


def horizontais(lugar: Lugar) -> tuple[np.ndarray, np.ndarray]:
    """A horizontal da vista frontal e a da lateral: na frontal, a viga principal se vê ao longo."""
    if lugar.base is not None:
        return np.array(lugar.base.x, float), np.array(lugar.base.y, float)
    n = lugar.no
    x = ml.eixos_do_no(n)[0]
    if n.tipo == mc.NO_PILAR:
        d = max((ml._saida(n, v) for v in n.vigas), key=lambda d: (round(abs(float(d @ n.apoio.R[:, 2])), 1), round(float(d[0]), 1), round(float(d[1]), 1)))
        x = d if d[0] > 1e-6 or abs(d[0]) <= 1e-6 and d[1] > 0 else -d
    return x, np.cross(mv.Z, x)


def documento_da_ligacao(o, cena: mc.Cena, vista: vd.VistaDesenho, todos: list[Lugar], nome: str = "", ordem: int = ORDEM_DA_LIGACAO):
    lugar = achar(vista, todos)
    if lugar is None:
        return None, f"{vista.nome}: a ligação não está mais nesse lugar do modelo; escolha o nó de novo ou apague a vista"
    escala = vista.escala or o.escala_tipica("base" if lugar.base is not None else "ligacao")
    partes = [_parte(o, cena, vista, lugar, x, escala) for x in vd.DA_LIGACAO if x in vista.vistas]
    f = _Folha(escala)
    x, base = 0.0, 0.0
    for q, texto in partes:
        x0, y0, x1, _y1 = q.caixa()
        w = _largura(texto, SUBTITULO_MM) * f.mm
        q.texto(N_SUBTITULO, texto, ((x0 + x1) / 2 - w / 2, y0 - 6.0 * f.mm), altura_mm=SUBTITULO_MM, alinhar="esquerda")
        x0, y0, x1, _y1 = q.caixa()
        for obj in q.objetos:
            _mover(obj, x - x0, base - y0)
            f.objetos.append(obj)
        x += x1 - x0 + ENTRE_VISTAS_MM * f.mm
    x0, y0, x1, _y1 = f.caixa()
    titulo = vista.nome.upper()
    mv.titulo(f, titulo, ((x0 + x1) / 2 - _largura(titulo, TITULO_DETALHE_MM) * f.mm / 2, y0 - 9.0 * f.mm))
    return _documento(f, nome or vista.nome, LIGACOES, ordem, vista_id=vista.id, elementos=sorted(i for i in lugar.elementos if i)), ""


def _mover(obj, dx: float, dy: float) -> None:
    alvo = obj.primitiva if obj.primitiva is not None else obj.anotacao
    alvo.pontos = [(p[0] + dx, p[1] + dy) for p in alvo.pontos]


def _parte(o, cena, vista, lugar: Lugar, qual: str, escala: int) -> tuple:
    """(folha com uma vista do nó, título dela)."""
    f = _Folha(escala)
    f.em(0.0, 0.0)
    oc = mv.Ocupado()
    n, b = lugar.no, lugar.base
    if qual == vd.TRES_D:
        j = _janela_do_no(vista, lugar, *horizontais(lugar))
        parte = recortada(cena, j, com_principais(o.edificio, lugar.elementos))
        mp.linhas_da_perspectiva(f, mp.da_perspectiva(parte), *mp.olhar(vista.azimute, vista.elevacao), mp.dos_furos(parte.pecas))
        return f, "PERSPECTIVA"
    if b is not None and qual == vd.SUPERIOR:
        mb.desenhar(f, o, b.numero, b, com_vista=False)
        return f, "VISTA SUPERIOR EM CORTE"
    if b is not None and qual == vd.LATERAL:
        mb._vista(f, o, b, "", 0.0, 0.0, 0.0)
        return f, "VISTA LATERAL"
    if n is not None and n.tipo == mc.NO_PILAR and qual == vd.SUPERIOR:
        ml._no_pilar(f, oc, n)
        return f, "VISTA SUPERIOR EM CORTE"
    if n is not None and n.tipo != mc.NO_PILAR and qual == vd.FRONTAL:
        ml._suporte(o, f, oc, n, False) if n.tipo == mc.DE_TERCA else ml._contraventamento(o, f, oc, n, False) if n.tipo == mc.DE_BARRA else ml._cruzamento(o, f, oc, n) if n.tipo == mc.CRUZAMENTO else ml._em_vista(f, oc, n)
        return f, "VISTA FRONTAL"
    frente, lado = horizontais(lugar)
    if qual == vd.SUPERIOR:
        x, y = frente, np.cross(mv.Z, frente)
    else:
        x, y = (frente if qual == vd.FRONTAL else lado), mv.Z
    _vista_do_no(f, oc, o, cena, vista, lugar, x, y)
    return f, {vd.SUPERIOR: "VISTA SUPERIOR EM CORTE", vd.FRONTAL: "VISTA FRONTAL", vd.LATERAL: "VISTA LATERAL"}[qual]


def _janela_do_no(vista: vd.VistaDesenho, lugar: Lugar, x, y=None) -> Janela:
    """A caixa em volta do nó, com x na horizontal: a da vista, ou a que pega os parafusos e a altura das peças."""
    z = np.array(mv.Z)
    if not vista.acompanha:
        return Janela(lugar.ponto, np.asarray(x, float), z, (500 * vista.largura, 500 * vista.altura, 500 * vista.profundidade))
    if lugar.base is not None:
        b = lugar.base
        meia = max(abs(v) for q in b.bloco for v in q) + 60.0
        baixo, alto = -b.altura - 20.0, 700.0
        c = b.centro + z * (alto + baixo) / 2
        return Janela(c, np.asarray(x, float), z, (meia, (alto - baixo) / 2, meia))
    n = lugar.no
    pts = np.array([p for b in n.parafusos for p in (b.p, b.p + b.d * b.mm)])
    meia = float(np.abs((pts - n.ponto)[:, :2]).max()) + EM_VOLTA_DO_NO
    baixo = min(min((v.fundo for v in n.vigas), default=math.inf), float(pts[:, 2].min())) - EM_VOLTA_DO_NO / 2
    alto = max(max((v.topo for v in n.vigas), default=-math.inf), float(pts[:, 2].max())) + EM_VOLTA_DO_NO / 2
    return Janela(np.array([*n.ponto[:2], (baixo + alto) / 2]), np.asarray(x, float), z, (meia, (alto - baixo) / 2, meia))


def _vista_do_no(f: _Folha, oc, o, cena: mc.Cena, vista, lugar: Lugar, x, y) -> None:
    """Uma vista do nó sem desenho próprio: as peças da caixa, os parafusos, as marcas e as cotas dos furos."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    de_cima = abs(y[2]) < 0.5
    j = _janela_do_no(vista, lugar, x)
    if de_cima:                                            # o corte logo acima dos parafusos
        baixo = j.centro[2] - j.meia[1]
        alto = max((float(max(b.p[2], (b.p + b.d * b.mm)[2])) for b in lugar.no.parafusos), default=lugar.ponto[2]) + SOBRE_O_CORTE
        j = Janela(np.array([*j.centro[:2], (baixo + alto) / 2]), x, y, (j.meia[0], j.meia[2], (alto - baixo) / 2))
    parte = recortada(cena, j, com_principais(o.edificio, lugar.elementos))         # só as peças do nó
    ref = np.array(lugar.ponto, float)
    corpos = [c for p in parte.pecas for c in p.corpos]
    concreto = [*parte.blocos, *parte.grouts]
    ls = mv.linhas(f, [*corpos, *concreto, *parte.arruelas, *parte.porcas], ref, x, y)
    mv.desenhar(f, ls)
    for q in ls:
        oc.reta(f.p(q.a), f.p(q.b))
    no = type("No", (), {"ponto": ref})
    ml._cobrir(f, oc, corpos, no, x, y)
    ml._parafusos_da_vista(f, no, [b for b in parte.parafusos if len(b.pecas) > 1], x, y)
    if not de_cima:
        for c in parte.chumbadores:
            mv.barra(f, [((p - ref) @ x, (p - ref) @ y) for p in c.eixo], c.d, cheia=False)
    meus = [p for p in parte.pecas if p.elemento_id in lugar.elementos]
    chamadas = []
    for p in sorted(meus, key=lambda p: p.elemento != pd.PILAR):
        q = np.vstack([fa for fa in p.corpos[0].faces]) - ref
        q = np.column_stack([q @ x, q @ y])
        lo, hi = q.min(0), q.max(0)
        em_pe = hi[1] - lo[1] > hi[0] - lo[0]
        fora = 1.0 if (lo[0] + hi[0]) / 2 >= -1.0 else -1.0
        alvo = np.array([hi[0], lo[1] + 0.85 * (hi[1] - lo[1])]) if em_pe else np.array([hi[0] - 60.0 if fora > 0 else lo[0] + 60.0, hi[1]])
        chamadas.append(([parte.nome(p.marca)], alvo, np.array([1.0, 0.3]) if em_pe else np.array([0.3 * fora, 1.0])))
    bs = [b for b in (lugar.no.parafusos if lugar.no is not None else ()) if j.tem(b.meio)]
    for comp in sorted({b.comprimento for b in bs}):       # uma chamada para cada comprimento, no parafuso dele
        iguais = [b for b in bs if b.comprimento == comp]
        b = min(iguais, key=lambda b: (round(float((b.p - ref) @ y)), -float((b.p - ref) @ x)))
        q = b.p + b.d * (0.0 if isinstance(b, mc.SoldaDaBarra) else mv.pega(b) / 2) - ref
        chamadas.append((ml._textos(iguais), np.array([q @ x, q @ y - 0.7 * b.ø]), np.array([0.45, -1.0])))
    if bs:
        _cotas_dos_furos(f, oc, bs, meus, ref, x, y)
    ml._chamar(f, oc, chamadas)


def _cotas_dos_furos(f: _Folha, oc, bs, pecas, ref, x, y) -> None:
    """À esquerda, da mesa de baixo à de cima da viga com as linhas de parafusos; embaixo, as colunas dos que se veem de frente."""
    para = np.cross(x, y)
    corpos = [c for p in pecas for c in p.corpos]
    lo, hi = mp.extensao(corpos, x, y)
    lo, hi = lo - (ref @ x, ref @ y), hi - (ref @ x, ref @ y)
    de_frente = [b for b in bs if abs(float(b.d @ para)) > 0.9]
    quantos = Counter(b.comprimento for b in bs)
    cotados = de_frente or [b for b in bs if b.comprimento == max(quantos, key=lambda c: (quantos[c], c))]
    linhas = sorted({round(float((b.meio - ref) @ y) / 2) * 2 for b in cotados})
    vigas = [p for p in pecas if p.elemento == pd.VIGA]
    if abs(y[2]) > 0.5 and vigas:
        v = max(vigas, key=lambda p: p.topo - p.fundo)
        linhas = sorted({*linhas, round(v.fundo - ref[2], 1), round(v.topo - ref[2], 1)})
    juntas = [linhas[0]] + [b for a, b in zip(linhas, linhas[1:]) if b - a > 4.0]
    if len(juntas) > 1:
        onde = f.p(lo)[0] - 8.0 * f.mm
        mv.corrente(f, [round(f.p((0, q))[1], 5) for q in juntas], onde, True, {round(f.p((0, q))[1], 5): f.p(lo)[0] - 1.0 * f.mm for q in juntas}, oc)
    colunas = sorted({round(float((b.p - ref) @ x) / 2) * 2 for b in de_frente})
    if len(colunas) > 1:
        onde = f.p(lo)[1] - 8.0 * f.mm
        mv.corrente(f, [round(f.p((q, 0))[0], 5) for q in colunas], onde, False, {round(f.p((q, 0))[0], 5): f.p(lo)[1] - 1.0 * f.mm for q in colunas}, oc)


# --- todas ------------------------------------------------------------------------------------------------------------------
@dataclass
class Criadas:
    documentos: list = field(default_factory=list)
    avisos: list = field(default_factory=list)


def desenhos(o, cena: mc.Cena, vistas, todos: list[Lugar], usados=()) -> Criadas:
    """Os documentos das vistas, na ordem da lista. `usados`: nomes de desenhos que já saem com outro conteúdo."""
    saida, usados = Criadas(), {n.casefold() for n in usados}
    for k, v in enumerate(vistas):
        nome = v.nome if v.nome.casefold() not in usados else f"{v.nome} (vista)"
        if v.tipo == vd.LIGACAO:
            d, aviso = documento_da_ligacao(o, cena, v, todos, nome, ORDEM_DA_LIGACAO + k)
        else:
            d, aviso = documento(o, cena, v, nome, ORDEM_DA_VISTA + k)
        if d is not None:
            saida.documentos.append(d)
        if aviso:
            saida.avisos.append(aviso)
    return saida
