"""Resumos de lajes, muros de arrimo e cortinas para os Relatórios (frente «Apresentação dos resultados», R.4). Sem Qt.

Pedido do Eng. Rodrigo (28/11/2026, 11h29 a 11h39 Cuiabá): um relatório por grupo com o aproveitamento e as taxas, no
padrão dos relatórios de grupo do TQS (uma linha por elemento, barra do aproveitamento, «Não ok» em vermelho, clique
para o detalhe). Este módulo só LÊ o que cada processamento validado devolveu; nada é recalculado:

- lajes: `lajes.processamento.LajeProcessada` (camadas por metro, vigotas da treliçada, nervuras da nervurada); a razão
  de cada armadura é As,nec/As,ef, com As,nec = máx(As,calc; As,mín) (NBR 6118:2023, 17.3.5.2.1 e 19.3.3.2) e As,ef a
  da bitola e do espaçamento adotados (ou da treliça + adicional, ou do arranjo da nervura);
- muros: `fundacoes.muros.central.ResultadoMuro` (estabilidade por etapa e dimensionamento pelo motor do MuroCalc). O
  aproveitamento de cada verificação é a razão que o próprio motor compara: nos fatores de segurança (tombamento,
  deslizamento, capacidade de carga; NBR 11682 e NBR 6122:2022) η = FS mínimo / FS obtido; em e/B e σmáx (NBR 6122:2022,
  7.6) e nas verificações de dimensionamento (flexão, cortante, fissuração, armaduras construtivas; NBR 6118:2023, 17.2,
  19.4.1, 17.3.3, 20.1) η = solicitação / resistência (o par valor/limite do motor nessa ordem);
- cortinas: `fundacoes.cortinas.dimensionamento.ResultadoCortina` (trechos, verificações estruturais e geotécnicas do
  motor da cortina). O sentido da comparação vem do próprio texto do motor («≤?» ou «≥?»): η = valor/limite no
  primeiro, limite/valor no segundo; deslocamento do topo: δ / limite de reprovação (3·H/200 no padrão do app).

Unidades internas (kN, m, kPa, cm² nas armaduras por metro das lajes); a página converte para a da tela (tf).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

TIPO_MACICA, TIPO_TRELICADA, TIPO_NERVURADA, TIPO_ALVEOLAR, TIPO_PI, TIPO_PROTENDIDA = "Maciça", "Treliçada", "Nervurada", "Alveolar", "Painel π", "Protendida"


def _razao(num, den) -> float | None:
    """num/den com os dois positivos e finitos; senão None (a página mostra «—»)."""
    try:
        a, b = float(num), float(den)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(a) and math.isfinite(b)) or b <= 0 or a < 0:
        return None
    return a / b


def _mm(phi: float) -> str:
    return f"{float(phi):g}".replace(".", ",")


# ================================================================================================ lajes
@dataclass(frozen=True)
class ArmaduraLajeRel:
    """Uma armadura da laje por metro (camada) ou por peça (vigota, nervura)."""
    rotulo: str                  # «Positivo x», «Negativo sobre V3 (L1–L2)», «Vigota VT1A», «Nervura x, y = 1,20 m»
    face: str                    # «inferior» / «superior»
    direcao: str                 # direção das barras
    md: float                    # kN·m/m na camada; kN·m na peça
    as_calc: float               # cm²/m (camada) ou cm² (peça)
    as_min: float
    as_ef: float
    armadura: str                # «ø8 c/15», «TG8L + 1 ø10», «2 ø10»
    ok: bool
    por_metro: bool = True
    d: float | None = None       # m
    vsd: float | None = None     # kN, peça (vigota, nervura)
    vrd1: float | None = None    # kN
    estribos: bool = False       # nervura com VSd > VRd1 armada com estribos (19.4.2, D-501): o cortante atende

    @property
    def as_nec(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def razao(self) -> float | None:
        """As,nec/As,ef (≤ 1 atende)."""
        if self.as_ef <= 1e-12:
            return None if self.as_nec <= 1e-12 else math.inf
        return self.as_nec / self.as_ef

    @property
    def cortante(self) -> float | None:
        """VSd/VRd1 da peça (sem armadura transversal, 19.4.1)."""
        return _razao(abs(self.vsd), self.vrd1) if self.vsd is not None and self.vrd1 else None


@dataclass(frozen=True)
class ResumoLaje:
    laje_id: str
    nome: str
    pavimento_id: str
    tipo: str = TIPO_MACICA
    h: float | None = None              # m
    vao_x: float | None = None          # m, entre eixos
    vao_y: float | None = None
    lam: float | None = None
    uma_direcao: bool = False
    armaduras: tuple = ()               # ArmaduraLajeRel
    erro: str | None = None
    avisos: tuple = ()
    pi: object = None                   # PRE.23: `paineis_pi.VerificacaoPi`
    alveolar: object = None             # PRE.8b: `paineis_alveolares.VerificacaoLaje`

    def _pior(self, filtro) -> ArmaduraLajeRel | None:
        cand = [a for a in self.armaduras if filtro(a) and a.razao is not None]
        return max(cand, key=lambda a: a.razao, default=None)

    def positivo(self, direcao: str) -> ArmaduraLajeRel | None:
        """A armadura inferior mais aproveitada com barras na `direcao` (camada, vigota ou nervura)."""
        return self._pior(lambda a: a.face == "inferior" and a.direcao == direcao)

    @property
    def negativo(self) -> ArmaduraLajeRel | None:
        return self._pior(lambda a: a.face == "superior")

    @property
    def ok(self) -> bool:
        return self.erro is None and all(a.ok for a in self.armaduras)


def _rotulo_camada(cam, painel) -> str:
    from estructo.lajes import dimensionamento as dm
    if cam.face == dm.INFERIOR:
        return f"Positivo {cam.direcao}"
    if cam.papel == dm.NEGATIVA_INTERNA:
        return f"Negativo interno {cam.direcao} ({cam.regra_min.split('; ')[-1]})"
    ap = (getattr(painel, "apoios", None) or {}).get(cam.lado)
    sobre = f" sobre {ap.viga}" if ap is not None and getattr(ap, "viga", "") else ""
    if any(n for _t0, _t1, n in getattr(cam, "regioes", ())):              # D-2643: uma linha por faixa do mesmo apoio
        sobre += ", faixa sem cubetas"
    if cam.papel == dm.NEGATIVA_CONTINUIDADE:
        viz = f" (com {ap.vizinha})" if ap is not None and getattr(ap, "vizinha", "") else ""
        return f"Negativo de continuidade{sobre}{viz}"
    return f"Negativo de borda {cam.lado}{sobre}"


def _camada(cam, painel, rotulo: str = "") -> ArmaduraLajeRel:
    esp = round(float(cam.espacamento) * 100)
    return ArmaduraLajeRel(rotulo or _rotulo_camada(cam, painel), cam.face, cam.direcao, float(cam.md), float(cam.as_calc),
                           float(cam.as_min), float(cam.as_efetiva),
                           f"ø{_mm(cam.bitola)} c/{esp}" if cam.bitola and esp else "—", bool(cam.ok),
                           d=float(cam.d) if cam.d else None)


def resumo_da_laje(lp, pavimento_id: str = "") -> ResumoLaje:
    """O que a página da laje mostra, lido de `lajes.processamento.LajeProcessada`."""
    pa = lp.painel
    geo = {}
    if pa is not None:
        geo = dict(h=float(pa.h), vao_x=float(pa.vao_x), vao_y=float(pa.vao_y), lam=float(pa.lam),
                   uma_direcao=bool(pa.uma_direcao))
    tr, nv = getattr(lp, "trelicada", None), getattr(lp, "nervurada", None)
    tipo = TIPO_TRELICADA if tr is not None else TIPO_NERVURADA if nv is not None else \
        TIPO_PROTENDIDA if getattr(lp, "passiva_rpus", None) is not None else TIPO_MACICA
    if getattr(lp, "alveolar", None) is not None:
        return ResumoLaje(lp.laje_id, lp.nome, pavimento_id, TIPO_ALVEOLAR, h=lp.altura_alveolar, erro=lp.erro,
                          avisos=tuple(lp.avisos), alveolar=lp.alveolar)
    if getattr(lp, "pi", None) is not None:
        return ResumoLaje(lp.laje_id, lp.nome, pavimento_id, TIPO_PI, h=lp.altura_alveolar, erro=lp.erro, avisos=tuple(lp.avisos), pi=lp.pi)
    if lp.dimensionamento is None or lp.erro:
        return ResumoLaje(lp.laje_id, lp.nome, pavimento_id, tipo, erro=lp.erro or "laje sem dimensionamento",
                          avisos=tuple(lp.avisos), **geo)
    arm: list[ArmaduraLajeRel] = []
    if tr is not None:
        geo["h"] = float(tr.secao.h)
        for t in tr.tipos:
            vs = [v for v in tr.vigotas if v.coord in t.coords]
            if not vs:
                continue
            pior = max(vs, key=lambda v: v.as_necessaria / max(v.as_resistente, 1e-12))
            vmax = max(vs, key=lambda v: abs(v.v))
            n, phi = t.adicional
            texto = f"{t.trelica}" + (f" + {n} ø{_mm(phi)}" if n else "")
            arm.append(ArmaduraLajeRel(f"Vigota {t.nome} ({t.quantidade})", "inferior", tr.direcao, float(pior.md),
                                       float(pior.as_calc), float(pior.as_min),
                                       float(pior.as_resistente), texto, all(v.ok for v in vs),
                                       por_metro=False, vsd=float(vmax.v), vrd1=float(vmax.vrd1)))
    if nv is not None:
        geo["h"] = max((float(s.h) for s in nv.secoes.values()), default=geo.get("h"))
        for direcao in nv.ordem:
            outra = "y" if direcao == "x" else "x"
            for n in nv.nervuras[direcao]:
                a = n.arranjo
                arm.append(ArmaduraLajeRel(
                    f"{n.rotulo} {direcao}, {outra} = {n.coord:.2f} m".replace(".", ","), "inferior", direcao,
                    float(n.md), float(n.as_calc), float(n.as_min), float(a.area), f"{a.n} ø{_mm(a.phi)}",
                    bool(n.ok), por_metro=False, d=float(n.d), vsd=float(n.v), vrd1=float(n.vrd1),
                    estribos=bool(n.estribos)))
        for reg in getattr(nv, "regioes", ()) or ():
            nome = f"Região maciça {reg.indice + 1}" + (f" ({reg.faixa})" if getattr(reg, "faixa", "") else "")
            for direcao, dd in sorted(reg.direcoes.items()):
                comp = dd.complementar
                texto = "nervuras" + (f" + ø{_mm(comp.bitola)} c/{round(comp.espacamento * 100)}" if comp else "")
                arm.append(ArmaduraLajeRel(f"{nome}, barras em {direcao}", "inferior", direcao, float(dd.m_pos),
                                           float(dd.as_calc), float(dd.as_min), float(dd.as_efetiva), texto,
                                           bool(dd.ok), d=float(dd.d)))
                if dd.negativo is not None:
                    arm.append(_camada(dd.negativo, pa, f"{nome}, negativo em {direcao}"))
                for n in dd.negativos_pilar:                 # um por pilar (D-504) ou por faixa (D-4330)
                    trecho = f"{'y' if direcao == 'x' else 'x'} = {n.faixa[0]:.2f} a {n.faixa[1]:.2f} m".replace(".", ",")
                    arm.append(_camada(n.negativo, pa, f"{nome}, {n.pilar}, negativo em {direcao}, {trecho}"))
        mesa = getattr(nv, "mesa_dim", None)
        if mesa is not None:
            from estructo.lajes import nervurada as nvm
            area = nvm.area_tela(mesa.tela) if mesa.tela in nvm.TELAS_Q else 0.0
            arm.append(ArmaduraLajeRel("Armadura de mesa (tela soldada)", "superior", "x", float(mesa.md),
                                       float(mesa.as_calc), float(mesa.as_min), float(area),
                                       mesa.tela or "—", bool(mesa.ok), d=float(mesa.d)))
    from estructo.lajes.macica_recortada import parte_da_camada
    if getattr(lp, "passiva_rpus", None) is not None:                    # VI.10e9
        from estructo.lajes.memoria import nome_da_passiva
        arm += [_camada(c, pa, f"{nome_da_passiva(c)}, {c.direcao}") for c in lp.dimensionamento.camadas]
    else:
        arm += [_camada(c, parte_da_camada(lp, c).painel) for c in lp.dimensionamento.camadas]
    return ResumoLaje(lp.laje_id, lp.nome, pavimento_id, tipo, armaduras=tuple(arm), avisos=tuple(lp.avisos), **geo)


# ================================================================================================ verificações
@dataclass(frozen=True)
class VerificacaoRel:
    """Uma verificação de um motor (muro ou cortina), com o aproveitamento quando ele tem sentido."""
    parte: str                   # «Estabilidade», «fuste», «estaca», «viga de coroamento»
    nome: str
    estado: str                  # o do motor: «Atende», «Não atende», «Não aplicável», «Não verificado»…
    eta: float | None
    detalhe: str = ""
    fonte: str = ""
    etapa: str = ""


# fatores de segurança: o motor compara FS obtido ≥ FS mínimo (η = mínimo/obtido)
_FS_MURO = ("FS tombamento", "FS deslizamento", "Capacidade de carga")
# verificações do dimensionamento do muro com o par valor (solicitação) / limite (resistência) do motor
_DIM_MURO_COM_ETA = ("Flexão", "Cortante", "Fissuração", "Face livre", "Armadura de distribuição")


def eta_estabilidade_muro(check: dict) -> float | None:
    nome = str(check.get("verificacao", ""))
    v, lim = check.get("valor"), check.get("limite")
    if nome.startswith(_FS_MURO):
        return _razao(lim, v)
    return _razao(v, lim)


def eta_dimensionamento_muro(check: dict) -> float | None:
    if not str(check.get("verificacao", "")).startswith(_DIM_MURO_COM_ETA):
        return None
    return _razao(check.get("valor"), check.get("limite"))


def eta_cortina(check: dict) -> float | None:
    """Pelo sentido do texto do motor da cortina: «a ≤? b» → a/b; «a ≥? b» → b/a (o valor é sempre o lado esquerdo)."""
    det = str(check.get("detalhe", ""))
    v, lim = check.get("valor"), check.get("limite")
    if "≤?" in det and "≥?" not in det:
        return _razao(v, lim)
    if "≥?" in det and "≤?" not in det:
        return _razao(lim, v)
    return None


# ================================================================================================ muros
@dataclass(frozen=True)
class ArmaduraMuroRel:
    posicao: str                 # «fuste, face do aterro»
    texto: str                   # «ø10 c/12,5»
    as_m: float                  # cm²/m


@dataclass(frozen=True)
class ResumoMuro:
    muro_id: str
    nome: str
    altura: float | None = None          # m, H total
    largura_base: float | None = None    # m, B
    espessura_topo: float | None = None  # m
    espessura_base: float | None = None  # m (fuste no pé)
    altura_base: float | None = None     # m, h da base
    estabilidade: tuple = ()             # VerificacaoRel (uma por verificação e etapa)
    dimensionamento: tuple = ()          # VerificacaoRel (envoltória: a etapa de maior η)
    armaduras: tuple = ()                # ArmaduraMuroRel
    estado_estabilidade: str = ""
    estado_dimensionamento: str = ""
    hipoteses: tuple = ()
    avisos: tuple = ()
    erro: str | None = None

    def pior_estabilidade(self, nome: str) -> VerificacaoRel | None:
        """A etapa de maior η da verificação `nome` (tombamento, deslizamento, e/B, σmáx)."""
        cand = [v for v in self.estabilidade if v.nome.startswith(nome)]
        com = [v for v in cand if v.eta is not None]
        return max(com, key=lambda v: v.eta) if com else (cand[0] if cand else None)

    def pior_dimensionamento(self, prefixo: str = "") -> VerificacaoRel | None:
        com = [v for v in self.dimensionamento if v.eta is not None and v.nome.startswith(prefixo)]
        return max(com, key=lambda v: v.eta, default=None)


def _gravidade(v: VerificacaoRel) -> tuple:
    """Ordem da envoltória das etapas: a que não atende primeiro, depois a de maior η."""
    return (v.estado == "Não atende", -1.0 if v.eta is None else v.eta)


def _rotulo_arranjo():
    from estructo.fundacoes.muros import dimensionamento as dmm
    return dmm.ROTULOS


def resumo_do_muro(muro, res) -> ResumoMuro:
    """O que a página do muro mostra, lido do `ResultadoMuro` (a geometria vem do muro do modelo)."""
    geo = {}
    if muro is not None:
        for campo, attr in (("altura", "altura"), ("largura_base", "largura_base"), ("espessura_topo", "espessura_topo"),
                            ("espessura_base", "espessura_base"), ("altura_base", "altura_base")):
            v = getattr(muro, attr, None)
            geo[campo] = float(v) if isinstance(v, (int, float)) else None
    nome = getattr(muro, "nome", "") or ""
    mid = getattr(muro, "id", "") or ""
    if res is None:
        return ResumoMuro(mid, nome, erro="sem cálculo", **geo)
    est = tuple(VerificacaoRel("Estabilidade", str(c.get("verificacao", "")), str(c.get("estado", "")),
                               eta_estabilidade_muro(c), str(c.get("detalhe") or ""), str(c.get("fonte") or ""),
                               e.etapa)
                for e in res.estabilidade.etapas for c in e.checks)
    # dimensionamento: a envoltória das etapas (por parte e verificação, a de maior η; sem η, a pior situação)
    por_chave: dict = {}
    ordem = []
    for e in res.dimensionamento.etapas:
        for c in e.checks:
            v = VerificacaoRel(str(c.get("elemento") or ""), str(c.get("verificacao", "")), str(c.get("estado", "")),
                               eta_dimensionamento_muro(c), str(c.get("detalhe") or ""), str(c.get("fonte") or ""),
                               e.etapa)
            k = (v.parte, v.nome)
            if k not in por_chave:
                ordem.append(k)
                por_chave[k] = v
            elif _gravidade(v) > _gravidade(por_chave[k]):
                por_chave[k] = v
    arm = []
    a = res.dimensionamento.arranjo
    if a is not None:
        from estructo.fundacoes.muros import dimensionamento as dmm
        for campo, rotulo in _rotulo_arranjo().items():
            b = getattr(a, campo, None)
            if b is None:
                continue
            esp = float(b.espacamento) * 100
            esp_t = f"{esp:.1f}".replace(".", ",").replace(",0", "")
            arm.append(ArmaduraMuroRel(rotulo, f"ø{_mm(b.diametro)} c/{esp_t}",
                                       dmm.area_por_metro(b.diametro, b.espacamento)))
        if getattr(a, "dente", None) is not None:
            d = a.dente
            esp_t = f"{float(d.espacamento) * 100:.1f}".replace(".", ",").replace(",0", "")
            arm.append(ArmaduraMuroRel("dente", f"ø{_mm(d.diametro)} c/{esp_t}",
                                       dmm.area_por_metro(d.diametro, d.espacamento)))
    hip = tuple(dict.fromkeys(tuple(res.estabilidade.hipoteses) + tuple(res.dimensionamento.hipoteses)))
    avisos = tuple(dict.fromkeys(tuple(res.dimensionamento.avisos) + tuple(x for e in res.dimensionamento.etapas
                                                                           for x in e.avisos)))
    return ResumoMuro(mid, nome, estabilidade=est, dimensionamento=tuple(por_chave[k] for k in ordem),
                      armaduras=tuple(arm), estado_estabilidade=res.estabilidade.estado,
                      estado_dimensionamento=res.dimensionamento.estado, hipoteses=hip, avisos=avisos, erro=res.erro,
                      **geo)


# ================================================================================================ cortinas
@dataclass(frozen=True)
class TrechoCortinaRel:
    nome: str
    comprimento: float           # m, ao longo da linha
    n_estacas: int
    s: float                     # m, eixo a eixo
    ficha: float | None          # m
    comprimento_estaca: float | None
    armadura: str                # «20 ø16 + espiral ø8 c/10»
    md: float | None             # kN·m por estaca
    mrd: float | None
    vd: float | None             # kN por estaca
    vrd: float | None            # o menor entre VRd2 e VRd3 (a resistência que governa)
    delta: float | None          # m, deslocamento do topo
    delta_limite: float | None   # m, o de reprovação
    delta_admissivel: float | None   # m, H/200 (acima dele, aviso)
    estado: str
    verificacoes: tuple = ()     # VerificacaoRel
    avisos: tuple = ()

    @property
    def flexao(self) -> float | None:
        return _razao(self.md, self.mrd)

    @property
    def cortante(self) -> float | None:
        return _razao(self.vd, self.vrd)

    @property
    def deslocamento(self) -> float | None:
        return _razao(self.delta, self.delta_limite)


@dataclass(frozen=True)
class ResumoCortina:
    cortina_id: str
    nome: str
    tipologia: str = ""
    diametro: float | None = None        # m
    altura_escavacao: float | None = None    # m
    trechos: tuple = ()                  # TrechoCortinaRel
    hipoteses: tuple = ()
    avisos: tuple = ()
    erro: str | None = None

    def _max(self, prop: str) -> float | None:
        return max((getattr(t, prop) for t in self.trechos if getattr(t, prop) is not None), default=None)

    @property
    def flexao(self) -> float | None:
        return self._max("flexao")

    @property
    def cortante(self) -> float | None:
        return self._max("cortante")

    @property
    def deslocamento(self) -> float | None:
        return self._max("deslocamento")

    @property
    def ficha_max(self) -> float | None:
        return max((t.ficha for t in self.trechos if t.ficha is not None), default=None)


def _texto_armadura_estaca(a: dict) -> str:
    if not a:
        return "—"
    t = f"{int(a.get('n', 0))} ø{_mm(a.get('diameter', 0))}"
    esp = a.get("espiral") or {}
    if esp.get("diameter"):
        passo = float(esp.get("passo") or 0) * 100
        t += f" + espiral ø{_mm(esp['diameter'])} c/{passo:.1f}".replace(".", ",").replace(",0", "")
    return t


def _trecho(t) -> TrechoCortinaRel:
    an = t.analise or {}
    est = an.get("estrutura") or {}
    geo = an.get("geotecnia") or {}
    checks = list(est.get("checks") or []) + list(geo.get("checks") or [])
    ver = tuple(VerificacaoRel(str(c.get("elemento") or ("geotecnia" if c in geo.get("checks", []) else "")),
                               str(c.get("verificacao", "")), str(c.get("estado", "")), eta_cortina(c),
                               str(c.get("detalhe") or ""), str(c.get("fonte") or "")) for c in checks)
    mrd = next((c.get("limite") for c in est.get("checks") or () if str(c.get("verificacao", "")).startswith("Flexão")),
               None)
    vrds = [c.get("limite") for c in est.get("checks") or ()
            if str(c.get("verificacao", "")).startswith("Cortante —") and "mínima" not in str(c.get("verificacao"))
            and isinstance(c.get("limite"), (int, float))]
    desl = (an.get("resumo") or {}).get("deslocamento") or {}
    return TrechoCortinaRel(
        t.nome, float(t.comprimento), int(t.n_proprias), float(t.s_real),
        float(t.ficha) if t.ficha is not None else None,
        float(t.comprimento_estaca) if t.comprimento_estaca is not None else None,
        _texto_armadura_estaca(t.armadura), float(t.Md) if t.Md is not None else None,
        float(mrd) if isinstance(mrd, (int, float)) else None, float(t.Vd) if t.Vd is not None else None,
        float(min(vrds)) if vrds else None,
        float(desl["delta"]) if isinstance(desl.get("delta"), (int, float)) else None,
        float(desl.get("limite_nao_atende") or desl.get("limite") or 0) or None,
        float(desl["limite"]) if isinstance(desl.get("limite"), (int, float)) else None,
        str(t.estado), ver, tuple(t.falhas) + tuple(t.avisos))


def resumo_da_cortina(cortina, res) -> ResumoCortina:
    """O que a página da cortina mostra, lido do `ResultadoCortina` (a geometria vem da cortina do modelo)."""
    base = dict(tipologia=str(getattr(cortina, "tipologia", "") or ""),
                diametro=float(cortina.diametro) if getattr(cortina, "diametro", None) else None,
                altura_escavacao=float(cortina.altura_escavacao) if getattr(cortina, "altura_escavacao", None)
                else None)
    cid, nome = getattr(cortina, "id", "") or "", getattr(cortina, "nome", "") or ""
    if res is None:
        return ResumoCortina(cid, nome, erro="sem cálculo", **base)
    return ResumoCortina(cid, nome, trechos=tuple(_trecho(t) for t in res.trechos), hipoteses=tuple(res.hipoteses),
                         avisos=tuple(res.avisos), erro=res.erro, **base)


__all__ = ["ArmaduraLajeRel", "ResumoLaje", "resumo_da_laje", "VerificacaoRel", "ResumoMuro", "resumo_do_muro",
           "TrechoCortinaRel", "ResumoCortina", "resumo_da_cortina", "eta_estabilidade_muro",
           "eta_dimensionamento_muro", "eta_cortina"]
