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
def _camada(pos, d) -> tuple[float, float]:
    """(z do eixo da barra, sinal da perna) da posição da sapata, m."""
    c, phi = d.cobrimento, pos.phi / 1000.0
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
    barras = []
    for pos in arm.posicoes:
        phi = pos.phi / 1000.0
        z, sinal = _camada(pos, d)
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
        hosp = [hp.Prisma(d.nome, ret, d.h, cobrimento=d.cobrimento)]
    else:
        from estructo.aplicacoes import sapata as sp
        x0, x1, y0, y1 = sp.plataforma(d)
        hosp = [hp.Prisma(d.nome, ret, d.h0, cobrimento=d.cobrimento),
                hp.Prisma(f"{d.nome}-plataforma", ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), d.h,
                          cobrimento=d.cobrimento)]
    contatos = set()
    for face in ("inferior", "superior"):
        primeira = {p.nome for p in arm.posicoes if p.chave == f"{face}_x"}
        segunda = {p.nome for p in arm.posicoes if p.face == face and p.chave != f"{face}_x"}
        contatos |= contatos_de_malha(barras, primeira, segunda)
    return barras, hosp, contatos


def _sapata(doc) -> Colocacao:
    from estructo.aplicacoes import sapata as sp
    arm = sp.detalhar(sp.de_dict(doc.aplicacao["dados"]))
    barras, hosp, contatos = barras_sapata(arm)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="sapata")


APLICACOES = {"sapata": _sapata}


def do_documento(doc) -> Colocacao:
    """A colocação 3D do documento: pela aplicação que o gerou, se conhecida; senão os ferros no plano do desenho."""
    tipo = (doc.aplicacao or {}).get("tipo")
    if tipo in APLICACOES:
        return APLICACOES[tipo](doc)
    barras = cn.barras_do_documento(doc)
    return Colocacao(barras, [], {b.id: (b.id,) for b in barras})
