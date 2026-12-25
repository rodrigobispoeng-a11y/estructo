"""Resumos de piscinas e de escadas para os Relatórios (frente «Apresentação dos resultados», R.9). Sem Qt.

O detalhamento já calcula cada piscina (`piscinas.processamento.calcular`) e cada escada (`escada_lisa_dimensionamento` e
`escada_viga_calculo`); aqui o resultado vira um resumo leve, guardado no resultado do global (`ResultadoGlobal.piscinas`
e `.escadas`): a malha de cascas da piscina não fica na memória. Nada é recalculado:

- piscina: η = solicitação/resistência das verificações do cálculo (σmáx/σadm, FS mínimo/FS da flutuação, As,nec/As,ef e
  wk/wk,lim de cada face, VSd/VRd1 de cada superfície);
- escada lisa: As,nec/As,ef com a barra do DETALHE (a da rotina de escadas do escritório, D-541), VSd/VRd1 e flecha;
- espinha de peixe e balanço: a viga da escada (D-575): As, As ≤ As,máx, biela, cortante com torção e estribos;
- em L, em U e helicoidal: a laje de cada trecho pelo cálculo em cascas do detalhe (K.9d5), com As, wk, cortante, seção e flecha;
- os outros tipos saem armados por arranjo, sem esforços: o resumo diz «sem cálculo».

Unidades internas (kN, m, kPa; cm²/m ou cm² nas armaduras; mm nas fissuras).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.resumos_lajes_contencoes import VerificacaoRel, _razao

ATENDE, NAO_ATENDE = "Atende", "Não atende"
SEM_CALCULO = "escada armada por arranjo, sem esforços: este tipo ainda não tem cálculo"


def _br(v: float, casas: int = 2) -> str:
    return f"{float(v):.{casas}f}".replace(".", ",")


def _estado(ok: bool) -> str:
    return ATENDE if ok else NAO_ATENDE


def _barra(phi: float, s_m: float) -> str:
    esp = f"{s_m * 100:.1f}".replace(".", ",").removesuffix(",0")
    return f"ø{phi:g} c/{esp}".replace(".", ",")


@dataclass(frozen=True)
class ArmaduraRel:
    posicao: str                 # «PA1.1 vertical, interna», «Principal»
    texto: str                   # «ø10 c/12,5», «4 ø10»; «—» sem barra
    as_nec: float                # cm²/m (cm² na viga da escada)
    as_ef: float
    ok: bool = True
    wk: float | None = None      # mm (piscina)
    wk_limite: float | None = None

    @property
    def razao(self) -> float | None:
        return _razao(self.as_nec, self.as_ef)

    @property
    def fissura(self) -> float | None:
        return _razao(self.wk, self.wk_limite)


class _Resumo:
    """O que os dois resumos têm em comum."""

    @property
    def ok(self) -> bool:
        return self.erro is None and all(v.estado != NAO_ATENDE for v in self.verificacoes)

    @property
    def reprovadas(self) -> tuple:
        return tuple(v for v in self.verificacoes if v.estado == NAO_ATENDE)

    def verificacao(self, prefixo: str) -> VerificacaoRel | None:
        """A de maior η entre as que começam por `prefixo`."""
        cand = [v for v in self.verificacoes if v.nome.startswith(prefixo)]
        return max(cand, key=lambda v: (v.estado == NAO_ATENDE, -1.0 if v.eta is None else v.eta), default=None)


# ================================================================================================ piscinas
@dataclass(frozen=True)
class ResumoPiscina(_Resumo):
    piscina_id: str
    nome: str
    pavimento_id: str = ""
    elevada: bool = False
    verificacoes: tuple = ()             # VerificacaoRel
    armaduras: tuple = ()                # ArmaduraRel, uma por face
    reacoes: tuple = ()                  # (combinação, apoio, kN), elevada
    hipoteses: tuple = ()
    avisos: tuple = ()
    erro: str | None = None

    def pior_armadura(self, campo: str) -> ArmaduraRel | None:
        """A face de maior `razao` ou `fissura`."""
        return max((a for a in self.armaduras if getattr(a, campo) is not None), key=lambda a: getattr(a, campo),
                   default=None)


# as direções das barras (`analise.montar_malha`): na parede a = horizontal e b = vertical; no fundo, x e y
DIRECAO = {("parede", "a"): "horizontal", ("parede", "b"): "vertical", ("laje", "a"): "x", ("laje", "b"): "y",
           ("tampa", "a"): "x", ("tampa", "b"): "y"}


def resumo_da_piscina(calc, piscina_id: str = "", pavimento_id: str = "") -> ResumoPiscina:
    """O resumo do `piscinas.processamento.CalculoPiscina`."""
    e, f, d = calc.entrada, calc.flutuacao, calc.dimensionamento
    ver: list[VerificacaoRel] = []
    if not e.elevada and calc.elementos_da_base():
        smax, cmax, smin, cmin = calc.pico_solo()
        ver.append(VerificacaoRel("Solo", "Tensão máxima no solo", _estado(smax <= calc.tensao_admissivel + 1e-9),
                                  _razao(smax, calc.tensao_admissivel),
                                  f"σmáx = {_br(smax, 1)} ≤? σadm = {_br(calc.tensao_admissivel, 1)} kPa",
                                  "NBR 6122:2022, 6.2", cmax))
        ver.append(VerificacaoRel("Solo", "Base sem tração no solo", _estado(smin >= -1e-6), None,
                                  f"σmín = {_br(smin, 1)} kPa", "", cmin))
    if not e.elevada:
        sem = not math.isfinite(f.fs)
        ver.append(VerificacaoRel("Conjunto", "Flutuação", _estado(f.atende), None if sem else _razao(f.fs_minimo, f.fs),
                                  "sem lençol: não há subpressão" if sem else
                                  f"FS = {_br(f.fs)} ≥? {_br(f.fs_minimo)}", "", "Vazia, NA máximo"))
    tipos = {s.nome: s.tipo for s in calc.resultado.malha.superficies}
    armaduras = []
    for a in d.armaduras:
        onde = f"{a.superficie} {DIRECAO.get((tipos.get(a.superficie), a.direcao), a.direcao)}, {a.rotulo}"
        if a.barra is None:
            armaduras.append(ArmaduraRel(onde, "—", a.as_nec, 0.0, False))
            ver.append(VerificacaoRel(a.superficie, "Flexão", NAO_ATENDE, None,
                                      f"{onde}: nenhuma barra atende", "NBR 6118:2023, 17.3.5.2"))
            continue
        fissura_ok = a.wk <= a.wk_limite + 1e-9
        flexao_ok = a.as_nec <= a.barra.area + 1e-9
        armaduras.append(ArmaduraRel(onde, _barra(a.barra.diametro, a.barra.espacamento), a.as_nec, a.barra.area,
                                     flexao_ok and fissura_ok, a.wk, a.wk_limite))
        ver.append(VerificacaoRel(a.superficie, "Flexão", _estado(flexao_ok), _razao(a.as_nec, a.barra.area),
                                  f"{onde}: As,nec = {_br(a.as_nec)} ≤? As,ef = {_br(a.barra.area)} cm²/m",
                                  "NBR 6118:2023, 17.3.5.2", (a.pico_elu or {}).get("combinacao", "")))
        ver.append(VerificacaoRel(a.superficie, "Abertura de fissuras", _estado(fissura_ok), _razao(a.wk, a.wk_limite),
                                  f"{onde}: wk = {_br(a.wk, 3)} ≤? {_br(a.wk_limite, 3)} mm", "EN 1992-3, tab. 7.105",
                                  (a.pico_els or {}).get("combinacao", "")))
    for v in d.cortantes:
        onde = f"{v.superficie}, {DIRECAO.get((tipos.get(v.superficie), v.direcao), v.direcao)}"
        ver.append(VerificacaoRel(onde, "Cortante", _estado(v.atende), _razao(v.vsd, v.vrd1),
                                  f"VSd = {_br(v.vsd, 1)} ≤? VRd1 = {_br(v.vrd1, 1)} kN/m", "NBR 6118:2023, 19.4.1",
                                  (v.pico or {}).get("combinacao", "")))
    for v in d.vigas_parede:                         # só o reservatório (D-2685)
        for borda, as_calc, camadas in (("base", v.as_base, v.camadas_base), ("topo", v.as_topo, v.camadas_topo)):
            nec, ef = max(as_calc, v.as_min), camadas * v.area_da_camada
            ver.append(VerificacaoRel(v.superficie, "Viga-parede", _estado(v.atende and nec <= ef + 1e-9), _razao(nec, ef),
                                      f"{borda}: As,nec = {_br(nec)} ≤? As,ef = {_br(ef)} cm² ({v.texto(camadas)})",
                                      "NBR 6118:2023, 22.4", (v.pico or {}).get("combinacao", "")))
    reacoes = tuple((comb, apoio, kn) for comb in ("Vazia", "Cheia")
                    for apoio, kn in calc.resultado.reacoes_por_apoio(calc.combinacao(comb)).items()) if e.elevada else ()
    hip = ("Fundo articulado nos eixos das vigas e nos pilares; as reações vão ao edifício como cargas." if e.elevada else
           "Tensões no solo com mola bilateral: tração na base indica descolamento e pede revisão da hipótese.",
           "Enchimentos e escadas como carga no fundo, sem rigidez.")
    return ResumoPiscina(piscina_id or calc.nome, calc.nome, pavimento_id, bool(e.elevada), tuple(ver), tuple(armaduras),
                         reacoes, hip, tuple(dict.fromkeys(calc.avisos)))


# ================================================================================================ escadas
@dataclass(frozen=True)
class ResumoEscada(_Resumo):
    escada_id: str
    nome: str
    pavimento_id: str = ""
    tipo: str = ""                       # «Lisa», «Espinha de peixe», «Balanço»...
    viga: bool = False                   # a verificada é a viga da escada (áreas em cm², não por metro)
    vao: float | None = None             # m, entre os eixos dos apoios
    largura: float | None = None         # m
    h: float | None = None               # m, da laje ou da viga
    md: float | None = None              # kN·m/m (lisa) ou kN·m (viga)
    verificacoes: tuple = ()
    armaduras: tuple = ()                # ArmaduraRel
    hipoteses: tuple = ()
    avisos: tuple = ()
    erro: str | None = None

    def armadura(self, posicao: str) -> ArmaduraRel | None:
        return next((a for a in self.armaduras if a.posicao.startswith(posicao)), None)


SEM_BARRA = "sem barra (ver avisos)"
ROTULO = {"Principal": "Armadura principal", "Distribuição": "Armadura de distribuição"}


def _da_lisa(escada, apoios, cobrimento, fck, base: dict, parametros=None) -> ResumoEscada:
    """`parametros`: os do detalhe que vale (gravado); None = os do cálculo de agora."""
    from estructo.aplicacoes import escada_lisa as el
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    from estructo.aplicacoes import impossivel_dimensionar as imp
    dim = edim.dimensionar(escada, apoios, cobrimento, fck)
    if dim is None:
        return ResumoEscada(**base, h=float(escada.espessura), erro=SEM_CALCULO)
    d, r = dim.dados, dim.resultado
    base = {**base, "vao": d.vao + d.patamar, "h": d.h}
    if r is None:
        # o Md que não cabe reprova; o dado inválido fica sem cálculo
        motivo = imp.recusa_escada(dim) or "; ".join(dim.avisos)
        ver = (VerificacaoRel("Lance", "Flexão", NAO_ATENDE, None, motivo, "NBR 6118:2023, 17.2.2"),) if dim.recusa else ()
        return ResumoEscada(**base, verificacoes=ver, avisos=tuple(dim.avisos), erro=None if dim.recusa else motivo)
    p = parametros if parametros is not None else dim.parametros
    principal, negativa = (p.bitola_principal, p.espacamento_principal), (p.bitola_negativa, p.espacamento_negativa)
    # a barra de cima do topo: a negativa na armação de partida; na da rotina, a principal que sobe no patamar superior
    # (D-541); sem patamar superior a rotina não tem barra ali (aviso do cálculo, D-891 item 9)
    _v, ti, _l = el._apoios_da_ponta(tuple(apoios), "Início")
    _v, tf, _l = el._apoios_da_ponta(tuple(apoios), "Fim")
    barra_topo = negativa
    if ti is not None and tf is not None:
        barra_topo = principal if el.armar(escada, cobrimento, p, tuple(apoios), fck).rotina.get("temPS") else None
    try:
        r = edim.com_as_barras(r, principal, negativa, barra_topo)
    except ValueError as erro:
        ver = (VerificacaoRel("Lance", "Flexão", NAO_ATENDE, None, str(erro), "NBR 6118:2023, 17.2.2"),)
        return ResumoEscada(**base, md=r.md, verificacoes=ver, avisos=tuple(dim.avisos))
    ver, arm = [], []
    s_max, fi_max = min(2.0 * d.h, 0.20), d.h * 1000.0 / 8.0           # 20.1

    def camada(posicao: str, as_nec: float, barra: tuple, item: str, s_lim: float = s_max) -> None:
        phi, s = barra
        as_ef = edim._area_m(phi, s)
        area_ok, s_ok, fi_ok = as_nec <= as_ef + 1e-9, s <= s_lim + 1e-9, phi <= fi_max + 1e-9
        arm.append(ArmaduraRel(posicao, _barra(phi, s), as_nec, as_ef, area_ok and s_ok and fi_ok))
        nome = ROTULO.get(posicao, posicao)
        ver.append(VerificacaoRel("Lance", nome, _estado(area_ok), _razao(as_nec, as_ef),
                                  f"As,nec = {_br(as_nec)} ≤? As,ef = {_br(as_ef)} cm²/m", item))
        if not s_ok:
            ver.append(VerificacaoRel("Lance", f"{nome}, espaçamento", NAO_ATENDE, _razao(s, s_lim),
                                      f"s = {_br(100 * s, 1)} ≤? {_br(100 * s_lim, 1)} cm", "NBR 6118:2023, 20.1"))
        if not fi_ok:
            ver.append(VerificacaoRel("Lance", f"{nome}, bitola", NAO_ATENDE, _razao(phi, fi_max),
                                      f"ø = {_br(phi, 1)} ≤? h/8 = {_br(fi_max, 1)} mm", "NBR 6118:2023, 20.1"))

    camada("Principal", r.principal.as_necessaria, principal, "NBR 6118:2023, 17.2.2 e 17.3.5.2.1")
    camada("Distribuição", max(0.2 * edim._area_m(*principal), 0.9, 0.5 * r.principal.as_min),
           (p.bitola_distribuicao, p.espacamento_distribuicao), "NBR 6118:2023, 19.3.3.2 e 20.1", 0.33)
    camada("Negativo do pé", r.negativos["pé"].camada.as_necessaria, negativa, "NBR 6118:2023, 19.3.3.2")
    topo = r.negativos.get("topo")
    if topo is not None and barra_topo is not None:
        camada("Negativo do topo", topo.camada.as_necessaria, barra_topo, "NBR 6118:2023, 19.3.3.2")
    elif topo is not None:
        # apoiada: só a mínima de borda, que a rotina do escritório não põe (aviso); engastada: falta armadura calculada
        engastada = topo.vinculo == "engastado"
        arm.append(ArmaduraRel("Negativo do topo", SEM_BARRA, topo.camada.as_necessaria, 0.0, not engastada))
        if engastada:
            ver.append(VerificacaoRel("Lance", "Negativo do topo", NAO_ATENDE, None,
                                      f"ponta engastada sem barra em cima: As,nec = {_br(topo.camada.as_necessaria)} ≤? "
                                      "As,ef = 0,00 cm²/m", "NBR 6118:2023, 17.2.2 e 19.3.3.2"))
    ver.append(VerificacaoRel("Lance", "Cortante", _estado(r.cortante_ok), _razao(r.vd, r.vrd1),
                              f"VSd = {_br(r.vd, 1)} ≤? VRd1 = {_br(r.vrd1, 1)} kN/m", "NBR 6118:2023, 19.4.1"))
    if r.flecha is not None:
        ver.append(VerificacaoRel("Lance", "Flecha", _estado(r.flecha_ok), _razao(r.flecha.a_verif, r.flecha.lim),
                                  f"a = {_br(r.flecha.a_verif)} ≤? ℓ/{r.flecha.lim_den} = {_br(r.flecha.lim)} cm",
                                  "NBR 6118:2023, 17.3.2.1 e Tabela 13.3"))
    vinculo = {"apoiado": "apoiada", "engastado": "engastada"}
    hip = (f"Lance por metro de largura, com a ponta do pé {vinculo.get(d.vinculo_pe, d.vinculo_pe)} e a do topo "
           f"{vinculo.get(d.vinculo_topo, d.vinculo_topo)}, entre os eixos dos apoios.",
           f"Cargas em projeção: revestimento {_br(d.revestimento, 1)} kN/m² e acidental {_br(d.acidental, 1)} kN/m².")
    return ResumoEscada(**base, md=r.md, verificacoes=tuple(ver), armaduras=tuple(arm), hipoteses=hip,
                        avisos=tuple(a.removeprefix(f"{escada.nome} (cálculo da escada): ") for a in dim.avisos))


def _da_viga(escada, apoios, cobrimento, fck, base: dict, parametros=None) -> ResumoEscada:
    from estructo.aplicacoes import escada_lisa as el
    from estructo.aplicacoes import escada_viga as ev
    from estructo.modelo import escadas as es
    base = {**base, "viga": True, "h": es.altura_da_viga(escada)}
    par = parametros or el.ParametrosEscada()
    calc, n, n_pe = ev._dimensionar(escada, apoios, cobrimento, 20.0 if fck is None else float(fck), par)
    if calc is None:
        return ResumoEscada(**base, erro="a viga da escada precisa de apoio nas duas pontas e de seção que resista")
    r, p = calc["res"], calc["par"]
    f, c, t, e = r.flexao, r.cortante, r.torcao, r.estribos
    ver, arm = [], []
    for posicao, as_nec, qtd, phi in (("Inferior", r.as_inferior, n, p.bitola_principal),
                                      ("Superior", r.as_superior, n_pe, p.bitola_porta_estribo)):
        as_ef = qtd * math.pi * (phi / 20.0) ** 2
        ok = as_nec <= as_ef + 1e-9
        arm.append(ArmaduraRel(posicao, f"{qtd} ø{phi:g}".replace(".", ","), as_nec, as_ef, ok))
        ver.append(VerificacaoRel("Viga", f"Armadura {posicao.lower()}", _estado(ok), _razao(as_nec, as_ef),
                                  f"As,nec = {_br(as_nec)} ≤? As,ef = {_br(as_ef)} cm²", "NBR 6118:2023, 17.2.2 e 17.5.1.6"))
    total = f.as_adotada + f.as_comp
    ver.append(VerificacaoRel("Viga", "Armadura máxima", _estado(f.ok), _razao(total, f.as_max),
                              f"As + As′ = {_br(total)} ≤? As,máx = {_br(f.as_max)} cm²", "NBR 6118:2023, 17.3.5.2.4"))
    ver.append(VerificacaoRel("Viga", "Cortante, biela", _estado(c.vsd <= c.vrd2 + 1e-9), _razao(c.vsd, c.vrd2),
                              f"VSd = {_br(c.vsd, 1)} ≤? VRd2 = {_br(c.vrd2, 1)} kN", "NBR 6118:2023, 17.4.2.2"))
    if t is not None:
        ver.append(VerificacaoRel("Viga", "Cortante com torção", _estado(t.interacao <= 1.0 + 1e-9), t.interacao,
                                  f"VSd/VRd2 + TSd/TRd2 = {_br(t.interacao, 3)} ≤? 1", "NBR 6118:2023, 17.7.2.2"))
    lim = min(e.s_calc, e.s_max)
    ver.append(VerificacaoRel("Viga", "Estribos", _estado(e.s <= lim + 1e-9), _razao(e.s, lim),
                              f"calculados {e.texto()} (o detalhe usa este espaçamento ou menor): "
                              f"s = {_br(e.s, 1)} ≤? {_br(lim, 1)} cm", "NBR 6118:2023, 17.7.2.3 e 18.3.3.2"))
    hip = ("Viga da escada biapoiada entre os eixos dos apoios, com a torção travada nos dois; a laje dos degraus sai "
           "armada por arranjo, sem verificação própria.",)
    return ResumoEscada(**{**base, "vao": r.vao}, md=r.md, verificacoes=tuple(ver), armaduras=tuple(arm), hipoteses=hip,
                        avisos=tuple(dict.fromkeys(map(str, r.avisos))))


def _parametros_preservados(edificio, escada_id: str):
    """Os parâmetros do detalhe gravado que o global não refaz (editado ou verificado, o critério de `detalhar.detalhar`): a
    conferência é das barras dele com as cargas de agora; None = as do cálculo."""
    from estructo.aplicacoes import escada_aplicacao as ea
    for doc in reversed(ea.documentos_da_escada(edificio, escada_id)):
        if doc.verificacao != "Gerada":
            return ea.dados(doc).parametros
    return None


def _da_que_gira(edificio, pavimento, escada, inclinada: bool, base: dict) -> ResumoEscada:
    """A escada em L, em U ou helicoidal, com o cálculo em cascas que armou o detalhe (K.9d5, guardado por `dimensionar`)."""
    from estructo.aplicacoes import escada_especial_modelo as em
    from estructo.modelo import escadas_giro as eg
    problemas = eg.problemas(escada)
    if problemas:
        raise ValueError(problemas[0][1])
    esc, par, avisos = em.dados(edificio, pavimento, escada, inclinada)
    return _das_cascas(esc, par, avisos, lambda: em.apoios(edificio, pavimento, escada), base)


def _do_conjunto(edificio, c, inclinada: bool) -> ResumoEscada:
    """VI.10e8: os dois lances e o patamar que só eles sustentam, num resumo só."""
    from estructo.aplicacoes import escada_com_patamar as ecp
    esc, par, avisos = ecp.dados(edificio, c, inclinada)
    r = _das_cascas(esc, par, avisos, lambda: ecp.apoios(edificio, c, esc),
                    {"escada_id": c.ids[0], "nome": c.nome, "pavimento_id": c.pavimento.id, "tipo": esc.tipo, "largura": esc.largura})
    return replace(r, avisos=tuple(a.removeprefix(f"{c.nome}: ") for a in r.avisos))


def _das_cascas(esc, par, avisos, apoios, base: dict) -> ResumoEscada:
    from estructo.aplicacoes import escada_especial_modelo as em
    base = {**base, "h": esc.espessura}
    r = em.dimensionar(esc, par)
    recusas, _flechas = em.recusas_e_flechas(r)
    if recusas:
        ver = tuple(VerificacaoRel("Escada", "Dimensionamento", NAO_ATENDE, None, x, "NBR 6118:2023, 17.2.2") for x in recusas)
        return ResumoEscada(**base, verificacoes=ver, avisos=tuple(avisos))
    pe, topo, dos_apoios = apoios()
    r, arm, motivo = em.armar(r, pe, topo)
    if arm is None:
        return ResumoEscada(**base, avisos=(*avisos, *dos_apoios), erro=motivo)
    nomes = {"As (cm²/m)": ("Flexão", "As,nec", "As,ef", "cm²/m", 2), "wk (mm)": ("Abertura de fissuras", "wk", "limite", "mm", 3),
             "V (kN/m)": ("Cortante", "VSd", "VRd1", "kN/m", 1), "Md/MRd": ("Seção inteira", "Md/MRd", "limite", "", 3),
             "flecha (cm)": ("Flecha", "a", "limite", "cm", 2)}
    ver = []
    for v in em.verificacoes(r):
        nome, s_, r_, un, casas = nomes[v["grandeza"]]
        s, lim = v["solicitante"], v["resistente"]
        ver.append(VerificacaoRel(v["nome"], nome, _estado(s <= lim * (1 + 1e-3)), _razao(s, lim),
                                  f"{s_} = {_br(s, casas)} ≤? {r_} = {_br(lim, casas)} {un}".rstrip(), f"NBR 6118:2023, {v['item']}"))
    armaduras = []
    for x in r.malhas:
        posicao = "Transversal" if x.direcao == 2 else "Principal" if x.face == "inferior" else "Negativo"
        onde = f"{posicao}, {x.trecho.lower()}" + (f", {x.face}" if x.direcao == 2 else "")
        nec = max(x.as_miolo, x.as_minima)
        armaduras.append(ArmaduraRel(onde, _barra(x.bitola, x.espacamento), nec, x.area, nec <= x.area * (1 + 1e-3), x.wk, par.wk_limite))
    armaduras.sort(key=lambda a: (("Principal", "Negativo", "Transversal").index(a.posicao.partition(",")[0]), -(a.razao or 0.0)))
    hip = ("Análise elástica linear em elementos finitos de casca, com os apoios indeslocáveis e a seção bruta.",
           f"Revestimento {_br(esc.revestimento, 1)} kN/m² e acidental {_br(esc.acidental, 1)} kN/m², em planta"
           + ("." if esc.acidental_patamar is None else f"; no patamar, {_br(esc.revestimento_patamar, 1)} e {_br(esc.acidental_patamar, 1)} kN/m²."))
    return ResumoEscada(**base, verificacoes=tuple(ver), armaduras=tuple(armaduras), hipoteses=hip,
                        avisos=(*avisos, *dos_apoios, *r.avisos, *arm.avisos))


def resumo_da_escada(edificio, pavimento, escada, inclinada: bool = False) -> ResumoEscada:
    """O resumo da escada do modelo, com os dados do detalhe (`escada_aplicacao.dados_da_escada`) e, no detalhe editado
    ou verificado, com as barras dele. `ForaDoArranjo` (ValueError) quando a escada não tem detalhe."""
    from estructo.aplicacoes import escada_apoios as eap
    from estructo.aplicacoes import escada_lisa as el
    from estructo.modelo import escadas as es
    tipo = es.tipo(escada)
    base = {"escada_id": escada.id, "nome": escada.nome, "pavimento_id": pavimento.id, "tipo": tipo,
            "largura": float(escada.largura)}
    if es.muda_de_direcao(escada):
        return _da_que_gira(edificio, pavimento, escada, inclinada, base)
    apoios, _avisos = eap.apoios_no_corte(edificio, pavimento, escada)
    cob, fck = el.cobrimento_da_escada(edificio), float(edificio.fck_do_pavimento(pavimento))
    par = _parametros_preservados(edificio, escada.id)
    r = (_da_viga if tipo in ("Espinha de peixe", "Balanço") else _da_lisa)(escada, apoios, cob, fck, base, par)
    if r.ok:                                # nada de «atende» para a escada que não sai detalhada
        el.armar(escada, cob, par or el.ParametrosEscada(), tuple(apoios), fck)
    return r


def resumos_das_escadas(edificio, pavimento, inclinada: bool = False, conjuntos=None) -> dict[str, ResumoEscada]:
    """id → resumo das escadas do pavimento, menos as de piscina (degraus maciços no fundo, carga da piscina, D-819). Os lances que
    sustentam um patamar solto têm um resumo só, no id do primeiro e no pavimento do patamar (VI.10e8)."""
    from estructo.aplicacoes import escada_com_patamar as ecp
    from estructo.modelo import escadas as es
    da_piscina = {i for pis in getattr(pavimento, "piscinas", None) or [] for i in pis.escadas}
    saida = {}
    feitos, *_ = ecp.detalhados(edificio, inclinada) if conjuntos is None else conjuntos
    for c in feitos:
        if c.pavimento is not pavimento:
            continue
        try:
            saida[c.ids[0]] = _do_conjunto(edificio, c, inclinada)
        except (ValueError, KeyError, ZeroDivisionError) as erro:
            saida[c.ids[0]] = ResumoEscada(c.ids[0], c.nome, pavimento.id, c.escada.tipo, erro=str(erro))
    com_patamar = {i for c in feitos for i in c.ids}
    for e in getattr(pavimento, "escadas", None) or []:
        if e.id in da_piscina or e.id in com_patamar:
            continue
        try:
            saida[e.id] = resumo_da_escada(edificio, pavimento, e, inclinada)
        except (ValueError, KeyError, ZeroDivisionError) as erro:      # fora do arranjo ou dado inválido: só este elemento
            saida[e.id] = ResumoEscada(e.id, e.nome, pavimento.id, es.tipo(e), erro=str(erro))
    return saida
