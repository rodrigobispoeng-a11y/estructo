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
from dataclasses import dataclass, field, replace

from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from estructo.colisao.ocorrencias import ENCHIMENTO as ENCH

ALTURA_BASE_VIGOTA = 0.03     # m, sem o critério `lajes_enchimento_altura_vigota` (padrão 13 × 3 cm)
COBRIMENTO_VIGOTA = 0.015     # m, sem o critério `lajes_trelicada_cobrimento_vigota` (D-553 item 1)
FOLGA_FAMILIAS_ESCADA = 0.001   # m, entre famílias lado a lado na escada: a corda das dobras é conservadora (D-554)
COBRIMENTO_ACEITO_LAJE = 0.015  # m, padrão de `lajes_cobrimento_aceito_3d` (Eng. Rodrigo 24/11; escada: D-554 item 4)


@dataclass
class Colocacao:
    barras: list
    hospedeiros: list = field(default_factory=list)
    grupos: dict = field(default_factory=dict)        # id da barra → IDs dos objetos do documento ligados a ela
    contatos: set = field(default_factory=set)        # pares em contato esperado (camadas cruzadas de uma malha)
    editavel: bool = True                             # a proposta aceita vira comando do documento
    origem: str = "plano"                             # "plano" ou o tipo da aplicação
    plano: cn.PlanoDocumento = field(default_factory=cn.PlanoDocumento)
    pecas: list = field(default_factory=list)          # W.8: sólidos só de vista (ancoragens), fora da colisão
    bainhas: list = field(default_factory=list)        # PRE.13d: as do pilar pré-moldado (`Barra3D`), para o IFC e o Viewer
    cantoneiras: list = field(default_factory=list)    # PRE.23f: as quinas das dos conectores do painel π, para o IFC e o Viewer
    nos: list = field(default_factory=list)            # (nome, mínimo, máximo) m: caixas dos nós para o modo «Nós»
    janela: dict | None = None                         # P.6h8e: cortina vista num pedaço (total, comprimento, passo, início)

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
    ext = getattr(d, "camada_externa", "x") or "x"          # D-423: a camada de maior momento por baixo
    phi_x = {f: (d.malhas[f"{f}_{ext}"].phi / 1000.0 if f"{f}_{ext}" in d.malhas else 0.0)
             for f in ("inferior", "superior")}
    primeira = pos.chave in (f"inferior_{ext}", f"superior_{ext}")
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
def _av(phi: float) -> float:
    """Espaçamento livre vertical mínimo entre camadas, m: máx(2 cm; ø; 0,5·dmáx), NBR 6118:2023, 18.3.2.2 (dmáx da
    armação dos blocos, brita 1, hipótese)."""
    from estructo.fundacoes.blocos import armacao as ar
    return max(0.02, phi, 0.5 * ar.DMAX_AGREGADO / 100.0)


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


def _dist_ponto_segmento(p, a, b) -> float:
    d = [b[k] - a[k] for k in range(3)]
    L2 = sum(v * v for v in d)
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, sum((p[k] - a[k]) * d[k] for k in range(3)) / L2))
    return math.dist(p, [a[k] + t * d[k] for k in range(3)])


def _faixa_nos_vaos(alvos: list, malha: list, phi: float, lo: float, hi: float) -> list:
    """D-384 item 5 com folgas_3d (regra combinada com a frente Blocos): as barras da faixa, na largura dela (lo a hi,
    eixos), vão para os vãos livres da malha da mesma camada, com o espaço livre a_h = max(2 cm; ø; 1,2·dmáx)
    (NBR 6118:2023 18.3.2.2; dmáx 19 mm, como `blocos.armacao._faixa`) das barras da malha e entre si. Cada barra vai
    ao vão mais perto da sua posição por igual que ainda tenha lugar (a ordem se mantém e os vãos seguintes guardam
    lugar para as barras que faltam); dentro do vão, a posição por igual levada para dentro dele e afastada das
    vizinhas o necessário. Sem lugar para todas, as posições por igual ficam e o detector acusa."""
    from estructo.fundacoes.blocos import armacao as ar
    def ah(o):
        return max(0.02, phi, o, 1.2 * ar.DMAX_AGREGADO / 100.0)
    passo = ah(phi) + phi
    proibido = sorted((m - ah(fm) - (phi + fm) / 2.0, m + ah(fm) + (phi + fm) / 2.0) for m, fm in malha)
    vaos, a = [], lo                                    # intervalos livres dos eixos dentro da faixa
    for pa, pb in proibido:
        if pa > a:
            vaos.append((a, min(pa, hi)))
        a = max(a, pb)
    if a <= hi:
        vaos.append((a, hi))
    vaos = [(va, vb) for va, vb in vaos if vb >= va - 1e-12]
    cap = [int(math.floor((vb - va) / passo + 1e-9)) + 1 for va, vb in vaos]
    if sum(cap) < len(alvos):
        return list(alvos)
    resto, por_vao, j = cap[:], [[] for _ in vaos], 0
    for k, alvo in enumerate(alvos):
        faltam = len(alvos) - k - 1
        opcoes = [i for i in range(j, len(vaos)) if resto[i] > 0 and sum(resto[i:]) - 1 >= faltam]
        i = min(opcoes, key=lambda q: 0.0 if vaos[q][0] <= alvo <= vaos[q][1]
                else min(abs(alvo - vaos[q][0]), abs(alvo - vaos[q][1])))
        por_vao[i].append(alvo)
        resto[i] -= 1
        j = i
    saida = []
    for (va, vb), ts in zip(vaos, por_vao):
        pos = [min(max(t, va), vb) for t in ts]
        for q in range(1, len(pos)):                    # afasta para a frente e depois para trás
            pos[q] = max(pos[q], pos[q - 1] + passo)
        for q in range(len(pos) - 1, -1, -1):
            pos[q] = min(pos[q], vb if q == len(pos) - 1 else pos[q + 1] - passo)
        saida += pos
    return saida


def _assento_na_dobra(pele, phi_l: float, recuo_perna: float, c: float, t0: float) -> float:
    """m que a barra da ponta entra para a perna dela (vertical, a `recuo_perna` da face na direção do reto) assentar na
    dobra horizontal da pele do canto (eixo da pele a c + ø_p/2 das faces, raio do eixo D/2 + ø_p/2, com D o pino da
    NBR 6118:2023 Tabela 9.1): a perna encosta por dentro do arco. `t0`: distância atual da perna à outra face. Zero se
    a perna está longe demais do canto para tocar o arco (|dx| maior que a folga) ou já passou do centro dele."""
    from estructo.desenho import barra as br
    fp = pele.bitola / 1000.0
    pino = (br.pino_minimo(pele.bitola, "50A", "longitudinal") or 0.0) / 1000.0
    raio = pino / 2.0 + fp / 2.0
    centro = c + fp / 2.0 + raio                     # centro do arco, das duas faces
    livre = raio - fp / 2.0 - phi_l / 2.0            # distância máxima do eixo da perna ao centro
    dx = centro - recuo_perna
    if livre <= 0 or abs(dx) > livre + 1e-9 or t0 >= centro:
        return 0.0
    alvo = centro - math.sqrt(max(0.0, livre * livre - dx * dx))
    return max(0.0, alvo - t0)


def barras_bloco(bloco, pecas, folgas_3d: bool = False, pecas_das_barras: dict | None = None) -> tuple[list, list, set]:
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
      traspassam), perímetro externo pelas medidas da peça ((lx − 2c + 2) × (ly − 2c + 2) no modelo; lx − 2c com
      folgas_3d); o 2º U da camada um ø acima do 1º
      (traspasse por contato); camadas por igual com 2 cm livres acima da malha inferior e abaixo da superior (o corte
      esquemático põe o eixo a 2ø + 2 cm);
    - arranque e estribos do arranque: ficam com o pilar (a posição em planta vem do detalhe do pilar), fora daqui.
    `pecas_das_barras` (opcional): o dicionário recebe id da barra → peça de origem.
    Bloco sobre uma estaca (`blocos.uma_estaca`, prancha 005): N1 horizontais fechados de 6 cm acima do fundo, C/s;
    N2 no plano xz e N3 no plano yz com a base de `bloco_uma_estaca_desenho` (FUNDO_N2 = 8 cm, FUNDO_N3 = 5 cm),
    centrados, a 25 cm (`ParametrosUmaEstaca.s_vertical`).
    `folgas_3d` (D-384, opção `blocos.armacao.Parametros.folgas_3d`, P.4e3b4): as malhas por dentro da pele
    (c_ef = c + ø_pele da face às barras de fora); a 1ª barra de cada camada a borda + ø/2 da face, com a borda c_ef
    na inferior x, c_ef + ø_inf_x + D_inf_x/2 na inferior y e na superior y, e c_ef + o maior ø + D/2 entre a
    inferior y e a superior y na superior x (D: pino da NBR 6118:2023 Tabela 9.1; regra combinada com a frente
    Blocos); pernas e retos pelas medidas das peças; superior apoiada na inferior e pele encostada nas malhas como
    contato de projeto."""
    from estructo.aplicacoes import bloco_uma_estaca_desenho as bu
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos import uma_estaca as ue
    if any(p.familia == "cinta" for p in pecas):              # contorno não retangular (D-481)
        return _barras_poligonal(bloco, pecas, pecas_das_barras)
    x0, x1, y0, y1 = ar._retangulo(bloco)
    h, c, emb = bloco.altura, bloco.cobrimento, bloco.embutimento
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    por = {p.familia: p for p in pecas}
    barras: list = []
    contador: dict = {}
    grupos_id: dict = {}

    def nova(peca, pts, familia, **kw):
        contador[peca.marca] = contador.get(peca.marca, 0) + 1
        aco = "60A" if peca.bitola < 6.3 else "50A"      # ø5 só existe em CA-60 (NBR 7480; N1 mínimo do bloco)
        b = b3.Barra3D(f"N{peca.marca}#{contador[peca.marca]}", tuple(pts), bitola=peca.bitola, aco=aco,
                       marca=peca.marca, elemento=bloco.id, **kw)
        barras.append(b)
        grupos_id.setdefault(familia, []).append(b.id)
        if pecas_das_barras is not None:              # id da barra → peça (o desenho agrupa as faixas pela peça)
            pecas_das_barras[b.id] = peca
        return b

    contatos: set = set()
    if "estribo transversal" in por:                       # bloco de 2 estacas, prancha 007 (D-429)
        _barras_duas_estacas(bloco, por, nova, grupos_id, contatos, (x0, x1, y0, y1))
    elif "gaiola x" in por:                                # bloco maior, arranjo do B10 da prancha 006 (D-433)
        _barras_maior(bloco, pecas, nova, grupos_id, contatos)
    elif "estribo horizontal" in por:                      # bloco sobre uma estaca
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
        # D-384 com folgas_3d: as malhas por dentro da pele; a camada de dentro depois da dobra da de fora
        c_ef = c + (phi["pele"] if folgas_3d and "pele" in phi else 0.0)

        # espessura de cada camada inferior: a maior bitola entre a malha e as faixas da direção (a faixa pode sair
        # mais grossa que a malha, `armacao._faixa`); a camada y assenta sobre a mais grossa da x
        # Q.9f5: a faixa em duas camadas ocupa 2ø + av, com av = máx(2 cm; ø; 0,5·dmáx) (NBR 6118:2023, 18.3.2.2)
        def _espessura(p) -> float:
            f_ = p.bitola / 1000.0
            if getattr(p, "camadas", 1) == 2:
                return 2 * f_ + _av(f_)
            return f_
        camada = {d: max(_espessura(p) for p in pecas if p.familia in (f"inferior {d}", f"faixa {d}"))
                  for d in ("x", "y")}
        # maior bitola da direção (m), para a dobra e a folga a_h: a espessura da camada não é bitola
        bitola_dir = {d: max(p.bitola / 1000.0 for p in pecas if p.familia in (f"inferior {d}", f"faixa {d}"))
                      for d in ("x", "y")}

        def _dobra(phi_m: float) -> float:          # ø + D/2 da barra de ø_m (m; D: NBR 6118:2023 Tabela 9.1)
            from estructo.desenho import barra as br
            pino = br.pino_minimo(round(phi_m * 1000.0, 1), "50A", "longitudinal") or 0.0
            return phi_m + pino / 2000.0
        # recuo da borda de cada camada (D-384 com folgas_3d, regra da frente Blocos nos #484 e #487, com ø e D da
        # maior bitola da direção, malha e faixas): de fora a c_ef; a inferior y e a superior y depois da dobra da
        # inferior x; a superior x depois da dobra da inferior y mais a folga a_h = máx(2 cm; ø; 1,2·dmáx) entre as
        # pernas no canto, ou da dobra da superior y contada da perna dela (regra 2b), o que for maior
        recuo_borda = {"inferior x": c_ef, "superior y": c_ef, "inferior y": c_ef, "superior x": c_ef}
        if folgas_3d:
            recuo_borda["inferior y"] = recuo_borda["superior y"] = c_ef + _dobra(bitola_dir["x"])
            # Q.9f5: a malha y também fica fora da dobra do U de dentro da faixa x em duas camadas (`armacao`)
            recuo_borda["inferior y"] += max([ar.recuo_segunda_camada(p.bitola) / 100.0 for p in pecas
                                              if p.familia == "faixa x" and getattr(p, "camada", 1) == 2], default=0.0)
            a_h = max(0.02, bitola_dir["y"], phi["superior x"], 1.2 * ar.DMAX_AGREGADO / 100.0)
            # regra 2b: a dobra da superior y conta da perna dela, já recuada pela regra 3 (reto da peça)
            recuo_sy = (y1 - y0 - por["superior y"].trechos[1] / 100.0) / 2.0
            recuo_borda["superior x"] = max(c_ef + _dobra(bitola_dir["y"]) + a_h, recuo_sy + _dobra(phi["superior y"]))
        base = {"x": emb, "y": emb + camada["x"]}
        z_inf = {d: base[d] + phi[f"inferior {d}"] / 2.0 for d in ("x", "y")}
        z_sup = {"y": h - c - phi["superior y"] / 2.0}
        z_sup["x"] = h - c - phi["superior y"] - phi["superior x"] / 2.0
        na_malha: dict = {}                               # d → [(eixo, ø)] das barras da malha inferior
        primeira: dict = {}                               # (d, posição) → (eixos, z) da camada de baixo da faixa
        ordem = sorted(pecas, key=lambda q: q.familia.startswith("faixa"))     # as faixas depois das malhas
        for p in ordem:                                   # as faixas repetem a família (uma por tirante)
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
                lo_f, hi_f = p.posicao - larg / 2.0 + f / 2.0, p.posicao + larg / 2.0 - f / 2.0
                if folgas_3d:       # Q.9f5: a faixa também fica dentro da borda da malha da camada (dobras de fora)
                    borda = recuo_borda[f"inferior {d}"]
                    lo_f, hi_f = max(lo_f, tlo + borda + f / 2.0), min(hi_f, thi - borda - f / 2.0)
                ts = _distribuir(lo_f, hi_f, p.quantidade)
                if folgas_3d:
                    ts = _faixa_nos_vaos(ts, na_malha.get(d, []), f, lo_f, hi_f)
            else:
                borda = recuo_borda[f"{face} {d}"]
                ts = _distribuir(tlo + borda + f / 2.0, thi - borda - f / 2.0, p.quantidade)
                if folgas_3d and (face, d) == ("inferior", "x") and "pele" in por and len(ts) > 1:
                    # as pernas das barras das pontas ficam nos cantos, dentro da dobra da pele: assentadas nela
                    # (como a barra de canto no estribo), e não encostadas nos dois ramos retos (D-384)
                    sobe = _assento_na_dobra(por["pele"], f, (x1 - x0) / 2.0 - meia, c, ts[0] - tlo)
                    ts[0], ts[-1] = ts[0] + sobe, ts[-1] - sobe
                if face == "inferior":
                    na_malha[d] = [(t, f) for t in ts]
            chave = f"{'inferior' if face == 'faixa' else face} {d}"
            if face == "faixa" and getattr(p, "camadas", 1) == 2:
                # Q.9f5: uma peça por camada (`armacao`, D-253 d). A de baixo (⌈n/2⌉ barras) como uma faixa de uma
                # camada (com folgas_3d, nos vãos da malha, D-384); a de cima, U por dentro do de baixo, a ø + av acima,
                # sobre as barras da de baixo; com uma a menos, sai a do meio (fica centrada)
                if getattr(p, "camada", 1) == 1:
                    primeira[(d, p.posicao)] = (ts, z)
                    for t in ts:
                        nova(p, _u3(d, t, centro, meia, z, ponta), chave)
                    continue
                ts1, z1 = primeira[(d, p.posicao)]
                k = len(ts1)
                ts2 = ts1 if p.quantidade == k else ts1[:k // 2] + ts1[k // 2 + 1:]
                z2 = z1 + f + _av(f)
                ponta2 = z2 - f / 2.0 + p.trechos[0] / 100.0
                for t in ts2[:p.quantidade]:
                    nova(p, _u3(d, t, centro, meia, z2, ponta2), chave)
                continue
            for t in ts:
                nova(p, _u3(d, t, centro, meia, z, ponta), chave)
        pele = por.get("pele")
        if pele is not None:
            f = pele.bitola / 1000.0
            reto, perna = pele.trechos[1] / 100.0, pele.trechos[0] / 100.0
            folga = (x1 - x0 - reto) / 2.0                # da face à pele: c − 1 cm no modelo, c com folgas_3d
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
        if folgas_3d:
            # D-384 (3): a ponta da perna da superior apoiada numa barra da malha inferior (contato de projeto, como a
            # D-382). Só os pares que se tocam de fato: as pernas paralelas e vizinhas continuam conferidas (C2).
            sup_ = grupos_id.get("superior x", []) + grupos_id.get("superior y", [])
            inf_ = grupos_id.get("inferior x", []) + grupos_id.get("inferior y", [])
            pb = {b.id: b for b in barras}
            for i in sup_:
                for ponta in (pb[i].pontos[0], pb[i].pontos[-1]):
                    for j in inf_:
                        a_, b_ = pb[j].pontos[1], pb[j].pontos[2]           # trecho reto da barra de baixo
                        if _dist_ponto_segmento(ponta, a_, b_) <= (pb[i].bitola + pb[j].bitola) / 2000.0 + 1e-6:
                            contatos.add(frozenset((i, j)))
            # D-384 (1): a pele por fora das malhas, encostada nelas (as malhas entram ø_pele): amarração de projeto
            contatos |= {frozenset((i, j)) for i in grupos_id.get("pele", []) for j in sup_ + inf_}
    hosp = [hp.Prisma(bloco.id, tuple(bloco.contorno), h, cobrimento=c, papel="fundacao")]
    return barras, hosp, contatos


def _barras_poligonal(bloco, pecas, pecas_das_barras: dict | None = None) -> tuple[list, list, set]:
    """Bloco de contorno não retangular (D-481, `fundacoes.blocos.poligonal.barras_3d`). Amarrados (contato de
    projeto): o ∩ e o U de cada posição da malha (traspasse das pernas), as malhas x e y entre si, os tirantes na malha
    e nos tirantes que cruzam sobre as estacas, a cinta encostada nas pernas das malhas e dos tirantes, e as duas barras
    da cinta da mesma camada entre si (traspasse)."""
    from estructo.fundacoes.blocos import poligonal as pg
    barras, grupos = [], {}
    contador: dict = {}
    camada_cinta: dict = {}
    for peca, fam, pts, ch in pg.barras_3d(bloco, pecas):
        contador[peca.marca] = contador.get(peca.marca, 0) + 1
        aco = "60A" if peca.bitola < 6.3 else "50A"
        kw = {"uso": "estribo", "fechada": True, "papel": "estribo"} if fam == "cinta" and not peca.lados else {}
        b = b3.Barra3D(f"N{peca.marca}#{contador[peca.marca]}", tuple(pts), bitola=peca.bitola, aco=aco,
                       marca=peca.marca, elemento=bloco.id, **kw)
        barras.append(b)
        grupos.setdefault(fam, []).append(b.id)
        if fam == "cinta":
            camada_cinta.setdefault(ch[1], []).append(b.id)
        if pecas_das_barras is not None:
            pecas_das_barras[b.id] = peca
    contatos: set = set()
    # as duas barras abertas da cinta na mesma camada: traspasse lado a lado nos lados vizinhos ao maior (contato)
    for ids in camada_cinta.values():
        contatos |= {frozenset((x, y)) for x in ids for y in ids if x != y}
    fams = list(grupos)
    for i, a in enumerate(fams):
        for b_ in fams[i:]:
            if a == b_ and a == "cinta":
                continue
            contatos |= {frozenset((x, y)) for x in grupos[a] for y in grupos[b_] if x != y}
    hosp = [hp.Prisma(bloco.id, tuple(bloco.contorno), bloco.altura, cobrimento=bloco.cobrimento, papel="fundacao")]
    return barras, hosp, contatos


def _barras_maior(bloco, pecas, nova, grupos_id: dict, contatos: set) -> None:
    """Bloco de 4 ou mais estacas no arranjo do B10 da prancha 006 (D-433), com a geometria do desenho
    (`aplicacoes.bloco_maior_desenho.GeometriaB10`): em cada posição da gaiola um ∩ de cima (pernas por fora) e um U
    de baixo um ø para dentro, no mesmo plano vertical, as pernas sobrepostas no meio da altura (traspasse, contato);
    os tirantes em U sobre as estacas, na camada da direção; a pele em pares de U horizontais (como o bloco comum),
    entre a camada de baixo e a de cima. Amarrados: as barras em x nas em y (camadas que se cruzam), ∩ com U da mesma
    posição, os dois U de cada camada da pele."""
    from estructo.aplicacoes.bloco_maior_desenho import GeometriaB10
    g = GeometriaB10(bloco, pecas)
    x0, y0, x1, y1 = g.caixa
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    for d in ("x", "y"):
        peca = g.gx if d == "x" else g.gy
        f = peca.bitola / 1000.0
        o = g.o_gx if d == "x" else g.o_gy
        centro, lo = (cx, x0) if d == "x" else (cy, y0)
        meia = centro - lo - o
        perna = peca.trechos[0] / 100.0
        zb, zt = (g.z_bx, g.z_tx) if d == "x" else (g.z_by, g.z_ty)
        pares, cimas, baixos = [], [], []
        for t, tc in zip(g.posicoes_gaiola(d), g.posicoes_gaiola_cima(d)):
            cima = nova(peca, _u3(d, tc, centro, meia, zt, zt + f / 2.0 - perna), f"gaiola {d}")
            baixo = nova(peca, _u3(d, t, centro, meia - f, zb, zb - f / 2.0 + perna), f"gaiola {d}")
            contatos.add(frozenset((cima.id, baixo.id)))            # traspasse das pernas
            pares.append((cima.id, baixo.id))
            cimas.append((tc, cima.id))
            baixos.append((t, baixo.id))
        # as pernas do ∩ e as do U ficam em planos a um ø (o U um ø para dentro): o ∩ do passo regular que cai junto do
        # U de outra posição (a de baixo divide a largura com os tirantes) encosta nele sem entrar (eixos a ≥ ø nominal);
        # amarrados como o par da mesma posição (catálogo até 24, 22/11/2026)
        contatos |= {frozenset((ic, ib)) for tc, ic in cimas for t, ib in baixos if abs(tc - t) < 1.2 * f}
        ids_tir = {}
        for p in g.tirantes[d]:
            f_ = p.bitola / 1000.0
            z = g.z_tirante(p)
            for j, t in enumerate(g.posicoes_tirante(p)):
                b_ = nova(p, _u3(d, t, centro, g.meia_tirante(p), z, z - f_ / 2.0 + p.trechos[0] / 100.0), f"faixa {d}")
                ids_tir[(id(p), j)] = b_.id
        for i, p, j in g.encostos(d):                                # feixe de 2 (D-433 hipótese 5)
            for k in pares[i]:
                contatos.add(frozenset((k, ids_tir[(id(p), j)])))
    xs = grupos_id.get("gaiola x", []) + grupos_id.get("faixa x", [])
    ys = grupos_id.get("gaiola y", []) + grupos_id.get("faixa y", [])
    contatos |= {frozenset((i, j)) for i in xs for j in ys}
    pele = g.pele
    f = pele.bitola / 1000.0
    reto, perna = pele.trechos[1] / 100.0, pele.trechos[0] / 100.0
    folga = (x1 - x0 - reto) / 2.0
    ex, ey0, ey1 = x0 + folga + f / 2.0, y0 + folga + f / 2.0, y1 - folga - f / 2.0
    za = g.z_by + g.fgy / 2.0 + 0.02 + f / 2.0
    zz = g.z_ty - g.fgy / 2.0 - 0.02 - 1.5 * f
    for z in _distribuir(za, zz, pele.quantidade):
        ya, yb = ey0, ey0 + perna - f / 2.0
        u1 = nova(pele, ((ex, yb, z), (ex, ya, z), (x1 - (ex - x0), ya, z), (x1 - (ex - x0), yb, z)), "pele")
        ya, yb = ey1, ey1 - perna + f / 2.0
        z2 = z + f
        u2 = nova(pele, ((ex, yb, z2), (ex, ya, z2), (x1 - (ex - x0), ya, z2), (x1 - (ex - x0), yb, z2)), "pele")
        contatos.add(frozenset((u1.id, u2.id)))
    # a pele encostada por fora das pernas das gaiolas (amarração de projeto, como a D-384 (1))
    contatos |= {frozenset((i, j)) for i in grupos_id.get("pele", []) for j in xs + ys}


def _barras_duas_estacas(bloco, por: dict, nova, grupos_id: dict, contatos: set, caixa: tuple) -> None:
    """Bloco de 2 estacas no arranjo do BE25 da prancha 007 (D-429; `aplicacoes.bloco_duas_estacas_desenho`, mesma
    geometria): estribos verticais fechados no plano yz, de emb a emb + h_e, por igual entre as pernas do tirante; o
    tirante em U sobre o ramo de baixo deles, pernas junto da pele; o superior sob o ramo de cima, pernas por dentro das
    do tirante; anéis da pele horizontais por fora de tudo, do topo (h − c) para baixo, C/s. Amarrados: tirante e
    superior nos estribos, pernas do superior nas do tirante, pele nos estribos e nas pernas do tirante."""
    x0, x1, y0, y1 = caixa
    h, c, emb = bloco.altura, bloco.cobrimento, bloco.embutimento
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    pele, tir, sup, est = por["anel pele"], por["faixa x"], por["superior x"], por["estribo transversal"]
    fp, ft, fs, fe = (q.bitola / 1000.0 for q in (pele, tir, sup, est))
    b_e, h_e = est.trechos[0] / 100.0, est.trechos[1] / 100.0
    xt = (x1 - x0) / 2.0 - c - fp - ft / 2.0
    xs_ = xt - (ft + fs) / 2.0
    zt, zs = emb + fe + ft / 2.0, emb + h_e - fe - fs / 2.0
    a = xt - ft / 2.0 - fe / 2.0
    for x in _distribuir(cx - a, cx + a, est.quantidade):
        nova(est, _ret3("y", x, cy - b_e / 2.0 + fe / 2.0, cy + b_e / 2.0 - fe / 2.0, emb + fe / 2.0,
                        emb + h_e - fe / 2.0), "estribo transversal", uso="estribo", fechada=True, papel="estribo")
    meia_e = b_e / 2.0 - fe
    # as barras de canto assentam na dobra do estribo (pino D da NBR 6118:2023 Tabela 9.2): deitadas no ramo reto, o
    # eixo delas fica no máximo sobre o centro do arco de raio interno r = D/2 (a r da face de dentro do ramo vertical);
    # o desenho as põe encostadas nos dois ramos retos (como a barra de canto da alavanca, D-383)
    from estructo.desenho.barra import pino_minimo
    r_e = (pino_minimo(est.bitola, "50A", "estribo") or 0.0) / 2000.0
    for peca, z, x, ponta, familia in ((tir, zt, xt, zt - ft / 2.0 + tir.trechos[0] / 100.0, "faixa x"),
                                       (sup, zs, xs_, zs + fs / 2.0 - sup.trechos[0] / 100.0, "superior x")):
        f = peca.bitola / 1000.0
        canto = meia_e - f / 2.0
        if r_e > f / 2.0:
            canto = meia_e - r_e
        for y in _distribuir(cy - canto, cy + canto, peca.quantidade):
            nova(peca, _u3("x", y, cx, x, z, ponta), familia)
    for k in range(pele.quantidade):
        z = h - c - fp / 2.0 - k * (pele.espacamento_cm or 15) / 100.0
        o = c + fp / 2.0
        nova(pele, ((x0 + o, y0 + o, z), (x1 - o, y0 + o, z), (x1 - o, y1 - o, z), (x0 + o, y1 - o, z)),
             "anel pele", uso="estribo", fechada=True, papel="estribo")
    ids = {k: grupos_id.get(k, []) for k in ("estribo transversal", "faixa x", "superior x", "anel pele")}
    for p_, q_ in (("faixa x", "estribo transversal"), ("superior x", "estribo transversal"),
                   ("superior x", "faixa x"), ("anel pele", "estribo transversal"), ("anel pele", "faixa x"),
                   ("anel pele", "superior x")):
        contatos |= {frozenset((i, j)) for i in ids[p_] for j in ids[q_]}


def pecas_de_documento_antigo(dicts) -> list:
    """Peças do bloco gravadas no documento, aceitando documentos de versões anteriores: campos que a `Peca` não tem
    mais são ignorados, e o estribo do fendilhamento sob o pilar (D-666, com `centro`), retirado na D-698 (Q.6g5: só
    erro grave na Central, sem armadura detalhada), não entra no 3D."""
    from dataclasses import fields

    from estructo.fundacoes.blocos import armacao as ar
    nomes = {f.name for f in fields(ar.Peca)}
    saida = []
    for p in dicts:
        if p.get("centro") is not None:
            continue
        dados = {k: v for k, v in p.items() if k in nomes}
        for k in ("trechos", "variaveis", "lados"):
            if k in dados and dados[k] is not None:
                dados[k] = tuple(dados[k])
        if dados.get("linha") is not None:
            dados["linha"] = tuple(dados["linha"])
        saida.append(ar.Peca(**dados))
    return saida


def _bloco(doc) -> Colocacao:
    from estructo.fundacoes.blocos.contrato import bloco_de_dict
    app = doc.aplicacao
    bloco = bloco_de_dict(app["dados"])
    pecas = pecas_de_documento_antigo(app["pecas"])
    barras, hosp, contatos = barras_bloco(bloco, pecas, bool(app.get("folgas_3d", False)))
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="bloco")


# --- muro de arrimo (P.4e3c) -----------------------------------------------------------------------------------------
# pares de papéis amarrados no detalhe do muro (item 8.77 do MuroCalc, `aplicacoes.muro`): a distribuição por dentro
# das verticais e dos U, os pés das verticais sobre a distribuição da base, a dobra do topo da face livre sob a do
# aterro e sobre a distribuição dele, as verticais cruzando o U de cima encostadas (D-386), os ramos do U de cima sobre a dobra do de baixo, o estribo do dente por dentro dos U. Só viram contato
# esperado onde as barras de fato encostam (eixos a (ø1 + ø2)/2, diâmetros nominais).
_AMARRAS_MURO = (
    ({"fuste_terra_longa", "fuste_terra_curta", "fuste_terra_arranque"}, {"dist_fuste_terra", "dist_base_inferior"}),
    ({"fuste_livre", "fuste_livre_arranque"}, {"dist_fuste_livre", "dist_fuste_terra", "dist_base_inferior"}),
    ({"fuste_livre"}, {"fuste_terra_longa", "fuste_terra_curta"}),
    ({"base_inferior"}, {"dist_base_inferior"}),
    ({"base_superior"}, {"dist_base_superior", "base_inferior", "fuste_terra_longa", "fuste_terra_curta",
                         "fuste_terra_arranque", "fuste_livre_arranque"}),
    ({"dente"}, {"dist_dente", "base_inferior", "base_superior", "dist_base_superior"}),
)
# emendas por traspasse (barras encostadas; no detalhe 2D, e aqui, no mesmo eixo): a barra e o arranque da mesma estação
_TRASPASSES_MURO = (("fuste_livre", "fuste_livre_arranque"), ("fuste_terra_longa", "fuste_terra_arranque"),
                    ("fuste_terra_curta", "fuste_terra_arranque"))
_TOL_ENCOSTO = 1e-4                  # m


def _encostadas(a, b, caps: dict) -> bool:
    """As duas barras se tocam pelos diâmetros nominais sem se interpenetrar: a menor distância entre os eixos (com as
    dobras, em cordas de flecha ≤ ERRO_CORDA) é (øa + øb)/2, com a flecha de folga para cima."""
    from estructo.colisao import distancia as ds
    alvo = (a.bitola + b.bitola) / 2000.0
    (ca, la, ha), (cb, lb, hb) = caps[a.id], caps[b.id]
    if any(la[k] > hb[k] + alvo + b3.ERRO_CORDA or lb[k] > ha[k] + alvo + b3.ERRO_CORDA for k in range(3)):
        return False
    dmin = min(ds.segmentos(x.a, x.b, y.a, y.b)[0] for x in ca for y in cb)
    return alvo - _TOL_ENCOSTO <= dmin <= alvo + b3.ERRO_CORDA + _TOL_ENCOSTO


def barras_muro(d, det) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos esperados de um trecho do muro (`aplicacoes.muro.DetalheTrecho`).

    Referencial do trecho: x ao longo dele a partir do vértice inicial (o t das estações), y na normal à esquerda da
    linha lançada (`muros.deslocamento_esquerda`: o x da seção menos o da linha de referência, com o sinal do lado do
    aterro), z para cima a partir da face inferior da base (o y da seção). Cada barra das estações é a polilinha do eixo
    da posição (`perfil`, os vértices nas interseções dos retos, como na sapata) no plano da seção da estação; a
    distribuição corrida vai de c a L − c, em peças com o traspasse ℓ0t quando passa da barra de 12 m (as peças da
    linha no mesmo eixo, emendadas por contato). Hospedeiros: a seção (base e fuste) e o dente, prismas ao longo do
    trecho; base e dente com o cobrimento do solo, o fuste com o maior dos dois (solo e face livre: o C3 confere um só
    por prisma, e o maior é o lado conservador)."""
    from estructo.aplicacoes.muro_desenho import ACOS
    from estructo.modelo import muros as mu
    m, L = d.muro, det.comprimento
    sinal = 1.0 if m.lado_aterro == "Esquerdo" else -1.0
    xr = mu.x_referencia(m)

    def p3(t, x, y):
        return (t, sinal * (x - xr), y)

    barras, papel, estacao, contador = [], {}, {}, {}
    for pos in det.posicoes:
        marca = int(pos.N[1:])
        uso = "estribo" if pos.papel == "dente" else "longitudinal"

        def nova(pts, k_est):
            contador[pos.N] = contador.get(pos.N, 0) + 1
            b = b3.Barra3D(f"{pos.N}#{contador[pos.N]}", tuple(pts), bitola=pos.phi, aco=ACOS[pos.aco], uso=uso,
                           papel=uso, marca=marca, elemento=m.nome)
            barras.append(b)
            papel[b.id], estacao[b.id] = pos.papel, k_est
            return b
        if pos.corrida:
            n = pos.pecas_por_linha
            unit = pos.comprimento_exato
            l0t = pos.traspasse or 0.0
            c_ext = (L - (n * unit - (n - 1) * l0t)) / 2.0
            # peças emendadas lado a lado no plano da malha (na direção em que as linhas se repetem), a 2ª, a 4ª... a um ø
            p0, p1 = (pos.linhas[0], pos.linhas[1]) if len(pos.linhas) > 1 else ((0.0, 0.0), (0.0, -1.0))
            nd = math.dist(p0, p1) or 1.0
            ex, ey = (p1[0] - p0[0]) / nd * pos.phi / 1000.0, (p1[1] - p0[1]) / nd * pos.phi / 1000.0
            for k, (x, y) in enumerate(pos.linhas):
                for j in range(n):
                    t0 = c_ext + j * (unit - l0t)
                    xj, yj = (x + ex, y + ey) if j % 2 else (x, y)
                    nova((p3(t0, xj, yj), p3(t0 + unit, xj, yj)), (k, j))
            continue
        espera = pos.papel.endswith("_arranque")
        for t in pos.estacoes:
            # a espera ao lado da barra que ela emenda (mesmo Ø da face), para o meio do trecho
            dt = (pos.phi / 1000.0) * (1.0 if t <= L / 2.0 else -1.0) if espera else 0.0
            nova([p3(t + dt, x, y) for x, y in pos.perfil], round(t, 9))
    contatos = set()
    por_papel: dict = {}
    for b in barras:
        por_papel.setdefault(papel[b.id], []).append(b)
    caps = {}
    for b in barras:
        cs = b3.capsulas(b, envolvente=False)
        pts = [p for c in cs for p in (c.a, c.b)]
        caps[b.id] = (cs, tuple(min(p[k] for p in pts) for k in range(3)), tuple(max(p[k] for p in pts) for k in range(3)))
    for grupo_a, grupo_b in _AMARRAS_MURO:
        for a in (b for pa in grupo_a for b in por_papel.get(pa, ())):
            for c in (b for pb in grupo_b for b in por_papel.get(pb, ())):
                if _encostadas(a, c, caps):
                    contatos.add(frozenset((a.id, c.id)))
    for pa, pb in _TRASPASSES_MURO:
        idx = {estacao[b.id]: b.id for b in por_papel.get(pb, ())}
        for b in por_papel.get(pa, ()):
            if estacao[b.id] in idx:
                contatos.add(frozenset((b.id, idx[estacao[b.id]])))
    for b in barras:                              # peças da mesma linha da distribuição (traspasse ℓ0t)
        e = estacao[b.id]
        if isinstance(e, tuple) and e[1] > 0:
            ant = next(x.id for x in por_papel[papel[b.id]] if estacao[x.id] == (e[0], e[1] - 1))
            contatos.add(frozenset((b.id, ant)))
    u = (0.0, sinal, 0.0)
    origem = (0.0, -xr, 0.0) if sinal > 0 else (L, xr, 0.0)
    cob = max(float(d.cobrimento_solo), float(d.cobrimento_livre))
    # base, fuste e dente em prismas convexos (as faces encostadas de um no outro deixam de ser externas, `faces`)
    H, hb, B, a = float(m.altura), float(m.altura_base), float(m.largura_base), float(m.ponta)
    tb, tt = float(m.espessura_base), float(m.espessura_topo)
    pecas = {m.nome: ((0.0, 0.0), (B, 0.0), (B, hb), (0.0, hb)),
             f"{m.nome}-fuste": ((a, hb), (a + tb, hb), (a + tt, H), (a, H))}
    pol = mu.poligonos_secao(m)
    if "dente" in pol:
        pecas[f"{m.nome}-dente"] = tuple(pol["dente"])
    # cobrimento por peça: base e dente só têm faces no solo; o fuste tem as duas (o maior, lado conservador do C3)
    cobs = {m.nome: float(d.cobrimento_solo), f"{m.nome}-fuste": cob, f"{m.nome}-dente": float(d.cobrimento_solo)}
    hosp = [hp.Prisma(nome, contorno, L, origem=origem, eixo_u=u, eixo_v=(0.0, 0.0, 1.0), cobrimento=cobs[nome],
                      papel="fundacao") for nome, contorno in pecas.items()]
    return barras, hosp, contatos


def _muro(doc) -> Colocacao:
    from estructo.aplicacoes import muro as am
    app = doc.aplicacao
    d = am.de_dict(app["dados"])
    det = am.detalhar_muro(d)[int(app.get("trecho", 0))]
    barras, hosp, contatos = barras_muro(d, det)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="muro")


# --- pilar (prancha de pilares, U.13c) --------------------------------------------------------------------------------
FOLGA_FUNDACAO = 0.10                # m, a fundação fictícia passa disso do arranque (D-388)


def _sinal(v: float) -> float:
    return 1.0 if v >= 0.0 else -1.0


def _dist_segmento(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 < 1e-18 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / n2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _dentro_com_cobrimento(px: float, py: float, contorno, cob: float) -> bool:
    """O ponto está dentro do polígono e a pelo menos `cob` de todos os lados (planta, m)."""
    dentro = False
    n = len(contorno)
    for k in range(n):
        (x1, y1), (x2, y2) = contorno[k], contorno[(k + 1) % n]
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
        if _dist_segmento(px, py, x1, y1, x2, y2) < cob - 1e-9:
            return False
    return dentro


def _dist_segmentos(a, b, c, d) -> float:
    """Menor distância (planta) entre os segmentos ab e cd."""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if lado(a, b, c) * lado(a, b, d) < 0.0 and lado(c, d, a) * lado(c, d, b) < 0.0:
        return 0.0
    return min(_dist_segmento(*c, *a, *b), _dist_segmento(*d, *a, *b), _dist_segmento(*a, *c, *d),
               _dist_segmento(*b, *c, *d))


def _gancho_na_fundacao(x: float, y: float, gx: float, gy: float, phi: float, outras, fundacoes,
                        ganchos=()) -> tuple:
    """D-933 (29/11/2026, achado do IFC na D-930): a direção do gancho do arranque. A de sempre é para fora
    (D-388); quando a ponta sairia de alguma fundação do detalhe (sapata de divisa: a face da sapata rente à do
    pilar), vira PARALELO à face que cruzaria (Eng. Rodrigo, 29/11/2026), se a ponta fica dentro de todas, com o
    cobrimento delas, e o gancho não passa por outra barra do arranque; sem lugar, as outras direções.
    `outras`: (x, y) das outras barras; `fundacoes`: (contorno, cobrimento) no sistema do detalhe; `ganchos`: os
    ((x0, y0), (x1, y1), φ) já postos, na mesma cota (não podem se cruzar). Sem fundação gravada (documento antigo),
    para fora."""
    if not fundacoes:
        return gx, gy
    g = math.hypot(gx, gy)
    d = g / math.sqrt(2.0)
    # Eng. Rodrigo (29/11/2026, cartão da D-933): na divisa o gancho corre PARALELO à face da fundação que ele
    # cruzaria: zera a componente que sai e mantém o sentido da outra (o de canto segue ao longo da divisa, para o seu
    # lado; o do meio da face, para um dos lados livres). Só sem lugar (barra no caminho) volta às outras direções
    def _sn(v):
        return 1.0 if v > 1e-12 else -1.0 if v < -1e-12 else 0.0
    sx, sy = _sn(gx), _sn(gy)
    candidatos = [(gx, gy)]
    candidatos += [(0.0, sy * g)] if sy else [(0.0, g), (0.0, -g)]
    candidatos += [(sx * g, 0.0)] if sx else [(g, 0.0), (-g, 0.0)]
    candidatos += [(0.0, -sy * g), (-sx * g, 0.0)] if sx and sy else []
    candidatos += [(ux * d, uy * d) for ux in (1.0, -1.0) for uy in (1.0, -1.0)]
    candidatos += [(-gx, gy), (gx, -gy), (-gx, -gy)]

    def serve(cx, cy):
        if not all(_dentro_com_cobrimento(x + cx, y + cy, ct, cb) for ct, cb in fundacoes):
            return False
        # a outra barra em pé não pode ficar no caminho do gancho (eixos a mais de um φ, com 1 mm de folga)
        if not all(_dist_segmento(ox, oy, x, y, x + cx, y + cy) >= phi + 1e-3 for ox, oy in outras):
            return False
        return all(_dist_segmentos((x, y), (x + cx, y + cy), p0, p1) >= (phi + f) / 2.0 + 1e-3 for p0, p1, f in ganchos)
    return next((cd for cd in candidatos if serve(*cd)), (gx, gy))


def _estribos_do_lance(lo: float, hi: float, q: int, s: float, pe=None, topo=None) -> list:
    """Cotas (m) das `q` camadas de estribo de um lance entre `lo` e `hi` (eixos), D-388: o adensamento da emenda no pé
    (`pe` = (n, s_e)) de `lo` para cima e o do topo (`topo`, seção que diminui) de `hi` para baixo, a s_e; o resto a s
    a partir do adensamento do pé (ou de `lo`), apertado por igual quando não cabe (s' = mín(s, vão/n)); com o
    adensamento só no topo, por igual de `lo` até ele."""
    zp = [lo + k * pe[1] for k in range(pe[0])] if pe else []
    zt = [hi - k * topo[1] for k in range(topo[0])][::-1] if topo else []
    n = q - len(zp) - len(zt)
    if n < 0:
        raise ValueError("adensamento com mais estribos que o lance")
    a = zp[-1] if zp else None
    b = zt[0] if zt else None
    if a is None and b is None:
        passo = min(s, (hi - lo) / (n - 1)) if n > 1 else 0.0
        meio = [lo + k * passo for k in range(n)]
    elif b is None:
        passo = min(s, (hi - a) / n) if n else 0.0
        meio = [a + k * passo for k in range(1, n + 1)]
    elif a is None:                           # de lo até o adensamento do topo, por igual (a última a um passo dele)
        passo = (b - lo) / n if n else 0.0
        meio = [lo + k * passo for k in range(n)]
    else:
        passo = min(s, (b - a) / (n + 1))
        meio = [a + k * passo for k in range(1, n + 1)]
    z = zp + meio + zt
    if any(y1 - y0 <= 1e-9 for y0, y1 in zip(z, z[1:])):
        raise ValueError("as camadas de estribo do lance não cabem nele")
    return z


def _grampos_da_camada(la, cobrimento: float, recuo_mm: float | None = None) -> tuple[list, list]:
    """(abscissas dos grampos em pé, ordenadas dos deitados), m, do eixo das barras sem proteção (18.2.4), pela mesma
    regra de `pilares.armacao.grampos_por_camada`, com os do editor e os lidos do TQS (`indices_de_grampos`).
    `recuo_mm`: a bitola que recua as barras, se for maior que a do estribo."""
    from estructo.pilares.arranjos import ArranjoRetangular
    from estructo.pilares.armacao import indices_de_grampos
    from estructo.pilares.transversal import barras_sem_protecao
    nx, ny = la.arranjo
    canto = la.bitola_canto_mm if getattr(la, "mista", False) else None     # U.13e3d: os cantos com a bitola deles
    bs = ArranjoRetangular(nx, ny, la.bitola_mm, canto).barras(la.b, la.h, cobrimento=cobrimento,
                                                               estribo_mm=recuo_mm or la.estribo_mm)
    sem = barras_sem_protecao(bs, phi_t_mm=la.estribo_mm)
    # ordem de `ArranjoRetangular.barras`: 4 cantos, as intermediárias das faces paralelas a x, as das paralelas a y
    n_x = 2 * max(nx - 2, 0)
    xs = sorted({round(bb.x, 9) for bb in bs[4:4 + n_x]})            # só as intermediárias: a k-ésima é xs[k − 1]
    ys = sorted({round(bb.y, 9) for bb in bs[4 + n_x:]})
    k_pe, k_deit = indices_de_grampos(la, {xs.index(round(bs[i].x, 9)) + 1 for i in sem if 4 <= i < 4 + n_x},
                                      {ys.index(round(bs[i].y, 9)) + 1 for i in sem if i >= 4 + n_x})
    return [xs[k - 1] for k in sorted(k_pe)], [ys[k - 1] for k in sorted(k_deit)]


def _barras_dos_inclinados(la) -> list[tuple[int, int]]:
    """Os grampos inclinados do lance («d», ix, iy, ix, iy) pelos índices das duas barras na ordem de
    `ArranjoRetangular.barras`: 4 cantos, as intermediárias das faces paralelas a x e as das paralelas a y."""
    from estructo.pilares.armacao import grampos_informados
    from estructo.pilares.arranjos import ArranjoRetangular
    nx, ny = la.arranjo
    bs = ArranjoRetangular(nx, ny, 10.0, None).barras(1.0, 1.0, cobrimento=0.0, estribo_mm=0.0)
    passo = 1.0 - 0.010                                          # entre os eixos das barras dos cantos desta seção de 1 × 1 m
    de = {(round((b.x / passo + 0.5) * (nx - 1)), round((b.y / passo + 0.5) * (ny - 1))): k for k, b in enumerate(bs)}
    return [(de[a], de[b]) for g in grampos_informados(la) if len(g) == 5 and g[0] == "d"
            if (a := (g[1], g[2])) in de and (b := (g[3], g[4])) in de and a != b]


def _posicoes_do_lance(arm, tipo: str, nivel: str) -> list:
    """[(posição, quantidade)] das barras do tipo no lance."""
    return [(p, q) for p in arm.posicoes if p.tipo == tipo for nv, q in zip(p.lances, p.quantidades, strict=True) if nv == nivel]


def _sobe(p) -> float:
    """Quanto o pé da barra fica acima do nível (cm): a da emenda alternada e a que o TQS desenha mais acima (FR.2b)."""
    return p.medidas_cm[0] if getattr(p, "alternada", False) and p.medidas_cm else 0.0


def _so_passa(p, i: int, lances) -> bool:
    """No lance `i` a barra só passa, vinda do de baixo (a mesma regra de `pilar_detalhe._barras_do_lance`)."""
    passa = getattr(p, "passa", ())
    return lances[i].nivel in passa if passa else bool(i) and lances[i - 1].nivel in p.lances and p.quantidade < sum(p.quantidades)


def _sem_par(pontos, outros) -> list[int]:
    """Os índices de `pontos`, primeiro os mais longe da barra mais próxima de `outros` (a do outro lance)."""
    def longe(k):
        return min((math.dist(pontos[k][:2], q[:2]) for q in outros), default=0.0)
    return sorted(range(len(pontos)), key=lambda k: (-round(longe(k), 3), k))


def _repartir(grupo, pos_l, phis_l, cima, do_tqs: bool) -> dict[int, object]:
    """{barra do arranjo: posição} quando o lance tem duas ou mais posições da mesma bitola (T.7j). O desenho diz quantas são,
    não quais: HIPÓTESE, a mais curta fica com as barras sem par no lance de cima, a regra das que morrem no nível (19/11/2026).
    {}: uma posição por bitola, ou os grupos que já têm regra própria (emenda alternada do Estructo, fundação alta, dobra)."""
    saida: dict = {}
    for phi in {p.bitola_mm for p, _q in grupo}:
        do_phi = sorted(((p, q) for p, q in grupo if p.bitola_mm == phi), key=lambda pq: pq[0].comprimento_cm)
        lugares = [k for k in _sem_par(pos_l, cima) if abs(phis_l[k] - phi) < 1e-9]
        if len(do_phi) > 1 and sum(q for _p, q in do_phi) == len(lugares) and not any(
                getattr(p, "curto", False) or getattr(p, "engarrafa", False) or getattr(p, "alternada", False) and not do_tqs
                for p, _q in do_phi):
            saida.update(zip(lugares, [p for p, q in do_phi for _ in range(q)], strict=True))
    return saida


TOL_GRAMPO_LIDO = 3.0      # cm: entre a medida do grampo da armação e a tirada da seção ou das duas barras que ele prende


def _na_cota(eixo, z: float) -> tuple[tuple, float]:
    """(x, y) da barra em pé de eixo dado na cota `z` e quanto ela anda em planta por metro de altura ali (a rampa do
    engarrafamento)."""
    for (xa, ya, za), (xb, yb, zb) in zip(eixo, eixo[1:]):
        if z <= zb and zb > za:
            t = max(0.0, (z - za) / (zb - za))
            return (xa + t * (xb - xa), ya + t * (yb - ya)), math.hypot(xb - xa, yb - ya) / (zb - za)
    return tuple(eixo[-1][:2]), 0.0


def _reta_do_inclinado(a, b, lado: float, ex: float, ey: float) -> tuple:
    """As pontas (x, y) do grampo inclinado que prende as barras de centro `a` e `b`: a reta ao lado das duas, a `lado` dos
    centros e do lado de fora (o contrário do eixo do pilar), até o eixo do estribo (retângulo ±ex × ±ey), como o reto."""
    comp = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    s = 1.0 if a[0] * -uy + a[1] * ux >= 0.0 else -1.0
    px, py = a[0] - s * uy * lado, a[1] + s * ux * lado
    t0, t1 = -math.inf, math.inf
    for p, u, e in ((px, ux, ex), (py, uy, ey)):
        if abs(u) > 1e-12:
            t0, t1 = max(t0, min((-e - p) / u, (e - p) / u)), min(t1, max((-e - p) / u, (e - p) / u))
    return (px + t0 * ux, py + t0 * uy), (px + t1 * ux, py + t1 * uy)


def _niveis_dos_inclinados(la, pos_l, em_pe, deit, ex: float, ey: float) -> list[tuple[int, int, int]]:
    """[(barra, barra, nível)] dos grampos inclinados da camada; o nível é quantos φt acima (+) ou abaixo (−) do estribo ele
    fica: o mais perto do estribo em que não cruza outro grampo (os em pé estão no +1 e os deitados no −1, D-388)."""
    from shapely.geometry import LineString
    phi_t, lado = la.estribo_mm / 1000.0, (la.bitola_mm + la.estribo_mm) / 2000.0
    postos = {1: [LineString([(v - _sinal(v) * lado, -ey), (v - _sinal(v) * lado, ey)]) for v in em_pe],
              -1: [LineString([(-ex, v - _sinal(v) * lado), (ex, v - _sinal(v) * lado)]) for v in deit]}
    saida = []
    for a, b in _barras_dos_inclinados(la):
        reta = LineString(_reta_do_inclinado(pos_l[a][:2], pos_l[b][:2], lado, ex, ey))
        nivel = next(n for k in range(1, 99) for n in (-k, k)
                     if all(reta.distance(o) >= phi_t for o in postos.get(n, ())))
        postos.setdefault(nivel, []).append(reta)
        saida.append((a, b, nivel))
    return saida


LADOS_POR_VAO = 8      # lados do polígono do pilar circular por vão entre barras (com 6 barras, 48 lados)


def _poligono_circular(raio: float, n_barras: int) -> tuple:
    """Pilar circular no 3D (U.13e3c1, D-388): polígono circunscrito ao círculo de `raio` (cada lado tangente a ele),
    com LADOS_POR_VAO lados por vão entre barras e o meio de um lado no ângulo de cada barra (k · 360°/n). O estribo e
    o concreto usam os mesmos ângulos: os lados ficam paralelos, à distância exata dos raios, e a barra encosta no meio
    do lado do estribo (a distância exata do círculo). Os vértices ficam fora do círculo, R · (1/cos(π/m) − 1)."""
    m = max(n_barras, 1) * LADOS_POR_VAO
    rv = raio / math.cos(math.pi / m)
    return tuple((rv * math.cos(math.pi * (2 * j + 1) / m), rv * math.sin(math.pi * (2 * j + 1) / m))
                 for j in range(m))


# Emenda do pilar engarrafada (Eng. Rodrigo, 05/12/2026): o 3D mostrava armadura contínua na emenda do nível; a
# barra de baixo faz o desvio do engarrafamento (P.4f, D-389: 1:6, para dentro, encostada na de cima) e as de cima
# ficam nos vértices do estribo. False = as emendas no mesmo eixo, como o desenho (P.4e3d, D-388): os testes antigos.
EMENDA_ENGARRAFADA = True


def barras_pilar(dados: dict) -> tuple[list, list, set]:
    """`_barras_pilar_no_eixo` com as emendas no mesmo eixo já engarrafadas (`EMENDA_ENGARRAFADA`): as propostas
    «engarrafar» do P.4f (`propostas._engarrafar`) aceitas, com o contato declarado de cada emenda."""
    barras, hosp, contatos = _barras_pilar_no_eixo(dados)
    if not EMENDA_ENGARRAFADA:
        return barras, hosp, contatos
    from estructo.colisao import propostas as pr
    s = pr.SessaoColisao(list(barras), list(hosp), tuple(contatos))
    pend = s.pendentes()
    escolha = [k for k, (_item, p) in enumerate(pend) if p.codigo == "engarrafar"]
    if escolha:
        s.aceitar(escolha)
    return list(s.barras), hosp, set(s.contatos)


def _dois_em_u(ex: float, ey: float, z: float, sobe: float, phi: float, aco: str, pino) -> list[tuple]:
    """Os pontos dos 2 estribos em U de uma camada do pilar-parede (eixos, m): as costas numa face comprida, as pernas nas
    curtas e, na ponta de cada perna, o gancho de 135° em volta da barra do canto oposto; o segundo virado para o primeiro,
    `sobe` acima dele. O vértice do gancho fica a √2·r além do canto, como no estribo aberto da viga (D-407)."""
    from estructo.colisao.realista import ponta_135
    r = b3.raio_dobra(b3.Barra3D("_", ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), bitola=phi, aco=aco, uso="estribo", pino=pino))
    m, n = max(ex, ey), min(ex, ey)
    alem, ponta = n + math.sqrt(2.0) * r, (r * math.tan(math.radians(67.5)) + ponta_135(phi)) * math.sqrt(0.5)
    u = [(-m + ponta, alem - ponta), (-m, alem), (-m, -n), (m, -n), (m, alem), (m - ponta, alem - ponta)]
    return [tuple((s * p, s * q, zz) if ex >= ey else (s * q, s * p, zz) for p, q in u) for s, zz in ((1, z), (-1, z + sobe))]


def _barras_pilar_no_eixo(dados: dict) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos esperados do pilar da prancha (`aplicacoes.pilar_desenho.de_dados`).

    Referencial: x ao longo de b, y ao longo de h, com o eixo do pilar na origem (lances centrados, D-388), z na cota do
    edifício. Por lance:
    - longitudinais em pé nas posições do arranjo (`ArranjoRetangular.barras`, eixo a c + φt + φ/2 das faces), as de
      canto assentadas na dobra do estribo (pino mínimo da 9.4.6.1, como a barra de canto da alavanca, D-383); do pé
      (o nível, ou a descida das esperas na seção que diminui) até o pé mais C; o arranque do fundo do embutimento, com
      o gancho para fora (de canto, na diagonal; D-388);
    - estribos: retângulo fechado com o eixo a c + φt/2 das faces, nas cotas de `_estribos_do_lance` (entre c + φt/2
      acima do nível e o mesmo abaixo do topo, ou do fim das barras no último lance);
    - grampos: um segmento reto por grampo da camada (sem os ganchos), ao lado da barra que ele segura, do lado de
      dentro, encostado no estribo: os em pé (paralelos a y) por cima, os deitados (paralelos a x) por baixo, para os
      dois sentidos não se cruzarem; em contato declarado com o estribo da camada. Com grampos em pé, a última camada
      do lance desce φt (o grampo de cima fica no cobrimento).
    As barras de lances vizinhos que se emendam ficam no mesmo eixo, como o desenho: o detector acusa (o
    engarrafamento é o P.4f). Hospedeiros: um prisma por lance (o último até o fim das barras mais c) e a fundação,
    fictícia, para o arranque (D-388)."""
    from estructo.aplicacoes.pilar_desenho import ACO_FERRO
    from estructo.desenho.barra import pino_minimo
    from estructo.pilares.armacao import grupo_alternado, grupo_curto
    from estructo.pilares.arranjos import ArranjoRetangular
    lances, arm, arranjos = dados["lances"], dados["armacao"], dados["arranjos"]
    # T.7j: o grampo pedido no editor num lance do TQS aparece no corte, mas a tabela importada não ganha a posição dele: o 3D
    # mostra os grampos da tabela
    lances = [la if la.grampos_lidos is None else replace(la, grampos_extra=(), grampos_todas=False) for la in lances]
    # bitola de canto diferente (U.13e3d): duas posições longitudinais por lance (cantos e intermediárias), cada barra
    # com a sua bitola e a sua posição; no circular não existe (não há canto)
    mistas = [la.nivel for la in lances if getattr(la, "mista", False) and la.forma == "circular"]
    if mistas:
        raise ValueError(f"bitola de canto diferente em lance circular ({', '.join(mistas)})")
    compostas = [la.nivel for la in lances if la.forma in ("L", "U", "T", "poligonal")]
    if compostas:                  # L e U (U.13e3e2): um estribo por retângulo, que a colocação ainda não monta
        qual = "polígono" if any(la.forma == "poligonal" for la in lances) else "L ou em U"
        raise ValueError(f"seção em {qual} nos lances {', '.join(compostas)}: colocação 3D ainda não feita "
                         "(U.13e3e2)")
    # arranque separado do primeiro lance (U.13e3f, D-317): além das barras do arranque, as do 1º lance nascem no nível,
    # nos mesmos eixos; a emenda entre elas é engarrafada como a dos outros lances (`barras_pilar`)
    separado = bool(lances) and any(p.tipo == "arranque" for p in arm.posicoes) and any(
        p.tipo == "longitudinal" and lances[0].nivel in p.lances for p in arm.posicoes)
    if getattr(arm, "gancho_topo_cm", 0):
        # tirante (fatia 7): a dobra no topo da viga de cima ainda não entra na colocação; recusa em vez de verificar
        # colisão com a barra reta mais comprida
        raise ValueError("tirante com dobra no topo: colocação 3D ainda não feita (fatia 7)")
    nome, c, aco = dados["nome"], float(dados["cobrimento"]), dados["aco"]
    emendas = {e.nivel: e for e in arm.emendas}
    p_arr = next((p for p in arm.posicoes if p.tipo == "arranque"), None)

    def arranque(phi):
        return next((p for p in arm.posicoes if p.tipo == "arranque" and abs(p.bitola_mm - phi) < 1e-9), p_arr)
    emb = arm.embutimento_arranque
    g = arm.gancho_arranque_cm / 100.0
    # D-933: as fundações dos pilares do detalhe (`pilares_do_modelo.fundacao_no_detalhe`), no sistema dele
    fundacoes = [(tuple(tuple(p) for p in f["contorno"]), float(f["cobrimento"])) for f in dados.get("fundacoes") or ()]
    contador: dict = {}
    barras: list = []
    contatos: set = set()

    def nova(pos, pts, aco_f, elemento, **kw):
        contador[pos.numero] = contador.get(pos.numero, 0) + 1
        b = b3.Barra3D(f"N{pos.numero}#{contador[pos.numero]}", tuple(pts), bitola=pos.bitola_mm, aco=aco_f,
                       marca=pos.numero, elemento=elemento, **kw)
        barras.append(b)
        return b

    def alternada(tipo, nivel, phi, alt):
        """A posição do grupo (alternado ou não) da emenda alternada (FR.2b), se o lance tiver as duas."""
        cand = [p for p in arm.posicoes if p.tipo == tipo and nivel in p.lances and abs(p.bitola_mm - phi) < 1e-9]
        if not any(getattr(p, "alternada", False) for p in cand):
            return None
        return next((p for p in cand if bool(getattr(p, "alternada", False)) == alt), None)

    def posicao(tipo, nivel, phi=None):
        for p in sorted(arm.posicoes, key=lambda p: not getattr(p, "aberto", False)):      # os 2 U antes do estribo interno
            if p.tipo == tipo and nivel in p.lances and (phi is None or abs(p.bitola_mm - phi) < 1e-9):
                return p, p.quantidades[p.lances.index(nivel)]
        return None, 0

    def bitolas(la, n):
        """A bitola de cada barra, na ordem de `assentadas` (as 4 de canto primeiro; U.13e3d)."""
        if la.forma == "circular" or not getattr(la, "mista", False):
            return [la.bitola_mm] * n
        return [la.bitola_canto_mm] * 4 + [la.bitola_mm] * (n - 4)

    def assentadas(la, nx, ny):
        """Posições (x, y, canto, face_x) das barras do lance, o canto assentado na dobra do estribo (D-383). Circular
        (U.13e3c1): no círculo de raio D/2 − (c + φt + φℓ/2), a primeira em +x, como o desenho `_secao_circular`."""
        if la.forma == "circular":
            r = la.b / 2.0 - c - la.estribo_mm / 1000.0 - la.bitola_mm / 2000.0
            return [(r * math.cos(2.0 * math.pi * k / la.n_barras), r * math.sin(2.0 * math.pi * k / la.n_barras),
                     False, False) for k in range(la.n_barras)]
        aco_e = ACO_FERRO[la.aco_estribo or dados["aco_estribo"]]
        pino = pino_minimo(la.estribo_mm, aco_e, "estribo") or 0.0
        mista = getattr(la, "mista", False)
        rd, rl = pino / 2000.0, (la.bitola_canto_mm if mista else la.bitola_mm) / 2000.0
        dl = max(0.0, rd - (rd - rl) / math.sqrt(2.0) - rl) if rd > rl else 0.0
        bs = ArranjoRetangular(nx, ny, la.bitola_mm, la.bitola_canto_mm if mista else None).barras(
            la.b, la.h, cobrimento=c, estribo_mm=la.estribo_mm)
        # pela ordem de `ArranjoRetangular.barras` (4 cantos, intermediárias das faces paralelas a x, as das paralelas
        # a y): com canto mais grosso as intermediárias ficam mais perto da face que os cantos (U.13e3d)
        n_x = 4 + 2 * max(nx - 2, 0)
        saida = []
        for k_b, b in enumerate(bs):
            canto = k_b < 4
            saida.append((b.x - _sinal(b.x) * dl if canto else b.x, b.y - _sinal(b.y) * dl if canto else b.y, canto,
                          k_b < n_x))
        return saida

    engarrafa = {g.nivel: g for g in getattr(arm, "engarrafamentos", ())}
    longs: dict = {}            # ids das longitudinais por lance, na ordem das posições
    fim_de: dict = {}           # cota do fim da última barra de cada posição
    ultima: dict = {}           # (id, posição) da última barra posta em cada lugar do arranjo
    encostos: list = []         # (barra dobrada, lance de cima, índice da barra de cima): contato declarado
    hosp = []
    for i, (la, (nx, ny)) in enumerate(zip(lances, arranjos, strict=True)):
        hid = f"{nome}-{la.nivel}"
        # engarrafamento (U.13e3b): as barras deste lance dobram no topo para as posições das do lance de cima
        eng = engarrafa.get(lances[i + 1].nivel) if i + 1 < len(lances) else None
        alvo, par = None, []
        if eng is not None:
            # U.13e3b2d (D-312, D-388): a barra dobrada termina DENTRO do estribo de cima, ao lado da barra de cima
            # (a mais próxima, nas posições reais do lance de cima) ao longo da face da direção em que ela anda mais,
            # a (φ1 + φ2)/2 entre eixos; a de baixo mais grossa fica (φ1 − φ2)/2 mais para dentro na outra direção.
            # Barra de cima no meio de uma face: ao lado dela ao longo da face, do lado de onde a de baixo vem
            cima_q = assentadas(lances[i + 1], *arranjos[i + 1])
            cima = [(q[0], q[1]) for q in cima_q]
            phi_cima = bitolas(lances[i + 1], len(cima))
            baixo_q = assentadas(la, nx, ny)
            phi_baixo = bitolas(la, len(baixo_q))
            alvo = []
            for k_b, (x, y, _canto, _fx) in enumerate(baixo_q):
                ux, uy = min(cima, key=lambda q: math.hypot(q[0] - x, q[1] - y))
                par.append(cima.index((ux, uy)))
                p1, p2 = phi_baixo[k_b], phi_cima[par[-1]]          # cada par com as suas bitolas (U.13e3d)
                s_enc, dentro = (p1 + p2) / 2000.0, max(0.0, (p1 - p2) / 2000.0)
                dx, dy = ux - x, uy - y
                if la.forma == "circular":     # no círculo das de cima (raio r − δ), à corda (φ1 + φ2)/2 dela
                    r = math.hypot(ux, uy)
                    r1 = r - dentro
                    t = math.atan2(uy, ux) + math.acos((r * r + r1 * r1 - s_enc * s_enc) / (2.0 * r * r1))
                    alvo.append((r1 * math.cos(t), r1 * math.sin(t)))
                elif cima_q[par[-1]][2]:         # canto de cima: passa dele na direção em que anda mais (para dentro)
                    if abs(dx) >= abs(dy):
                        alvo.append((ux + _sinal(dx) * s_enc, uy - _sinal(uy) * dentro))
                    else:
                        alvo.append((ux - _sinal(ux) * dentro, uy + _sinal(dy) * s_enc))
                elif cima_q[par[-1]][3]:         # na face paralela a x: ao lado em x, do lado de onde vem
                    sx = -_sinal(dx) if abs(dx) > 1e-9 else -_sinal(ux)
                    alvo.append((ux + sx * s_enc, uy - _sinal(uy) * dentro))
                else:                            # na face paralela a y: ao lado em y, do lado de onde vem
                    sy = -_sinal(dy) if abs(dy) > 1e-9 else -_sinal(uy)
                    alvo.append((ux - _sinal(ux) * dentro, uy + sy * s_enc))
        ultimo = i == len(lances) - 1
        aco_t = ACO_FERRO[la.aco_estribo or dados["aco_estribo"]]
        phi_l, phi_t = la.bitola_mm / 1000.0, la.estribo_mm / 1000.0
        # longitudinais (ou o arranque, no primeiro lance); com bitola de canto diferente, cada barra na posição da
        # sua bitola (U.13e3d)
        def da_barra(phi, alt=False, curto=False, arr=i == 0 and p_arr is not None):
            if arr:
                if curto:          # FR.2c2 (D-1162): o grupo curto entra só a entrada curta na fundação alta, reto
                    p_c = next(p for p in arm.posicoes if p.tipo == "arranque" and getattr(p, "curto", False))
                    pe_ = la.cota_base - p_c.medidas_cm[0] / 100.0
                    return p_c, pe_, pe_ + p_c.comprimento_cm / 100.0
                p_a = alternada("arranque", la.nivel, phi, alt) or next(
                    (p for p in arm.posicoes if p.tipo == "arranque" and abs(p.bitola_mm - phi) < 1e-9
                     and not getattr(p, "curto", False)), None) or arranque(phi)
                pe_ = la.cota_base - emb
                return p_a, pe_, pe_ + (p_a.comprimento_cm - arm.gancho_arranque_cm) / 100.0
            p_l = alternada("longitudinal", la.nivel, phi, alt)
            if p_l is None:
                p_l, _q = posicao("longitudinal", la.nivel, phi)
            if p_l is None:
                p_l, _q = posicao("longitudinal", la.nivel)
            e_ = emendas.get(la.nivel)
            pe_ = la.cota_base - (e_.descida_cm / 100.0 if e_ is not None and e_.no_lance_de_baixo else 0.0)
            if getattr(p_l, "alternada", False) and p_l.medidas_cm:
                pe_ = la.cota_base + p_l.medidas_cm[0] / 100.0      # FR.2b: nasce acima do nível
            return p_l, pe_, pe_ + p_l.comprimento_cm / 100.0
        pos_l = assentadas(la, nx, ny)
        # FR.2b (D-1160): as barras do grupo da emenda alternada, em zigue-zague no contorno, como a armação
        tem_alt = any(getattr(p, "alternada", False) and la.nivel in p.lances and p.tipo in ("arranque", "longitudinal")
                      for p in arm.posicoes)
        grupo_b = grupo_alternado([(q[0], q[1]) for q in pos_l]) if tem_alt else set()
        # FR.2c2 (D-1162): o grupo curto do arranque na fundação alta (intermediárias alternadas; cantos até o fundo)
        tem_curto = i == 0 and any(getattr(p, "curto", False) and p.tipo == "arranque" for p in arm.posicoes)
        grupo_c = grupo_curto([(q[0], q[1]) for q in pos_l], [k for k, q in enumerate(pos_l) if q[2]]) \
            if tem_curto else set()
        postos: list = []          # D-933: os ganchos do arranque já postos (não se cruzam)
        eixos = []                  # intermediárias (x, y, face_x, eixo sem o gancho): os grampos as seguem na rampa
        corpos = []                 # o eixo sem o gancho de todas, na ordem de `pos_l`: os grampos inclinados (T.7j)
        phis_l = bitolas(la, len(pos_l))
        # T.7j: posições de mesma bitola e comprimentos diferentes no lance, cada uma com as suas barras
        do_tqs = bool(getattr(arm, "numeracao_fixa", False))
        cima_l = assentadas(lances[i + 1], *arranjos[i + 1]) if not ultimo else []
        do_lance = _repartir(_posicoes_do_lance(arm, "longitudinal", la.nivel), pos_l, phis_l, cima_l, do_tqs)
        do_pe = _repartir(_posicoes_do_lance(arm, "arranque", la.nivel), pos_l, phis_l, cima_l, do_tqs) if i == 0 else {}
        fim = None
        for k, (x, y, canto, face_x) in enumerate(pos_l):
            pos, pe, fim_k = da_barra(phis_l[k], k in grupo_b, k in grupo_c)
            if k in do_pe:
                pos = do_pe[k]
                fim_k = pe + (pos.comprimento_cm - arm.gancho_arranque_cm) / 100.0
            arr = None
            if i == 0 and separado:                            # o arranque; as do lance seguem abaixo, no mesmo eixo
                arr = (pos, pe, fim_k)
                pos, pe, fim_k = da_barra(phis_l[k], k in grupo_b, arr=False)
            if k in do_lance:
                pos = do_lance[k]
                pe = la.cota_base + (_sobe(pos) / 100.0 if _sobe(pos) else pe - la.cota_base)
                fim_k = pe + pos.comprimento_cm / 100.0
            so_passa = (i > 0 or arr is not None) and pos.tipo == "longitudinal" and _so_passa(pos, i, lances)
            if so_passa and ultima.get(k, ("", 0))[1] == pos.numero:     # já está no 3D, do lance de baixo
                pe, fim_k = la.cota_base, fim_de[pos.numero]
            else:
                so_passa = False
                fim_de[pos.numero] = fim_k
            fim = fim_k if fim is None else max(fim, fim_k)     # o topo do lance (estribos, hospedeiro): o maior
            corpo = [(x, y, pe), (x, y, fim_k)]
            if alvo is not None:
                # sobe até o início do trecho inclinado (altura Lv abaixo do nível), desvia até a posição de cima no
                # nível e segue; o inclinado é mais comprido que a altura que vence: o topo desce o que a dobra consome
                # (com o desvio da armação, o do pior caso, como o desenho `pilar_desenho._com_dobra`)
                lv, e_arm = eng.altura_cm / 100.0, eng.desvio_cm / 100.0
                xt, yt = alvo[k]
                # a dobra de cima é um arco (raio r no eixo): para a barra já estar reta e no alvo no nível (onde a de
                # cima começa, encostada), o trecho inclinado desce r·tg(θ/2) (θ = atan(desvio/Lv)); o arco no nível
                # puxava a barra de volta para a de cima (0,1 mm, D-388). Mesmo critério do P.4f (D-389)
                r_d = b3.raio_dobra(b3.Barra3D("_", ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), bitola=pos.bitola_mm,
                                               aco=ACO_FERRO[aco]))
                t_d = r_d * math.tan(math.atan2(math.hypot(xt - x, yt - y), lv) / 2.0)
                corpo = [(x, y, pe), (x, y, la.cota_topo - lv - t_d), (xt, yt, la.cota_topo - t_d),
                         (xt, yt, fim_k - (math.hypot(lv, e_arm) - lv))]
            if i == 0 and p_arr is not None and k not in grupo_c:
                if la.forma == "circular":                     # na radial, para fora
                    d = math.hypot(x, y)
                    gx, gy = g * x / d, g * y / d
                elif canto:
                    gx, gy = _sinal(x) * g / math.sqrt(2.0), _sinal(y) * g / math.sqrt(2.0)
                elif face_x:                                  # face paralela a x: o gancho sai em y
                    gx, gy = 0.0, _sinal(y) * g
                else:
                    gx, gy = _sinal(x) * g, 0.0
                gx, gy = _gancho_na_fundacao(x, y, gx, gy, phis_l[k] / 1000.0,
                                             [(q[0], q[1]) for j, q in enumerate(pos_l) if j != k], fundacoes,
                                             postos)
                postos.append(((x, y), (x + gx, y + gy), phis_l[k] / 1000.0))
                gancho = [(x + gx, y + gy)] if math.hypot(gx, gy) > 1e-9 else []     # arranque sem gancho: reto
                if arr is not None:
                    p_a, pe_a, fim_a = arr
                    nova(p_a, [(*q, pe_a) for q in gancho] + [(x, y, pe_a), (x, y, fim_a)], ACO_FERRO[aco], hid)
                    gancho = []
                pts = [(*q, pe) for q in gancho] + corpo
            else:
                if arr is not None:                            # o grupo curto da fundação alta (D-1162), reto
                    nova(arr[0], [(x, y, arr[1]), (x, y, arr[2])], ACO_FERRO[aco], hid)
                pts = corpo
            b_l = next(b for b in barras if b.id == ultima[k][0]) if so_passa else nova(pos, pts, ACO_FERRO[aco], hid)
            ultima[k] = (b_l.id, pos.numero)
            corpos.append(corpo)
            if not canto:
                eixos.append((x, y, face_x, corpo))
            longs.setdefault(i, []).append(b_l.id)
            if alvo is not None:
                encostos.append((b_l.id, i + 1, par[k]))
        # chumbadores (fatia 5): cruzam o nível de cima, ao lado das barras do lance de cima que não têm par neste, como no corte
        # (`pilar_detalhe`), encostados nelas para o lado de dentro da face; no último lance, ao lado das dele
        chumb = [p for p, q in _posicoes_do_lance(arm, "chumbador", la.nivel) for _ in range(q)]
        onde = cima_l or pos_l
        phis_c = bitolas(lances[i + 1], len(cima_l)) if cima_l else phis_l
        for p_c, k in zip(chumb, _sem_par(onde, pos_l if cima_l else ())):
            (x, y, canto, face_x), s_c = onde[k], (p_c.bitola_mm + phis_c[k]) / 2000.0
            la_c = lances[i + 1] if cima_l else la
            if face_x if not canto else la_c.b >= la_c.h:
                x -= _sinal(x) * s_c
            else:
                y -= _sinal(y) * s_c
            b_c = nova(p_c, [(x, y, la.cota_topo - p_c.medidas_cm[0] / 100.0), (x, y, la.cota_topo + p_c.medidas_cm[1] / 100.0)],
                       ACO_FERRO[aco], hid)
            if cima_l:
                encostos.append((b_c.id, i + 1, k))
            else:
                contatos.add(frozenset((b_c.id, longs[i][k])))
        # estribos e grampos
        p_est, q_est = posicao("estribo", la.nivel)
        # D-420: os estribos ao longo do arranque, dentro da fundação, já estão somados na quantidade do 1º lance; no
        # 3D ficam abaixo do nível da base, no espaçamento do lance (os grampos só com `grampos_fundacao`, TQS)
        q_fund = (getattr(arm, "estribos_fundacao", 0) or 0) if i == 0 and getattr(arm, "embutimento_arranque",
                                                                                    None) is not None else 0
        aberto = getattr(p_est, "aberto", False)      # pilar-parede: 2 estribos em U por camada, um sobre o outro (T.7c)
        q_est = q_est // (2 if aberto else 1) - q_fund
        # um U sobre o outro: um ø mais a folga da corda das dobras (D-554), que se cruzam em planta nos cantos
        passo_u = phi_t + FOLGA_FAMILIAS_ESCADA if aberto else 0.0
        a = c + phi_t / 2.0
        # FR.2a (D-1069): no fundo do reservatório as barras sobem nas paredes e os estribos param no nível
        topo = fim if ultimo and not getattr(arm, "topo_reservatorio_cm", 0) else la.cota_topo
        e_pe = emendas.get(la.nivel)
        pe_z = (e_pe.estribos, e_pe.s_emenda_cm / 100.0) if e_pe is not None and not e_pe.no_lance_de_baixo else None
        e_tp = emendas.get(lances[i + 1].nivel) if not ultimo else None
        tp_z = (e_tp.estribos, e_tp.s_emenda_cm / 100.0) if e_tp is not None and e_tp.no_lance_de_baixo else None
        ex, ey = la.b / 2.0 - a, la.h / 2.0 - a
        # a armação só faz grampos com o arranjo no lance (sem ele, com mais de 4 barras, fica pendência)
        if la.forma != "circular" and la.arranjo is not None and tuple(la.arranjo) != (nx, ny):
            raise ValueError(f"o arranjo do desenho difere do da armação no lance {la.nivel}")
        # o circular não tem grampos (D-314), mesmo com um arranjo informado no lance
        com_grampos = la.arranjo is not None and la.forma != "circular"
        em_pe, deit = _grampos_da_camada(la, c) if com_grampos else ([], [])
        inclinados = _niveis_dos_inclinados(la, pos_l, em_pe, deit, ex, ey) if com_grampos else []
        # os grampos em pé vão por cima do estribo: a última camada desce φt para eles ficarem no cobrimento (D-388)
        extra = eng.estribos_extra if eng is not None else 0
        acima_do_estribo = phi_t * max([1 if em_pe else 0] + [n for *_ab, n in inclinados]) + passo_u
        zs = _estribos_do_lance(la.cota_base + a, topo - a - acima_do_estribo, q_est - extra, la.s_estribo,
                                pe_z, tp_z)
        if extra:
            # estribos a mais na dobra de baixo (ACI 318-19 10.7.4, U.13e3b): as camadas da faixa de ±15 cm em volta
            # dela e as extras, por igual entre a última camada abaixo da faixa e a primeira acima (D-388)
            z_d = la.cota_topo - eng.altura_cm / 100.0
            dentro = [z for z in zs if abs(z - z_d) <= 0.15]
            abaixo = [z for z in zs if z < z_d - 0.15]
            acima = [z for z in zs if z > z_d + 0.15]
            z0 = abaixo[-1] if abaixo else la.cota_base + a
            z1 = acima[0] if acima else topo - a - acima_do_estribo
            n = len(dentro) + extra
            fecha0, fecha1 = not abaixo, not acima          # a borda do lance recebe camada
            passos = n + 1 - fecha0 - fecha1
            if passos <= 0:
                raise ValueError(f"sem lugar para os estribos da dobra no lance {la.nivel}")
            passo = (z1 - z0) / passos
            novos = [z0 + (k + (0 if fecha0 else 1)) * passo for k in range(n)]
            zs = abaixo + novos + acima
        grampos = [(p, q) for p in arm.posicoes if p.tipo == "grampo" and la.nivel in p.lances
                   for q in [p.quantidades[p.lances.index(la.nivel)]]]
        # a obra importada antes da T.7j não guardou os grampos do desenho
        dica = "; importe a obra do TQS de novo" if getattr(arm, "numeracao_fixa", False) and la.grampos_lidos is None \
            and not (la.grampos_extra or la.grampos_todas) else ""

        def do_grampo(m, tol, qual=""):
            """O grampo da armação de medida mais próxima de `m` (cm)."""
            p_g = min((p for p, _q in grampos), key=lambda p: abs(p.medidas_cm[0] - m), default=None)
            if p_g is None or abs(p_g.medidas_cm[0] - m) >= tol:    # armadura do TQS sem grampo numa das direções do arranjo
                raise ValueError(f"lance {la.nivel}: a armação não tem o grampo {qual}de {m:.1f} cm que o arranjo pede{dica}")
            return p_g
        # T.7j: os lidos do TQS e os inclinados são medidos no desenho ou ao cm, e não pela seção menos os cobrimentos
        tol = TOL_GRAMPO_LIDO if la.grampos_lidos is not None else 0.06
        p_em_pe = do_grampo((la.h - 2 * c) * 100.0, tol) if em_pe else None
        p_deit = do_grampo((la.b - 2 * c) * 100.0, tol) if deit else None
        do_inclinado = [do_grampo((math.dist(pos_l[i_a][:2], pos_l[i_b][:2]) + phi_l + 2.0 * phi_t) * 100.0, TOL_GRAMPO_LIDO,
                                  "inclinado ") for i_a, i_b, _n in inclinados]
        n_cam = q_est + (q_fund if getattr(arm, "grampos_fundacao", False) else 0)
        for p_g, q_g in grampos:
            if q_g != n_cam * sum(p is p_g for p in [p_em_pe] * len(em_pe) + [p_deit] * len(deit) + do_inclinado):
                raise ValueError(f"grampos do lance {la.nivel} diferentes da armação{dica}")
        lado = (phi_l + phi_t) / 2.0
        if la.forma == "circular":
            contorno_est = _poligono_circular(la.b / 2.0 - a, la.n_barras)
        else:
            contorno_est = ((-ex, -ey), (ex, -ey), (ex, ey), (-ex, ey))
        def seguida(v, eixo_x, zg):
            """U.13e3b2c: a coordenada (x dos em pé, y dos deitados) das intermediárias que o grampo segura, na cota
            dele; na rampa do engarrafamento elas andam, e o grampo vai junto (encostado, do lado de dentro). Média das
            duas da mesma fila (simétricas); fora da rampa, a posição de sempre. Devolve também a inclinação dv/dz
            da barra ali: o grampo, perpendicular a ela no plano (v, z), fica a `lado` · √(1 + (dv/dz)²) em v para a
            distância entre os eixos ser `lado` (a barra inclinada encosta, não interpenetra)."""
            vals, incl = [], []
            for x0, y0, fx, eixo in eixos:
                if fx != eixo_x or abs((x0 if eixo_x else y0) - v) > 1e-6:
                    continue
                for (xa, ya, za), (xb, yb, zb) in zip(eixo, eixo[1:]):
                    if za - 1e-12 <= zg <= zb + 1e-12:
                        va, vb = (xa, xb) if eixo_x else (ya, yb)
                        t = 0.0 if zb - za < 1e-12 else (zg - za) / (zb - za)
                        vals.append(va + t * (vb - va))
                        incl.append(0.0 if zb - za < 1e-12 else (vb - va) / (zb - za))
                        break
            if not vals:
                return v, 0.0
            return sum(vals) / len(vals), max(incl, key=abs)

        # D-550 item 3 (Eng. Rodrigo, 23/11/2026): pino do estribo = máx(mínimo da Tabela 9.2; ø da barra de canto),
        # para o gancho de 135° abraçar a barra de canto; com a barra maior que o pino mínimo ela não assenta (dl = 0)
        # e continua tangente aos dois lados
        if la.forma != "circular":
            _ae = ACO_FERRO[la.aco_estribo or dados["aco_estribo"]]
            _canto = max(la.bitola_mm, getattr(la, "bitola_canto_mm", None) or 0.0)
            pino_est = max(pino_minimo(la.estribo_mm, _ae, "estribo") or 0.0, _canto)
        else:
            pino_est = None
        zs_fund = [la.cota_base + a - k * la.s_estribo for k in range(1, q_fund + 1)]
        com_grampo = set(zs) | (set(zs_fund) if getattr(arm, "grampos_fundacao", False) else set())
        for z in sorted(zs_fund) + list(zs):
            if aberto:
                ests = [nova(p_est, pts, aco_t, hid, uso="estribo", papel="estribo", pino=pino_est)
                        for pts in _dois_em_u(ex, ey, z, passo_u, la.estribo_mm, aco_t, pino_est)]
                contatos.add(frozenset(e.id for e in ests))
            else:
                ests = [nova(p_est, tuple((u, v, z) for u, v in contorno_est), aco_t, hid, uso="estribo", fechada=True,
                             papel="estribo", pino=pino_est)]
            if z not in com_grampo:
                continue
            for v in em_pe:                       # por cima do estribo; os deitados por baixo: não se cruzam (D-388)
                zg = z + phi_t + passo_u
                vz, k_v = seguida(v, True, zg)
                xg = vz - _sinal(vz) * lado * math.hypot(1.0, k_v)
                gb = nova(p_em_pe, ((xg, -ey, zg), (xg, ey, zg)), aco_t, hid, uso="estribo", papel="estribo")
                contatos.update(frozenset((gb.id, e.id)) for e in ests)
            for v in deit:
                zg = z - phi_t
                vz, k_v = seguida(v, False, zg)
                yg = vz - _sinal(vz) * lado * math.hypot(1.0, k_v)
                gb = nova(p_deit, ((-ex, yg, zg), (ex, yg, zg)), aco_t, hid, uso="estribo", papel="estribo")
                contatos.update(frozenset((gb.id, e.id)) for e in ests)
            for p_g, (i_a, i_b, n) in zip(do_inclinado, inclinados, strict=True):
                zg = z + n * phi_t + (passo_u if n > 0 else 0.0)
                (qa, ka), (qb, kb) = _na_cota(corpos[i_a], zg), _na_cota(corpos[i_b], zg)
                pa, pb = _reta_do_inclinado(qa, qb, lado * math.hypot(1.0, max(ka, kb)), ex, ey)
                gb = nova(p_g, ((*pa, zg), (*pb, zg)), aco_t, hid, uso="estribo", papel="estribo")
                contatos.update(frozenset((gb.id, e.id)) for e in ests)
        ret = _poligono_circular(la.b / 2.0, la.n_barras) if la.forma == "circular" else \
            ((-la.b / 2.0, -la.h / 2.0), (la.b / 2.0, -la.h / 2.0), (la.b / 2.0, la.h / 2.0), (-la.b / 2.0, la.h / 2.0))
        alto = (max(la.cota_topo, fim + c) if ultimo else la.cota_topo) - la.cota_base
        hosp.append(hp.Prisma(hid, ret, alto, origem=(0.0, 0.0, la.cota_base), cobrimento=c, papel="pilar"))
        if i > 0 and (la.b > lances[i - 1].b + 1e-6 or la.h > lances[i - 1].h + 1e-6):
            # seção que aumenta (U.13e3a): as barras do lance nascem no nível, fora da seção de baixo; o piso do nível
            # (viga ou laje, fora do documento) entra fictício com a seção do lance e FOLGA_FUNDACAO de espessura (D-388)
            hosp.append(hp.Prisma(f"{nome}-piso-{la.nivel}", ret, FOLGA_FUNDACAO,
                                  origem=(0.0, 0.0, la.cota_base - FOLGA_FUNDACAO), cobrimento=c))
    for b_id, i_c, k_c in encostos:          # a emenda encostada é contato de projeto (como o aceite do P.4f)
        contatos.add(frozenset((b_id, longs[i_c][k_c])))
    # fundação fictícia (D-388): o arranque (ou o pé das barras do 1º lance) dentro de concreto
    l0 = lances[0]
    mx, my = l0.b / 2.0 + g + FOLGA_FUNDACAO, l0.h / 2.0 + g + FOLGA_FUNDACAO
    fundo = (emb or 0.0) + FOLGA_FUNDACAO
    hosp.append(hp.Prisma(f"{nome}-fundacao", ((-mx, -my), (mx, -my), (mx, my), (-mx, my)), fundo,
                          origem=(0.0, 0.0, l0.cota_base - fundo), cobrimento=c, papel="fundacao"))
    return barras, hosp, contatos


def _pilar(doc) -> Colocacao:
    from estructo.aplicacoes import pilar_desenho as pdz
    dados = doc.aplicacao.get("dados")
    if dados is None:
        raise ValueError("documento do pilar sem os dados da armação (refaça o desenho)")
    barras, hosp, contatos = barras_pilar(pdz.de_dados(dados))
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="pilar")


def _pilar_lance(doc, pilar: str | None = None) -> Colocacao:
    """Lance isolado do modelo de pilares (`aplicacoes.pilar_detalhe`): a colocação 3D do pilar inteiro fica no
    documento do 1º lance; os outros lances não repetem as barras. O pilar pré-moldado (PRE.13d) tem um documento só, com a peça inteira.
    `pilar`: de que pilar do grupo vêm os consolos (PRE.13f)."""
    da_peca = (doc.aplicacao or {}).get("modelo_3d")
    if da_peca:
        from estructo.colisao import pilar_pre_3d as pp3
        barras, hosp, contatos, pecas, bainhas = pp3.colocar(da_peca, pilar)
        marcas = _objetos_por_marca(doc)
        return Colocacao(barras, hosp, {b.id: tuple(marcas.get(b.marca, ())) if b.elemento == da_peca["nome"] else () for b in barras},
                         contatos, editavel=False, origem="pilar",
                         pecas=pecas, bainhas=bainhas)
    return Colocacao([], editavel=False, origem="pilar")


def _viga_peca(doc) -> Colocacao:
    """PRE.13e: a viga pré-moldada, com a peça inteira."""
    from estructo.colisao import viga_pre_3d as vp3
    d = (doc.aplicacao or {}).get("modelo_3d")
    if not d:
        raise ValueError("documento da viga pré-moldada sem os dados da armação (refaça o detalhe)")
    barras, hosp, contatos = vp3.colocar(d)
    marcas = _objetos_por_marca(doc)
    return Colocacao(barras, hosp, {b.id: tuple(marcas.get(b.marca, ())) for b in barras}, contatos, editavel=False, origem="viga_peca")


def _viga_capa(doc) -> Colocacao:
    """PRE.13n: as barras da capa da viga pré-moldada, colocadas na obra."""
    from estructo.colisao import capa_3d
    d = (doc.aplicacao or {}).get("modelo_3d")
    if not d:
        raise ValueError("desenho da armadura da capa sem os dados para o 3D (refaça o detalhe)")
    barras, hosp, contatos = capa_3d.colocar(d, "capa")
    marcas = _objetos_por_marca(doc)
    return Colocacao(barras, hosp, {b.id: tuple(marcas.get(b.marca, ())) for b in barras}, contatos, editavel=False, origem="viga_capa")


def _consolo(doc) -> Colocacao:
    """PRE.13o: o consolo do edifício, com um trecho do pilar, como na calculadora."""
    from estructo.colisao import consolo_3d
    d = (doc.aplicacao or {}).get("modelo_3d")
    if not d:
        raise ValueError("detalhe do consolo sem os dados para o 3D (refaça o detalhe)")
    barras, hosp, contatos = consolo_3d.colocar(d)
    return Colocacao(barras, hosp, {}, contatos, editavel=False, origem="consolo")      # o desenho não liga os objetos às posições


def _painel_pi(doc) -> Colocacao:
    """PRE.13m: o painel π, com as duas nervuras e as telas."""
    from estructo.colisao import cena as cn_, painel_pi_3d as p3
    d = (doc.aplicacao or {}).get("modelo_3d")
    if not d:
        raise ValueError("desenho do painel π sem a armação para o 3D: painel não verificado ou desenho antigo (refaça o detalhe)")
    barras, hosp, contatos = p3.colocar(d)
    marcas = _objetos_por_marca(doc)
    return Colocacao(barras, hosp, {b.id: tuple(marcas.get(b.marca, ())) for b in barras}, contatos, editavel=False, origem="painel_pi",
                      pecas=[cn_._solido(q.id, "conectores", "ancoragem", cn_.malha_hospedeiro(q), cn_.COR_ACO) for q in p3.cantoneiras(d)],
                      cantoneiras=p3.quinas(d))


# --- W.8 (23/11/2026): viga protendida ----------------------------------------------------------------------------
COR_ACO_NU = (0.55, 0.57, 0.60)   # LP.8: a cordoalha sem a capa, fora da placa (aço nu, mais escuro que o concreto claro)
D_CAPA_MM = 15.0               # envolvente da monocordoalha engraxada (capa de PEAD, `protensao_3d.D_CAPA`)


def barras_protensao(m: dict) -> tuple[list, list, set, list]:
    """(cordoalhas, hospedeiros, contatos, peças) da viga protendida a partir do `modelo_3d` do documento
    (`protensao.cabos.modelo_3d`, cm do detalhe). Sistema 3D (m): X ao longo da viga a partir da face externa do
    primeiro apoio, Y na largura a partir da face lateral esquerda, Z para cima a partir do fundo. As cordoalhas
    (papel «cordoalha»: fora das regras de espaçamento e de concretagem das barras longitudinais, C2 e C4) vão em
    feixe, encostadas: todos os pares são contato esperado. O concreto é o prisma bw × h × L da viga; as ancoragens
    são peças só de vista (caixa da placa, do cabeçote à placa), fora da colisão."""
    from estructo.colisao.cena import Malha, _solido
    import numpy as np
    L, bw, h = m["L"] / 100.0, m["bw"] / 100.0, m["h"] / 100.0
    barras = []
    for k, c in enumerate(m["cordoalhas"], start=1):
        pts = tuple((x / 100.0, z / 100.0, y / 100.0) for x, y, z in c["pontos"])
        # a cordoalha não é dobrada: o traçado já é a curva (pontos a cada 20 cm); pino de 1 mm só para o eixo passar
        # pelos pontos (`barra3d.raio_dobra`, uso «cordoalha»)
        barras.append(b3.Barra3D(f"cordoalha{k}", pts, bitola=12.7, aco="CP190 RB", uso="cordoalha", pino=1.0,
                                 papel="cordoalha", envolvente=D_CAPA_MM, marca=None, elemento="viga"))
    hosp = [hp.Prisma("viga", ((0.0, 0.0), (bw, 0.0), (bw, h), (0.0, h)), L, eixo_u=(0.0, 1.0, 0.0),
                      eixo_v=(0.0, 0.0, 1.0), papel="viga")]
    contatos = {frozenset((a.id, b.id)) for i, a in enumerate(barras) for b in barras[i + 1:]}
    # fretagem atrás das placas (27/11/2026, D-536): grampos U e barras transversais, armadura passiva (CA-50); a
    # transversal encosta por dentro do canto do U (contato declarado, como a barra no canto do estribo)
    fret = m.get("fretagem") or {}
    phi = float(fret.get("phi", 10.0))
    us, ts = [], []
    for k, g in enumerate(fret.get("grampos", ()), start=1):
        pts = tuple((x / 100.0, z / 100.0, y / 100.0) for x, y, z in g["pontos"])
        us.append(b3.Barra3D(f"fretagemU{k}", pts, bitola=phi, aco="50A", marca=None, elemento="viga"))
    for k, t in enumerate(fret.get("transversais", ()), start=1):
        pts = tuple((x / 100.0, z / 100.0, y / 100.0) for x, y, z in t["pontos"])
        ts.append(b3.Barra3D(f"fretagemT{k}", pts, bitola=phi, aco="50A", marca=None, elemento="viga"))
    contatos |= {frozenset((u.id, t.id)) for u in us for t in ts}
    barras += us + ts
    # o bloco realista da ancoragem do VigaCalc, com as cores do app (Eng. Rodrigo, 23/11/2026)
    from estructo.protensao import ancoragem_3d as a3
    pecas = []
    for k, an in enumerate(m["ancoragens"], start=1):
        for mat, v, t in a3.malhas_da_ancoragem(an):
            nome = f"ancoragem{k}"
            malha = Malha(v, t, np.zeros((0, 2), dtype=np.int64))
            pecas.append(_solido(f"{nome}:{mat}:{len(pecas)}", nome, "ancoragem", malha, a3.CORES[mat],
                                 a3.OPACIDADE.get(mat, 1.0)))
    return barras, hosp, contatos, pecas


def barras_cabos_laje(res, nomes: dict | None = None, cobrimento: float = 0.030) -> tuple[list, list, set, list]:
    """LP.8: barras 3D, hospedeiros, contatos e peças só de vista dos cabos das lajes protendidas
    (`lajes.cabos_3d.cabos_3d`, m no mundo). Cada cordoalha é uma `Barra3D` de papel «cordoalha» (fora das regras de
    espaçamento e de concretagem, C2 e C4) com a capa de PEAD como envolvente; as cordoalhas do mesmo cabo vão
    encostadas no feixe (contato esperado). Os cabos de outro feixe e da outra direção NÃO são contato: o cruzamento
    com folga menor que as capas é a interferência da LP.5b, agora vista no espaço. O concreto são os prismas da
    ocorrência do pavimento (lajes, vigas e os lances dos pilares na altura da laje), sem os furos (o hospedeiro é um
    prisma cheio: o cabo que passa num furo aparece no C5), com o `cobrimento` (m) da laje protendida
    (`cabos_3d.cobrimento_dos_cabos`). Peças só de vista: as ancoragens (o bloco do VigaCalc,
    uma malha por material) e a ponta de cada cordoalha ativa para o macaco, aço nu fora do concreto."""
    from estructo.colisao.cena import Malha, _solido
    from estructo.lajes import cabos_3d as c3
    from estructo.protensao import ancoragem_3d as a3
    import numpy as np
    nomes = nomes or {}
    barras = [b3.Barra3D(c.id, c.pontos, bitola=c.bitola, aco="CP190 RB", uso="cordoalha", pino=1.0,
                         papel="cordoalha", envolvente=D_CAPA_MM, marca=None, elemento=c.feixe)
              for c in res.cordoalhas if len(c.pontos) >= 2]
    por_cabo: dict[tuple, list] = {}
    for c, b in zip((c for c in res.cordoalhas if len(c.pontos) >= 2), barras):
        por_cabo.setdefault((c.cabo_id, c.ocorrencia), []).append(b.id)
    contatos = {frozenset((a, b)) for ids in por_cabo.values() for i, a in enumerate(ids) for b in ids[i + 1:]}
    hosp, usados = [], set()
    for p in res.concreto:
        nome = nomes.get(p.elemento_id) or p.tipo
        hid = f"{nome} ({p.tipo.lower()})" if p.tipo != "Laje" else nome
        k = 2
        base = hid
        while hid in usados:                     # nomes repetidos (laje em 2 contornos, lances): numerar
            hid, k = f"{base} #{k}", k + 1
        usados.add(hid)
        try:
            hosp.append(hp.Prisma(hid, tuple(p.contorno), p.z1 - p.z0, origem=(0.0, 0.0, p.z0),
                                  cobrimento=cobrimento, papel={"Pilar": "pilar", "Viga": "viga"}.get(p.tipo, "")))
        except ValueError:                       # contorno degenerado: fica fora do 3D
            continue
    pecas = []
    for mat, (v, t) in c3.malhas_juntas(res.ancoragens).items():
        pecas.append(_solido(f"ancoragens:{mat}", "ancoragens", "ancoragem", Malha(v, t, np.zeros((0, 2), dtype=np.int64)),
                             a3.CORES[mat], a3.OPACIDADE.get(mat, 1.0)))
    pontas = [b3.Barra3D(i, pts, bitola=12.7, aco="CP190 RB", uso="cordoalha", pino=1.0, papel="cordoalha",
                         marca=None) for i, pts in res.pontas]
    for x in cn.solidos(pontas):
        pecas.append(replace(x, tipo="ancoragem", elemento_id="pontas", cor=COR_ACO_NU))
    return barras, hosp, contatos, pecas


def _viga(doc) -> Colocacao:
    """Viga: a protendida mostra as cordoalhas e as ancoragens (W.8); a passiva das vigas de concreto armado ainda não
    tem colocação própria (os ferros ficam no plano do desenho, como antes)."""
    ap = doc.aplicacao or {}
    m = (ap.get("protensao") or {}).get("modelo_3d")
    passiva = ap.get("modelo_3d")
    if passiva and "erro" in passiva:
        raise ValueError(f"armação da viga sem 3D ({passiva['erro']})")
    if not m and not passiva:
        barras = cn.barras_do_documento(doc)
        return Colocacao(barras, [], {b.id: (b.id,) for b in barras})
    barras, hosp, contatos, pecas, grupos = [], [], set(), [], {}
    nos = []
    if passiva:                                   # P.4e3d2 (23/11/2026): a armação da viga no lugar real
        from estructo.colisao import viga_3d
        bp, hosp, contatos = viga_3d.barras(passiva)
        nos = viga_3d.nos(passiva)
        por_marca = _objetos_por_marca(doc)
        grupos = {b.id: tuple(por_marca.get(b.marca, ())) for b in bp}
        barras += bp
    if m:                                         # W.8: cordoalhas e ancoragens (armadura ativa)
        ba, ha, ca, pecas = barras_protensao(m)
        barras += ba
        hosp = hosp or ha
        contatos |= ca
        # as pernas dos U da fretagem se apoiam nas longitudinais da passiva (`protensao.fretagem.geometria`: por
        # dentro delas, encostadas, como a barra no canto do estribo): contato esperado, conferido pelo raio nominal
        # (revisão do 3D da calculadora V-PRO, 06/12/2026: C1 «envolvente» de 12,6 × 14,9 mm entre o U e a N2)
        contatos |= {frozenset((u.id, b.id)) for u in ba if u.id.startswith("fretagem")
                     for b in barras if b.papel == "longitudinal"}
        grupos.update({b.id: () for b in ba})
    origem = "viga protendida" if m else "viga"
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem=origem, pecas=pecas, nos=nos)





LADOS_BASE_TUBULAO = 48


def _poligono_fase(raio: float, m: int, fase: float) -> tuple:
    """Polígono de `m` lados circunscrito ao círculo de `raio`, com o meio do primeiro lado no ângulo `fase` (rad)."""
    rv = raio / math.cos(math.pi / m)
    return tuple((rv * math.cos(fase + math.pi * (2 * j + 1) / m), rv * math.sin(fase + math.pi * (2 * j + 1) / m))
                 for j in range(m))


def barras_estaca(dados: dict) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos da armação da estaca pelo FundaCalc (`fundacoes.estacas.detalhe`, D-254),
    com a geometria do `dxf_armadura.Detalhe` (cm). Referencial: eixo da estaca em z, z = 0 no fundo do bloco.
    - N2 (longitudinais): n barras no raio r_bar, a 1ª em −90° (como a elevação do FundaCalc), de +arranque (40φ no
      bloco) até o fim da armadura (−comp); com cone, de −(comp − cone) convergem até o raio r_ponta em −comp;
    - N1 (estribos circulares): anéis fechados no raio r_est (por fora das barras), do fundo do bloco para baixo a cada
      s (nenhum no trecho embutido no bloco), polígono de LADOS_POR_VAO lados por vão entre barras, com as barras no meio dos lados (como o pilar circular);
    - N5 (no cone): anéis no raio r_est_em(z), o mesmo espaçamento; N4: anel φ8 por dentro das barras na ponta;
    - N3 (enrijecedores em X): duas barras por X no plano das barras extremas, cada uma com as pernas X_PERNA soldadas
      por dentro das barras e a diagonal vencendo X_ALTURA; as duas do X a φ do plano uma da outra (não se cruzam);
      soldas = contato declarado.
    Hospedeiros: o fuste (−L a 0) e o bloco fictício acima do fundo do bloco, para o arranque.
    Tubulão (SE.6d, `dados["tubulao"]`): z = 0 no topo do fuste e o arranque negativo (a gaiola começa no cobrimento); sem bloco. A base alargada entra só
    na vista: a gaiola fica no fuste, que é o hospedeiro até o fundo."""
    d = dados
    cm = 0.01
    n, phi_l, phi_t = int(d["n_barras"]), float(d["phi_l"]), float(d["phi_t"])
    r_bar, r_est, r_ponta = d["r_bar"] * cm, d["r_est"] * cm, d["r_ponta"] * cm
    comp, arr, cone = d["comp"] * cm, d["arranque"] * cm, d["cone"] * cm
    aco, peca = d["aco"], "tubulão" if d.get("tubulao") else "estaca"
    fase = -math.pi / 2.0
    m_lados = max(n, 1) * LADOS_POR_VAO
    angs = [fase + 2.0 * math.pi * i / n for i in range(n)]
    barras, contatos = [], set()
    cont: dict = {}

    def nova(marca, pts, phi, **kw):
        cont[marca] = cont.get(marca, 0) + 1
        b = b3.Barra3D(f"N{marca}#{cont[marca]}", tuple(pts), bitola=phi, aco=aco if phi > 5.0 else "60A",
                       marca=marca, elemento=peca, **kw)
        barras.append(b)
        return b
    longs = []
    # CA3D.7 (D-784): a barra é cortada em esquadro; no cone ela inclina α e o disco da ponta desce r·sen α abaixo do
    # eixo. Com a armadura parando no cobrimento da ponta (cortina, D-780: L − comp = c), a borda mais baixa do disco
    # (raio envolvente, D-150: as nervuras chegam ao corte) entrava r·sen α no cobrimento. A ponta recua ao longo da
    # barra o que falta para a borda ficar a c do fundo (sobe no máximo r·sen α); armadura que para mais acima não se
    # move, e a que chega à ponta (detalhe curto do FundaCalc) segue acusada como está. O 2D não muda (décimos de mm).
    recuo, ln = 0.0, 1.0
    if cone > 0:
        ln = math.hypot(r_bar - r_ponta, cone)
        sen, cos = abs(r_bar - r_ponta) / ln, cone / ln
        folga = d["L"] * cm - comp                     # do fim da armadura ao fundo da estaca
        c_ponta = d["cobrimento"] * cm
        if folga >= c_ponta - 1e-9:
            sobe = c_ponta + b3.diametro_envolvente(phi_l) / 2000.0 * sen - folga
            recuo = max(0.0, sobe) / cos
    for a in angs:
        c, sn = math.cos(a), math.sin(a)
        pts = [(r_bar * c, r_bar * sn, arr), (r_bar * c, r_bar * sn, -(comp - cone))]
        if cone > 0:
            f = 1.0 - recuo / ln
            r_tip = r_bar - (r_bar - r_ponta) * f
            pts.append((r_tip * c, r_tip * sn, -(comp - cone) - cone * f))
        longs.append(nova(2, pts, phi_l, uso="longitudinal", papel="longitudinal"))

    def anel(marca, r, z, phi):
        return nova(marca, [(x, y, z) for x, y in _poligono_fase(r, m_lados, fase)], phi, uso="estribo",
                    fechada=True, papel="estribo")
    for z in d["z_est"] if d.get("z_est") else [k * d["s"] for k in range(int(d["n_estribos"]))]:      # sem `z_est`: detalhe de antes da SE.6d
        anel(1, r_est, -z * cm, phi_t)
    # no cone as barras inclinam (tg α = (r_bar − r_ponta)/cone): o anel encosta nelas na perpendicular, a
    # (r_est − r_bar)/cos α do eixo na horizontal (o FundaCalc mede na horizontal; diferença de décimos de mm)
    cos_a = math.cos(math.atan2(r_bar - r_ponta, cone)) if cone > 0 else 1.0
    for zc in d["z_cone"]:
        t = min(max((zc * cm - (comp - cone)) / cone, 0.0), 1.0) if cone else 0.0
        anel(5, r_bar - (r_bar - r_ponta) * t + (r_est - r_bar) / cos_a, -zc * cm, phi_t)
    if cone > 0:
        phi_a = float(d["phi_anel"])
        anel(4, r_ponta - phi_l / 2000.0 - phi_a / 2000.0, -comp + 0.006, phi_a)
    # enrijecedores: no plano das barras extremas em x (como a elevação), por dentro delas
    xs = sorted(range(n), key=lambda i: math.cos(angs[i]))
    ia, ib = xs[0], xs[-1]
    ua = (math.cos(angs[ia]), math.sin(angs[ia]))
    ub = (math.cos(angs[ib]), math.sin(angs[ib]))
    rx = r_bar - phi_l / 1000.0                           # eixo a φl do eixo da barra, encostado por dentro
    h, pe = d["x_altura"] * cm / 2.0, d["x_perna"] * cm
    # normal ao plano do X (horizontal, perpendicular à corda entre as duas barras)
    cx, cy = ub[0] - ua[0], ub[1] - ua[1]
    nn = math.hypot(cx, cy) or 1.0
    nx, ny = -cy / nn, cx / nn
    for yx in d["y_x"]:
        zm = arr - yx * cm
        for sinal, (u0, u1) in ((1.0, (ua, ub)), (-1.0, (ub, ua))):
            off = sinal * phi_l / 2000.0
            p0 = (rx * u0[0] + off * nx, rx * u0[1] + off * ny)
            p1 = (rx * u1[0] + off * nx, rx * u1[1] + off * ny)
            x = nova(3, [(p0[0], p0[1], zm + h + pe), (p0[0], p0[1], zm + h), (p1[0], p1[1], zm - h),
                         (p1[0], p1[1], zm - h - pe)], phi_l, uso="longitudinal", papel="longitudinal")
            for lb in (longs[ia], longs[ib]):
                contatos.add(frozenset((x.id, lb.id)))
        # as duas barras do X se cruzam no meio, a φ uma da outra: encostadas (amarradas/soldadas)
        contatos.add(frozenset((barras[-1].id, barras[-2].id)))
    raio = d["d"] * cm / 2.0
    hosp = [hp.Prisma("fuste" if d.get("tubulao") else "estaca", _poligono_fase(raio, m_lados, fase), d["L"] * cm, origem=(0.0, 0.0, -d["L"] * cm),
                      cobrimento=d["cobrimento"] * cm, papel="fundacao")]
    if d.get("tubulao"):
        base = _base_do_tubulao(d["tubulao"], d["cobrimento"] * cm)
        return barras, hosp + ([base] if base is not None else []), contatos
    m = raio + FOLGA_FUNDACAO
    hosp.append(hp.Prisma("bloco", ((-m, -m), (m, -m), (m, m), (-m, m)), arr + FOLGA_FUNDACAO,
                          origem=(0.0, 0.0, 0.0), cobrimento=d["cobrimento"] * cm, papel="fundacao"))
    return barras, hosp, contatos


def _base_do_tubulao(t: dict, cobrimento: float):
    """SE.6d: a base alargada (m), do fundo do tubulão até o fuste, como `MalhaDeVista`; None no tubulão sem alargamento."""
    if t["base"] <= t["fuste"] + 1e-9:
        return None
    n, fundo, rf, rb = LADOS_BASE_TUBULAO, -t["comprimento"], t["fuste"] / 2.0, t["base"] / 2.0
    aneis = [(rb, fundo)] + ([(rb, fundo + t["rodape"])] if t["rodape"] > 1e-9 else []) + [(rf, fundo + t["altura_base"])]
    vert = [(r * math.cos(2.0 * math.pi * k / n), r * math.sin(2.0 * math.pi * k / n), z) for r, z in aneis for k in range(n)]
    ultimo = (len(aneis) - 1) * n
    tris = [(0, k + 1, k) for k in range(1, n - 1)] + [(ultimo, ultimo + k, ultimo + k + 1) for k in range(1, n - 1)]
    arestas = []
    for a in range(len(vert)):
        b = a - a % n + (a + 1) % n
        arestas.append((a, b))
        if a < ultimo:
            tris += [(a, b, b + n), (a, b + n, a + n)]
    return hp.MalhaDeVista("base", tuple(vert), tuple(tris), tuple(arestas), cobrimento=cobrimento, papel="fundacao")


def _estaca(doc) -> Colocacao:
    dados = (doc.aplicacao or {}).get("dados")
    if dados is None or (doc.aplicacao["tipo"] == "tubulao" and not dados.get("tubulao")):
        raise ValueError("documento da estaca sem a geometria da armação (refaça o detalhe)")
    barras, hosp, contatos = barras_estaca(dados)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="tubulão" if dados.get("tubulao") else "estaca")


def _no_plano(d: str, u: float, t: float, z: float) -> tuple:
    """Ponto 3D de uma barra que corre na direção `d`: u ao longo, t transversal."""
    return (u, t, z) if d == "x" else (t, u, z)


def _hospedeiros_nervuras(l: dict, caixa: tuple) -> list:
    """Concreto da laje nervurada ou treliçada (P.4e3d2d): a capa (até a metade das vigas), cada nervura como prisma
    de seção trapezoidal (a largura de baixo e a de cima da fôrma) ao longo do alinhamento e as faixas maciças entre
    as vigas e os enchimentos. Os enchimentos (EPS, cubetas) não são concreto."""
    x0, y0, x1, y1 = caixa
    h, hf, c = l["h"], l["capa"], l["cobrimento"]
    hosp = [hp.Prisma(f"{l['nome']}-capa", ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), hf, origem=(0.0, 0.0, -hf),
                      cobrimento=c, papel="laje")]
    bases = {(round(v["coord"], 6), round(v["a"], 6)): v.get("base", 0.0) for v in l.get("vigotas") or ()}
    hb = float(l.get("altura_base_vigota", ALTURA_BASE_VIGOTA))
    c_fab = float(l.get("cobrimento_vigota", COBRIMENTO_VIGOTA))      # concreto de fábrica (D-553 item 1)
    for k, r in enumerate(l.get("nervuras") or ()):
        bi, bs = r["inf"] / 2.0, r["sup"] / 2.0
        sec = ((-bi, -h), (bi, -h), (bs, -hf), (-bs, -hf))
        base = bases.get((round(r["coord"], 6), round(r["a"], 6)), 0.0)
        if base > 0 and hb > 0:
            # treliçada: a base pré-moldada da vigota (sapata base × hb, Eng. Rodrigo: 13 × 3 cm) embaixo e a nervura
            # moldada no local por cima dela, com o trapézio da fôrma a partir do topo da base
            bm = bi + (bs - bi) * hb / (h - hf)
            sec = ((-bm, -h + hb), (bm, -h + hb), (bs, -hf), (-bs, -hf))
            meia = base / 2.0
            sb = ((-meia, -h), (meia, -h), (meia, -h + hb), (-meia, -h + hb))
            if r["d"] == "x":
                hosp.append(hp.Prisma(f"{l['nome']}-vigota-{k + 1}", sb, r["b"] - r["a"],
                                      origem=(r["a"], r["coord"], 0.0), eixo_u=(0.0, 1.0, 0.0),
                                      eixo_v=(0.0, 0.0, 1.0), cobrimento=c_fab, papel=oc.PRE_MOLDADO))
            else:
                hosp.append(hp.Prisma(f"{l['nome']}-vigota-{k + 1}", sb, r["b"] - r["a"],
                                      origem=(r["coord"], r["a"], 0.0), eixo_u=(-1.0, 0.0, 0.0),
                                      eixo_v=(0.0, 0.0, 1.0), cobrimento=c_fab, papel=oc.PRE_MOLDADO))
        if r["d"] == "x":
            hosp.append(hp.Prisma(f"{l['nome']}-nervura-{k + 1}", sec, r["b"] - r["a"], origem=(r["a"], r["coord"], 0.0),
                                  eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0), cobrimento=c, papel="laje"))
        else:                                          # (−1, 0, 0) × (0, 0, 1) = (0, 1, 0): ao longo de y
            hosp.append(hp.Prisma(f"{l['nome']}-nervura-{k + 1}", sec, r["b"] - r["a"], origem=(r["coord"], r["a"], 0.0),
                                  eixo_u=(-1.0, 0.0, 0.0), eixo_v=(0.0, 0.0, 1.0), cobrimento=c, papel="laje"))
    for k, r in enumerate(l.get("transversais") or ()):      # CT.4: nervura transversal do bloco com calha
        m = r["largura"] / 2.0
        (xa, ya), (xb, yb) = ((r["a"], r["coord"] - m), (r["b"], r["coord"] + m)) if r["d"] == "x" else (
            (r["coord"] - m, r["a"]), (r["coord"] + m, r["b"]))
        hosp.append(hp.Prisma(f"{l['nome']}-transversal-{k + 1}", ((xa, ya), (xb, ya), (xb, yb), (xa, yb)),
                              h - hf - r["base"], origem=(0.0, 0.0, -h + r["base"]), cobrimento=c, papel="laje"))
    for k, (a0, b0, a1, b1) in enumerate(l.get("macicas") or ()):
        hosp.append(hp.Prisma(f"{l['nome']}-macica-{k + 1}", ((a0, b0), (a1, b0), (a1, b1), (a0, b1)), h - hf,
                              origem=(0.0, 0.0, -h), cobrimento=c, papel="laje"))
    return hosp + _enchimentos(l)


def _enchimentos(l: dict) -> list:
    """Os enchimentos entre as nervuras (D-553), como hospedeiros de papel «enchimento» (`ocorrencias.ENCHIMENTO`):
    não são concreto, mas encostam nas faces das nervuras e da capa. Uma direção (treliçada): o prisma trapezoidal
    entre duas nervuras vizinhas (e entre a da ponta e a face da viga), ao longo do vão de face a face. Duas
    (nervurada): uma caixa por cubeta, entre as nervuras das duas direções, na largura de baixo (a maior abertura)."""
    v = l.get("vigas") or {}
    faces = {"x": (l["x0"] + v.get("x0", 0.0) / 2.0, l["x1"] - v.get("x1", 0.0) / 2.0),
             "y": (l["y0"] + v.get("y0", 0.0) / 2.0, l["y1"] - v.get("y1", 0.0) / 2.0)}
    h, hf = l["h"], l["capa"]
    linhas = l.get("nervuras") or ()
    por_d = {d: sorted({(round(r["coord"], 6), r["inf"], r["sup"]) for r in linhas if r["d"] == d}) for d in "xy"}
    ma = l.get("macicas") or ()
    lim = {"x": (max([faces["x"][0]] + [r[2] for r in ma if r[0] <= faces["x"][0] + 1e-6 and r[2] - r[0] < r[3] - r[1]]),
                 min([faces["x"][1]] + [r[0] for r in ma if r[2] >= faces["x"][1] - 1e-6 and r[2] - r[0] < r[3] - r[1]])),
           "y": (max([faces["y"][0]] + [r[3] for r in ma if r[1] <= faces["y"][0] + 1e-6 and r[3] - r[1] < r[2] - r[0]]),
                 min([faces["y"][1]] + [r[1] for r in ma if r[3] >= faces["y"][1] - 1e-6 and r[3] - r[1] < r[2] - r[0]]))}
    saida = []
    nome = l["nome"]
    if por_d["x"] and por_d["y"]:                       # nervurada nas duas direções: uma caixa por cubeta
        # a pegada da cubeta é a de cima; embaixo o vazio é maior quando a nervura alarga para cima (a caixa cobre o
        # vazio de baixo, para encostar nas faces inclinadas das nervuras)
        ex = max([0.0] + [(r[2] - r[1]) / 2.0 for r in por_d["y"]])
        ey = max([0.0] + [(r[2] - r[1]) / 2.0 for r in por_d["x"]])
        for k, (x0, y0, x1, y1) in enumerate(l.get("cubetas") or ()):
            x0, y0, x1, y1 = x0 - ex, y0 - ey, x1 + ex, y1 + ey
            saida.append(hp.Prisma(f"{nome}-enchimento-{k + 1}", ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), h - hf,
                                   origem=(0.0, 0.0, -h), cobrimento=0.0, papel=ENCH))
        return saida
    for d in "xy":
        rs = por_d[d]
        if not rs:
            continue
        outra = "y" if d == "x" else "x"
        # nervurada unidirecional (D-2552): o enchimento para na faixa maciça das pontas das nervuras
        ua, ub = lim[d] if l.get("tipo") == "nervurada" else faces[d]
        ta, tb = lim[outra]
        # as bordas: da face da viga (ou da faixa maciça) à nervura da ponta, com a face da viga reta
        cortes = [(ta, 0.0, 0.0)] + rs + [(tb, 0.0, 0.0)]
        for k, ((t0, i0, s0), (t1, i1, s1)) in enumerate(zip(cortes, cortes[1:])):
            sec = ((t0 + i0 / 2.0, -h), (t1 - i1 / 2.0, -h), (t1 - s1 / 2.0, -hf), (t0 + s0 / 2.0, -hf))
            if sec[1][0] - sec[0][0] < 1e-6 or sec[2][0] - sec[3][0] < 1e-6:
                continue
            # CT.4: cortado nas nervuras transversais dos blocos com calha
            cortado = [ua] + [t for r in l.get("transversais") or () if ua < r["coord"] < ub
                              for t in (r["coord"] - r["largura"] / 2.0, r["coord"] + r["largura"] / 2.0)] + [ub]
            cortado.sort()
            for j, (va, vb) in enumerate(zip(cortado[::2], cortado[1::2])):
                if vb - va < 1e-6:
                    continue
                nome_k = f"{nome}-enchimento-{k + 1}" + (f".{j + 1}" if len(cortado) > 2 else "")
                if d == "x":
                    saida.append(hp.Prisma(nome_k, sec, vb - va, origem=(va, 0.0, 0.0), eixo_u=(0.0, 1.0, 0.0),
                                           eixo_v=(0.0, 0.0, 1.0), cobrimento=0.0, papel=ENCH))
                else:
                    saida.append(hp.Prisma(nome_k, tuple((-q[0], q[1]) for q in sec), vb - va, origem=(0.0, va, 0.0),
                                           eixo_u=(-1.0, 0.0, 0.0), eixo_v=(0.0, 0.0, 1.0), cobrimento=0.0,
                                           papel=ENCH))
    return saida


def barras_vigotas(l: dict) -> tuple[list, set]:
    """Vigotas treliçadas no 3D (P.4e3d2d; hipóteses na D-553). Por vigota, do início ao fim dela (Ltot = LapE + Liv +
    LapD, apoios de b/2 nas vigas, D-447):
    - banzos inferiores (2 fios ø_i) a ±LARGURA_BANZOS/2 do eixo da vigota, eixo a c_fab + ø_i/2 do fundo, dentro da
      base pré-moldada (cobrimento de fábrica, critério `lajes_trelicada_cobrimento_vigota`, Eng. Rodrigo, 24/11/2026,
      D-553 item 1; o dimensionamento continua com o cobrimento da laje);
    - banzo superior (ø_s) no eixo, topo a H do fundo dos inferiores (H = altura nominal da treliça, NBR 14862: de fora
      a fora dos banzos);
    - diagonais (ø_d) em zigue-zague nos dois planos inclinados, nós a cada PASSO_DIAGONAL/2 alternando embaixo e em
      cima, soldadas nos banzos (contato declarado);
    - adicional: n barras ø entre os banzos inferiores, na altura deles, igualmente espaçadas; reta de Ltot de fora a
      fora com as dobras de 10ø para cima nas pontas (DE e DD da prancha 016, `TipoVigota.prolongamento`)."""
    from estructo.lajes import trelicada as tl
    barras, contatos = [], set()
    h = l["h"]
    c = float(l.get("cobrimento_vigota", COBRIMENTO_VIGOTA))
    cont: dict = {}
    for v in l.get("vigotas") or ():
        tr = tl.trelica_do_nome(v["trelica"])
        d, t0, ua, ub = v["d"], v["coord"], v["a"], v["b"]
        fi, fs, fd = tr.phi_inferior / 1000.0, tr.phi_superior / 1000.0, tr.phi_diagonal / 1000.0
        z_i = -h + c + fi / 2.0
        z_s = (z_i - fi / 2.0) + tr.altura - fs / 2.0
        meia = tl.LARGURA_BANZOS / 2.0
        cont[v["tipo"]] = cont.get(v["tipo"], 0) + 1
        pre = f"{v['tipo']}.{cont[v['tipo']]}"
        el = l["nome"]

        def nova(sufixo, pts, phi, aco="60A"):
            b = b3.Barra3D(f"{pre}.{sufixo}#1", tuple(pts), bitola=phi, aco=aco, elemento=el, uso="longitudinal",
                           papel="longitudinal")
            barras.append(b)
            return b.id
        bi = [nova(f"BI{j + 1}", [_no_plano(d, ua, t0 + s * meia, z_i), _no_plano(d, ub, t0 + s * meia, z_i)],
                   tr.phi_inferior) for j, s in enumerate((-1, 1))]
        bs = nova("BS", [_no_plano(d, ua, t0, z_s), _no_plano(d, ub, t0, z_s)], tr.phi_superior)
        passo = tl.PASSO_DIAGONAL / 2.0
        nos = int(math.floor((ub - ua) / passo + 1e-9))
        # nós soldados: embaixo, por dentro do banzo inferior, encostado ((ø_i + ø_d)/2 entre eixos); em cima, as duas
        # diagonais lado a lado (ø_d entre eixos) por baixo do banzo superior, encostadas nele
        t_bx = meia - (fi + fd) / 2.0
        dz_c = math.sqrt(max(((fs + fd) / 2.0) ** 2 - (fd / 2.0) ** 2, 0.0))
        dis = []
        for j, s in enumerate((-1, 1)):
            pts = [_no_plano(d, ua + k * passo, t0 + s * (t_bx if k % 2 == 0 else fd / 2.0),
                             z_i if k % 2 == 0 else z_s - dz_c) for k in range(nos + 1)]
            dis.append(nova(f"D{j + 1}", pts, tr.phi_diagonal))
            contatos |= {frozenset((dis[-1], bi[j])), frozenset((dis[-1], bs))}
        contatos.add(frozenset(dis))
        n, phi_a = int(v["adicional"][0]), float(v["adicional"][1])
        if n:
            fa = phi_a / 1000.0
            sobe = v["prolongamento"] / 100.0 - fa
            za = -h + c + fa / 2.0
            for j in range(n):
                t = t0 - meia + 2 * meia * (j + 1) / (n + 1)
                pts = [_no_plano(d, ua + fa / 2.0, t, za + sobe), _no_plano(d, ua + fa / 2.0, t, za),
                       _no_plano(d, ub - fa / 2.0, t, za), _no_plano(d, ub - fa / 2.0, t, za + sobe)]
                nova(f"AD{j + 1}", pts, phi_a, aco="50A" if phi_a > 5.0 else "60A")
    return barras, contatos


def _direcao(b) -> str:
    """A direção em planta (x ou y) do trecho reto da barra de laje."""
    xs, ys = [p[0] for p in b.pontos], [p[1] for p in b.pontos]
    return "x" if max(xs) - min(xs) >= max(ys) - min(ys) else "y"


def barras_tela(l: dict, vigotas: list, negativos: list = ()) -> tuple[list, set]:
    """Tela soldada da capa no 3D (P.4e3d2d; D-553): fios de ø a s nas duas direções (catálogo Q, `TELAS_Q`), de face
    a face das vigas, o primeiro a s/2 da face. Treliçada (D-961, 28/11/2026): a camada de baixo (transversal às
    vigotas) apoiada nos banzos superiores e a outra por cima dela; os negativos paralelos às vigotas deitam nos fios
    de baixo, entre os de cima (`_negativos_na_tela`), e os que cruzam as vigotas ficam nos banzos, ao lado dos fios
    de baixo: a camada de cima passa por cima do mais alto dos dois. Nervurada (armadura de mesa): logo abaixo da
    camada de baixo dos negativos, encostada nela (d da tela ≥ hf/2 do dimensionamento da mesa: a favor da
    segurança); sem negativos, no meio da capa. Fios soldados entre si, sobre os banzos e encostados nos negativos:
    contato declarado."""
    from estructo.lajes.nervurada import TELAS_Q
    if l["tela"] not in TELAS_Q:
        return [], set()
    phi_mm, s_cm, _a = TELAS_Q[l["tela"]]
    phi, s = phi_mm / 1000.0, s_cm / 100.0
    v = l.get("vigas") or {}
    fx = (l["x0"] + v.get("x0", 0.0) / 2.0, l["x1"] - v.get("x1", 0.0) / 2.0)
    fy = (l["y0"] + v.get("y0", 0.0) / 2.0, l["y1"] - v.get("y1", 0.0) / 2.0)
    vig = l.get("vigotas") or ()
    d_vig = vig[0]["d"] if vig else "x"
    baixo = "y" if d_vig == "x" else "x"                # os fios de baixo cruzam as vigotas
    # treliçada (D-961): a camada de baixo nos banzos superiores; a de cima encostada nela ou, onde um negativo que
    # cruza as vigotas (no banzo, ao lado dos fios de baixo) é mais grosso que o fio, por cima dele
    sobre = [b for b in negativos if _direcao(b) == baixo] if vig else []
    z1 = None
    if vig:
        z_bs = max(b.pontos[0][2] + b.bitola / 2000.0 for b in vigotas if ".BS#" in b.id)
        z0 = z_bs + phi / 2.0
        z1 = max([z0 + phi] + [max(p[2] for p in b.pontos) + b.bitola / 2000.0 + phi / 2.0 for b in sobre])
    elif negativos:
        fundo = min(max(p[2] for p in b.pontos) - b.bitola / 2000.0 for b in negativos)
        z0 = fundo - phi - phi / 2.0
    else:
        z0 = -l["capa"] / 2.0 - phi / 2.0
    barras, ids = [], {"baixo": [], "cima": []}
    for camada, d, z in (("baixo", baixo, z0), ("cima", "y" if baixo == "x" else "x", z0 + phi if z1 is None else z1)):
        ua, ub = fx if d == "x" else fy
        ta, tb = fy if d == "x" else fx
        n = max(int(math.floor((tb - ta) / s + 1e-9)), 1)
        for k in range(n):
            t = ta + s / 2.0 + k * s
            bid = f"TELA-{l['nome']}-{d}#{k + 1}"
            barras.append(b3.Barra3D(bid, (_no_plano(d, ua, t, z), _no_plano(d, ub, t, z)), bitola=phi_mm, aco="60A",
                                     elemento=l["nome"], uso="longitudinal", papel="longitudinal"))
            ids[camada].append(bid)
    contatos = {frozenset((a, b)) for a in ids["baixo"] for b in ids["cima"]}
    if vig:
        bss = [b.id for b in vigotas if ".BS#" in b.id]
        contatos |= {frozenset((a, b)) for a in ids["baixo"] for b in bss}
        contatos |= {frozenset((a, b.id)) for a in ids["cima"] for b in sobre}
    else:
        contatos |= {frozenset((a, b.id)) for a in ids["cima"] for b in negativos}
    return barras, contatos


def _negativos_na_tela(negs: list, tela: list, d_vig: str, cruzam=()) -> tuple[list, set]:
    """Treliçada (D-961, 28/11/2026): os negativos paralelos às vigotas deitam nos fios de baixo da tela (os que
    cruzam as vigotas, apoiados nos banzos superiores), no nível dos fios de cima, que correm paralelos a eles: eixo a
    ø_tela + ø/2 acima do topo dos banzos. Onde um negativo cairia sobre um fio de cima, ele se desloca de lado até
    encostar no fio ((ø + ø_tela)/2 entre eixos), como na obra, amarrado ao lado dele. Devolve os negativos
    recolocados e os contatos (fios de baixo e fio de cima encostado). `cruzam` (CT.4): os negativos das nervuras
    transversais, também nos banzos e mais grossos que o fio, amarrados aos que os cruzam (encosto declarado, D-2543)."""
    baixo = [b for b in tela if _direcao(b) != d_vig]
    cima = [b for b in tela if _direcao(b) == d_vig]
    if not baixo:
        return negs, set()
    k = 1 if d_vig == "x" else 0                        # a coordenada transversal dos negativos
    topo_baixo = max(b.pontos[0][2] + b.bitola / 2000.0 for b in baixo)
    fios = [(b.pontos[0][k], b.bitola / 1000.0, b.id) for b in cima]
    saida, contatos = [], set()
    for b in negs:
        if _direcao(b) != d_vig:
            saida.append(b)
            continue
        phi = b.bitola / 1000.0
        dz = topo_baixo + phi / 2.0 - min(p[2] for p in b.pontos[1:-1] or b.pontos)
        t = b.pontos[0][k]
        dt = 0.0
        for tf, pf, fid in fios:
            folga = (phi + pf) / 2.0
            if abs(t - tf) < folga - 1e-9:
                dt = (tf + folga if t >= tf else tf - folga) - t
                contatos.add(frozenset((b.id, fid)))
                break
        pts = tuple((p[0], p[1] + dt, p[2] + dz) if k == 1 else (p[0] + dt, p[1], p[2] + dz) for p in b.pontos)
        saida.append(replace(b, pontos=pts))
        contatos |= {frozenset((b.id, f.id)) for f in [*baixo, *cruzam]}
    return saida, contatos


def _na_nervura(f, laje, d, phi, c) -> list:
    """Deslocamentos (transversal, vertical; m) das barras de uma posição: uma só na laje maciça e na treliçada; na
    nervurada, as `grupos` barras de cada nervura (D-500 item 3, 18.3.2.2): lado a lado, centradas, com a folga
    ah = máx(2 cm; ø; 1,2·dmáx) entre elas, se cabem na largura de baixo da nervura com o cobrimento dos dois lados;
    senão uma sobre a outra, com av = máx(2 cm; ø; 0,5·dmáx)."""
    n = int(getattr(f, "grupos", 1) or 1) if getattr(f, "por_nervura", False) else 1
    if n <= 1:
        return [(0.0, 0.0)]
    from estructo.lajes import nervurada as nv
    if laje.get("transversais"):                    # CT.4: as da nervura transversal do bloco, sempre lado a lado (D-2543)
        ah = max(0.02, phi, 1.2 * nv.DMAX_BRITA)
        return [((j - (n - 1) / 2.0) * (phi + ah), 0.0) for j in range(n)]
    larg = min((r["inf"] for r in laje.get("nervuras") or () if r["d"] == d), default=0.0)
    if nv.cabem_lado_a_lado(n, phi * 1000.0, larg, c):
        ah = max(0.02, phi, 1.2 * nv.DMAX_BRITA)
        return [((j - (n - 1) / 2.0) * (phi + ah), 0.0) for j in range(n)]
    av = max(0.02, phi, 0.5 * nv.DMAX_BRITA)
    return [(0.0, j * (phi + av)) for j in range(n)]


def _posicoes_laje(o, f, d, app) -> list:
    """Posições (coordenada transversal, m) das barras de uma faixa de laje, como em `barras_laje`."""
    ini, fim, s, n = f.faixa[0], f.faixa[1], float(f.faixa[2]), max(int(f.faixa[3]), 1)
    eixo = 1 if d == "x" else 0
    dist = (app.get("distribuicao_3d") or {}).get(o.id)
    if dist is not None:
        t0, t1 = float(dist[0][eixo]), float(dist[1][eixo])
        return [t0 + (t1 - t0) * j / (n - 1) for j in range(n)] if n > 1 else [(t0 + t1) / 2.0]
    lo, hi = sorted((float(ini[eixo]), float(fim[eixo])))
    return [(lo + hi) / 2.0 + (j - (n - 1) / 2.0) * s for j in range(n)]


def _defasar_na_viga_comum(itens, app, fora, positiva) -> tuple[dict, list]:
    """Positivas de duas lajes contínuas que param depois da ancoragem dentro da viga comum (D-552, opção do Eng.
    Rodrigo em 24/11/2026): onde as pontas das duas se sobrepõem no mesmo alinhamento, a barra da segunda laje
    (na ordem dos ferros) desvia de lado até encostar na da primeira, (øa + øb)/2 entre eixos (camadas defasadas).
    Devolve as posições deslocadas por ferro e os pares que se encostam ((ferro, índice), (ferro, índice))."""
    if not positiva:
        return {}, []
    linhas = []                                         # (ferro, d, laje, z, intervalo ao longo, phi, posições)
    for o, f, a, b, d, laje, _p in itens:
        phi = float(f.bitola) / 1000.0
        extra = 0.0 if d == laje["direcao_principal"] else fora.get(laje["id"], 0.0) / 1000.0
        z = -laje["h"] + laje["cobrimento"] + extra + phi / 2.0
        k = 0 if d == "x" else 1
        linhas.append([o, d, laje["id"], z, tuple(sorted((a[k], b[k]))), phi, _posicoes_laje(o, f, d, app)])
    deslocadas, encostos = {}, []
    for i, la in enumerate(linhas):
        for lb in linhas[i + 1:]:
            if la[1] != lb[1] or la[2] == lb[2] or abs(la[3] - lb[3]) > (la[5] + lb[5]) / 2.0:
                continue
            if min(la[4][1], lb[4][1]) - max(la[4][0], lb[4][0]) <= 1e-9:      # as pontas não se sobrepõem
                continue
            dmin = (la[5] + lb[5]) / 2.0
            for jb, tb in enumerate(lb[6]):
                for ja, ta in enumerate(la[6]):
                    if abs(tb - ta) < dmin - 1e-9:
                        lb[6][jb] = ta + (dmin if tb >= ta else -dmin)
                        encostos.append(((la[0].id, ja), (lb[0].id, jb)))
                        break
            deslocadas[lb[0].id] = lb[6]
    return deslocadas, encostos


def _vigas_da_recortada(l: dict) -> list:
    """D-2914: as vigas de apoio da laje recortada, uma por trecho do contorno, na altura delas."""
    saida = []
    for i, (xa, ya, xb, yb, b, h) in enumerate(l.get("trechos_vigas") or ()):
        L = math.dist((xa, ya), (xb, yb))
        if h <= l["h"] + 1e-9 or L < 1e-6:
            continue
        ux, uy = (xb - xa) / L * b / 2, (yb - ya) / L * b / 2
        ret = ((xa - ux + uy, ya - uy - ux), (xb + ux + uy, yb + uy - ux), (xb + ux - uy, yb + uy + ux), (xa - ux - uy, ya - uy + ux))
        saida.append(hp.Prisma(f"{l['nome']}-viga-{i + 1}", ret, h, origem=(0.0, 0.0, -h), cobrimento=l["cobrimento"], papel="viga"))
    return saida


def _reta_inclinada(f, a, b, dist) -> list | None:
    """TK.4f (D-3658): as pontas de cada barra da faixa, na normal da que está desenhada de `a` a `b`; None: paralela a x ou a y."""
    c = math.dist(a, b)
    n = -(b[1] - a[1]) / c, (b[0] - a[0]) / c
    if min(map(abs, n)) * c < 1e-4:
        return None
    s, qtd = float(f.faixa[2]), max(int(f.faixa[3]), 1)
    t = [(q[0] - a[0]) * n[0] + (q[1] - a[1]) * n[1] for q in dist or f.faixa[:2]]
    if dist is None:                                    # centradas entre as faces da faixa, como as outras
        t = [sum(t) / 2.0 + k * (qtd - 1) * s / 2.0 for k in (-1, 1)]
    onde = [t[0] + (t[1] - t[0]) * j / (qtd - 1) for j in range(qtd)] if qtd > 1 else [sum(t) / 2.0]
    return [[(p[0] + v * n[0], p[1] + v * n[1]) for p in (a, b)] for v in onde]


def barras_laje(doc) -> tuple[list, list, set, dict]:
    """Barras 3D, hospedeiros, contatos e grupos da planta de armação de lajes maciças (`aplicacoes.laje_desenho`,
    positiva ou negativa), pelos ferros do documento (o que o editor mostra). Hipóteses da D-552:
    - topo de todas as lajes em z = 0 (o nível da planta), x e y do modelo;
    - positiva: a camada da direção principal (menor vão) embaixo, eixo a c + ø/2 do fundo, a outra apoiada nela
      (c + ø_principal + ø/2), como o d1/d2 do dimensionamento; dobras para cima;
    - negativa: a direção principal por cima, eixo a c + ø/2 do topo, a outra logo abaixo; dobras para baixo;
    - a barra representativa (trecho reto = o maior trecho do ferro na planta, dobras rebatidas) se repete nas n
      posições da faixa, a s uma da outra, centradas entre as faces da faixa desenhada;
    - lajes nervuradas e treliçadas ficam de fora (fatia seguinte).
    Hospedeiros: cada laje do eixo das vigas até a face de fora delas (largura da viga/2 além do eixo), na espessura."""
    app = doc.aplicacao or {}
    lajes = [l for l in app.get("lajes_3d") or () if l.get("tipo") == "maciça" or l.get("capa")]
    if app.get("face") == "cisalhamento":              # D-2615
        raise ValueError("a planta de cisalhamento não tem 3D: ela traz só os estribos das nervuras e das faixas maciças")
    if not lajes and app.get("formato"):
        # tabela ou detalhe genérico (tela, fabricação, enchimento): os ferros estão nas plantas de armação
        raise ValueError("este detalhe não tem planta de armação: a tela e os ferros aparecem no 3D da armadura "
                         "positiva ou negativa das lajes")
    if not lajes:
        raise ValueError("planta de lajes sem a geometria para o 3D (refaça o desenho)")
    positiva = app.get("face") != "superior"
    tol = 1e-6
    recortadas = [l for l in lajes if l.get("contorno")]

    def da_laje(m):
        for l in sorted(lajes, key=lambda l: bool(l.get("contorno"))) if recortadas else lajes:
            if l["x0"] - tol <= m[0] <= l["x1"] + tol and l["y0"] - tol <= m[1] <= l["y1"] + tol:
                return l
        return None
    def no_vao(q, l):
        v = l.get("vigas") or {}
        return (l["x0"] + v.get("x0", 0.0) / 2.0 < q[0] < l["x1"] - v.get("x1", 0.0) / 2.0
                and l["y0"] + v.get("y0", 0.0) / 2.0 < q[1] < l["y1"] - v.get("y1", 0.0) / 2.0)
    from estructo.colisao.armadura_tekla import das_faixas
    do_tekla = das_faixas(doc)                           # TK.4f
    era = do_tekla["era"]
    itens = []
    for o in doc.objetos:
        f = o.ferro
        if o.id in do_tekla["feitas"]:                   # as barras delas são as de lá
            continue
        if f is None or not getattr(f, "faixa", None) or len(f.pontos) < 2 or getattr(f, "so_relacao", False):
            continue
        pts = [tuple(map(float, p[:2])) for p in f.pontos]
        k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
        a, b = pts[k], pts[k + 1]
        d = "x" if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else "y"
        dona = (app.get("papeis") or {}).get(o.id)       # D-2914: a caixa da recortada cobre também as vizinhas
        laje = next((l for l in recortadas if dona and l["id"] == dona[0]), None) if recortadas else None
        if o.id in do_tekla["lajes"]:                    # a encurtada lá continua na laje dela
            laje = next((l for l in lajes if l["nome"] == do_tekla["lajes"][o.id]), laje)
        laje = laje or da_laje(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        if laje is None:
            continue
        pernas = (sum(math.dist(pts[i], pts[i + 1]) for i in range(k)),
                  sum(math.dist(pts[i], pts[i + 1]) for i in range(k + 1, len(pts) - 1)))
        if era.get(o.id):                                # o lugar das camadas é o de antes; a bitola de agora entra no fim
            f = replace(f, bitola=era[o.id])
        itens.append((o, f, a, b, d, laje, pernas))
    # bitola da camada de fora de cada laje (a da direção principal), para apoiar a outra nela
    fora: dict = {}
    for _o, f, _a, _b, d, laje, _p in itens:
        if d == laje["direcao_principal"]:
            fora[laje["id"]] = max(fora.get(laje["id"], 0.0), float(f.bitola))
    dist_3d = app.get("distribuicao_3d") or {}
    deslocadas, encostos = _defasar_na_viga_comum([q for q in itens if q[0].id not in do_tekla["ferros"] or min(abs(q[2][k] - q[3][k]) for k in (0, 1)) < 1e-4],
                                                  app, fora, positiva)
    barras, cont, primeira, segunda = [], {}, set(), set()
    inclinados = {o.id: _reta_inclinada(o.ferro, a, b, dist_3d.get(o.id)) for o, _f, a, b, *_q in itens if o.id in do_tekla["ferros"]}
    grupos: dict = {}
    ids_por_ferro: dict = {}
    for o, f, a, b, d, laje, pernas in itens:
        phi = float(f.bitola) / 1000.0
        h, c = laje["h"], laje["cobrimento"]
        de_fora = d == laje["direcao_principal"]
        extra = 0.0 if de_fora else fora.get(laje["id"], 0.0) / 1000.0
        z = (-h + c + extra + phi / 2.0) if positiva else (-c - extra - phi / 2.0)
        if positiva and laje.get("transversais") and getattr(f, "por_nervura", False):
            z = -h + laje["transversais"][0]["base"] + c + phi / 2.0       # CT.4: a nervura fica sobre a aba do bloco
        sobe = 1.0 if positiva else -1.0
        ini, fim, s, n = f.faixa[0], f.faixa[1], float(f.faixa[2]), max(int(f.faixa[3]), 1)
        eixo = 1 if d == "x" else 0                     # coordenada que muda de uma barra para a outra
        dist = (app.get("distribuicao_3d") or {}).get(o.id)
        if dist is not None:                            # a 1ª e a última barra da faixa (armação da laje)
            t0, t1 = float(dist[0][eixo]), float(dist[1][eixo])
            posicoes = [t0 + (t1 - t0) * j / (n - 1) for j in range(n)] if n > 1 else [(t0 + t1) / 2.0]
        else:                                           # ferro editado: centradas entre as faces da faixa desenhada
            lo, hi = sorted((float(ini[eixo]), float(fim[eixo])))
            posicoes = [(lo + hi) / 2.0 + (j - (n - 1) / 2.0) * s for j in range(n)]
        # a dobra (medida de fora a fora, h − 2c) no eixo: perna − ø, limitada ao cobrimento da outra face
        topo_perna = -c - phi / 2.0
        posicoes = deslocadas.get(o.id, posicoes)
        pontas = (app.get("barras_3d") or {}).get(o.id) if dist is not None else None
        if pontas is not None and len(pontas) != len(posicoes):
            pontas = None                               # a quantidade mudou no editor
        reta_ab = a, b
        for j, t in enumerate(posicoes):
            if pontas is not None:                      # D-2914: a barra j com as pontas dela
                k_ = 1 - eixo
                (u0, u1) = pontas[j][1:3] if reta_ab[0][k_] <= reta_ab[1][k_] else pontas[j][2:0:-1]
                a, b = [list(q) for q in reta_ab]
                a[k_], b[k_] = u0, u1

            def em(p):
                q = list(p)
                q[eixo] = t
                return q
            for g, (dt, dz) in enumerate(_na_nervura(f, laje, d, phi, c)):
                zb = z + dz
                pa, pb = em(a), em(b)
                pa[eixo] += dt
                pb[eixo] += dt
                if inclinados.get(o.id):
                    pa, pb = (list(q) for q in inclinados[o.id][j])
                # a cota do detalhe é de fora a fora: com dobra, o eixo da perna fica ø/2 para dentro da ponta
                ao_longo = 1 - eixo
                sentido = 1.0 if pb[ao_longo] >= pa[ao_longo] else -1.0
                dentro = [0.0, 0.0]
                dentro[ao_longo] = sentido * phi / 2.0
                if inclinados.get(o.id):
                    dentro = [(q - p) / math.dist(pa, pb) * phi / 2.0 for p, q in zip(pa, pb)]
                if pernas[0] > 1e-6:
                    pa = [p + v for p, v in zip(pa, dentro)]
                if pernas[1] > 1e-6:
                    pb = [p - v for p, v in zip(pb, dentro)]
                pts3 = [(pa[0], pa[1], zb), (pb[0], pb[1], zb)]

                def ponta(perna, q):
                    zp = zb + sobe * (perna - phi)
                    # positiva: a dobra fica na laje (no máximo até o cobrimento de cima); a negativa desce na viga e,
                    # no vão (fora das vigas), para no cobrimento de baixo da laje
                    if positiva:
                        return min(zp, topo_perna)
                    return max(zp, -h + c + phi / 2.0) if no_vao(q, laje) else zp
                if pernas[0] > 1e-6:
                    pts3.insert(0, (pa[0], pa[1], ponta(pernas[0], pa)))
                if pernas[1] > 1e-6:
                    pts3.append((pb[0], pb[1], ponta(pernas[1], pb)))
                cont[f.marca] = cont.get(f.marca, 0) + 1
                bid = f"N{f.marca}#{cont[f.marca]}"
                barras.append(b3.Barra3D(bid, tuple(pts3), bitola=float(f.bitola), aco=f.aco or "50A",
                                         marca=f.marca, elemento=laje["nome"], uso="longitudinal",
                                         papel="longitudinal"))
                (primeira if de_fora else segunda).add(f"N{f.marca}")
                grupos[bid] = (o.id,)
                if g == 0:
                    ids_por_ferro.setdefault(o.id, []).append([])
                ids_por_ferro[o.id][-1].append(bid)
    contatos = contatos_de_malha(barras, primeira, segunda)
    for (oa, ja), (ob, jb) in encostos:                # as duas positivas lado a lado na viga comum: encosto
        ia, ib = ids_por_ferro.get(oa, []), ids_por_ferro.get(ob, [])
        if ja < len(ia) and jb < len(ib):
            contatos |= {frozenset(q) for q in zip(ia[ja], ib[jb])}     # cada barra da posição com a da vizinha
    hosp = []
    for l in lajes:
        v = l.get("vigas") or {}
        x0, x1 = l["x0"] - v.get("x0", 0.0) / 2.0, l["x1"] + v.get("x1", 0.0) / 2.0
        y0, y1 = l["y0"] - v.get("y0", 0.0) / 2.0, l["y1"] + v.get("y1", 0.0) / 2.0
        if l.get("contorno"):                          # D-2914: a recortada, no contorno dela
            hosp.append(hp.Prisma(l["nome"], tuple(map(tuple, l["contorno"])), l["h"], origem=(0.0, 0.0, -l["h"]),
                                  cobrimento=l["cobrimento"], papel="laje"))
            hosp += _vigas_da_recortada(l)
            continue
        if l.get("capa"):                              # nervurada e treliçada: a capa, as nervuras e as faixas maciças
            hosp += _hospedeiros_nervuras(l, (x0, y0, x1, y1))
        else:
            hosp.append(hp.Prisma(l["nome"], ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), l["h"],
                                  origem=(0.0, 0.0, -l["h"]), cobrimento=l["cobrimento"], papel="laje"))
        # as vigas de apoio (onde a dobra do negativo de borda desce), na altura delas, ao longo do lado
        for lado, hv in (l.get("alturas_vigas") or {}).items():
            bv = v.get(lado, 0.0)
            if bv <= 0 or hv <= l["h"] + 1e-9:
                continue
            if lado in ("x0", "x1"):
                xc = l[lado]
                ret = ((xc - bv / 2, y0), (xc + bv / 2, y0), (xc + bv / 2, y1), (xc - bv / 2, y1))
            else:
                yc = l[lado]
                ret = ((x0, yc - bv / 2), (x1, yc - bv / 2), (x1, yc + bv / 2), (x0, yc + bv / 2))
            hosp.append(hp.Prisma(f"{l['nome']}-viga-{lado}", ret, hv, origem=(0.0, 0.0, -hv),
                                  cobrimento=l["cobrimento"], papel="viga"))
    for l in lajes:                                    # treliçada: as vigotas nas duas plantas; a tela na negativa
        vb, vc = barras_vigotas(l)
        barras += vb
        contatos |= vc
        if positiva:
            continue
        negs = [b for b in barras if b.elemento == l["nome"] and b.id.startswith("N")]
        if vb and negs:
            # treliçada (Eng. Rodrigo, 24/11/2026, D-553 item 10): os negativos na altura do topo dos banzos
            # superiores (os que cruzam as vigotas apoiados neles); com tela, os paralelos às vigotas sobem para os
            # fios de baixo dela (D-961, `_negativos_na_tela`)
            bss = [b for b in vb if ".BS#" in b.id]
            topo = max(b.pontos[0][2] + b.bitola / 2000.0 for b in bss)
            d_vig = l["vigotas"][0]["d"]
            novas = {}
            for b in negs:
                alvo = topo + b.bitola / 2000.0
                atual = min(p[2] for p in b.pontos[1:-1] or b.pontos)
                dz = alvo - atual
                novas[b.id] = replace(b, pontos=tuple((p[0], p[1], p[2] + dz) for p in b.pontos))
            barras = [novas.get(b.id, b) for b in barras]
            negs = list(novas.values())
            contatos |= {frozenset((b.id, a.id)) for b in negs if _direcao(b) != d_vig for a in bss}
        tb, tc = barras_tela(l, vb, negs) if l.get("tela") else ([], set())
        if vb and negs and tb:
            d_vig = l["vigotas"][0]["d"]
            cruzam = [b for b in negs if _direcao(b) != d_vig] if l.get("transversais") else ()
            novos, cn = _negativos_na_tela(negs, tb, d_vig, cruzam)
            trocar = {b.id: b for b in novos}
            barras = [trocar.get(b.id, b) for b in barras]
            tc |= cn
        barras += tb
        contatos |= tc
    # cobrimento aceito (Eng. Rodrigo, 24/11/2026: sempre há revestimento por cima da laje; D-553 itens 10 e 11)
    por_nome = {l["nome"]: l for l in lajes}
    bitolas = {o.id: float(o.ferro.bitola) for o, *_q in itens if era.get(o.id)}
    for i, b in enumerate(barras):
        l = por_nome.get(b.elemento)
        chave = "cobrimento_aceito_tela" if b.id.startswith("TELA") else "cobrimento_aceito"
        aceito = float(l[chave]) if l is not None and l.get(chave) is not None else b.cobrimento_aceito
        # o espaço livre mínimo (C2) não vale entre as armaduras da laje (Eng. Rodrigo, 24/11/2026, D-553 item 11)
        agora = bitolas.get(grupos.get(b.id, ("",))[0], b.bitola)
        barras[i] = replace(b, cobrimento_aceito=aceito, sem_c2=True, bitola=agora)
    return barras, hosp, contatos, grupos


def _laje(doc) -> Colocacao:
    barras, hosp, contatos, grupos = barras_laje(doc)
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="laje")

# --- escada lisa (P.4e3d2e, fatia 5a; hipóteses na D-554) -----------------------------------------------------------
def _normal_da_linha(pts, s: float) -> tuple:
    """A normal para cima (ns, nz) do trecho da polilinha (s, z) `pts` que contém s."""
    for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
        if s0 - 1e-9 <= s <= s1 + 1e-9 and s1 - s0 > 1e-12:
            ln = math.hypot(s1 - s0, z1 - z0)
            return (-(z1 - z0) / ln, (s1 - s0) / ln)
    return (0.0, 1.0)


def _ao_longo(pts, k: int) -> list:
    """k pontos (s, z) igualmente espaçados ao longo da polilinha, o 1º e o último a meio passo das pontas."""
    comp = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    total = sum(comp)
    saida = []
    for i in range(k):
        alvo, acum = (i + 0.5) * total / k, 0.0
        for (a, b), ln in zip(zip(pts, pts[1:]), comp):
            if acum + ln >= alvo - 1e-12 and ln > 0:
                f = (alvo - acum) / ln
                saida.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
                break
            acum += ln
    return saida


def barras_escada(escada, arm, apoios=()) -> tuple[list, list, set]:
    """Escada lisa no 3D (P.4e3d2e; hipóteses na D-554), no sistema do corte A-A: x = s (projeção a partir do pé),
    y na largura (0 a b), z do perfil (0 no piso do pé). Pela armação da rotina de escadas (D-541):
    - barras longitudinais (principal, chegada, negativa, reforço): a polilinha (s, z) do eixo de cada peça, repetida
      nas q posições da peça, de c + ø/2 a b − c − ø/2 na largura, igualmente espaçadas; as pernas das pontas de
      famílias diferentes caem no mesmo s na rotina, então cada família fica ao lado da anterior (principal, depois
      as outras na ordem das marcas), ao lado ((ø + ø_anterior)/2 + 1 mm; a última barra, pelo outro lado);
    - distribuição: barras na largura (de fora a fora b − 2c, ganchos de hkd), apoiadas na principal (centro a
      (ø1 + ød)/2 do eixo dela, na normal), ganchos para cima; k posições ao longo da linha da distribuição
      (`rotina["linha_distribuicao"]`), a meio passo das pontas; as do topo dos patamares ficam para a fatia seguinte
      (D-554 item 3);
    - concreto: o perfil do lance (`escadas.perfil_da_lisa`) e os apoios do corte (vigas e lajes) na largura b."""
    from estructo.modelo import escadas as es
    b, c = float(arm.largura), float(arm.cobrimento)
    barras, contatos = [], set()
    baixo, cima = [], []
    pecas = {p.familia: p for p in arm.pecas}
    de_baixo = [p for p in arm.pecas if p.familia in ("inferior", "chegada") and p.pontos]
    longas = [p for p in arm.pecas if p.familia != "distribuicao" and p.pontos]
    base = pecas.get("inferior") if pecas.get("inferior") in longas else (longas[0] if longas else None)
    # D-554 item 2: as pernas das pontas de famílias diferentes caem no mesmo s na rotina (xa, xb); no 3D cada
    # família fica ao lado da anterior na largura, encostada ((ø + ø_anterior)/2), a última barra pelo outro lado
    desvio, ant, acum = {}, None, 0.0
    for p in ([base] if base else []) + [q for q in longas if q is not base]:
        phi = float(p.bitola) / 1000.0
        acum += 0.0 if ant is None else (phi + ant) / 2.0 + FOLGA_FAMILIAS_ESCADA
        desvio[p.marca], ant = acum, phi
    phi_max = max((float(q.bitola) / 1000.0 for q in longas), default=0.0)
    ids_por_marca: dict = {}
    for p in longas:
        phi = float(p.bitola) / 1000.0
        n = max(int(p.quantidade), 1)
        y0, y1 = c + phi_max / 2.0, b - c - phi_max / 2.0
        ys = [(y0 + y1) / 2.0] if n == 1 else [y0 + (y1 - y0) * j / (n - 1) for j in range(n)]
        o = desvio.get(p.marca, 0.0)
        if o > 0:
            ys = [y + o for y in ys[:-1]] + [ys[-1] - o] if n > 1 else [ys[0] + o]
        for j, y in enumerate(ys, start=1):
            bid = f"N{p.marca}#{j}"
            barras.append(b3.Barra3D(bid, tuple((s_, y, z) for s_, z in p.pontos), bitola=float(p.bitola),
                                     aco="50A", marca=p.marca, elemento=arm.nome, uso="longitudinal",
                                     papel="longitudinal", cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True))
            (baixo if p in de_baixo else cima).append(bid)
            ids_por_marca.setdefault(p.marca, []).append(bid)
    # famílias vizinhas na largura encostadas, posição a posição: contato
    marcas = list(desvio)
    for m0, m1 in zip(marcas, marcas[1:]):
        for i0, i1 in zip(ids_por_marca.get(m0, []), ids_por_marca.get(m1, [])):
            contatos.add(frozenset((i0, i1)))
    pd_ = pecas.get("distribuicao")
    linha = (arm.rotina or {}).get("linha_distribuicao")
    p1 = pecas.get("inferior")
    if pd_ is not None and linha and p1 is not None:
        fd, f1 = float(pd_.bitola) / 1000.0, float(p1.bitola) / 1000.0
        perna = max(float(pd_.gancho_cm) / 100.0 - fd, 0.0)
        r = (f1 + fd) / 2.0 + 1e-6      # encostada (+ 0,001 mm: os pontos da rotina vêm arredondados a 1 µm)
        k = max(_n_pontos_linha(linha, float(pd_.espacamento)), 1)
        for j, (s_, z) in enumerate(_ao_longo(list(linha), k), start=1):
            ns, nz = _normal_da_linha(list(linha), s_)
            sc, zc = s_ + ns * r, z + nz * r
            ya, yb = c + fd / 2.0, b - c - fd / 2.0
            pts = ((sc + ns * perna, ya, zc + nz * perna), (sc, ya, zc), (sc, yb, zc),
                   (sc + ns * perna, yb, zc + nz * perna))
            bid = f"N{pd_.marca}#{j}"
            barras.append(b3.Barra3D(bid, pts, bitola=float(pd_.bitola), aco="50A" if pd_.bitola > 5 else "60A",
                                     marca=pd_.marca, elemento=arm.nome, uso="longitudinal", papel="longitudinal",
                                     cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True))
            # apoiada na de baixo; a negativa do pé corre na linha da de baixo no ℓb (rotina, D-541): também encosta
            contatos |= {frozenset((bid, x)) for x in baixo + cima}
    # o lance e os apoios numa peça só, como no corte do detalhe (`escada_apoios.contorno_unido`, pedido de 23/11/2026)
    from estructo.aplicacoes import escada_apoios as eap
    perfil = es.perfil_da_lisa(escada)
    pecas_c = eap.contorno_unido(apoios, perfil) if apoios else [perfil]
    hosp = [hp.Prisma(arm.nome if k == 0 else f"{arm.nome}-{k + 1}", tuple(pol), b, origem=(0.0, b, 0.0),
                      eixo_u=(1.0, 0.0, 0.0), eixo_v=(0.0, 0.0, 1.0), cobrimento=c, papel="laje")
            for k, pol in enumerate(pecas_c)]
    return barras, hosp, contatos


# --- escada plissada (P.4e3d2e2; hipóteses na D-554) ----------------------------------------------------------------
def _ys_familias(familias, b: float, c: float) -> dict:
    """D-554 item 8: na plissada as linhas das famílias (pontas, estribos de espelho e de piso) coincidem no corte; no
    3D cada família fica ao lado da anterior na largura ((ø + ø_anterior)/2 + 1 mm), o conjunto centrado em cada
    posição, e as posições de fora a fora com a família mais de fora a c + ø/2 das faces. `familias` = [(marca, ø em
    m, quantidade)] na ordem; devolve {marca: [y]}."""
    desvio, ant, acum = {}, None, 0.0
    for marca, phi, _q in familias:
        acum += 0.0 if ant is None else (phi + ant) / 2.0 + FOLGA_FAMILIAS_ESCADA
        desvio[marca], ant = acum, phi
    meio = (min(desvio.values()) + max(desvio.values())) / 2.0 if desvio else 0.0
    desvio = {k: v - meio for k, v in desvio.items()}
    phi_max = max((f[1] for f in familias), default=0.0)
    a0, a1 = c + phi_max / 2.0 - min(desvio.values(), default=0.0), b - c - phi_max / 2.0 - max(desvio.values(),
                                                                                                default=0.0)
    saida = {}
    for marca, _phi, q in familias:
        n = max(int(q), 1)
        ys = [(a0 + a1) / 2.0] if n == 1 else [a0 + (a1 - a0) * j / (n - 1) for j in range(n)]
        saida[marca] = [y + desvio[marca] for y in ys]
    return saida


def barras_plissada(arm) -> tuple[list, list, set]:
    """Escada plissada no 3D (P.4e3d2e2; hipóteses na D-554), no sistema do corte A-A (x = s, y na largura, z do
    perfil), pela geometria da rotina de escadas (`escada_plissada.armar`, D-542, `arm.geo`):
    - pontas (2 de baixo, 2 de cima) e estribos (um por espelho e por piso) no corte, repetidos na largura; cada
      família ao lado da anterior (`_ys_familias`, D-554 item 8); os estribos fechados no plano do corte;
    - transversais das dobras (3 por quadrado, sem o canto excluído) e dos patamares: barras na largura, de c + ø/2 a
      b − c − ø/2, encostadas por dentro (centro a (ø_long + ø_t)/2 das linhas do corte);
    - concreto: o contorno da rotina (`geo["conc"]`, o lance com os apoios), na largura b."""
    g = arm.geo
    b, c = float(arm.largura), float(arm.cobrimento)
    pecas = list(arm.pecas)
    pI = [p for p in pecas if p.familia == "ponta inferior"]
    pS = [p for p in pecas if p.familia == "ponta superior"]
    por_marca = {p.marca: p for p in pecas}
    formas = []                                   # (marca, pontos (s, z), fechada)
    formas += [(p.marca, tuple(map(tuple, pts)), False) for p, pts in zip(pI, g["pI"])]
    formas += [(mk, tuple(map(tuple, r)), True) for r, mk in zip(g["er"], g["er_marca"])]
    formas += [(g["et_marca"], tuple(map(tuple, r)), True) for r in g["et"]]
    formas += [(p.marca, tuple(map(tuple, pts)), False) for p, pts in zip(pS, g["pS"])]
    ordem = list(dict.fromkeys(mk for mk, _f, _fe in formas))
    familias = [(mk, float(por_marca[mk].bitola) / 1000.0,
                 por_marca[mk].quantidade // max(por_marca[mk].grupos, 1)) for mk in ordem]
    ys = _ys_familias(familias, b, c)
    # D-554 item 9: as transversais das dobras ficam nos cantos (rotina), então as dobras das pontas e dos estribos
    # abraçam a transversal (pino = ø da transversal, como o estribo abraça a barra de canto na viga, D-550)
    tr = next((p for p in pecas if p.familia == "transversal"), None)
    pino = float(tr.bitola) if tr is not None else None
    barras, contatos, cont = [], set(), {}
    longas = []
    por_posicao: dict = {}
    for mk, pts, fechada in formas:
        p = por_marca[mk]
        for j, y in enumerate(ys[mk]):
            cont[mk] = cont.get(mk, 0) + 1
            bid = f"N{mk}#{cont[mk]}"
            kw = dict(uso="estribo", fechada=True, papel="estribo") if fechada else dict(uso="longitudinal",
                                                                                          papel="longitudinal")
            barras.append(b3.Barra3D(bid, tuple((s_, y, z) for s_, z in pts), bitola=float(p.bitola), aco="50A",
                                     marca=mk, elemento=arm.nome, cobrimento_aceito=COBRIMENTO_ACEITO_LAJE,
                                     sem_c2=True, pino=pino, **kw))
            longas.append(bid)
            por_posicao.setdefault((mk, j), []).append(bid)
    # famílias vizinhas na largura encostadas, posição a posição
    for m0, m1 in zip(ordem, ordem[1:]):
        for j in range(len(ys[m0])):
            contatos |= {frozenset((i0, i1)) for i0 in por_posicao.get((m0, j), ())
                         for i1 in por_posicao.get((m1, j), ())}
    phi_l = max((f[1] for f in familias), default=0.0)

    def transversal(p, s_, z, k):
        ft = float(p.bitola) / 1000.0
        bid = f"N{p.marca}#{k}"
        barras.append(b3.Barra3D(bid, ((s_, c + ft / 2.0, z), (s_, b - c - ft / 2.0, z)), bitola=float(p.bitola),
                                 aco="50A" if p.bitola > 5 else "60A", marca=p.marca, elemento=arm.nome,
                                 uso="longitudinal", papel="longitudinal", cobrimento_aceito=COBRIMENTO_ACEITO_LAJE,
                                 sem_c2=True))
        contatos.update(frozenset((bid, x)) for x in longas)

    if tr is not None:
        r = (phi_l + float(tr.bitola) / 1000.0) / 2.0 + 1e-6
        k = 0
        for (x1, z1), (x2, z2), ex, _lado in g["sq"]:
            cantos = [(x1 + r, z1 + r), (x1 + r, z2 - r), (x2 - r, z2 - r), (x2 - r, z1 + r)]
            for j, (s_, z) in enumerate(cantos):
                if j != ex:
                    k += 1
                    transversal(tr, s_, z, k)
    tp = next((p for p in pecas if p.familia == "transversal patamar"), None)
    if tp is not None:
        phi_a = max((float(p.bitola) / 1000.0 for p in pI + pS), default=phi_l)
        r = (phi_a + float(tp.bitola) / 1000.0) / 2.0 + 1e-6
        for k, ((s_, z), lado) in enumerate(g["dots"], start=1):
            transversal(tp, s_, z + lado * r, k)
    hosp = [hp.Prisma(arm.nome, tuple(map(tuple, g["conc"])), b, origem=(0.0, b, 0.0), eixo_u=(1.0, 0.0, 0.0),
                      eixo_v=(0.0, 0.0, 1.0), cobrimento=c, papel="laje")]
    return barras, hosp, contatos


# --- escadas com viga inclinada: espinha de peixe e balanço (P.4e3d2e2; hipóteses na D-554) -------------------------
def _area2_pol(pol) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pol, pol[1:] + pol[:1]))


def _recorte_s(pol, s0: float, s1: float) -> list:
    """Sutherland–Hodgman do polígono (s, z) na faixa s0 ≤ s ≤ s1."""
    def corta(pts, dentro, x):
        saida = []
        for k in range(len(pts)):
            a, b = pts[k - 1], pts[k]
            if dentro(b):
                if not dentro(a):
                    saida.append((x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])))
                saida.append(b)
            elif dentro(a):
                saida.append((x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])))
        return saida
    pts = corta(list(pol), lambda q: q[0] >= s0 - 1e-12, s0)
    return corta(pts, lambda q: q[0] <= s1 + 1e-12, s1) if pts else []


def _fatias_convexas(pol) -> list:
    """O polígono (s, z) em fatias verticais entre os s dos vértices: cada fatia é um trapézio (convexo) quando a
    seção vertical do polígono é um intervalo só, como no contorno da viga inclinada com os patamares. O cobrimento só
    desconta a face encostada num vizinho convexo (`hospedeiro.faces`)."""
    xs = sorted({round(q[0], 9) for q in pol})
    partes = []
    for s0, s1 in zip(xs, xs[1:]):
        f = []
        for q in _recorte_s(pol, s0, s1):
            if not f or math.dist(q, f[-1]) > 1e-9:
                f.append(q)
        if len(f) > 1 and math.dist(f[0], f[-1]) <= 1e-9:
            f.pop()
        if len(f) >= 3 and abs(_area2_pol(f)) > 1e-10:
            partes.append(f if _area2_pol(f) > 0 else f[::-1])
    return partes


def _no_poligono(p, pol, tol: float = 1e-6) -> bool:
    """Ponto (s, z) dentro do polígono ou a até `tol` da borda."""
    dentro = False
    for a, b in zip(pol, pol[1:] + pol[:1]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        ln2 = dx * dx + dz * dz
        f = 0.0 if ln2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / ln2))
        if math.dist(p, (a[0] + f * dx, a[1] + f * dz)) <= tol:
            return True
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * dx / dz:
            dentro = not dentro
    return dentro


def _prismas_yz(nome, polis, y0: float, y1: float, c: float, papel: str = "laje") -> list:
    """Cada polígono (s, z) em fatias convexas, extrudado de y0 a y1 (os sólidos podem se sobrepor)."""
    return [hp.Prisma(nome, tuple(parte), y1 - y0, origem=(0.0, y1, 0.0), eixo_u=(1.0, 0.0, 0.0),
                      eixo_v=(0.0, 0.0, 1.0), cobrimento=c, papel=papel)
            for pol in polis for parte in _fatias_convexas(pol)]


def _sem_ponta_curta(linha, bitola: float) -> list:
    """K.9d7: a barra lateral que passa poucos milímetros da mudança de direção não tem lugar para a dobra (e a vista inteira era recusada):
    sem o vértice, ela vai reta até a ponta."""
    pts = [q for k, q in enumerate(linha) if k == 0 or math.dist(q, linha[k - 1]) > 1e-9]
    r = b3.raio_dobra(b3.Barra3D("", ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), bitola))

    def curta(a, b, c) -> bool:
        """A ponta a–b, antes do vértice b, é menor que o recuo da dobra."""
        d1, d2 = math.atan2(b[1] - a[1], b[0] - a[0]), math.atan2(c[1] - b[1], c[0] - b[0])
        return math.dist(a, b) < r * math.tan(abs(math.remainder(d2 - d1, math.tau)) / 2.0)
    if len(pts) > 2 and curta(*pts[:3]):
        del pts[1]
    if len(pts) > 2 and curta(*pts[:-4:-1]):
        del pts[-2]
    return pts


def barras_escada_viga(arm, apoios) -> tuple[list, list, set]:
    """Espinha de peixe e balanço no 3D (P.4e3d2e2; hipóteses na D-554), x = s, y na largura (0 no eixo da linha de
    subida, + à esquerda, como `escadas.faixa_da_viga`), z do corte A-A, pela armação de `escada_viga.armar` (D-543):
    - viga inclinada: as barras da lisa com h = h_v (principal, negativa, chegada, reforço, porta-estribos) no corte,
      repetidas na largura da viga, cada família ao lado da anterior (`_ys_familias`); estribos fechados no plano
      perpendicular ao eixo, por fora das barras (eixo a c − ø_t/2 das faces: as barras da rotina estão a c + ø/2,
      D-554 item 10), a cada (ℓ − 2c)/(q − 1) no comprimento inclinado ℓ a partir de c, com a dobra abraçando a barra
      de canto (pino = ø dela, D-550);
    - degraus: a negativa (forma de `degrau negativa`, no plano da largura) em q posições em cada degrau, de c + ø/2 a
      p − c − ø/2 no piso; a distribuição reta, embaixo e encostada nela, de c a p − c, em k posições na largura;
    - concreto: a viga (o contorno do corte A-A com os apoios e, na espinha, os degraus) na largura da viga; os
      apoios e os degraus no resto da largura."""
    from estructo.aplicacoes import escada_apoios as eap
    from estructo.aplicacoes import escada_viga_desenho as evd
    g = arm.geo
    c, b = float(arm.cobrimento), float(arm.largura)
    yv0, yv1 = g["faixa"]
    bv, hv = g["bv"], g["hv"]
    s_k, e, n, km = g["s_k"], g["e"], g["n"], g["km"]
    placa = float(arm.espessura)
    P = {p.familia: p for p in arm.pecas}
    barras, contatos = [], set()
    pernas_est: list = []                              # pernas dos estribos da viga: (ø, y, (s, z) base, (s, z) topo)
    # viga: as famílias da lisa na largura da viga
    longas = [p for p in arm.pecas if p.familia.startswith("viga") and p.familia != "viga pele"]
    familias = [(p.marca, float(p.bitola) / 1000.0, p.quantidade) for p in longas]
    pl = P.get("viga pele")
    fp = float(pl.bitola) / 1000.0 if pl is not None else 0.0
    # D-575: com barras laterais (pele e torção) encostadas no estribo, as famílias da viga entram uma vaga
    c_fam = c + fp + FOLGA_FAMILIAS_ESCADA if pl is not None else c
    ys = _ys_familias(familias, bv, c_fam)
    # as barras a mais de uma família (D-575: a principal calculada passa das 2 da rotina) ficam entre os cantos de
    # todas as famílias, igualmente espaçadas
    if any(q > 2 for _m, _f, q in familias) and len(familias) > 1:
        esq = max(ys[m][0] for m, _f, _q in familias)
        dir_ = min(ys[m][-1] for m, _f, _q in familias)
        for m, _f, q in familias:
            if q > 2:
                ys[m] = [ys[m][0]] + [esq + (dir_ - esq) * i / (q - 1) for i in range(1, q - 1)] + [ys[m][-1]]
    por_posicao: dict = {}
    for p in longas:
        pts_v = [q for k, q in enumerate(p.pontos) if k == 0 or math.dist(q, p.pontos[k - 1]) > 1e-9]
        for j, y in enumerate(ys[p.marca], start=1):
            bid = f"N{p.marca}#{j}"
            barras.append(b3.Barra3D(bid, tuple((s_, yv0 + y, z) for s_, z in pts_v), bitola=float(p.bitola),
                                     aco="50A" if p.bitola > 5 else "60A", marca=p.marca, elemento=arm.nome,
                                     uso="longitudinal", papel="longitudinal", cobrimento_aceito=COBRIMENTO_ACEITO_LAJE,
                                     sem_c2=True))
            por_posicao.setdefault((p.marca, j), []).append(bid)
    # famílias vizinhas encostadas (a vaga ao lado, (ø + ø_ant)/2 + folga): em contato
    marcas = [p.marca for p in longas]
    phis = {p.marca: float(p.bitola) / 1000.0 for p in longas}
    for m0, m1 in zip(marcas, marcas[1:]):
        lim = (phis[m0] + phis[m1]) / 2.0 + FOLGA_FAMILIAS_ESCADA + 1e-6
        for j0, y0 in enumerate(ys[m0], start=1):
            for j1, y1 in enumerate(ys[m1], start=1):
                if abs(y0 - y1) <= lim:
                    contatos |= {frozenset((a, b_)) for a in por_posicao.get((m0, j0), ())
                                 for b_ in por_posicao.get((m1, j1), ())}
    # pele e torção nas faces laterais (D-575): retas na linha de `geo["pele"]`, encostadas por dentro dos estribos
    if pl is not None:
        j = 0
        for y in (yv0 + c + fp / 2.0, yv1 - c - fp / 2.0):
            for linha in g["pele"]["linhas"]:
                j += 1
                bid = f"N{pl.marca}#{j}"
                barras.append(b3.Barra3D(bid, tuple((s_, y, z) for s_, z in _sem_ponta_curta(linha, float(pl.bitola))), bitola=float(pl.bitola),
                                         aco="50A", marca=pl.marca, elemento=arm.nome, uso="longitudinal",
                                         papel="longitudinal", cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True))
                # na vaga vizinha das barras de fora das famílias: em contato, como as famílias entre si
                for (m, jj), ids_ in por_posicao.items():
                    if abs(ys[m][jj - 1] + yv0 - y) <= (fp + phis[m]) / 2.0 + FOLGA_FAMILIAS_ESCADA + 1e-6:
                        contatos |= {frozenset((bid, x)) for x in ids_}
    ids_viga = [x.id for x in barras]
    lig, ids_lig = P.get("degrau ligação"), []
    # estribos da viga, perpendiculares ao eixo inclinado, por fora das barras (D-554 item 10)
    est = P.get("estribo viga")
    if est is not None:
        ft = float(est.bitola) / 1000.0
        phi_v = max(f[1] for f in familias)
        # por fora das barras, encostado (+ a flecha das cordas das dobras, b3.ERRO_CORDA)
        dn = c - ft / 2.0 - b3.ERRO_CORDA
        ya, yb = yv0 + dn, yv1 - dn
        # estribos em toda a viga (pedido do Eng. Rodrigo de 26/11/2026, D-575): as posições de
        # `escada_viga.estribos_da_viga`, verticais nos patamares e perpendiculares ao eixo no lance
        posicoes = [q_ for t_ in g.get("estribos", ()) for q_ in t_["posicoes"]]
        for i, ((sb, zb), (ls, lz)) in enumerate(posicoes):
            base = (sb + ls * dn, zb + lz * dn)
            topo = (sb + ls * (hv - dn), zb + lz * (hv - dn))
            pts = ((base[0], ya, base[1]), (base[0], yb, base[1]), (topo[0], yb, topo[1]), (topo[0], ya, topo[1]))
            pernas_est += [(ft, ya, base, topo), (ft, yb, base, topo)]
            bid = f"N{est.marca}#{i + 1}"
            barras.append(b3.Barra3D(bid, pts, bitola=float(est.bitola), aco="50A" if est.bitola > 5 else "60A",
                                     marca=est.marca, elemento=arm.nome, uso="estribo", fechada=True, papel="estribo",
                                     pino=phi_v * 1000.0, cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True))
            contatos |= {frozenset((bid, x)) for x in ids_viga}
    # K.10k2 (D-2722): os U da ligação do degrau, no alinhamento dos estribos e por fora das barras da viga
    if lig is not None:
        fl = float(lig.bitola) / 1000.0
        dn = c - fl / 2.0 - b3.ERRO_CORDA
        for i, (alto, baixo) in enumerate(q_ for d_ in g["ligacao"]["posicoes"] for q_ in d_):
            bid = f"N{lig.marca}#{i + 1}"
            ya, yb = yv0 + dn, yv1 - dn
            barras.append(b3.Barra3D(bid, ((baixo[0], ya, baixo[1]), (alto[0], ya, alto[1]), (alto[0], yb, alto[1]),
                                           (baixo[0], yb, baixo[1])), bitola=float(lig.bitola), aco="50A",
                                     marca=lig.marca, elemento=arm.nome, uso="longitudinal", papel="longitudinal",
                                     cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True))
            ids_lig.append(bid)
            contatos |= {frozenset((bid, x)) for x in ids_viga}
    # D-575: os trechos não horizontais das barras longitudinais da viga (pernas e diagonais da negativa, da chegada e do
    # reforço, e as barras laterais no lance) também desviam a negativa do degrau, como as pernas dos estribos
    marcas_viga = {p.marca for p in longas} | ({pl.marca} if pl is not None else set())
    for bv_ in barras:
        if bv_.uso != "longitudinal" or bv_.marca not in marcas_viga:
            continue
        for q0, q1 in zip(bv_.pontos, bv_.pontos[1:]):
            if abs(q1[2] - q0[2]) > 1e-6:
                pernas_est.append((float(bv_.bitola) / 1000.0, q0[1], (q0[0], q0[2]), (q1[0], q1[2])))
    # degraus
    ng, ds = P.get("degrau negativa"), P.get("degrau distribuição")
    q_d = int(g["q_degrau"])
    neg_por_degrau: dict = {}
    if ng is not None:
        fn = float(ng.bitola) / 1000.0
        j = 0
        for k in range(n - 1):
            dz = (k - km) * e
            a0, a1 = s_k[k] + c + fn / 2.0, s_k[k + 1] - c - fn / 2.0
            for i in range(q_d):
                s_ = a0 + (a1 - a0) * (i / (q_d - 1) if q_d > 1 else 0.5)
                s_ = _fora_das_pernas(s_, ng.pontos, dz, fn, pernas_est, (a0, a1))
                j += 1
                bid = f"N{ng.marca}#{j}"
                # dobrada em volta da distribuição de fora (pino = ø dela, como o estribo na barra de canto, D-550)
                barras.append(b3.Barra3D(bid, tuple((s_, y, z + dz) for y, z in ng.pontos), bitola=float(ng.bitola),
                                         aco="50A", marca=ng.marca, elemento=arm.nome, uso="longitudinal",
                                         papel="longitudinal", cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True,
                                         pino=float(ds.bitola) if ds is not None else None))
                neg_por_degrau.setdefault(k, []).append(bid)
                contatos |= {frozenset((bid, x)) for x in ids_viga if x.startswith("N")}
    if ds is not None and ng is not None:
        fd, fn = float(ds.bitola) / 1000.0, float(ng.bitola) / 1000.0
        from estructo.aplicacoes import escada_viga as ev
        zrel = max(z for _y, z in ng.pontos) - (fn + fd) / 2.0 - 1e-6 - ev.folga_da_distribuicao(arm)
        # entre os ganchos da negativa (eixo a c da face, rotina) e, no balanço, até a face da viga − c
        ys_ng = [y for y, _z in ng.pontos]
        y0 = -b / 2.0 + c + (fn + fd) / 2.0 + 1e-6 if min(ys_ng) <= -b / 2.0 + c + 1e-9 else -b / 2.0 + c + fd / 2.0
        y1 = b / 2.0 - c - (fn + fd) / 2.0 - 1e-6 if max(ys_ng) >= b / 2.0 - c - 1e-9 else b / 2.0 - c - fd / 2.0
        ys_d = ev.ys_distribuicao(arm, y0, y1)
        j = 0
        for k in range(n - 1):
            dz = (k - km) * e
            for y in ys_d:
                j += 1
                bid = f"N{ds.marca}#{j}"
                barras.append(b3.Barra3D(bid, ((s_k[k] + c, y, zrel + dz), (s_k[k + 1] - c, y, zrel + dz)),
                                         bitola=float(ds.bitola), aco="50A" if ds.bitola > 5 else "60A",
                                         marca=ds.marca, elemento=arm.nome, uso="longitudinal", papel="longitudinal",
                                         cobrimento_aceito=COBRIMENTO_ACEITO_LAJE, sem_c2=True))
                contatos |= {frozenset((bid, x)) for x in neg_por_degrau.get(k, []) + ids_lig}
    # concreto
    faixa = evd._faixa_da_viga(arm, apoios)
    apo = [list(a.retangulo()) for a in apoios]
    for ext in dict.fromkeys(a.extremo for a in apoios):
        apo += eap._ligacoes(apoios, faixa, ext)
    degraus = []
    for k in range(n - 1):
        T = (k + 1) * e
        degraus.append([(s_k[k], T - placa), (s_k[k + 1], T - placa), (s_k[k + 1], T), (s_k[k], T)])
        if arm.tipo == "Espinha de peixe" and not g["espelho"]:
            degraus.append([(s_k[k], T - placa), (s_k[k + 1], T - placa), (s_k[k], T - placa - e)])
    ymin, ymax = min(-b / 2.0, yv0), max(b / 2.0, yv1)
    hosp = _prismas_yz(arm.nome, [faixa], yv0, yv1, c) + _prismas_yz(arm.nome, apo, ymin, ymax, c)
    hosp += _prismas_yz(arm.nome, degraus, -b / 2.0, b / 2.0, c)
    hosp = [replace(h, id=arm.nome if k == 0 else f"{arm.nome}-{k + 1}") for k, h in enumerate(hosp)]
    return barras, hosp, contatos


def _fora_das_pernas(s_, pontos, dz, phi, pernas, limites=None) -> float:
    """D-554 itens 12 e 16: a negativa do degrau (plano s = `s_`, trechos horizontais de `pontos` (y, z) mais `dz`)
    que cai em cima da perna inclinada de um estribo da viga anda em s até encostar nela, do lado em que já estava
    (como as peças transversais da viga, `viga_3d`)."""
    horiz = [(min(p[0], q[0]), max(p[0], q[0]), p[1] + dz) for p, q in zip(pontos, pontos[1:]) if abs(p[1] - q[1]) < 1e-9]
    # D-575: repete até nenhuma perna ficar em cima (o desvio de uma pode cair na vizinha), andando sempre para o mesmo
    # lado; dos dois lados fica o desvio menor que não sai do degrau (`limites`)
    primeiro = _fora_das_pernas_uma(s_, horiz, phi, pernas, 0.0)
    if abs(primeiro - s_) < 1e-12:
        return s_
    sentidos = [math.copysign(1.0, primeiro - s_), -math.copysign(1.0, primeiro - s_)]
    opcoes = []
    for sentido in sentidos:
        x = s_
        for _ in range(20):
            x_novo = _fora_das_pernas_uma(x, horiz, phi, pernas, sentido)
            if abs(x_novo - x) < 1e-12:
                break
            x = x_novo
        if limites is None or limites[0] - 1e-9 <= x <= limites[1] + 1e-9:
            opcoes.append(x)
    return min(opcoes, key=lambda x: abs(x - s_)) if opcoes else primeiro


def _fora_das_pernas_uma(s_, horiz, phi, pernas, sentido: float) -> float:
    for ft, y, (sb, zb), (st, zt) in pernas:
        for y0, y1, z in horiz:
            if not (y0 - 1e-9 <= y <= y1 + 1e-9) or not (min(zb, zt) <= z <= max(zb, zt)) or abs(zt - zb) < 1e-12:
                continue
            s_perna = sb + (st - sb) * (z - zb) / (zt - zb)
            folga = (phi + ft) / 2.0 + b3.ERRO_CORDA + 1e-4
            # a distância ao eixo da perna inclinada é Δs·|Δz|/ℓ: o passo em s que dá a folga
            ds = folga * math.hypot(st - sb, zt - zb) / abs(zt - zb)
            if abs(s_ - s_perna) < ds - 1e-9:
                lado = sentido or (s_ - s_perna if abs(s_ - s_perna) > 1e-12 else 1.0)
                s_ = s_perna + math.copysign(ds, lado)
    return s_


def _n_pontos_linha(linha, s: float) -> int:
    """Posições da distribuição na linha: máx(1, ⌊ℓ / s⌋) (rotina de escadas, esc:pontos; `escada_lisa._n_pontos`)."""
    from estructo.aplicacoes.escada_lisa import _n_pontos
    return _n_pontos(sum(math.dist(a, b) for a, b in zip(linha, linha[1:])), s)


def _escada(doc) -> Colocacao:
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.aplicacoes import escada_lisa as el
    from estructo.modelo import escadas as es
    if not isinstance((doc.aplicacao or {}).get("dados"), dict):
        raise ValueError("documento da escada sem os dados da aplicação (refaça o detalhe)")
    d = ea.dados(doc)
    tipo = es.tipo(d.escada)
    arm = el.armar(d.escada, d.cobrimento, d.parametros, d.apoios, d.fck)
    if tipo == "Plissada":
        barras, hosp, contatos = barras_plissada(arm)
    elif tipo in ("Espinha de peixe", "Balanço"):
        barras, hosp, contatos = barras_escada_viga(arm, d.apoios)
    else:
        barras, hosp, contatos = barras_escada(d.escada, arm, d.apoios)
    marcas = _objetos_por_marca(doc)
    grupos = {b.id: tuple(marcas.get(b.marca, ())) for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="escada")


def _escada_especial(doc) -> Colocacao:
    """K.9d6 (D-2803): escadas em L, em U e helicoidal, pelas barras gravadas no detalhe."""
    from estructo.colisao import escada_especial_3d as ee
    barras, hosp, contatos = ee.colocar(ee.armacao_do_documento(doc), str(doc.nome or "escada"))
    marcas = _objetos_por_marca(doc)
    return Colocacao(barras, hosp, {b.id: tuple(marcas.get(b.marca, ())) for b in barras}, contatos, editavel=False,
                     origem="escada_especial")


# --- cortina de estacas (P.6h8e, pedido do Eng. Rodrigo de 28/11/2026: «quero verificar o 3D de armaduras da cortina») --
def _mover(barras, hosp, contatos, dx: float, dy: float, dz: float, prefixo: str):
    """As barras e o concreto de uma peça da cortina levados ao lugar do trecho (só translação: todas as peças têm X ao
    longo do trecho, Y na espessura e Z para cima), com os ids prefixados para não colidirem com os de outra peça."""
    d = (dx, dy, dz)
    novas = [replace(b, id=f"{prefixo}{b.id}", pontos=tuple(tuple(p[k] + d[k] for k in range(3)) for p in b.pontos))
             for b in barras]
    hs = [replace(h, id=f"{prefixo}{h.id}", origem=tuple(h.origem[k] + d[k] for k in range(3))) for h in hosp]
    cs = {frozenset(f"{prefixo}{i}" for i in par) for par in contatos}
    return novas, hs, cs


LADOS_FUSTE_CORTINA = 16


ESTRIBOS_AMOSTRA = 3                  # estribos do topo e do fim do trecho reto da 1ª estaca que passam pelo cobrimento


def _amostra_da_estaca(barras) -> list:
    """Os estribos N1 do trecho reto são o mesmo anel transladado no mesmo fuste: só os do topo (junto da viga de
    coroamento) e os do fim (junto do cone) passam pelo cobrimento e pelo concreto; os do meio, só pelo choque."""
    n1 = [b for b in barras if b.marca == 1]
    meio = {b.id for b in n1[ESTRIBOS_AMOSTRA:-ESTRIBOS_AMOSTRA]}
    return [replace(b, so_choque=True) if b.id in meio else b for b in barras]


def barras_cortina(d: dict, dados_estaca: dict | None, nome: str, janela: tuple | None = None):
    """O trecho da cortina montado no 3D: as estacas armadas (`barras_estaca`, a armação do FundaCalc), a viga de
    coroamento e as longarinas pelo modelo do detalhador de vigas (`viga_3d`) e os tirantes com o bulbo.
    Referencial (m): X ao longo da viga de coroamento (0 na ponta dela; estaca k no eixo b/2 + k·s, como em
    `cortina_desenho.viga_de_coroamento`), Y na espessura com 0 no eixo das estacas e o solo contido para +Y (o corte
    típico), Z para cima com 0 no arrasamento (fundo da viga de coroamento, o z = 0 da estaca do FundaCalc).
    A longarina vai do eixo das estacas para a escavação (item 8.54, D-187), centrada na linha de tirantes; o tirante
    sai da face dela (ou da viga de coroamento, na linha dentro da altura da viga) inclinado de α para o solo, com o
    livre e o bulbo (`cortina_desenho._tirante_no_corte`). Devolve (partes, hospedeiros, contatos, pecas), com
    partes = {"estaca"|"viga"|"longarina"|"tirante": [barras]}.
    `janela` = (x0, x1): só o pedaço da cortina entre x0 e x1 (pedido do Eng. Rodrigo, 28/11/2026: «mostrar um trecho
    da cortina com armaduras de cada vez, um trecho de 5 m ... deslocado ao longo de toda a cortina»): as estacas com o
    eixo nele, os tirantes com a cabeça nele, as barras da viga e das longarinas cortadas nele (os estribos pelo plano
    deles) e o concreto delas FOLGA_JANELA além, para o corte das barras não virar falta de cobrimento."""
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.colisao import viga_3d
    from estructo.colisao.cena import _solido, tubo
    from estructo.fundacoes.cortinas import cabeca_tirante as ct
    b, hv = d["viga"]["b"], d["viga"]["h"]
    D, s, n = d["D"], d["s"], int(d["n_estacas"])
    x_eixo0 = b / 2.0
    partes = {"estaca": [], "viga": [], "longarina": []}
    hosp, contatos, pecas = [], set(), []
    if dados_estaca is not None:
        be, he, ce = barras_estaca(dados_estaca)
        # D-783: a barra da estaca vale com o cobrimento da estaca também onde a viga de coroamento ou a longarina
        # (que entra 10 cm na estaca, D-780) envolvem o fuste: lá o concreto de fora é o da estaca mais o da outra peça
        c_estaca = min((h.cobrimento for h in he if h.id == "estaca"), default=None)
        if c_estaca is not None:
            be = [replace(x, cobrimento_aceito=c_estaca) for x in be]
        # o bloco fictício do arranque é a viga de coroamento; o fuste num polígono de LADOS_FUSTE_CORTINA lados
        # circunscrito ao círculo: o cobrimento mínimo (no ponto de tangência) é o mesmo do de muitos lados e a
        # verificação de 11 estacas fica em segundos (com 120 lados, minutos por estaca)
        # (o anel do estribo é um polígono de m lados circunscrito: o vértice passa do raio em 1/cos(π/m); o fuste
        # de muitos lados acompanha, então o de poucos lados toca o círculo de raio R/cos(π/m), como ele)
        m_anel = max(int(dados_estaca["n_barras"]), 1) * LADOS_POR_VAO
        he = [replace(h, contorno=_poligono_fase(D / 2.0 / math.cos(math.pi / m_anel), LADOS_FUSTE_CORTINA,
                                                 -math.pi / 2.0))
              for h in he if h.id == "estaca"]
        armadas = cd._armadas(d)
        primeira = True
        for k in range(n):
            if armadas < n and k % 2:                         # secante: primárias (ímpares) sem armadura (P.6h5)
                continue
            if janela is not None and not _na_janela(x_eixo0 + k * s, janela):
                continue
            # as estacas são iguais: a primeira passa por todas as verificações; as outras, só pelo choque com as
            # barras vizinhas (viga de coroamento, longarinas, tirantes)
            bek = _amostra_da_estaca(be) if primeira else [replace(x, so_choque=True) for x in be]
            primeira = False
            bk, hk, ck = _mover(bek, he, ce, x_eixo0 + k * s, 0.0, 0.0, f"E{k + 1}:")
            partes["estaca"] += bk
            hosp += hk
            contatos |= ck
    res, arm = cd.viga_de_coroamento(d, nome)
    inteiras = []                                          # (chave, barras, concreto, contatos) da peça inteira
    for chave, prefixo, (res_, arm_), dx, dy, dz in (
            [("viga", "VC:", (res, arm), 0.0, -b / 2.0, 0.0)]
            + [("longarina", f"L{a['linha']}:", cd.longarina(d, a, nome), x_eixo0 - D / 2.0,
                cd.face_interna_longarina(D / 2.0) - a["b"],
                d["topo"] - a["z"] - d["arrasamento"] - a["h"] / 2.0) for a in d.get("longarinas") or ()]):
        bv, hvv, cv = viga_3d.barras(viga_3d.modelo(res_, arm_))
        inteiras.append((chave, *_mover(bv, hvv, cv, dx, dy, dz, prefixo)))
    obstaculos = []                                        # o que a viga e as longarinas contornam (D-783)
    for tir in d.get("tirantes") or ():
        al = math.radians(tir["alpha"])
        lg = tir.get("longarina")
        na_viga = tir["z"] < hv - 1e-9 or not lg
        y_face = -b / 2.0 if na_viga else cd.face_interna_longarina(D / 2.0) - lg["b"]
        espessura = b if na_viga else lg["b"]                  # estrutura atravessada pelo tubo de proteção
        z_t = d["topo"] - tir["z"] - d["arrasamento"]
        cab, avisos = ct.cabeca(tir.get("A_s"), tir.get("sistema") or ct.SISTEMA_PADRAO)
        L = d["comprimento_trecho"]
        posicoes = tir.get("posicoes") or [(j + 0.5) * L / tir["n"] for j in range(int(tir["n"]))]
        for j, xp in enumerate(posicoes, start=1):
            nome_t = f"T{tir['linha']}.{j}"
            h0 = (x_eixo0 + xp, y_face, z_t)
            geo = _cabeca_tirante_3d(h0, al, cab, espessura)
            ponto = geo["ponto"]
            bt = b3.Barra3D(nome_t, (ponto(geo["s_barra"]), ponto(tir["L_l"] + tir["L_b"])),
                            bitola=cab.d_nominal * 1000.0, aco=cab.nome, uso=oc.TIRANTE, papel=oc.TIRANTE,
                            elemento="tirante")
            # D-783: as barras da estrutura contornam o tubo de proteção (e a barra além dele)
            obstaculos += [bt, b3.Barra3D(f"tubo{nome_t}", (ponto(geo["s_barra"]), ponto(geo["s_tras"])),
                                          bitola=cab.tubo_d * 1000.0, papel=oc.TIRANTE, uso=oc.TIRANTE)]
            if janela is not None and not _na_janela(x_eixo0 + xp, janela):
                continue
            partes.setdefault("tirante", []).append(bt)
            bulbo = b3.Barra3D(f"bulbo{nome_t}", (ponto(tir["L_l"]), ponto(tir["L_l"] + tir["L_b"])),
                               bitola=float(tir["D_b"]) * 1000.0)
            pecas.append(_solido(f"{nome_t}:bulbo", nome_t, "bulbo", tubo(bulbo), COR_BULBO, OPACIDADE_BULBO))
            for chave, malha, cor, opac in geo["pecas"]:
                pecas.append(_solido(f"{nome_t}:{chave}", nome_t, chave, malha, cor, opac))
    if dados_estaca is not None:
        # as gaiolas das estacas (todas, não só as da janela: o ajuste não muda com a caixa deslizante) só onde
        # cruzam a viga ou as longarinas
        zs = [p[2] for _c, bv, _h, _cv in inteiras for x in bv for p in x.pontos]
        z0, z1 = (min(zs) - 0.1, max(zs) + 0.1) if zs else (0.0, 0.0)
        base = [x for x in be if max(p[2] for p in x.pontos) >= z0 and min(p[2] for p in x.pontos) <= z1]
        for k in range(n):
            if armadas < n and k % 2:
                continue
            obstaculos += _mover(base, [], set(), x_eixo0 + k * s, 0.0, 0.0, f"E{k + 1}:")[0]
    from estructo.colisao import montagem_cortina as mc
    for chave, bv, hvv, cv in inteiras:
        bv, _ajustes = mc.montar(bv, obstaculos)
        if janela is not None:
            bv, hvv, cv = _recortar_peca(bv, hvv, cv, janela)
        partes[chave] += bv
        hosp += hvv
        contatos |= cv
    return partes, hosp, contatos, pecas


JANELA_CORTINA = 5.0                  # m, comprimento do pedaço da cortina no 3D (sugestão do Eng. Rodrigo, 28/11/2026)
FOLGA_JANELA = 0.50                   # m, o concreto da viga e das longarinas passa disso das barras cortadas


def _na_janela(x: float, janela: tuple) -> bool:
    return janela[0] - 1e-9 <= x <= janela[1] + 1e-9


def _recorte_x(pontos, x0: float, x1: float) -> tuple:
    """O maior pedaço contínuo da polilinha entre os planos X = x0 e X = x1."""
    pedacos, atual = [], []
    for p, q in zip(pontos, pontos[1:]):
        t0, t1 = 0.0, 1.0
        dx = q[0] - p[0]
        if abs(dx) < 1e-12:
            if not x0 - 1e-9 <= p[0] <= x1 + 1e-9:
                t0, t1 = 1.0, 0.0
        else:
            ta, tb = (x0 - p[0]) / dx, (x1 - p[0]) / dx
            t0, t1 = max(t0, min(ta, tb)), min(t1, max(ta, tb))
        if t1 < t0 + 1e-12:
            if atual:
                pedacos.append(atual)
                atual = []
            continue
        a = tuple(p[k] + t0 * (q[k] - p[k]) for k in range(3))
        z = tuple(p[k] + t1 * (q[k] - p[k]) for k in range(3))
        if not atual:
            atual = [a]
        elif math.dist(atual[-1], a) > 1e-9:
            pedacos.append(atual)
            atual = [a]
        atual.append(z)
        if t1 < 1.0 - 1e-12:
            pedacos.append(atual)
            atual = []
    if atual:
        pedacos.append(atual)
    if not pedacos:
        return ()
    return tuple(max(pedacos, key=lambda c: sum(math.dist(u, v) for u, v in zip(c, c[1:]))))


def _recortar_peca(barras, hosp, contatos, janela: tuple):
    """A viga ou a longarina só no pedaço: o estribo entra inteiro se o plano dele está na janela; as outras barras
    são cortadas nos planos X = x0 e X = x1; o concreto (prismas ao longo de X) vai FOLGA_JANELA além."""
    x0, x1 = janela
    saida = []
    for b in barras:
        xs = [p[0] for p in b.pontos]
        if b.papel == "estribo" or b.fechada:
            if _na_janela(sum(xs) / len(xs), janela):
                saida.append(b)
            continue
        if min(xs) >= x0 - 1e-9 and max(xs) <= x1 + 1e-9:
            saida.append(b)
            continue
        pts = _recorte_x(b.pontos, x0, x1)
        if len(pts) >= 2 and sum(math.dist(u, v) for u, v in zip(pts, pts[1:])) > 1e-6:
            saida.append(replace(b, pontos=pts))
    hs = []
    for h in hosp:
        a, z = h.origem[0], h.origem[0] + h.comprimento       # prismas da viga: extrudados ao longo de X
        a2, z2 = max(a, x0 - FOLGA_JANELA), min(z, x1 + FOLGA_JANELA)
        if z2 - a2 > 1e-6:
            hs.append(replace(h, origem=(a2, h.origem[1], h.origem[2]), comprimento=z2 - a2))
    ids = {b.id for b in saida}
    return saida, hs, {c for c in contatos if c <= ids}


def janelas_cortina(d: dict) -> dict:
    """Comprimento total da cortina no 3D (o da viga de coroamento), o da janela e o passo do deslocamento (s)."""
    total = float(d["comprimento_trecho"]) + float(d["viga"]["b"])
    return {"total": total, "comprimento": min(JANELA_CORTINA, total), "passo": float(d["s"])}


COR_ACO_CABECA = (0.42, 0.43, 0.45)     # placa e porca de aço
COR_CUNHA = (0.74, 0.74, 0.72)          # bloco de apoio de concreto/graute
COR_TUBO = (0.20, 0.20, 0.22)           # bainha de PEAD
OPACIDADE_TUBO = 0.35
LADOS_CILINDRO = 24


def _malha_prisma(base, vetor) -> "cn.Malha":
    """Prisma de base convexa `base` (pontos 3D, anti-horário visto de fora pelo lado oposto a `vetor`) extrudado de
    `vetor`."""
    import numpy as np
    base = [np.asarray(p, dtype=float) for p in base]
    v = np.asarray(vetor, dtype=float)
    n = len(base)
    vert = np.vstack(base + [p + v for p in base])
    tri = []
    for i in range(1, n - 1):
        tri += [(0, i + 1, i), (n, n + i, n + i + 1)]
    for i in range(n):
        k = (i + 1) % n
        tri += [(i, k, n + k), (i, n + k, n + i)]
    are = [(i, (i + 1) % n) for i in range(n)] + [(n + i, n + (i + 1) % n) for i in range(n)] + \
          [(i, n + i) for i in range(n)]
    return cn.Malha(vert, np.asarray(tri, dtype=np.int64), np.asarray(are, dtype=np.int64))


def _cabeca_tirante_3d(h0, al: float, cab, espessura: float) -> dict:
    """Cabeça do tirante em tamanho real (Eng. Rodrigo, 28/11/2026; D-780): bloco de apoio em cunha na face da
    estrutura (as medidas típicas do detalhe 1:10, `cortina_desenho._cabeca`), placa quadrada e porca sextavada
    abaulada pela tabela do sistema (`fundacoes.cortinas.cabeca_tirante`), a ponta da barra além da porca e o tubo de
    proteção atravessando a estrutura. `h0`: ponto da face no eixo do tirante; o tirante vai para +Y descendo α.
    Devolve {ponto(s), s_barra, pecas=[(chave, malha, cor, opacidade)]}; s ao longo do tirante a partir da face."""
    from estructo.aplicacoes import cortina_desenho as cd
    u = (0.0, math.cos(al), -math.sin(al))
    nv = (0.0, math.sin(al), math.cos(al))                 # normal ao tirante no plano do corte, para cima
    ex = (1.0, 0.0, 0.0)

    def P(s_, v=0.0, w=0.0):
        return tuple(h0[k] + u[k] * s_ + nv[k] * v + ex[k] * w for k in range(3))
    meia = cd.CUNHA_L / 2.0
    e = (meia * abs(nv[1]) + cd.CUNHA_MIN) / abs(u[1])     # a face da frente da cunha (como no corte)
    q1, q2 = P(-e, meia), P(-e, -meia)
    cunha = [(h0[0], h0[1], q1[2]), q1, q2, (h0[0], h0[1], q2[2])]
    cunha = [(p[0] - meia, p[1], p[2]) for p in cunha]
    pecas = [("cunha", _malha_prisma(cunha, (2.0 * meia, 0.0, 0.0)), COR_CUNHA, 1.0)]
    pl = cab.placa_l / 2.0
    placa = [P(-e, -pl, -pl), P(-e, pl, -pl), P(-e, pl, pl), P(-e, -pl, pl)]
    pecas.append(("placa", _malha_prisma(placa, tuple(-x * cab.placa_e for x in u)), COR_ACO_CABECA, 1.0))
    s_porca = -e - cab.placa_e
    rv = cab.porca_af / math.sqrt(3.0)                      # sextavado: raio do vértice pela medida entre faces
    sext = [P(s_porca, rv * math.cos(math.pi / 3 * k), rv * math.sin(math.pi / 3 * k)) for k in range(6)]
    pecas.append(("porca", _malha_prisma(sext, tuple(-x * cab.porca_l for x in u)), COR_ACO_CABECA, 1.0))
    s_barra = s_porca - cab.porca_l - cab.ponta
    s_tras = espessura / abs(u[1])
    from estructo.colisao.cena import tubo
    tb = b3.Barra3D("tubo", (P(-e), P(s_tras)), bitola=cab.tubo_d * 1000.0)
    pecas.append(("tubo", tubo(tb, lados=LADOS_CILINDRO), COR_TUBO, OPACIDADE_TUBO))
    return {"ponto": P, "s_barra": s_barra, "s_tras": s_tras, "pecas": pecas}


COR_BULBO = (0.62, 0.60, 0.55)          # calda de cimento, cinza do concreto um pouco mais escuro
OPACIDADE_BULBO = 0.45


def _cortina(doc, inicio: float | None = None) -> Colocacao:
    """Detalhes da cortina (estacas, viga de coroamento, longarinas): o 3D mostra o trecho inteiro montado, para ver
    as peças juntas (o arranque das estacas na viga, as longarinas e os tirantes); as barras da peça do documento se
    ligam aos objetos do desenho pela marca, as das outras peças ficam só de vista."""
    ap = doc.aplicacao or {}
    d = ap.get("cortina")
    if not isinstance(d, dict) or "viga" not in d:
        raise ValueError("detalhe da cortina sem os dados do trecho (refaça o detalhe)")
    dados_estaca = ap.get("dados") if ap.get("parte") == "estaca" else _dados_estaca_do_trecho(d)
    faixa = janelas_cortina(d)
    x0 = min(max(float(inicio or 0.0), 0.0), faixa["total"] - faixa["comprimento"])
    janela = (x0, x0 + faixa["comprimento"])
    partes, hosp, contatos, pecas = barras_cortina(d, dados_estaca, d["nome"], janela)
    proprias = set()
    parte = ap.get("parte")
    if parte == "longarina":
        prefixo = next((f"L{a['linha']}:" for a in d.get("longarinas") or ()
                        if f"LINHA {a['linha']} " in (doc.nome or "")), None)
        proprias = {b.id for b in partes["longarina"] if prefixo and b.id.startswith(prefixo)}
    elif parte in partes:
        proprias = {b.id for b in partes[parte]}
    marcas = _objetos_por_marca(doc)
    barras = [b for lista in partes.values() for b in lista]
    grupos = {b.id: tuple(marcas.get(b.marca, ())) if b.id in proprias else () for b in barras}
    return Colocacao(barras, hosp, grupos, contatos, editavel=False, origem="cortina", pecas=pecas,
                     janela=dict(faixa, inicio=x0))


def _dados_estaca_do_trecho(d: dict) -> dict | None:
    """A geometria da armação da estaca do trecho (a mesma do detalhe «ESTACAS», `aplicacao["dados"]`)."""
    from estructo.aplicacoes import cortina_desenho as cd
    try:
        return (cd.documento_estacas(d, d["nome"]).aplicacao or {}).get("dados")
    except Exception:                                  # o 3D da viga não depende do desenho da estaca
        return None


APLICACOES = {"viga": _viga, "sapata": _sapata, "alavanca": _alavanca, "bloco": _bloco, "muro": _muro, "pilar": _pilar,
              "pilar_lance": _pilar_lance, "estaca": _estaca, "tubulao": _estaca,
              "laje": _laje, "escada": _escada, "escada_especial": _escada_especial,
              "cortina": _cortina, "viga_peca": _viga_peca, "painel_pi": _painel_pi, "viga_capa": _viga_capa, "consolo": _consolo}


REALISTA = ("sapata", "alavanca", "muro", "pilar", "bloco", "viga_peca", "painel_pi")


def do_documento(doc, realista: bool = True, inicio: float | None = None, pilar: str | None = None) -> Colocacao:
    """A colocação 3D do documento: pela aplicação que o gerou, se conhecida; senão os ferros no plano do desenho. As posições mudadas no Tekla
    entram como estão lá (TK.4c). `inicio`: na cortina, onde começa o pedaço mostrado (m ao longo dela); `pilar`: na peça pré-moldada, o id do
    pilar do grupo."""
    c = _do_documento(doc, realista, inicio, pilar)
    if not getattr(doc, "armadura_tekla", None):
        return c
    from estructo.colisao.armadura_tekla import aplicar
    return aplicar(doc, c)


def _do_documento(doc, realista: bool, inicio: float | None, pilar: str | None) -> Colocacao:
    tipo = (doc.aplicacao or {}).get("tipo")
    if tipo == "cortina":
        return _cortina(doc, inicio)
    if tipo in APLICACOES:
        c = _pilar_lance(doc, pilar) if tipo == "pilar_lance" else APLICACOES[tipo](doc)
        if realista and c.origem in REALISTA:
            # ferro realista (23/11/2026): estribos fechados com ganchos de 135° e defasagem (NBR 6118:2023 9.4.6.1;
            # Manual de boas práticas cap. 7); a viga já sai assim do seu modelo. Pilar e bloco: defasagem só no fim
            # do lado que fecha e gancho no canto livre, abraçando a barra que encosta na de canto (D-551)
            from estructo.colisao import realista as rl
            pb = c.origem in ("pilar", "bloco", "viga_peca", "painel_pi")
            serve, vizinhas, abraco = None, (), None
            if tipo == "pilar_lance":                          # o gancho do ferro do consolo não desce no cobrimento da mísula
                from estructo.colisao.consolo_no_pilar import fora_da_misula
                serve = fora_da_misula(c.hospedeiros)
            elif tipo == "painel_pi":                          # nem no das faces da nervura
                from estructo.colisao.painel_pi_3d import dentro_da_nervura
                serve = dentro_da_nervura(doc.aplicacao["modelo_3d"])
            elif tipo == "viga_peca":                          # os ganchos passam ao largo das barras da capa (D-3882)
                from estructo.colisao.capa_3d import sobre_a_peca
                vizinhas = sobre_a_peca(doc.aplicacao["modelo_3d"])
                # nem descem no cobrimento da aba baixa (PRE.23q)
                serve = rl.com_o_cobrimento(c.barras, c.hospedeiros, sorted({x for t in doc.aplicacao["modelo_3d"]["trechos"] for x in t[:2]}))
                abraco = serve if vizinhas else None
            c.barras = rl.realista(c.barras, local=pb, livrar=pb, contatos=c.contatos if pb else (),
                                     so_livres=c.origem in ("viga_peca", "painel_pi") or tipo == "pilar_lance", serve=serve, vizinhas=vizinhas,
                                     serve_abraco=abraco, deitar=tipo == "viga_peca")
        elif realista and tipo == "consolo":                    # como na calculadora de consolo (PRE.12)
            from estructo.colisao import realista as rl
            c.barras = rl.da_peca(c.barras, c.hospedeiros, c.contatos)
        return c
    barras = cn.barras_do_documento(doc)
    return Colocacao(barras, [], {b.id: (b.id,) for b in barras})
