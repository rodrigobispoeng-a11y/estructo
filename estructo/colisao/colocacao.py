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


# --- bloco sobre estacas (aplicações bloco_desenho e bloco_uma_estaca_desenho) ------------------------------------
def _distribuir(lo: float, hi: float, n: int) -> list:
    """n eixos igualmente espaçados de lo a hi (um só: no meio)."""
    if n <= 1:
        return [(lo + hi) / 2.0]
    return [lo + i * (hi - lo) / (n - 1) for i in range(n)]


def _u3(direcao: str, t: float, centro: float, meia: float, z: float, ponta: float) -> tuple:
    """U de eixo na cota z, reto ao longo de `direcao` (de centro − meia a centro + meia), na coordenada transversal t,
    pernas verticais até a cota `ponta`."""
    if direcao == "x":
        return ((centro - meia, t, ponta), (centro - meia, t, z), (centro + meia, t, z), (centro + meia, t, ponta))
    return ((t, centro - meia, ponta), (t, centro - meia, z), (t, centro + meia, z), (t, centro + meia, ponta))


def _ret3(plano: str, t: float, a0: float, a1: float, z0: float, z1: float) -> tuple:
    """Retângulo fechado de eixo no plano vertical xz (t = y) ou yz (t = x), de a0 a a1 na horizontal."""
    if plano == "x":
        return ((a0, t, z0), (a1, t, z0), (a1, t, z1), (a0, t, z1))
    return ((t, a0, z0), (t, a1, z0), (t, a1, z1), (t, a0, z1))


def barras_bloco(bloco, pecas) -> tuple[list, list, set]:
    """Barras 3D, hospedeiro e contatos esperados do bloco (`fundacoes.blocos.contrato.Bloco`) com as peças da
    armação (`blocos.armacao.Peca`), como o detalhe as dá (P.4e3b3; hipóteses de leitura na D-384). Coordenadas da
    planta do bloco, z = 0 no fundo; medidas externas das peças em cm; eixo das barras a c + ø/2 das faces.
    Bloco comum (`blocos.armacao`, modelo do escritório):
    - malha inferior: 1ª camada a paralela a x (e as faixas x) com a face de baixo em z = emb, sobre a cabeça das
      estacas; 2ª a paralela a y (e as faixas y) assentada na barra mais grossa da 1ª; U com as pernas para cima, perna externa da face de baixo
      da barra até a ponta; barras distribuídas por igual de c + ø/2 a c + ø/2 das faces;
    - faixas sobre as estacas: n barras na largura 1,2·φ da estaca (NBR 6118:2023 22.7.4.1.1) centrada no tirante;
    - malha superior: a paralela a y em cima (eixo em h − c − ø/2), a paralela a x logo abaixo; pernas para baixo;
    - pele: em cada camada, dois U horizontais (reto ao longo de x nas faces y0 e y1, pernas ao longo de y que se
      traspassam), perímetro externo (lx − 2c + 2) × (ly − 2c + 2) como as medidas; o 2º U da camada um ø acima do 1º
      (traspasse por contato); camadas por igual com 2 cm livres acima da malha inferior e abaixo da superior (o corte
      esquemático põe o eixo a 2ø + 2 cm);
    - arranque e estribos do arranque: ficam com o pilar (a posição em planta vem do detalhe do pilar), fora daqui.
    Bloco sobre uma estaca (`blocos.uma_estaca`, prancha 005): N1 horizontais fechados de 6 cm acima do fundo, C/s;
    N2 no plano xz e N3 no plano yz com a base de `bloco_uma_estaca_desenho` (FUNDO_N2 = 8 cm, FUNDO_N3 = 5 cm),
    centrados, a 25 cm (`ParametrosUmaEstaca.s_vertical`)."""
    from estructo.aplicacoes import bloco_uma_estaca_desenho as bu
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos import uma_estaca as ue
    x0, x1, y0, y1 = ar._retangulo(bloco)
    h, c, emb = bloco.altura, bloco.cobrimento, bloco.embutimento
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    por = {p.familia: p for p in pecas}
    barras: list = []
    contador: dict = {}
    grupos_id: dict = {}

    def nova(peca, pts, familia, **kw):
        contador[peca.marca] = contador.get(peca.marca, 0) + 1
        b = b3.Barra3D(f"N{peca.marca}#{contador[peca.marca]}", tuple(pts), bitola=peca.bitola, aco="50A",
                       marca=peca.marca, elemento=bloco.id, **kw)
        barras.append(b)
        grupos_id.setdefault(familia, []).append(b.id)
        return b

    contatos: set = set()
    if "estribo horizontal" in por:                        # bloco sobre uma estaca
        par = ue.ParametrosUmaEstaca()
        n1 = por["estribo horizontal"]
        r = n1.bitola / 2000.0
        for k in range(n1.quantidade):
            z = par.fundo_n1 / 100.0 + r + k * (n1.espacamento_cm or 0) / 100.0
            pts = ((x0 + c + r, y0 + c + r, z), (x1 - c - r, y0 + c + r, z), (x1 - c - r, y1 - c - r, z),
                   (x0 + c + r, y1 - c - r, z))
            nova(n1, pts, "n1", uso="estribo", fechada=True, papel="estribo")
        for familia, plano, fundo, lo, hi, tlo, thi in (
                ("estribo vertical x", "x", bu.FUNDO_N2, x0, x1, y0, y1),
                ("estribo vertical y", "y", bu.FUNDO_N3, y0, y1, x0, x1)):
            p = por[familia]
            r = p.bitola / 2000.0
            recuo = ((hi - lo) * 100.0 - p.trechos[0]) / 200.0        # (lado − largura)/2: 4 cm no modelo
            meio = (tlo + thi) / 2.0
            for i in range(p.quantidade):
                t = meio + (i - (p.quantidade - 1) / 2.0) * par.s_vertical / 100.0
                nova(p, _ret3(plano, t, lo + recuo + r, hi - recuo - r, fundo + r, fundo + p.trechos[1] / 100.0 - r),
                     familia, uso="estribo", fechada=True, papel="estribo")
        a, b_ = grupos_id.get("estribo vertical x", []), grupos_id.get("estribo vertical y", [])
        contatos |= {frozenset((i, j)) for i in a for j in b_}      # gaiola amarrada
    else:                                                   # bloco comum
        phi = {f: por[f].bitola / 1000.0 for f in por}
        # espessura de cada camada inferior: a maior bitola entre a malha e as faixas da direção (a faixa pode sair
        # mais grossa que a malha, `armacao._faixa`); a camada y assenta sobre a mais grossa da x
        camada = {d: max(p.bitola / 1000.0 for p in pecas if p.familia in (f"inferior {d}", f"faixa {d}"))
                  for d in ("x", "y")}
        base = {"x": emb, "y": emb + camada["x"]}
        z_inf = {d: base[d] + phi[f"inferior {d}"] / 2.0 for d in ("x", "y")}
        z_sup = {"y": h - c - phi["superior y"] / 2.0}
        z_sup["x"] = h - c - phi["superior y"] - phi["superior x"] / 2.0
        for p in pecas:                                   # as faixas repetem a família (uma por tirante)
            if p.familia.split()[0] not in ("inferior", "superior", "faixa"):
                continue
            face, d = p.familia.split()
            f = p.bitola / 1000.0
            if face == "faixa":
                z, sinal = base[d] + f / 2.0, 1.0
            elif face == "inferior":
                z, sinal = z_inf[d], 1.0
            else:
                z, sinal = z_sup[d], -1.0
            meia = p.trechos[1] / 200.0 - f / 2.0
            ponta = z - sinal * f / 2.0 + sinal * p.trechos[0] / 100.0
            centro, (tlo, thi) = (cx, (y0, y1)) if d == "x" else (cy, (x0, x1))
            if face == "faixa":
                em_x = d == "x"
                sob = [e.largura((0.0, 1.0) if em_x else (1.0, 0.0)) for e in bloco.estacas
                       if abs((e.y if em_x else e.x) - p.posicao) < 1e-6]
                larg = ar.FAIXA_SOBRE_DIAMETRO * min(sob, default=0.0)
                ts = _distribuir(p.posicao - larg / 2.0 + f / 2.0, p.posicao + larg / 2.0 - f / 2.0, p.quantidade)
            else:
                ts = _distribuir(tlo + c + f / 2.0, thi - c - f / 2.0, p.quantidade)
            chave = f"{'inferior' if face == 'faixa' else face} {d}"
            for t in ts:
                nova(p, _u3(d, t, centro, meia, z, ponta), chave)
        pele = por.get("pele")
        if pele is not None:
            f = pele.bitola / 1000.0
            reto, perna = pele.trechos[1] / 100.0, pele.trechos[0] / 100.0
            folga = (x1 - x0 - reto) / 2.0                # lx − (lx − 2c + 2) = 2c − 2 (cm): c − 1 de cada lado
            ex, ey0, ey1 = x0 + folga + f / 2.0, y0 + folga + f / 2.0, y1 - folga - f / 2.0
            za = emb + camada["x"] + camada["y"] + 0.02 + f / 2.0
            zb = h - c - phi["superior y"] - phi["superior x"] - 0.02 - 1.5 * f
            for k, z in enumerate(_distribuir(za, zb, pele.quantidade)):
                ya, yb = ey0, ey0 + perna - f / 2.0      # U de baixo: reto na face y0, pernas para +y
                u1 = nova(pele, ((ex, yb, z), (ex, ya, z), (x1 - (ex - x0), ya, z), (x1 - (ex - x0), yb, z)), "pele")
                ya, yb = ey1, ey1 - perna + f / 2.0      # U de cima, um ø acima: reto na face y1, pernas para −y
                z2 = z + f
                u2 = nova(pele, ((ex, yb, z2), (ex, ya, z2), (x1 - (ex - x0), ya, z2), (x1 - (ex - x0), yb, z2)),
                          "pele")
                contatos.add(frozenset((u1.id, u2.id)))     # traspasse
        for face in ("inferior", "superior"):
            a, b_ = grupos_id.get(f"{face} x", []), grupos_id.get(f"{face} y", [])
            contatos |= {frozenset((i, j)) for i in a for j in b_}
    hosp = [hp.Prisma(bloco.id, tuple(bloco.contorno), h, cobrimento=c, papel="fundacao")]
    return barras, hosp, contatos


def _bloco(doc) -> Colocacao:
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.contrato import bloco_de_dict
    app = doc.aplicacao
    bloco = bloco_de_dict(app["dados"])
    pecas = [ar.Peca(**{**p, "trechos": tuple(p["trechos"])}) for p in app["pecas"]]
    barras, hosp, contatos = barras_bloco(bloco, pecas)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="bloco")


APLICACOES = {"sapata": _sapata, "alavanca": _alavanca, "bloco": _bloco}


def do_documento(doc) -> Colocacao:
    """A colocação 3D do documento: pela aplicação que o gerou, se conhecida; senão os ferros no plano do desenho."""
    tipo = (doc.aplicacao or {}).get("tipo")
    if tipo in APLICACOES:
        return APLICACOES[tipo](doc)
    barras = cn.barras_do_documento(doc)
    return Colocacao(barras, [], {b.id: (b.id,) for b in barras})
