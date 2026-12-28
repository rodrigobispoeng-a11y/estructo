"""Verificação do edifício em situação de incêndio (NBR 15200), depois do dimensionamento e do detalhamento. Sem Qt.

Não muda dimensionamento nem armadura: lê do `execucao_global.ResultadoGlobal` a seção e as barras adotadas de cada vão
de viga, laje e lance de pilar e as compara com o que o TRRF do projeto pede.

- vigas: método tabular (8.2.1, Tabelas 4 e 5), vão a vão, com o c1 médio das barras do corte do vão (o mesmo do
  detalhe) e a barra de canto;
- lajes: método tabular (8.2.2): maciça sobre vigas (Tabelas 6 e 7), lisa ou cogumelo (8) e nervurada, inclusive a
  treliçada (9 a 11), a espessura pela função corta-fogo e o c1 da armadura de baixo;
- pilares: método analítico (8.3), ou as tabelas por μfi da edição de 2004; o pilar-parede pela Tabela 13, o de uma
  face exposta pela Tabela 12 e o tirante pela Tabela 4 (8.2.4).

O esforço em incêndio é a fração dos esforços últimos sem o vento (8.1, padrão 0,70). μfi = NSd,fi/NRd com o NRd do
critério `incendio_nrd_pilares`: com o momento de 1ª ordem parado, ou na reta da origem com a 2ª ordem local (D-2771).
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from estructo.normas import incendio_15200 as inc

ATENDE, NAO_ATENDE, NAO_VERIFICADO = "Atende", "Não atende", "Não verificado"
VIGAS, LAJES, PILARES = "vigas", "lajes", "pilares"
TITULOS = {VIGAS: "Vigas", LAJES: "Lajes", PILARES: "Pilares"}
ANALITICO, TABELAS_2004 = "Método analítico (TRF)", "Tabelas por μfi (NBR 15200:2004)"
NRD_MOMENTO, NRD_RETA = "Momento de primeira ordem constante", "Força e momento proporcionais"
RELACAO_PAREDE = 5.0              # NBR 6118:2023, 18.5: pilar-parede com h > 5b
_MM = 1000.0


@dataclass(frozen=True)
class Criterios:
    """Os critérios `incendio_*` do edifício (medidas em mm)."""
    multiplicador: float = 0.70
    metodo_pilares: str = TABELAS_2004
    nrd_pilares: str = NRD_MOMENTO
    interpolar: bool = False
    pilares_uma_face: bool = False
    paredes_uma_face: bool = False
    vao_unico_continuo: bool = False
    corta_fogo: bool = True
    acrescimo_lateral: bool = False
    lajes_continuas: bool = False
    nervuras_uma_direcao: bool = False
    reducao_c1: bool = False
    revestimento_vigas: float = 0.0
    revestimento_lajes: float = 0.0
    revestimento_pilares: float = 0.0
    material_vigas: str = "Cal e areia"
    material_lajes: str = "Cal e areia"
    material_pilares: str = "Cal e areia"
    le_intermediario: float = 0.5
    le_ultimo: float = 0.7
    le_nos_moveis: float = 1.0
    limites_metodo_analitico: bool = True

    def revestimento(self, grupo: str) -> float:
        """mm de concreto equivalentes ao revestimento do grupo (8.2)."""
        return getattr(self, f"revestimento_{grupo}") * inc.EFICIENCIA_REVESTIMENTO[getattr(self, f"material_{grupo}")]


def criterios_do_edificio(projeto, edificio) -> Criterios:
    from dataclasses import fields

    from estructo import criterios as cr
    valores = {f.name: cr.valor_efetivo(f"incendio_{f.name}", projeto.criterios, edificio.norma, edificio=edificio.id).valor
               for f in fields(Criterios)}
    return Criterios(**valores)


@dataclass(frozen=True)
class Verificacao:
    """Uma grandeza do elemento contra o mínimo da norma, em mm (min no tempo de resistência)."""
    grandeza: str                 # «b», «bw», «h», «c1», «c1ℓ», «TRF»
    valor: float
    minimo: float
    referencia: str               # tabela ou item
    unidade: str = "mm"

    @property
    def ok(self) -> bool:
        return self.valor >= self.minimo - 0.05


@dataclass(frozen=True)
class ElementoIncendio:
    grupo: str
    elemento_id: str
    pavimento_id: str
    nome: str
    local: str                    # «Vão 1», «Lance 2», «»
    tipo: str                     # «Contínua», «Biapoiada», «Maciça contínua», «Pilar-parede»…
    dimensoes: str                # «15 × 50 cm»
    verificacoes: tuple[Verificacao, ...] = ()
    pendencia: str = ""           # por que não se verificou
    notas: tuple[str, ...] = ()
    dados: tuple = ()             # ((rótulo, valor), ...) do memorial: μfi, ℓef,fi, b′…

    @property
    def situacao(self) -> str:
        if any(not v.ok for v in self.verificacoes):
            return NAO_ATENDE
        return NAO_VERIFICADO if self.pendencia or not self.verificacoes else ATENDE

    @property
    def motivo(self) -> str:
        falhas = [f"{v.grandeza} = {_n(v.valor)} {v.unidade}, mínimo {_n(v.minimo)} ({v.referencia})"
                  for v in self.verificacoes if not v.ok]
        return "; ".join(falhas) or self.pendencia


@dataclass
class ResultadoIncendio:
    trrf: int
    criterios: Criterios = field(default_factory=Criterios)
    elementos: list[ElementoIncendio] = field(default_factory=list)

    def do_grupo(self, grupo: str) -> list[ElementoIncendio]:
        return [e for e in self.elementos if e.grupo == grupo]

    def contagem(self, grupo: str | None = None) -> dict[str, int]:
        return {s: sum(1 for e in self.elementos if e.situacao == s and grupo in (None, e.grupo))
                for s in (NAO_ATENDE, NAO_VERIFICADO, ATENDE)}

    @property
    def situacao(self) -> str:
        c = self.contagem()
        return NAO_ATENDE if c[NAO_ATENDE] else NAO_VERIFICADO if c[NAO_VERIFICADO] or not self.elementos else ATENDE


def _n(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}".replace(".", ",")


def _cm(v_m: float) -> str:
    return f"{v_m * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",")


# --------------------------------------------------------------------------------------------------------- vigas
def c1_medio(barras, largura: float) -> float:
    """c1m (mm) de 8.2.1: o menor entre a média das distâncias ao fundo e a das distâncias à face lateral mais próxima,
    ponderadas pela área. `barras`: [(x, y, φ mm)] em mm, x da face esquerda e y do fundo."""
    area = sum(phi ** 2 for _x, _y, phi in barras)
    fundo = sum(y * phi ** 2 for _x, y, phi in barras) / area
    lado = sum(min(x, largura - x) * phi ** 2 for x, _y, phi in barras) / area
    return min(fundo, lado)


def camadas(barras) -> int:
    return len({round(y / 8.0) for _x, y, _phi in barras}) if barras else 0


def verificar_viga(trrf: int, b: float, continua: bool, barras, revestimento: float = 0.0, *, alma: float | None = None,
                   canto_maior: bool = False, acrescimo_lateral: bool = True,
                   interpolar: bool = True) -> tuple[Verificacao, ...]:
    """Um vão retangular (8.2.1), com aquecimento em três faces. `b` em mm, `barras` da face inferior (`c1_medio`).
    `canto_maior`: a barra de canto tem uma bitola a mais que a necessária (dispensa o acréscimo lateral).
    `acrescimo_lateral` False: não cobra os 10 mm da barra de canto (critério, D-2773). `interpolar`: o c1
    entre duas larguras da tabela (critério, D-2777). `alma`: mm, a parede mais fina da peça pré-moldada (D-2923)."""
    tab = "Tabela 5" if continua else "Tabela 4"
    be = (alma or b) + 2.0 * revestimento
    m = inc.viga(trrf, be, continua, interpolar)
    saida = [Verificacao("b", be, m.b, tab), Verificacao("bw", be, float(inc.VIGA_BW_MIN[trrf]), tab)]
    if barras:
        saida.append(Verificacao("c1", c1_medio(barras, b) + revestimento, m.c1, tab))
        if acrescimo_lateral and inc.viga_pede_acrescimo_lateral(trrf, be, continua, camadas(barras)) and not canto_maior:
            lado = min(min(x, b - x) for x, _y, _phi in barras) + revestimento
            saida.append(Verificacao("c1ℓ", lado, m.c1 + inc.ACRESCIMO_LATERAL, "8.2.1"))
    return tuple(saida)


_BITOLAS = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0, 40.0)


def _canto_maior(barras, as_calc: float) -> bool:
    """8.2.1: as barras de canto têm a bitola imediatamente superior à calculada se, com a bitola abaixo nos dois cantos,
    o vão ainda cobre As,calc (cm²)."""
    if len(barras) < 2:
        return False
    xs = sorted(barras, key=lambda p: (round(p[1]), p[0]))
    fundo = [p for p in xs if p[1] <= xs[0][1] + 8.0]
    cantos = [fundo[0], fundo[-1]]
    total = sum(math.pi * (p[2] / 10.0) ** 2 / 4.0 for p in barras)
    for p in cantos:
        abaixo = max((x for x in _BITOLAS if x < p[2] - 1e-6), default=0.0)
        total -= math.pi * (p[2] ** 2 - abaixo ** 2) / 400.0
    return total >= as_calc - 1e-9


def _viga(vp, pav_id: str, trrf: int, cr: Criterios) -> list[ElementoIncendio]:
    from estructo.vigas import armacao as am
    en, d = vp.entrada, vp.dimensionamento
    base = dict(grupo=VIGAS, elemento_id=vp.viga_id, pavimento_id=pav_id, nome=vp.nome)
    if en is None or not vp.ok or vp.armacao is None:
        dim = f"{_cm(en.b)} × {_cm(en.h)} cm" if en is not None else "—"
        return [ElementoIncendio(local="", tipo="Viga", dimensoes=dim, pendencia="viga sem dimensionamento", **base)]
    cortes = {}
    for c in am.cortes(vp.armacao, d):
        cortes.setdefault(c.secao, []).append(c)
    as_calc = {s.rotulo: float(s.resultado.as_calc) for s in d.flexao}
    internos = [v for v in en.vaos if not v.balanco]
    continua = len(en.vaos) > 1 or cr.vao_unico_continuo
    rev = cr.revestimento(VIGAS)
    alma = en.peca.bw / en.peca.paredes * _MM if en.peca is not None and en.peca.bw else None
    saida = []
    for v in en.vaos:
        rotulo = f"Vão {v.indice}"
        secoes = [(b, h) for _a, _z, b, h in en.subtrechos(v)] if en.secoes else [(en.b, en.h)]
        b, h = min(s[0] for s in secoes), min(s[1] for s in secoes)
        verifs, notas = (), []
        balanco = v not in internos
        for c in ([] if balanco else cortes.get(rotulo, [])):
            barras = [(p.x * 10.0, p.y * 10.0, p.phi) for p in c.barras if p.y < c.h / 2.0]
            vs = verificar_viga(trrf, c.bw * 10.0, continua, barras, rev, alma=alma,
                                canto_maior=_canto_maior(barras, as_calc.get(rotulo, math.inf)),
                                acrescimo_lateral=cr.acrescimo_lateral, interpolar=cr.interpolar)
            if not verifs or _folga(vs) < _folga(verifs):
                verifs = vs
        if not verifs:
            verifs = verificar_viga(trrf, b * _MM, continua, (), rev, interpolar=cr.interpolar, alma=alma)
            if balanco:
                notas.append("Balanço: a armadura de tração fica em cima, fora da face exposta; vale a largura.")
        pendencia = "" if balanco or any(x.grandeza == "c1" for x in verifs) else "vão sem barras no corte"
        if vp.protensao is not None:
            pendencia = "viga protendida: o c1 das armaduras ativas não é verificado"
        saida.append(ElementoIncendio(local=rotulo, tipo="Contínua" if continua else "Biapoiada",
                                      dimensoes=f"{_cm(b)} × {_cm(h)} cm", verificacoes=verifs, pendencia=pendencia,
                                      notas=tuple(notas), **base))
    return saida


def _folga(verifs) -> float:
    return min((v.valor / v.minimo for v in verifs if v.minimo > 0), default=math.inf)


# --------------------------------------------------------------------------------------------------------- lajes
def _c1_nervura(arranjo, c1v: float, b: float, cobrimento: float) -> float:
    """c1m (mm) das barras de uma nervura: o menor entre a distância ao fundo e a média das distâncias laterais. `b`,
    `c1v` e `cobrimento` em mm."""
    n = arranjo.n if not arranjo.empilhadas else 1
    if n <= 1:
        return min(c1v, b / 2.0)
    canto = cobrimento + arranjo.phi / 2.0
    xs = [canto + (b - 2.0 * canto) * k / (n - 1) for k in range(n)]
    return min(c1v, sum(min(x, b - x) for x in xs) / n)


def _largura_no_cg(nervura, direcao: str, capa: float, z: float, padrao: float) -> float:
    """m: a largura da nervura na altura z do centro das barras (Tabelas 9 e 10, nota a), da fôrma inclinada."""
    from estructo.modelo.formas_nervura import secao_da_nervura
    try:
        s = secao_da_nervura(nervura.forma, direcao, capa)
        altura = float(nervura.forma.altura)
    except (AttributeError, ValueError):
        return padrao
    if s is None or altura <= 0:
        return padrao
    f = min(max(z / altura, 0.0), 1.0)
    return s.bw_inferior + (s.bw_superior - s.bw_inferior) * f


def _capa(trrf: int, hf: float, corta_fogo: bool, uma_direcao: bool, continua: bool, rev: float) -> list[Verificacao]:
    if not corta_fogo:
        return []
    minimo = inc.LAJE_APOIADA[trrf][0]
    ref = "Tabela 6, capa" if uma_direcao else "Tabela 10, capa" if continua else "Tabela 9, capa"
    return [Verificacao("h", hf * _MM + rev, float(minimo), ref)]


def _protendidas(pav) -> set[str]:
    """Ids das lajes com protensão: as cobertas pelas RPUs; cabo avulso (sem RPU) deixa em aberto as da planta toda."""
    if any(not c.rpu_id for c in pav.cabos_laje):
        return {la.id for la in pav.lajes}
    if not pav.rpus:
        return set()
    from types import SimpleNamespace

    from estructo.lajes.pavplus import lajes_sob_a_rpu
    from estructo.modelo.protensao_lajes import contorno
    saida = set()
    for rpu in pav.rpus:
        c = contorno(rpu) if len(rpu.pontos) >= 2 else []
        linhas = [rpu.pontos]
        if c:                                               # a borda da faixa, 1 % para dentro: a laje só encostada não conta
            cx, cy = (sum(q[k] for q in c) / len(c) for k in (0, 1))
            linhas.append([(cx + 0.99 * (x - cx), cy + 0.99 * (y - cy)) for x, y in [*c, c[0]]])
        for linha in linhas:
            saida |= {la.id for la in lajes_sob_a_rpu(pav, SimpleNamespace(pontos=linha), pav.lajes)}
    return saida


def _lam_em_planta(pa) -> float:
    """ℓy/ℓx da Tabela 6: a norma define as dimensões em planta da laje, aqui entre as faces dos apoios (D-2776)."""
    vaos = sorted(b - a for a, b in map(pa.faces, "xy"))
    return vaos[1] / vaos[0] if vaos[0] > 0 else pa.lam


def _laje(lp, laje, pav_id: str, trrf: int, cr: Criterios) -> ElementoIncendio:
    base = dict(grupo=LAJES, elemento_id=lp.laje_id, pavimento_id=pav_id, nome=lp.nome, local="")
    pa, d, rev = lp.painel, lp.dimensionamento, cr.revestimento(LAJES)
    if getattr(lp, "alveolar", None) is not None and not lp.erro:
        return ElementoIncendio(tipo="Laje", dimensoes="—", pendencia="laje alveolar: o tempo de resistência é o do fabricante", **base)
    if getattr(lp, "pi", None) is not None and not lp.erro:
        return ElementoIncendio(tipo="Laje", dimensoes="—", pendencia="laje π: confira a espessura da mesa com a capa e a largura da nervura "
                                "pela NBR 15200", **base)
    if lp.erro or pa is None or d is None:
        return ElementoIncendio(tipo="Laje", dimensoes="—", pendencia=lp.erro or "laje sem dimensionamento", **base)
    if getattr(lp, "passiva_rpus", None) is not None:
        return ElementoIncendio(tipo="Protendida", dimensoes=f"h = {_cm(pa.h)} cm",
                                pendencia="laje protendida: o c1 das armaduras ativas não é verificado", **base)
    from estructo.lajes.macica_recortada import apoios_da_laje
    apoios = apoios_da_laje(lp)
    continua, cob = any(getattr(a, "vizinha_id", "") for a in apoios), float(d.parametros.cobrimento)
    if lp.nervurada is not None or lp.trelicada is not None:
        verifs: list[Verificacao] = []
        nerv = getattr(laje, "nervura", None)
        if lp.trelicada is not None:
            tr, cob = lp.trelicada, float(d.parametros.cobrimento_da_vigota)
            uma, hf, h, tipo = True, tr.secao.hf, tr.secao.h, "Treliçada"
            piores = []
            for v in tr.vigotas:
                n_ad, phi_ad = v.adicional
                areas = [(2, tr.trelica.phi_inferior)] + ([(n_ad, phi_ad)] if n_ad else [])
                at = sum(n * p ** 2 for n, p in areas)
                c1v = sum(n * p ** 2 * (cob * _MM + p / 2.0) for n, p in areas) / at
                piores.append((min(c1v, tr.secao.bw_inferior * _MM / 2.0), tr.secao.bw_inferior * _MM))
        else:
            nv = lp.nervurada
            uma, tipo = bool(nv.unidirecional), "Nervurada"
            secoes = [nv.secoes[k] for k in nv.nervuras if k in nv.secoes and nv.nervuras[k]]
            hf, h = min(s.hf for s in secoes), max(s.h for s in secoes)
            piores = []
            for direcao, ns in nv.nervuras.items():
                s = nv.secoes.get(direcao)
                for n in ns:
                    if n.faixa or s is None or not n.arranjo.n:
                        continue
                    z = s.h - n.d
                    b = _largura_no_cg(nerv, direcao, s.hf, z, s.bw_inferior)
                    piores.append((_c1_nervura(n.arranjo, z * _MM, b * _MM, cob * _MM), b * _MM))
        uma = uma and cr.nervuras_uma_direcao               # D-2774: sem o critério, as tabelas 9 e 10 valem para todas
        verifs += _capa(trrf, hf, cr.corta_fogo, uma, continua, rev)
        if piores:
            tab = "Tabela 11" if uma else "Tabela 10" if continua else "Tabela 9"
            casos = []
            for c1, b in piores:
                be = b + 2.0 * rev
                m = inc.nervura(trrf, be, continua, uma, cr.interpolar)
                casos.append((Verificacao("b", be, m.b, tab), Verificacao("c1", c1 + rev, m.c1, tab)))
            verifs += min(casos, key=_folga)
        return ElementoIncendio(tipo=f"{tipo} {'em uma direção' if uma else 'contínua' if continua else 'apoiada'}",
                                dimensoes=f"h = {_cm(h)} ({_cm(hf)} de capa) cm", verificacoes=tuple(verifs),
                                pendencia="" if piores else "nervuras sem armadura", **base)
    # maciça
    from estructo.lajes import dimensionamento as dm
    h = float(pa.h) * _MM + rev
    camadas_ = [c for c in d.camadas if c.face == dm.INFERIOR and c.d > 0]
    lisa = bool(lp.faixas_pilar)
    uma = pa.uma_direcao or any(not ap.viga_id for ap in apoios)      # Tabela 6, nota b: apoio nas quatro bordas
    if lisa:
        m, tab, tipo = inc.laje_lisa(trrf), "Tabela 8", "Maciça lisa"
        h -= rev                                    # 8.2: o revestimento não conta na espessura da laje lisa
    elif continua and cr.lajes_continuas and uma == pa.uma_direcao:
        m, tab, tipo = inc.laje_continua(trrf), "Tabela 7", "Maciça contínua"
    else:
        lam = _lam_em_planta(pa)
        m = inc.laje_apoiada(trrf, lam, uma)
        tab, tipo = "Tabela 6", "Maciça apoiada"
    verifs = [Verificacao("h", h, m.b, tab)] if cr.corta_fogo or lisa else []
    if camadas_:
        c = min(camadas_, key=lambda x: pa.h - x.d)
        minimo, notas = m.c1, ()
        if cr.reducao_c1 and tab == "Tabela 6" and (uma or lam > 2.0) and c.as_efetiva > 0:
            delta = inc.reducao_c1(cr.multiplicador, c.as_calc / c.as_efetiva)
            if delta > 0.05:
                minimo, notas = m.c1 - delta, (f"c1 mínimo reduzido de {_n(delta)} mm pela folga de armadura (8.2).",)
        verifs.append(Verificacao("c1", (pa.h - c.d) * _MM + rev, minimo, tab))
        return ElementoIncendio(tipo=tipo, dimensoes=f"h = {_cm(pa.h)} cm", verificacoes=tuple(verifs), notas=notas,
                                **base)
    return ElementoIncendio(tipo=tipo, dimensoes=f"h = {_cm(pa.h)} cm", verificacoes=tuple(verifs),
                            pendencia="laje sem armadura de baixo", **base)


# --------------------------------------------------------------------------------------------------------- pilares
def _distancia_ao_contorno(x: float, y: float, contornos) -> float:
    menor = math.inf
    for cont in contornos:
        for (x0, y0), (x1, y1) in zip(cont, list(cont[1:]) + [cont[0]]):
            dx, dy = x1 - x0, y1 - y0
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 == 0.0 else min(1.0, max(0.0, ((x - x0) * dx + (y - y0) * dy) / l2))
            menor = min(menor, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return menor


def fator_na_reta(secao, n: float, mx: float, my: float, menor_que: float = math.inf) -> float:
    """k ≥ 0 tal que k·(N, Mx, My) está na superfície resistente (ELU, γm normal): NRd = k·N. Devolve `menor_que` quando k
    não é menor que ele (só interessa a pior seção)."""
    from estructo.concreto.secao.elu import aproveitamentos_n_constante as apr

    def dentro(k: float) -> bool:
        return apr(secao, k * n, ((k * mx, k * my),))[0] <= 1.0
    if math.isfinite(menor_que) and dentro(menor_que):
        return menor_que
    lo, hi = 0.0, menor_que if math.isfinite(menor_que) else 1.0
    while dentro(hi):
        lo, hi = hi, 2.0 * hi
        if hi > 1024.0:
            return hi
    while hi - lo > 1e-3 * hi:
        k = 0.5 * (lo + hi)
        lo, hi = (k, hi) if dentro(k) else (lo, k)
    return 0.5 * (lo + hi)


def fator_no_momento(secao, n: float, mx: float, my: float, menor_que: float = math.inf) -> float:
    """k ≥ 1 tal que (k·N, Mx, My) está na superfície resistente, com os momentos parados: NRd = k·N (D-2771). Seção que
    já não resiste com N: vale `fator_na_reta`. Devolve `menor_que` quando k não é menor que ele."""
    from estructo.concreto.secao.elu import aproveitamentos_n_constante as apr

    def dentro(k: float) -> bool:
        return apr(secao, k * n, ((mx, my),))[0] <= 1.0
    if not dentro(1.0):
        return fator_na_reta(secao, n, mx, my, menor_que)
    if math.isfinite(menor_que) and dentro(menor_que):
        return menor_que
    lo, hi = 1.0, menor_que if math.isfinite(menor_que) else 2.0
    while dentro(hi):
        lo, hi = hi, 2.0 * hi
        if hi > 65536.0:
            return hi
    while hi - lo > 1e-3 * hi:
        k = 0.5 * (lo + hi)
        lo, hi = (k, hi) if dentro(k) else (lo, k)
    return 0.5 * (lo + hi)


def combinacoes_sem_vento(portico) -> set[str] | None:
    """Nomes das combinações últimas do pórtico sem caso de vento; None sem o pórtico."""
    if not portico:
        return None
    from estructo.fundacoes.planta_cargas import tipos_dos_casos
    from estructo.fundacoes.blocos import cargas as cb
    tipos = tipos_dos_casos(portico[0])
    return {c.nome for c in portico[2] if not any(f and tipos.get(k) == cb.VENTO for k, f in c.parcelas)}


def _na_situacao(combinacao: str, sem_vento) -> bool:
    """A combinação do lance vem com sufixo quando sai de outro par do pórtico («ELU1 (transição enrijecida)») e
    com a posição da carga concentrada do piso («ELU1 com carga concentrada em V1 a 2,00 m», D-4220)."""
    from estructo.analitico.carga_concentrada_piso import sem_a_posicao
    combinacao = sem_a_posicao(combinacao)
    if sem_vento is None or combinacao in sem_vento:
        return True
    partes = combinacao.split(" (")
    return any(" (".join(partes[:k]) in sem_vento for k in range(1, len(partes)))


def _dimensoes(la, secao) -> tuple[float, float, float]:
    """(b, h, Ac) em m: a menor e a maior dimensão e a área. No L e no U b é a espessura da aba (`b_min` de 13.2.3)."""
    area = float(secao.momentos_de_area()[0])
    b, h = min(la.b, la.h), max(la.b, la.h)
    b_min = getattr(la.resultado.dimensoes, "b_min", None)
    return float(b_min) if b_min else b, h, area


def _lance(p, la, numero: int, ultimo: bool, trrf: int, cr: Criterios, sem_vento) -> ElementoIncendio:
    base = dict(grupo=PILARES, elemento_id=p.pilar_id, pavimento_id=la.lance_id.partition("#")[0], nome=p.nome,
                local=f"Lance {numero} ({la.nivel})")
    if la.erro is not None:
        return ElementoIncendio(tipo="Pilar", dimensoes=f"{_cm(la.b)} × {_cm(la.h)} cm", pendencia=la.erro, **base)
    r = la.resultado
    secao, arr, rev = r.escolha.secao, r.escolha.arranjo, cr.revestimento(PILARES)
    b, h, area = _dimensoes(la, secao)
    dim = f"{_cm(la.b)} × {_cm(la.h)} cm"
    c1 = min(_distancia_ao_contorno(q.x, q.y, secao.contornos) for q in secao.barras) * _MM + rev
    usadas = [v.secao for v in r.escolha.resultado.verificadas
              if _na_situacao(v.secao.combinacao, sem_vento)]
    usadas = usadas or [v.secao for v in r.escolha.resultado.verificadas]
    n_max, n_min = max(s.n for s in usadas), min(s.n for s in usadas)
    primeira = [e for e in la.esforcos if e.N > 0.0 and _na_situacao(e.combinacao, sem_vento)]
    if n_max <= 0.0:                                        # tirante (8.2.4): Tabela 4 e área ≥ 2·bmín²
        m = inc.viga(trrf, b * _MM, False, cr.interpolar)
        return ElementoIncendio(tipo="Tirante", dimensoes=dim, verificacoes=(
            Verificacao("b", b * _MM, m.b, "Tabela 4"), Verificacao("c1", c1, m.c1, "Tabela 4"),
            Verificacao("Ac", area * 1e4, 2.0 * m.b ** 2 / 100.0, "8.2.4", "cm²")), **base)
    k = math.inf
    nsd = n_max
    if cr.nrd_pilares == NRD_MOMENTO and primeira:          # sem a 2ª ordem local e sem o momento mínimo
        pontos, fator = {(e.N, e.Mx, e.My) for e in primeira}, fator_no_momento
    else:
        pontos, fator = {(s.n, s.mx, s.my) for s in usadas if s.n > 0.0}, fator_na_reta
    for n, mx, my in sorted(pontos, key=lambda q: (-q[0], q)):
        novo = fator(secao, n, mx, my, k)
        if novo < k:
            k, nsd = novo, n
    mi = cr.multiplicador / k if k > 0 else math.inf
    dados = [("NSd,fi (kN)", _n(cr.multiplicador * nsd)), ("NRd (kN)", _n(k * nsd)), ("μfi", f"{mi:.2f}".replace(".", ","))]
    notas = ("Há combinação com tração no lance: confira também como tirante (8.2.4).",) if n_min < 0.0 else ()
    if h > RELACAO_PAREDE * b + 1e-9:
        faces = 1 if cr.paredes_uma_face else 2
        try:
            m = inc.pilar_parede(trrf, mi, faces)
        except inc.ForaDaTabela as erro:
            return ElementoIncendio(tipo="Pilar-parede", dimensoes=dim, notas=notas, dados=tuple(dados),
                                    pendencia=f"{erro} (Tabela 13)", **base)
        return ElementoIncendio(tipo="Pilar-parede", dimensoes=dim, notas=notas, dados=tuple(dados), verificacoes=(
            Verificacao("b", b * _MM, m.b, "Tabela 13"), Verificacao("c1", c1, m.c1, "Tabela 13")), **base)
    if cr.metodo_pilares == TABELAS_2004 or cr.pilares_uma_face:
        antiga = cr.metodo_pilares == TABELAS_2004
        try:
            m = inc.pilar_uma_face(trrf, antiga) if cr.pilares_uma_face else inc.pilar_2004(trrf, mi)
        except inc.ForaDaTabela as erro:
            return ElementoIncendio(tipo="Pilar", dimensoes=dim, notas=notas, dados=tuple(dados), pendencia=str(erro), **base)
        ref = "NBR 15200:2004" if antiga else "Tabela 12"
        return ElementoIncendio(tipo="Pilar", dimensoes=dim, notas=notas, dados=tuple(dados), verificacoes=(
            Verificacao("b", b * _MM, m.b, ref), Verificacao("c1", c1, m.c1, ref)), **base)
    # 8.3
    le = la.cota_topo - la.cota_base                        # piso a piso, a favor da segurança (D-2775)
    gz = max((e.gama_z for e in la.esforcos if e.gama_z is not None), default=None)
    moveis = gz is not None and gz > inc.GAMA_Z_NOS_FIXOS + 1e-9
    mult = cr.le_nos_moveis if moveis else cr.le_ultimo if ultimo else cr.le_intermediario
    lef = mult * le
    bl = inc.b_linha(area * _MM ** 2, b * _MM, h * _MM)
    t = inc.tempo_do_pilar(mi, c1, lef, bl, arr.n_barras)
    e1 = max((math.hypot(e.Mx, e.My) / e.N for e in primeira), default=0.0)
    limites = inc.limites_do_pilar(taxa=r.taxa, c1=c1, bl=bl, e=e1, b=b, lef_fi=lef, gama_z=gz)
    dados += [("ℓef,fi (m)", f"{lef:.2f}".replace(".", ",")), ("b′ (mm)", _n(bl)), ("c1 (mm)", _n(c1)),
              ("Rμ", _n(t.r_mi)), ("Ra", _n(t.r_a)), ("Rℓ", _n(t.r_l)), ("Rb", _n(t.r_b)), ("Rn", _n(t.r_n))]
    pendencia = ("fora dos limites do método analítico (8.3): " + "; ".join(limites)
                 if limites and cr.limites_metodo_analitico else "")
    if limites and not cr.limites_metodo_analitico:
        notas += ("Fora dos limites do método analítico (8.3): " + "; ".join(limites) + ".",)
    return ElementoIncendio(tipo="Pilar", dimensoes=dim, notas=notas, dados=tuple(dados), pendencia=pendencia,
                            verificacoes=(Verificacao("TRF", t.trf, float(trrf), "8.3", "min"),), **base)


# --------------------------------------------------------------------------------------------------------- edifício
def verificar_edificio(projeto, edificio, resultado, *, checar: Callable[[], None] | None = None,
                       criterios: Criterios | None = None) -> ResultadoIncendio:
    """Verifica o que `resultado` (`execucao_global.ResultadoGlobal`) traz dimensionado, com o TRRF do projeto."""
    trrf = int(projeto.incendio.trrf)
    if trrf not in inc.TRRF_TABELADO:
        raise ValueError("TRRF não informado: escolha-o em Projeto, Incêndio." if not trrf else
                         f"TRRF de {trrf} min fora das tabelas da NBR 15200 (30, 60, 90, 120 e 180 min).")
    cr = criterios or criterios_do_edificio(projeto, edificio)
    from estructo.desenho.montagem import chave_natural
    ordem = [p.id for p in sorted(edificio.pavimentos, key=lambda p: -p.cota)]
    r = ResultadoIncendio(trrf, cr)
    lajes = {(p.id, la.id): la for p in edificio.pavimentos for la in getattr(p, "lajes", None) or []}
    for pid in ordem:
        proc = resultado.vigas.get(pid)
        for vp in sorted(proc.vigas.values(), key=lambda v: chave_natural(v.nome)) if proc is not None else ():
            r.elementos += _viga(vp, pid, trrf, cr)
        if checar is not None:
            checar()
    plantas = {p.id: p for p in edificio.pavimentos}
    for pid in ordem:
        proc = resultado.lajes.get(pid)
        ativas = _protendidas(plantas[pid]) if proc is not None and pid in plantas else set()
        for lp in sorted(proc.lajes.values(), key=lambda x: chave_natural(x.nome)) if proc is not None else ():
            if getattr(lp, "radier", False):              # fundação: fora da verificação, como sapatas e blocos
                continue
            e = _laje(lp, lajes.get((pid, lp.laje_id)), pid, trrf, cr)
            if lp.laje_id in ativas and not e.pendencia:
                e = replace(e, pendencia="laje protendida: o c1 das armaduras ativas não é verificado")
            r.elementos.append(e)
    if resultado.pilares is not None:
        sem_vento = combinacoes_sem_vento(resultado.pilares.portico)
        for p in resultado.pilares.ordenados():
            lances = sorted(p.lances, key=lambda la: la.cota_base)
            for k, la in enumerate(lances, 1):
                r.elementos.append(_lance(p, la, k, k == len(lances), trrf, cr, sem_vento))
            if checar is not None:
                checar()
    return r
