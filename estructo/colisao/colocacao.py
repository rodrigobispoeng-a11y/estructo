"""P.4e3: colocação 3D das barras de um documento de armadura, pela aplicação que o gerou. Sem Qt.

O desenho 2D da aplicação mostra cada posição (N1, N2...) em vistas diferentes (planta, cortes, croquis); o 3D não sai
do desenho e sim dos dados da aplicação, que dão a geometria real: cada barra da posição, no lugar dela, e o concreto
(hospedeiro). O elo com o 2D é a marca: as barras da posição Nk ficam ligadas aos objetos de ferro com marca k do
documento (selecionar N3 no 2D destaca as barras N3 no 3D, e vice-versa).

Documento sem aplicação conhecida: os ferros no plano do desenho (`cena.barras_do_documento`), editáveis pelo 3D.
Documento de aplicação: a proposta aceita no 3D não muda o desenho (ele é refeito pela aplicação, D-153); a correção
vai nos dados da aplicação.

Sapata (`aplicacoes.sapata`, origem no centro da base, z = 0 no fundo), medidas externas da `Posicao` em cm:
- malha inferior: 1ª camada a do eixo x, eixo em z = c + ø/2; 2ª camada (eixo y e faixas sob os pilares) em
  z = c + øx + ø/2. Superior: 1ª camada (x) em z = h − c − ø/2, 2ª (y) em h − c − øx − ø/2;
- cada barra é um U (pernas para cima na inferior, para baixo na superior): eixo nas pontas a reta/2 − ø/2 do meio
  da barra (`centro`), perna externa da face de fora da barra até a ponta;
- estribos da malha única: retângulo fechado no plano vertical dos dois ramos, do eixo inferior a c + ø/2 ao superior
  a c + altura − ø/2 (altura externa do estribo);
- hospedeiro: o prisma B × L × h (na trapezoidal, o da altura da borda h0 e o da plataforma, unidos).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import hospedeiro as hp


@dataclass
class Colocacao:
    barras: list
    hospedeiros: list = field(default_factory=list)
    grupos: dict = field(default_factory=dict)        # id da barra → IDs dos objetos do documento ligados a ela
    contatos: set = field(default_factory=set)        # pares em contato esperado (camadas cruzadas de uma malha)
    editavel: bool = True                             # a proposta aceita vira comando do documento
    origem: str = "plano"                             # "plano" ou o tipo da aplicação
    plano: cn.PlanoDocumento = field(default_factory=cn.PlanoDocumento)

    def objetos_de(self, ids_barras) -> list:
        saida = []
        for i in ids_barras:
            for o in self.grupos.get(i, (i,)):
                if o not in saida:
                    saida.append(o)
        return saida

    def barras_de(self, ids_objetos) -> list:
        alvo = set(ids_objetos)
        return [b.id for b in self.barras if alvo & set(self.grupos.get(b.id, (b.id,)))]


def _objetos_por_marca(doc) -> dict:
    saida: dict = {}
    for o in doc.objetos:
        if o.ferro is not None:
            saida.setdefault(int(o.ferro.marca), []).append(o.id)
    return saida


# --- sapata ----------------------------------------------------------------------------------------------------------
def _camada(pos, d, est: float = 0.0) -> tuple[float, float]:
    """(z do eixo da barra, sinal da perna) da posição da sapata, m. `est`: ø do estribo que envolve as malhas
    (D-382, recomendação adotada), m; as camadas ficam por dentro dele."""
    c, phi = d.cobrimento + est, pos.phi / 1000.0
    phi_x = {f: (d.malhas[f"{f}_x"].phi / 1000.0 if f"{f}_x" in d.malhas else 0.0) for f in ("inferior", "superior")}
    primeira = pos.chave in ("inferior_x", "superior_x")
    desce = 0.0 if primeira else phi_x[pos.face]
    if pos.face == "inferior":
        return c + desce + phi / 2.0, 1.0
    return d.h - c - desce - phi / 2.0, -1.0


def contatos_de_malha(barras, primeira: set, segunda: set) -> set:
    """Pares (1ª camada × 2ª camada da mesma face) que se cruzam encostados: a malha amarrada, contato esperado
    (PLANEJAMENTO 12.2, exceção pelo papel; só conta se os diâmetros nominais se interpenetram)."""
    a = [b.id for b in barras if b.id.split("#")[0] in primeira]
    z = [b.id for b in barras if b.id.split("#")[0] in segunda]
    return {frozenset((i, j)) for i in a for j in z}


def barras_sapata(arm) -> tuple[list, list, set]:
    """Barras 3D (id `<posição>#<k>`, k da 1ª barra = 1), hospedeiros e contatos esperados da `ArmacaoSapata`."""
    d = arm.dados
    est = 0.0 if (getattr(arm, "compativel_sapatacalc", True) or d.estribos is None) else d.estribos.phi / 1000.0
    barras = []
    for pos in arm.posicoes:
        phi = pos.phi / 1000.0
        z, sinal = _camada(pos, d, est)
        meia = pos.reta / 200.0 - phi / 2.0
        topo = z - sinal * phi / 2.0 + sinal * pos.perna / 100.0         # face de fora + perna externa
        c0 = pos.centro / 100.0
        for k, coord in enumerate(pos.coordenadas, start=1):
            t = coord / 100.0
            if pos.direcao == "x":
                pts = ((c0 - meia, t, topo), (c0 - meia, t, z), (c0 + meia, t, z), (c0 + meia, t, topo))
            else:
                pts = ((t, c0 - meia, topo), (t, c0 - meia, z), (t, c0 + meia, z), (t, c0 + meia, topo))
            barras.append(b3.Barra3D(f"{pos.nome}#{k}", pts, bitola=pos.phi, aco=d.aco, marca=int(pos.nome[1:]),
                                     elemento=d.nome))
    for est in arm.estribos:
        phi = est.phi / 1000.0
        for k, (tr, altura) in enumerate(zip(est.tracos, est.alturas), start=1):
            x0, y0, x1, y1 = (v / 100.0 for v in tr)
            z0, z1 = d.cobrimento + phi / 2.0, d.cobrimento + altura / 100.0 - phi / 2.0
            barras.append(b3.Barra3D(f"{est.nome}#{k}", ((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)),
                                     bitola=est.phi, aco=d.aco, uso="estribo", fechada=True, papel="estribo",
                                     marca=int(est.nome[1:]), elemento=d.nome))
    bx, ly = d.B / 2.0, d.L / 2.0
    ret = ((-bx, -ly), (bx, -ly), (bx, ly), (-bx, ly))
    if d.h0 is None:
        hosp = [hp.Prisma(d.nome, ret, d.h, cobrimento=d.cobrimento, papel="fundacao")]
    else:
        from estructo.aplicacoes import sapata as sp
        x0, x1, y0, y1 = sp.plataforma(d)
        hosp = [hp.Prisma(d.nome, ret, d.h0, cobrimento=d.cobrimento, papel="fundacao"),
                hp.Prisma(f"{d.nome}-plataforma", ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), d.h,
                          cobrimento=d.cobrimento, papel="fundacao")]
    contatos = set()
    for face in ("inferior", "superior"):
        primeira = {p.nome for p in arm.posicoes if p.chave == f"{face}_x"}
        segunda = {p.nome for p in arm.posicoes if p.face == face and p.chave != f"{face}_x"}
        contatos |= contatos_de_malha(barras, primeira, segunda)
    if not getattr(arm, "compativel_sapatacalc", True):
        # D-382: as pernas da superior se apoiam na malha inferior (contato de projeto, como a malha amarrada)
        contatos |= contatos_de_malha(barras, {p.nome for p in arm.posicoes if p.face == "superior"},
                                      {p.nome for p in arm.posicoes if p.face == "inferior"})
    return barras, hosp, contatos


def _sapata(doc) -> Colocacao:
    from estructo.aplicacoes import sapata as sp
    arm = sp.detalhar(sp.de_dict(doc.aplicacao["dados"]))
    barras, hosp, contatos = barras_sapata(arm)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="sapata")


# --- viga alavanca com a sapata de divisa (e a do P2) ------------------------------------------------------------
def _barra(nome, k, pts, phi, aco, elemento, **kw):
    return b3.Barra3D(f"{nome}#{k}", tuple(pts), bitola=phi, aco=aco, marca=int(nome[1:]), elemento=elemento, **kw)


def _deslocar(barras, hosp, dx: float):
    """Barras e hospedeiros da sapata do P2 levados de x = 0 (centro dela) ao eixo do P2."""
    from dataclasses import replace
    return ([replace(b, pontos=tuple((p[0] + dx, p[1], p[2]) for p in b.pontos)) for b in barras],
            [replace(h, origem=(h.origem[0] + dx, h.origem[1], h.origem[2])) for h in hosp])


def barras_alavanca(d, d2=None) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos esperados da viga alavanca (`aplicacoes.alavanca`), como o desenho
    (`alavanca_desenho`): x ao longo da viga a partir da divisa, y transversal com a viga no eixo, z = 0 no fundo da
    viga e das sapatas (o fundo da viga na base das sapatas, SapataCalc desenho_viga).
    - topo e fundo: U nas posições u da seção (`alavanca_desenho.niveis`), pernas nas pontas a c da face (eixo a
      c + ø/2), perna externa da face de fora da barra até a ponta;
    - pele e costura: retas nas duas faces (u = ±u_face), de x = c;
    - estribos: retângulos fechados no plano x de cada estribo, eixo a c + ø_t/2 das faces; grampos: ramos verticais
      nos ramos internos dos estribos do trecho;
    - sapata de divisa: a principal (paralela a A1, em x = coordenada) com as pernas para cima, eixo em c + ø/2; a
      distribuição (paralela a B1, em y = coordenada) por cima dela, de x = c a c + reta;
    - sapata do P2 (`barras_sapata`) com o centro no eixo do P2;
    - hospedeiros: a sapata de divisa (B1 × A1 × h0 na inclinada, sem a rampa, conservador como na trapezoidal), a
      viga (xend × bw × hv) e a sapata do P2."""
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import alavanca_desenho as ad
    posicoes, _avisos = av.detalhar(d, d2)
    por_tipo = {p.tipo: p for p in posicoes}
    nv = ad.niveis(d, por_tipo, av.geometria(d, d2))
    ap, xp = nv["apoio"], nv["ponta"]                  # D-383: apoio na malha das sapatas; início do que fica dentro
    c, hv, b2, xend, aco = d.cobrimento, d.hv, d.bw / 2.0, d.xend, d.aco
    # a barra de canto assenta na dobra do estribo (o desenho a põe encostada nos dois ramos retos): com o pino D do
    # estribo (NBR 6118:2023 9.4.6.1) maior que o ø da barra, o centro fica a D/2 − (D/2 − ø/2)/√2 das faces internas
    # do estribo, em vez de ø/2 (δ a mais para dentro, em u e em z)
    from estructo.desenho.barra import pino_minimo
    pino_t = pino_minimo(d.phi_t, aco, "estribo")
    rl, rd = d.phi_l / 2000.0, (pino_t or 0.0) / 2000.0
    delta = max(0.0, rd - (rd - rl) / math.sqrt(2.0) - rl) if rd > rl else 0.0
    viga, sap1 = d.nome, f"{d.nome}-{d.p1.id}"
    barras: list = []
    for p in posicoes:
        phi = p.phi / 1000.0
        if p.tipo in ("topo", "fundo"):
            xa = c if p.tipo == "topo" else xp
            x0, x1 = xa + phi / 2.0, xend - xa - phi / 2.0
            sinal = -1.0 if p.tipo == "topo" else 1.0
            k = 0
            for z, us in nv[p.tipo]:
                for j, u in enumerate(us):
                    zz = z
                    if j in (0, len(us) - 1) and delta:
                        u, zz = u - math.copysign(delta, u) if u else u, z + sinal * delta
                    ponta0 = zz - sinal * phi / 2.0 + sinal * p.segmentos[0] / 100.0
                    ponta1 = zz - sinal * phi / 2.0 + sinal * p.segmentos[2] / 100.0
                    k += 1
                    barras.append(_barra(p.nome, k, ((x0, u, ponta0), (x0, u, zz), (x1, u, zz), (x1, u, ponta1)),
                                         p.phi, aco, viga))
        elif p.tipo in ("pele", "costura"):
            k = 0
            for z in nv[p.tipo]:
                for u in (-nv["u_face"], nv["u_face"]):
                    k += 1
                    barras.append(_barra(p.nome, k, ((xp, u, z), (xp + p.segmentos[0] / 100.0, u, z)), p.phi, aco,
                                         viga))
        elif p.tipo == "estribo":
            o = c + phi / 2.0
            for k, x in enumerate(p.coordenadas, start=1):
                x = x / 100.0
                barras.append(_barra(p.nome, k, ((x, -b2 + o, o + ap), (x, b2 - o, o + ap), (x, b2 - o, hv - o),
                                                 (x, -b2 + o, hv - o)), p.phi, aco, viga, uso="estribo",
                                     fechada=True, papel="estribo"))
        elif p.tipo == "grampo":
            o = c + phi / 2.0
            larg = d.bw - 2.0 * o
            est = por_tipo["estribo"]
            n1 = est.zonas[0][0]
            k = 0
            for i, x in enumerate(est.coordenadas):
                ramos = (d.estribos_sapata if i < n1 else d.estribos_vao).ramos
                for j in range(1, ramos - 1):
                    k += 1
                    u = -larg / 2.0 + j * larg / (ramos - 1)
                    barras.append(_barra(p.nome, k, ((x / 100.0, u, o + ap), (x / 100.0, u, hv - o)), p.phi, aco, viga,
                                         uso="estribo", papel="estribo"))
        elif p.tipo == "principal":
            z = c + phi / 2.0
            meia = p.segmentos[1] / 200.0 - phi / 2.0
            for k, x in enumerate(p.coordenadas, start=1):
                x = x / 100.0
                barras.append(_barra(p.nome, k, ((x, -meia, c + p.segmentos[0] / 100.0), (x, -meia, z), (x, meia, z),
                                                 (x, meia, c + p.segmentos[2] / 100.0)), p.phi, aco, sap1))
        elif p.tipo == "distribuicao":
            pp = por_tipo.get("principal")
            z = c + (pp.phi / 1000.0 if pp else 0.0) + phi / 2.0
            for k, y in enumerate(p.coordenadas, start=1):
                barras.append(_barra(p.nome, k, ((c, y / 100.0, z), (c + p.segmentos[0] / 100.0, y / 100.0, z)),
                                     p.phi, aco, sap1))
    a2 = d.A1 / 2.0
    hosp = [hp.Prisma(sap1, ((0.0, -a2), (d.B1, -a2), (d.B1, a2), (0.0, a2)), d.h0 if d.inclinada else d.h1,
                      cobrimento=c, papel="fundacao"),
            hp.Prisma(viga, ((0.0, -b2), (xend, -b2), (xend, b2), (0.0, b2)), hv, cobrimento=c, papel="viga")]
    nomes = {p.nome for p in posicoes}
    contatos = contatos_de_malha(barras, {p.nome for p in posicoes if p.tipo == "principal"},
                                 {p.nome for p in posicoes if p.tipo == "distribuicao"})
    if d2 is not None:
        arm2 = ad._sapata2(d2, len(posicoes) + 1)
        b2s, h2s, c2s = barras_sapata(arm2)
        b2s, h2s = _deslocar(b2s, h2s, d.x_p2)
        barras += b2s
        hosp += h2s
        contatos |= c2s
    assert all(b.id.split("#")[0] in nomes or d2 is not None for b in barras)
    return barras, hosp, contatos


def _alavanca(doc) -> Colocacao:
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import sapata as sp
    app = doc.aplicacao
    d = av.de_dict(app["dados"])
    d2 = sp.de_dict(app["sapata2"]) if app.get("sapata2") else None
    barras, hosp, contatos = barras_alavanca(d, d2)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="alavanca")


APLICACOES = {"sapata": _sapata, "alavanca": _alavanca}


def do_documento(doc) -> Colocacao:
    """A colocação 3D do documento: pela aplicação que o gerou, se conhecida; senão os ferros no plano do desenho."""
    tipo = (doc.aplicacao or {}).get("tipo")
    if tipo in APLICACOES:
        return APLICACOES[tipo](doc)
    barras = cn.barras_do_documento(doc)
    return Colocacao(barras, [], {b.id: (b.id,) for b in barras})
