"""P.6c8a: estabilidade externa do muro lançado no modelo (tombamento, deslizamento, excentricidade e tensão na
base), por etapa construtiva, pelo motor do MuroCalc (`motor.estabilidade.verificar_trecho`). Sem Qt; kN, m, kPa.

O adaptador `trecho_do_muro` leva o muro e o empuxo efetivo (`modelo.muros.empuxo_efetivo`) ao trecho do app
(`motor.trecho.new_segment`), com as convenções que os dois já compartilham (`modelo/muros.py`: x para o aterro, y
para cima, origem na aresta inferior da base do lado sem aterro):
- seção: H, t_topo, t_base, h, B, a e o dente com os mesmos nomes; fuste trapezoidal quando t_base ≠ t_topo;
- solo: h_solo = h + altura do aterro da etapa (alturas a partir do fundo da base, D-01 do app); γ, γsat, φ', c',
  δ, q do empuxo efetivo (ângulos em graus no app); NA = cota absoluta − cota do fundo da base, acima do aterro vale
  a superfície (saturado até o topo) e abaixo do fundo da base não há água;
- solo de fundação: σadm do muro (`tensao_admissivel`) e φ' da base (`atrito_base`, atrito tg(2/3·φ'), Das cap. 8).
  Sem os dois o muro não é verificado (a regra do P.6c7: o modelo não tem padrão para eles);
- critérios do Estructo: γ do concreto armado, FS mínimos ao tombamento e ao deslizamento e e/B máximo.

Drenagem (D-279, decisão do Eng. Rodrigo de 15/11/2026: o escritório sempre detalha a drenagem nos muros de arrimo):
o campo `drenagem_eficaz` do muro (P.6c8c) nasce True e liga a drenagem do trecho novo do app (`new_drainage`: dreno
no tardoz, barbacãs e dreno de fundo); vale o NA da etapa. Desmarcado (ou `drenagem_eficaz=False` na chamada), o motor
satura o aterro (NA = h_solo, regra D-13 do MuroCalc, `empuxo.na_de_calculo`), com empuxo da água e subpressão.

Aterro e frente (P.6c8c): β do muro (`inclinacao_aterro`, graus no app), solo à frente (`solo_frente`, o `h_front`,
com o γ natural do aterro e o menor φ' entre o aterro e o solo de fundação, hipótese conservadora; o app usa o aterro
só no modo σadm, em que não conhece o solo de fundação) e `passivo` (o passivo no deslizamento, reduzido por 2,0, D-31
do app, sem água à frente). Camadas (P.6c8c2): `camadas_da_etapa`. Outras hipóteses (marcadas nas hipóteses do
resultado): o muro
isolado é sempre em balanço (o travamento pela laje só vale no integrado, `EtapaMuro`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.muros.motor import estabilidade as me
from estructo.fundacoes.muros.motor import trecho as mt

ATENDE, NAO_ATENDE, NAO_VERIFICADO = me.ATENDE, me.NAO_ATENDE, me.NAO_VERIFICADO
SEM_DRENAGEM = ("sem drenagem eficaz (desmarcada no muro; D-279): aterro saturado até a superfície, com empuxo da "
                "água e subpressão na base")
COM_DRENAGEM = "drenagem eficaz (dreno no tardoz, barbacãs e dreno de fundo): vale o NA da etapa"
ISOLADO = "muro isolado em balanço (o travamento pela laje só vale no muro integrado)"
# D-206 do MuroCalc (item 8.74, decisão do Eng. Rodrigo de 04/11/2026), `motor.empuxo.coesao_do_trecho`
COESAO = ("coesão c' do aterro reduz o empuxo ativo só com Rankine e terrapleno horizontal, com a pressão mínima de "
          "fluido equivalente de 5 kPa/m nas camadas com c' (item 8.74 do MuroCalc); fora disso, desprezada")
COESAO_INTEGRADO = "coesão c' do aterro desprezada no empuxo do modelo global (D-364)"
HIPOTESES = (COM_DRENAGEM,
             "solo à frente com o γ natural do aterro, sem água, e o menor φ' entre aterro e fundação no passivo",
             ISOLADO,
             COESAO,
             "NA acima da superfície do aterro de uma etapa parcial vale a superfície (sem aviso próprio)")


def hipoteses(muro, drenagem_eficaz: bool | None = None) -> tuple[str, ...]:
    """As hipóteses do resultado do `muro`: a da drenagem (D-279), o terrapleno, o solo à frente e o passivo, e as fixas."""
    dren = bool(muro.drenagem_eficaz) if drenagem_eficaz is None else drenagem_eficaz
    beta = math.degrees(float(muro.inclinacao_aterro))
    frente = float(muro.solo_frente)
    extra = ("terrapleno horizontal (β = 0)" if beta <= 1e-9 else f"terrapleno inclinado (β = {beta:.1f}°)".replace(".", ","),
             ("sem solo à frente da base" if frente <= 1e-9 else f"solo à frente com {frente:.2f} m".replace(".", ","))
             + ("; sem passivo" if not muro.passivo else "; passivo sem efeito (sem solo à frente)" if frente <= 1e-9
                else "; passivo no deslizamento (reduzido por 2,0)"))
    n = len(getattr(muro, "camadas", None) or ())
    camadas = ("aterro homogêneo (uma camada)" if not n else
               f"aterro em {n} camadas, de cima para baixo a partir da obra pronta; a última desce até o fundo da base")
    return (COM_DRENAGEM if dren else SEM_DRENAGEM,) + extra + (camadas,) + HIPOTESES[1:]


def hipoteses_do_integrado(muro, drenagem_eficaz: bool | None = None) -> tuple[str, ...]:
    """As de `hipoteses` que valem para o muro integrado ao pórtico: sem a do balanço e com c' desprezada."""
    return tuple(COESAO_INTEGRADO if h == COESAO else h for h in hipoteses(muro, drenagem_eficaz) if h != ISOLADO)


@dataclass(frozen=True)
class EtapaVerificada:
    etapa: str
    checks: tuple                  # os 4 checks do motor (dict: verificacao, estado, valor, limite, memoria…)
    estado: str
    trecho: dict = field(repr=False, compare=False, default_factory=dict)


@dataclass(frozen=True)
class ResultadoEstabilidade:
    etapas: tuple[EtapaVerificada, ...] = ()
    erro: str | None = None
    hipoteses: tuple[str, ...] = HIPOTESES

    @property
    def estado(self) -> str:
        if self.erro is not None:
            return NAO_VERIFICADO
        return me.pior_estado(e.estado for e in self.etapas)


def _pavimento(edificio, muro):
    for pav in edificio.pavimentos:
        if any(m is muro or m.id == muro.id for m in getattr(pav, "muros", ())):
            return pav
    raise ValueError(f"{muro.nome}: muro fora dos pavimentos do edifício")


def _criterio(projeto, edificio, muro, chave: str) -> float:
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", None) or []
    return float(valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, elemento=muro.id).valor)


def camadas_da_etapa(edificio, muro, aterro: float, projeto=None) -> list[dict]:
    """P.6c8c2: as `soil.layers` do app para uma etapa com `aterro` m acima do topo da base. As camadas do muro vão de
    cima para baixo a partir do aterro da obra pronta (a última etapa) e somam a altura dele; numa etapa com menos
    aterro, sai do topo o que ainda não foi lançado (o aterro sobe de baixo para cima). A última camada desce até o
    fundo da base (no plano de cálculo, além do talão, o solo continua até a cota de assentamento; o app mede as camadas
    a partir de h_solo, do fundo da base). γsat vazio = o critério `muros_gama_sat` no escopo do muro. Sem camadas: []."""
    from estructo.modelo import muros as mu
    if not muro.camadas:
        return []
    nome = muro.nome or "Muro"
    H, hb = float(muro.altura), float(muro.altura_base)
    final = min(hb + max(0.0, float(mu.etapas_efetivas(edificio, muro)[-1].altura_aterro or 0.0)), H) - hb
    soma = sum(float(c.espessura) for c in muro.camadas)
    if abs(soma - final) > mt.LAYER_SUM_TOL:
        raise ValueError(f"{nome}: a soma das camadas ({soma:.3f} m) deve ser a altura do aterro da obra pronta "
                         f"({final:.3f} m)".replace(".", ","))
    from estructo.modelo.empuxo import gama_sat_do_criterio
    gsat = gama_sat_do_criterio(projeto, edificio, getattr(muro, "id", None))
    for i, c in enumerate(muro.camadas):
        if c.gama_sat is None and gsat < float(c.gama):        # a regra γsat ≥ γ do aterro homogêneo, com o resolvido
            raise ValueError(f"{nome}, camada {c.nome or i + 1}: o γsat do critério ({gsat:g} kN/m³) fica abaixo do γ "
                             f"da camada ({float(c.gama):g} kN/m³); informe o γsat da camada".replace(".", ","))

    def _camada(c, e):
        return dict(name=c.nome or None, thickness=e, gamma=float(c.gama), phi=math.degrees(c.phi),
                    c=float(c.coesao), gamma_sat=float(c.gama_sat if c.gama_sat is not None else gsat))

    corte, saida = max(0.0, final - aterro), []
    for c in muro.camadas:
        e = float(c.espessura)
        if corte >= e - mt.TOL:
            corte -= e
            continue
        saida.append(_camada(c, e - corte))
        corte = 0.0
    if saida:
        saida[-1]["thickness"] += hb
    else:                                                       # etapa sem aterro: a última camada ao lado da base
        saida.append(_camada(muro.camadas[-1], hb))
    return saida


def trecho_do_muro(edificio, muro, etapa, projeto=None, drenagem_eficaz: bool | None = None,
                   cargas_topo=None) -> dict:
    """O trecho do MuroCalc do `muro` na `etapa` (`modelo.muros.EtapaMuro` já resolvida), validado. ValueError sem
    σadm ou φ' da base, ou com a seção ou o solo fora das regras do app. `drenagem_eficaz` False desliga os drenos do
    trecho e o motor satura o aterro; None = o `drenagem_eficaz` do muro (P.6c8c; padrão True, D-279)."""
    from estructo.modelo import muros as mu
    nome = muro.nome or "Muro"
    estacas = getattr(muro, "estacas", None)
    if estacas is None and (muro.tensao_admissivel is None or muro.atrito_base is None):
        raise ValueError(f"{nome}: informe a tensão admissível e o φ' do solo de fundação (painel do muro)")
    pav = _pavimento(edificio, muro)
    ef = mu.empuxo_efetivo(edificio, muro, projeto)
    H, hb = float(muro.altura), float(muro.altura_base)
    z_fundo = mu.cota_do_topo(muro, pav.cota) - H
    h_solo = min(hb + max(0.0, float(etapa.altura_aterro or 0.0)), H)
    na = None
    if etapa.nivel_agua is not None and float(etapa.nivel_agua) > z_fundo:
        na = min(float(etapa.nivel_agua) - z_fundo, h_solo)
    s = mt.new_segment(nome, wall_height=H)
    s["typology"] = muro.tipologia
    s["section"].update(t_top=float(muro.espessura_topo), t_base=float(muro.espessura_base),
                        tapered=bool(muro.trapezoidal), base_height=hb, B=float(muro.largura_base),
                        a=float(muro.ponta))
    s["section"]["key"].update(enabled=bool(muro.dente), width=float(muro.dente_largura),
                               height=float(muro.dente_altura), position=float(muro.dente_posicao))
    s["soil"].update(h_soil=h_solo, gamma=float(ef.gama), gamma_sat=float(ef.gama_sat), phi=math.degrees(ef.phi),
                     c=float(ef.coesao), delta=math.degrees(ef.delta), beta=math.degrees(float(muro.inclinacao_aterro)),
                     q=max(0.0, float(etapa.sobrecarga or 0.0)), water_level=na, passive=bool(muro.passivo),
                     h_front=float(muro.solo_frente),
                     sigma_adm=None if muro.tensao_admissivel is None else float(muro.tensao_admissivel),
                     layers=camadas_da_etapa(edificio, muro, h_solo - hb, projeto))
    if drenagem_eficaz is None:
        drenagem_eficaz = bool(muro.drenagem_eficaz)
    if not drenagem_eficaz:
        for parte in ("back_drain", "weep_holes", "bottom_drain"):
            s["drainage"][parte]["enabled"] = False
    if estacas is not None:
        # P.6c10: fundação em estacas em binário (`foundation.piles` do app; item 6.2a): as duas linhas a 0,10 m + Ø/2
        # das bordas (D-148 do app, `validar_trecho` deriva os eixos), capacidades admissíveis do muro (D-54)
        pl = mt.new_piles()
        pl.update(kind=estacas.tipo, diameter=float(estacas.diametro), spacing=float(estacas.espacamento),
                  length=float(estacas.comprimento), compression=estacas.compressao, horizontal=estacas.horizontal)
        s["foundation"] = dict(type="piles", piles=pl)
    s["materials"]["concrete_weight"] = _criterio(projeto, edificio, muro, "peso_especifico_concreto_armado")
    s["criteria"].update(method=ef.metodo, fs_overturning=_criterio(projeto, edificio, muro, "muros_fs_tombamento"),
                         fs_sliding=_criterio(projeto, edificio, muro, "muros_fs_deslizamento"),
                         e_max_ratio=_criterio(projeto, edificio, muro, "muros_e_max"))
    s = mt.validar_trecho(s)
    if cargas_topo:                    # P.6c9c: peças apoiadas no topo do muro não integrado (`cargas_topo.para_o_motor`)
        s["cargas_topo"] = [dict(c) for c in cargas_topo]
    return s


CARGAS_TOPO = ("peças apoiadas no topo do muro (muro não integrado, S.7e2/D-360): carga por metro com espraiamento a "
               "45° até o engaste do fuste (D-381), só na última etapa; a média na estabilidade (permanente sempre, "
               "variável só onde desfavorece) e o pico no fuste e na base, com o binário da excentricidade")


def verificar_muro(edificio, muro, projeto=None, drenagem_eficaz: bool | None = None,
                   cargas_topo=None) -> ResultadoEstabilidade:
    """Os 4 checks do motor em cada etapa construtiva (`modelo.muros.etapas_efetivas`); erro de dado no
    `ResultadoEstabilidade.erro`, sem exceção. `drenagem_eficaz`: ver `trecho_do_muro` (D-279). `cargas_topo`: as
    peças apoiadas no topo (P.6c9c), só na última etapa (a obra pronta, onde elas existem)."""
    from estructo.modelo import muros as mu
    try:
        saida = []
        etapas = mu.etapas_efetivas(edificio, muro)
        for i, etapa in enumerate(etapas):
            s = trecho_do_muro(edificio, muro, etapa, projeto, drenagem_eficaz,
                               cargas_topo if i == len(etapas) - 1 else None)
            # em estacas o φ' da base não entra (os checks da base direta são «Não aplicável»): vale o do aterro
            phi_base = (math.degrees(float(muro.atrito_base)) if muro.atrito_base is not None
                        else float(s["soil"]["phi"]))
            # passivo: o menor φ' entre o aterro e o solo de fundação (hipótese conservadora, P.6c8c; o app usa o do
            # aterro só no modo σadm, em que não conhece o solo de fundação)
            phi_passivo = min(float(s["soil"]["phi"]), phi_base)
            r = me.verificar_trecho(s, phi_base=phi_base, phi_passivo=phi_passivo)
            saida.append(EtapaVerificada(etapa.nome, tuple(r["checks"]), r["estado"], s))
    except ValueError as erro:
        return ResultadoEstabilidade(erro=str(erro))
    return ResultadoEstabilidade(tuple(saida), hipoteses=hipoteses(muro, drenagem_eficaz)
                                 + ((CARGAS_TOPO,) if cargas_topo else ()))
