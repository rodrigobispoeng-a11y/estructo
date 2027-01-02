"""Pilar-parede em faixas no pórtico com as lajes (Modelo VI), como o TQS (D-2930).

No Modelo VI o TQS não usa a barra única do pilar marcado «DSC 1» («Inércia à torção aproximada» no Estructo): cada lance
é um superelemento de faixas (P<n>L<lance>SE.por) e as faixas aparecem no .GRE do pavimento. Lido nos arquivos da
OBRA-7 (V22; P9 25 × 170 em duas faixas de 25 × 85, lance de 3,24 m):

- uma barra vertical no centro de cada faixa («LAMINAS» do LDF, critérios L103 e L117), A = w·t, inércias da faixa com o
  redutor da não linearidade (0,25·0,85³/12·0,8 = 0,01024 m⁴) e torção com o divisor 1000; o lance sempre em 5 trechos
  iguais (os 137 lances da obra, de 0,50 a 3,55 m), não nos ⌈L / largura⌉ do modelo isolado da D-1553;
- em cada nível, uma barra horizontal t × L/6 entre as faixas que se tocam (0,25 × 0,54), nas pontas também: o nível comum
  a dois lances tem as dos dois;
- a ponta da viga vai por RIGID à faixa MAIS PERTO, sem a mola da ligação P1 (que segue nos pilares de uma barra só), e os
  nós da laje dentro do pilar também: a V605 chega em x = 30,045 à faixa de 29,86, não ao centro (29,435).

O pilar «DSC 1» de uma faixa só (P7, 40 × 95) segue como uma barra, também sem a mola P1. A seção inteira só trabalha junta
pelas barras horizontais (Vierendeel): o giro e o recalque da faixa sob a viga são maiores que os da barra única com o
trecho rígido até a face, e o momento negativo da viga alivia. Os esforços do lance são a soma das faixas no centroide
(U.11d, `combinacoes.esforcos_de_pilares`), e cada faixa é armada com os dela (U.11d3, D-4532). Sem Qt; kN, m.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.analitico import contrato as ct
from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA
from estructo.geometria import poligonos as pg
from estructo.pilares.torcao_laminar import (
    Faixa,
    _tocam,
    faixa_do_retangulo,
    faixas_das_laminas,
)

OPCAO = "Inércia à torção aproximada"  # `Pilar.pilar_parede` do «DSC 1» do LDF
DIVISOES = 5                          # trechos de cada lance
MOTIVO_HORIZONTAL = "faixa_horizontal"
MOTIVO_SECAO = "secao_do_lance:"       # a origem da faixa guarda a seção inteira do lance (`secao_do_lance`)
DIVISOR_TORCAO = 1000.0               # .POR do TQS: divisor da inércia à torção das faixas e das horizontais
TOL = 1e-6
TOL_CONTORNO = 0.02                   # m: folga do vértice da faixa fora do contorno do pilar (LDF arredondado)


def _girada(f: Faixa, ang: float) -> Faixa:
    c, s = math.cos(ang), math.sin(ang)
    return Faixa(f.x * c - f.y * s, f.x * s + f.y * c, f.dx * c - f.dy * s, f.dx * s + f.dy * c, f.w, f.t)


def _no_centroide(faixas: list[Faixa]) -> list[Faixa]:
    area = sum(f.w * f.t for f in faixas)
    cx = sum(f.x * f.w * f.t for f in faixas) / area
    cy = sum(f.y * f.w * f.t for f in faixas) / area
    return [replace(f, x=f.x - cx, y=f.y - cy) for f in faixas]


def _dentro(faixas: list[Faixa], contorno) -> bool:
    cx, cy = pg.centroide(contorno)
    poli = [(x - cx, y - cy) for x, y in contorno]
    for f in faixas:
        for q in f.retangulo():
            if pg.ponto_no_poligono(q, poli) == pg.FORA and min(
                    pg.distancia_ponto_segmento(q, poli[k - 1], poli[k]) for k in range(len(poli))) > TOL_CONTORNO:
                return False
    return True


def faixas_do_lance(p, lance, comprimento_max: float, larguras_max: float) -> list[Faixa] | None:
    """Faixas do lance em planta (eixos globais, origem no centroide da seção); None quando não dá para posicionar. As
    importadas («LAMINAS») vêm nos eixos do edifício; no pilar girado depois da importação, com o ângulo dele."""
    from estructo.geometria.solidos import contorno_do_pilar
    contorno = contorno_do_pilar(p, lance)
    if lance.faixas_torcao:
        base = _no_centroide([faixa_do_retangulo(r) for r in lance.faixas_torcao])
        candidatas = [base, [_girada(f, p.angulo) for f in base], [_girada(f, p.angulo + math.pi / 2) for f in base]]
    else:
        from estructo.pilares.laminas import laminas_do_pilar
        if lance.poligono or p.forma not in ("Retangular", "Em L", "Em U", "Em T"):
            return None
        base = faixas_das_laminas(laminas_do_pilar(p, lance), comprimento_max, larguras_max)
        candidatas = [_no_centroide([_girada(f, p.angulo) for f in base])]
    for faixas in candidatas:
        if _dentro(faixas, contorno):
            return faixas
    return None


def _secao_retangular(m, b: float, h: float) -> str:
    from estructo.geometria import secoes as sec
    ident = ct.id_curto("S", "retangular", ct.arred(b), ct.arred(h))          # a mesma do `portico.secao_retangular`
    if ident not in m.secoes:
        pr = sec.propriedades("retangular", {"b": b, "h": h})
        m.secoes[ident] = ct.SecaoAnalitica(ident, "Retangular", pr.area, pr.iy, pr.iz, pr.iyz, 0.0, pr.j,
                                            pr.j_aproximado, (("b", ct.arred(b)), ("h", ct.arred(h))))
    return ident


class _Expansao:
    """Troca as barras dos lances com faixas pelas faixas, na `modelo_vi._Montagem` `m`, antes de as lajes entrarem."""

    def __init__(self, m) -> None:
        self.m = m
        self.por_ponto: dict = {}                       # (pilar, x, y, z) → nó da faixa
        self.no_nivel: dict[str, dict[str, list]] = {}  # nó do pilar → {"baixo" | "cima": [nós das faixas]}
        self.inteiros: set[str] = set()                 # nós do pilar ligados a todas as faixas
        self.pedacos: dict[str, tuple[float, list]] = {}          # barra do lance → (L, [(fração, [(ta, tb, barra)])])

    def no(self, base: ct.NoAnalitico, pilar_id: str, x: float, y: float, z: float) -> str:
        if math.hypot(x - base.x, y - base.y) <= TOL and abs(z - base.z) <= TOL:
            return base.id                              # a faixa do meio é o próprio nó do pilar
        chave = (pilar_id, round(x, 4), round(y, 4), round(z, 4))
        if chave not in self.por_ponto:
            ident = ct.id_curto("N", "vi_faixa", base.id, *chave)
            self.m.nos[ident] = replace(base, id=ident, x=ct.arred(x), y=ct.arred(y), z=ct.arred(z))
            self.por_ponto[chave] = ident
        return self.por_ponto[chave]

    def lance(self, b: ct.BarraAnalitica, faixas: list[Faixa]) -> None:
        m = self.m
        mods = dict(b.modificadores)
        f = mods.get("ELU_horizontal", (1.0, 1.0, 1.0, 1.0))[1]                # redutor da não linearidade
        fa = mods.get("ELU_vertical", (1.0, 1.0, 1.0, 1.0))[0]                 # MULAXI (ou MULETR) das verticais
        fa /= mods.get("ELS", (1.0,))[0]      # D-2996: a área reduzida do pilar de compatibilização não vale nas faixas
        fj = 1.0 / DIVISOR_TORCAO
        vertical = (("ELS", (1.0, 1.0, 1.0, fj)), ("ELU_horizontal", (f, f, f, fj)), ("ELU_vertical", (fa, f, f, fj)))
        # as horizontais ficam com a inércia bruta (campo nulo no .POR do TQS: calculada de b × h)
        horizontal = (("ELS", (1.0, 1.0, 1.0, fj)), ("ELU_horizontal", (f, 1.0, 1.0, fj)),
                      ("ELU_vertical", (1.0, 1.0, 1.0, fj)))
        ni, nj = m.nos[b.no_i], m.nos[b.no_j]
        comp = nj.z - ni.z
        nd = DIVISOES if len(faixas) > 1 else 1
        o = b.origem[0]
        s0, s1 = o.intervalo if o.intervalo else (0.0, comp)
        area = sum(fx.w * fx.t for fx in faixas)
        pares = [(i, j) for i in range(len(faixas)) for j in range(i + 1, len(faixas)) if _tocam(faixas[i], faixas[j])]
        niveis = []
        for k in range(nd + 1):
            t = k / nd
            ref = ni if k == 0 else nj                   # a planta do lance é a do nó de cima (`combinacoes._barras_de_pilar`)
            cx, cy, z = ni.x + t * (nj.x - ni.x), ni.y + t * (nj.y - ni.y), ni.z + t * comp
            eixo = ref if k in (0, nd) else replace(nj, id=ct.id_curto("N", "vi_faixa_meio", b.id, k), x=ct.arred(cx),
                                                    y=ct.arred(cy), z=ct.arred(z))
            linha = []
            for fx in faixas:
                no = self.no(eixo, o.elemento_id, cx + fx.x, cy + fx.y, z)
                if no == eixo.id and no not in m.nos:
                    m.nos[no] = eixo
                linha.append(no)
            niveis.append(linha)
        trechos = []
        for i, fx in enumerate(faixas):
            sec = _secao_retangular(m, fx.w, fx.t)
            lista = []
            for k in range(nd):
                iv = (ct.arred(s0 + k * (s1 - s0) / nd), ct.arred(s0 + (k + 1) * (s1 - s0) / nd))
                origem = (replace(o, intervalo=iv), replace(o, intervalo=(ct.arred(s0), ct.arred(s1)), motivo=f"lamina:F{i + 1}"),
                          replace(o, intervalo=None, motivo=f"{MOTIVO_SECAO}{b.secao_id}"))
                ident = ct.id_curto("B", b.id, "vi_faixa", i, k)
                # z local = normal da faixa: a largura w fica no y local, como as lâminas do `portico.pilares`
                m.barras.append(replace(b, id=ident, no_i=niveis[k][i], no_j=niveis[k + 1][i], secao_id=sec,
                                        v_ref=(ct.arred(-fx.dy), ct.arred(fx.dx), 0.0), offset_i=None, offset_j=None,
                                        modificadores=vertical, origem=origem, inercia_faixas=None))
                lista.append((k / nd, (k + 1) / nd, ident))
            trechos.append((fx.w * fx.t / area, lista))
        self.pedacos[b.id] = (comp, trechos)
        h = comp / (DIVISOES + 1)
        for k in range(nd + 1):
            for i, j in pares:
                # no nível comum a dois lances ficam as horizontais dos dois (cada superelemento do TQS traz as suas)
                m.barras.append(ct.BarraAnalitica(
                    ct.id_curto("B", b.id, "vi_faixa_h", k, i, j), "portico", niveis[k][i], niveis[k][j], (0.0, 0.0, 1.0),
                    _secao_retangular(m, min(faixas[i].t, faixas[j].t), h), b.material_id, b.formulacao, (False,) * 6,
                    (False,) * 6, None, None, None, None, horizontal, "",
                    (replace(o, papel="barra", intervalo=None, motivo=MOTIVO_HORIZONTAL),)))
        self.no_nivel.setdefault(b.no_i, {})["cima"] = niveis[0]
        self.no_nivel.setdefault(b.no_j, {})["baixo"] = niveis[-1]

    # --- ligações dos níveis ---------------------------------------------------------------------------------------
    def mais_perto(self, faixas: list[str], x: float, y: float) -> str:
        """A faixa mais perto do ponto; no empate, a última (o centro do P9 da OBRA-7, a 0,425 m das duas, vai à segunda)."""
        d = [math.hypot(self.m.nos[k].x - x, self.m.nos[k].y - y) for k in faixas]
        menor = min(d)
        return [k for k, v in zip(faixas, d) if v <= menor + 1e-4][-1]

    def ligar(self) -> None:
        """Os nós do pilar às faixas: na base (sem lance embaixo) e onde só um dos dois lances tem faixas, a seção inteira
        (elos a todas); nos outros níveis o nó do centro vai a uma faixa só, como o TQS (.GRE, 11815 → 11869)."""
        m = self.m
        com_lance: dict[str, set] = {}
        for b in m.barras:
            if b.tipo == "portico" and b.origem and b.origem[0].motivo == "lance_pilar" and _lamina(b) is None:
                com_lance.setdefault(b.no_i, set()).add("cima")
                com_lance.setdefault(b.no_j, set()).add("baixo")
        trocas = [b for b in m.barras if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo == "mudanca_secao"]
        par = {}
        for b in trocas:                                 # mudança de seção: o topo do lance de baixo e a base do de cima
            par[b.no_i], par[b.no_j] = b.no_j, b.no_i
            for no, outro in ((b.no_i, b.no_j), (b.no_j, b.no_i)):
                com_lance.setdefault(no, set()).update({"outro"} if com_lance.get(outro) else ())
        for no, lados in sorted(self.no_nivel.items()):
            n = m.nos[no]
            o = n.origem[0]
            baixo, cima = lados.get("baixo"), lados.get("cima")
            principal = baixo or cima
            inteira = "baixo" not in lados and par.get(no) not in self.no_nivel or bool(com_lance.get(no))
            if inteira:
                for k in dict.fromkeys(principal):
                    self.elo(no, k, o)
                self.inteiros.add(no)
            elif no not in principal:
                self.elo(self.mais_perto(principal, n.x, n.y), no, o)
            if baixo and cima:
                self.casar(baixo, cima, o)
        for b in trocas:
            a, c = b.no_i, b.no_j
            if a in self.no_nivel and c in self.no_nivel:
                fa = self.no_nivel[a].get("baixo") or self.no_nivel[a]["cima"]
                fc = self.no_nivel[c].get("cima") or self.no_nivel[c]["baixo"]
                self.casar(fa, fc, b.origem[0])
                m.barras.remove(b)

    def casar(self, baixo: list[str], cima: list[str], origem) -> None:
        """As faixas do lance de cima que não caem nas do de baixo ligam à mais perto delas."""
        for k in dict.fromkeys(cima):
            if k not in baixo:
                n = self.m.nos[k]
                self.elo(self.mais_perto(baixo, n.x, n.y), k, origem)

    def elo(self, a: str, b: str, origem) -> None:
        if a != b and math.dist(self.m.xyz(a), self.m.xyz(b)) > TOL:
            self.m.elo(a, b, origem, "vi_faixa_pilar")

    def vigas(self) -> None:
        """A ponta de cada barra que chega ao pilar passa à faixa mais perto dela, sem a mola da ligação P1."""
        m = self.m
        for q, b in enumerate(m.barras):
            do_consolo = b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo == MOTIVO_APOIO_DA_PECA          # PRE.6j
            if not do_consolo and (b.tipo != "portico" or not b.origem or b.origem[0].motivo in ("lance_pilar", MOTIVO_HORIZONTAL)):
                continue
            troca = {}
            for lado, no, off in (("i", b.no_i, b.offset_i), ("j", b.no_j, b.offset_j)):
                if no not in self.no_nivel or no in self.inteiros:
                    continue
                p = m.ponta(no, off)
                lados = self.no_nivel[no]
                perto = m.xyz(b.no_j if lado == "i" else b.no_i) if do_consolo else p          # a do lado do consolo
                k = self.mais_perto(lados.get("baixo") or lados["cima"], perto[0], perto[1])
                x = m.xyz(k)
                v = tuple(ct.arred(p[c] - x[c]) for c in range(3))
                velho = m.offsets.get(off) if off else None
                # a peça pré-moldada segue articulada no apoio dela (PRE.6b), que se reconhece pelo motivo do offset
                motivo = velho.motivo if velho else "ligacao_viga_pilar"
                novo = None
                if any(abs(c) > 1e-9 for c in v) or motivo == MOTIVO_APOIO_DA_PECA:
                    novo = ct.id_curto("O", k, v, "vi_faixa_pilar", *((motivo,) if motivo == MOTIVO_APOIO_DA_PECA else ()))
                    m.offsets[novo] = ct.Offset(novo, k, v, velho.base if velho else "eixo_pilar",
                                                tuple(ct.arred(c) for c in p), motivo)
                troca |= {f"no_{lado}": k, f"offset_{lado}": novo, f"mola_{lado}": None}
            if troca:
                m.barras[q] = replace(b, **troca)


def _lamina(b) -> str | None:
    return next((o.motivo for o in b.origem if o.motivo.startswith("lamina:")), None)


def secao_do_lance(barra) -> str:
    """Id da seção inteira do lance de uma barra de pilar: a da própria barra, ou a guardada na origem da faixa."""
    return next((o.motivo[len(MOTIVO_SECAO):] for o in barra.origem if o.motivo.startswith(MOTIVO_SECAO)), barra.secao_id)


def tensor_das_faixas(snap, barras) -> tuple[float, float, float] | None:
    """(∫y², ∫x², ∫xy) da seção do lance em planta, nos eixos globais e no centroide, pelas faixas de um trecho (Steiner);
    None na barra única e na faixa só."""
    um = [b for b in barras if _lamina(b) and b.origem[0].intervalo == barras[0].origem[0].intervalo]
    if len(um) < 2 or any(b.offset_i for b in um):
        return None
    secoes = {s.id: s for s in snap.secoes if s.id in {b.secao_id for b in um}}
    pts = [(snap.no(b.no_i).x, snap.no(b.no_i).y, secoes[b.secao_id], b.v_ref) for b in um]
    area = sum(s.area for _x, _y, s, _v in pts)
    cx, cy = sum(x * s.area for x, _y, s, _v in pts) / area, sum(y * s.area for _x, y, s, _v in pts) / area
    iyy = ixx = ixy = 0.0
    for x, y, s, v in pts:
        dx, dy = v[1], -v[0]                             # direção da faixa: s.iz = ∫ ao longo dela, s.iy na espessura
        iyy += s.area * (y - cy) ** 2 + s.iz * dy * dy + s.iy * dx * dx
        ixx += s.area * (x - cx) ** 2 + s.iz * dx * dx + s.iy * dy * dy
        ixy += s.area * (x - cx) * (y - cy) + (s.iz - s.iy) * dx * dy
    return iyy, ixx, ixy


def expandir(projeto, edificio, m) -> dict[str, tuple[float, list]]:
    """Os lances com «Inércia à torção aproximada» passam de barra única a faixas em `m`
    (`modelo_vi._Montagem`). Preenche `m.nos_de_faixa` (os nós das faixas, em que a laje liga por RIGID) e
    `m.centros_de_faixa` (os nós do centro, que deixam de receber a laje). Devolve {barra do lance: (comprimento,
    [(fração da área, [(ta, tb, barra)])])} para as cargas (`cargas_nas_faixas`)."""
    from estructo import criterios as cr
    from estructo.modelo import pavimento_tipo as pt

    def criterio(chave):
        return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    pilares = {p.id: p for p in edificio.pilares if getattr(p, "pilar_parede", "Não") == OPCAO}
    if not pilares:
        return {}
    l103, l117 = criterio("portico_faixa_comprimento_max"), criterio("portico_faixa_larguras_max")
    ex = _Expansao(m)
    trocadas, memoria = set(), {}
    for b in list(m.barras):
        if b.tipo != "portico" or not b.origem or b.origem[0].motivo != "lance_pilar" \
                or b.origem[0].elemento_id not in pilares:
            continue
        if any(b.liberacoes_i) or any(b.liberacoes_j) or b.mola_i or b.mola_j:
            continue                                     # o tirante biarticulado (D-1813) é uma barra só
        o = b.origem[0]
        chave = (o.elemento_id, m.nos[b.no_j].planta_id, o.ocorrencia)
        if chave not in memoria:
            p = pt.ler(pilares[o.elemento_id], chave[1], o.ocorrencia)
            lance = p.lance(chave[1])
            memoria[chave] = faixas_do_lance(p, lance, l103, l117) if lance is not None else None
            if memoria[chave] is None:
                m.aviso("VI-SEM-FAIXAS", f"{p.nome}: as faixas do pilar-parede não se posicionam na seção do lance; fica a "
                                         "barra única no pórtico com as lajes (D-2930)", p.id)
        faixas = memoria[chave]
        if not faixas:
            continue
        ex.lance(b, faixas)
        trocadas.add(b.id)
        m.nos_do_pilar_em_faixas.setdefault(o.elemento_id, set()).update((b.no_i, b.no_j))
    if not trocadas:
        return {}
    m.barras = [b for b in m.barras if b.id not in trocadas]
    ex.ligar()
    ex.vigas()
    m.nos_de_faixa = {k for lados in ex.no_nivel.values() for lista in lados.values() for k in lista}
    m.centros_de_faixa = {no for no in ex.no_nivel if no not in m.nos_de_faixa}
    m._por_viga = None
    return ex.pedacos


def cargas_nas_faixas(snap: ct.AnalysisSnapshot, pedacos: dict) -> ct.AnalysisSnapshot:
    """As cargas das barras de lance trocadas passam às faixas, na mesma cota, na proporção da área (o peso fica no centro
    de cada faixa e a resultante no centroide, como as lâminas da U.11d)."""
    if not pedacos:
        return snap
    from estructo.analitico.modelo_vi import _cargas_nos_pedacos

    def escala(v, f):
        return None if v is None else tuple(ct.arred(f * c) for c in v)
    campos = {"cargas": ("q",), "cargas_concentradas": ("forca", "momento"), "engastamentos": ("momento", "momento_j"),
              "deformacoes_impostas": ()}
    saida = {c: [x for x in getattr(snap, c) if x.barra_id not in pedacos] for c in campos}
    n = max(len(chains) for _L, chains in pedacos.values())
    for k in range(n):
        frac = {b: chains[k][0] for b, (_L, chains) in pedacos.items() if k < len(chains)}
        ped = {b: (L, chains[k][1]) for b, (L, chains) in pedacos.items() if k < len(chains)}
        parte = replace(snap, **{c: tuple(replace(x, id=f"{x.id}f{k}", **{a: escala(getattr(x, a), frac[x.barra_id]) for a in atr})
                                          for x in getattr(snap, c) if x.barra_id in ped) for c, atr in campos.items()})
        for c, lista in _cargas_nos_pedacos(parte, ped).items():
            saida[c] += lista
    return replace(snap, **{c: tuple(v) for c, v in saida.items()})


__all__ = ["cargas_nas_faixas", "expandir", "faixas_do_lance", "secao_do_lance", "tensor_das_faixas"]
