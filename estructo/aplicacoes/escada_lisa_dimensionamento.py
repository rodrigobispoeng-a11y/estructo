"""P.12c-escada4: o cálculo da escada lisa (`escada_lisa_calculo`, D-891) ligado ao detalhamento do modelo. Sem Qt.

Até aqui o detalhe da escada lisa do modelo saía com o arranjo de partida (ø8 C/15 na principal e no negativo, D-266 e
D-352). Agora a armação vem do MESMO motor da calculadora isolada (lição 51 do HANDOFF: um elemento, um motor), e as
posições do desenho seguem o mapeamento da própria rotina de escadas do Eng. Rodrigo (lisa.lsp 1.9, `esc:dim-lance`,
D-541), que é a regra do escritório:

- N1, principal: escolhida para o As do positivo; a principal sobe pelo topo do patamar superior e cobre também o
  negativo do topo, então, se o As do negativo do topo for maior, ela é escolhida para ele;
- distribuição: As ≥ máx(0,2·As,ef da principal; 0,9 cm²/m; 0,5·As,mín), NBR 6118:2023 Tabela 19.1 e 20.1 (mesma regra
  do motor, item 4, com a principal adotada no detalhe);
- negativo do pé («superior do patamar inferior») e reforço do canto superior: o As do negativo do pé do motor
  (apoiado: 0,67·ρmín·h, Tabela 19.1; engastado: máx(As do engaste; ρmín·h)). A rotina usa
  máx(0,67·As,mín; As do engaste), o motor põe ρmín na ponta engastada: CONSERVADOR;
- escolha da barra (`esc:escolher`): a menor bitola, a partir de um mínimo, cujo espaçamento (múltiplo de 2,5 cm,
  para baixo, até o máximo) não fica abaixo de 10 cm; mínimos da rotina: principal ø8, negativo ø6.3, distribuição ø5;
  máximo mín(20 cm; 2h) na principal e no negativo (20.1) e 30 cm na distribuição (a rotina; ≤ 33 cm da 20.1).

O lance do modelo vira os dados da calculadora assim (hipóteses, D-891 item 9):

- vão do eixo do apoio do pé ao eixo do apoio do topo (viga ou pilar no corte A-A, `escada_apoios`); ponta sem viga:
  o eixo é a própria ponta do lance. O que passa do lance até o eixo é patamar (mesma h); com sobra nas duas pontas,
  a menor entra como lance (carga do lance, maior que a do patamar: CONSERVADOR), porque a calculadora tem um patamar;
- cargas da escada: Permanente somada no revestimento, Variável na acidental; escada sem carga lançada: revestimento
  1,0 kN/m² e acidental 3,0 kN/m² (padrões da calculadora; a de 3,0 é a de acesso público, CONSERVADORA para uso
  privativo, D-891 item 2);
  com a acidental padrão (acesso público), ψ2 = 0,4 (Tabela 11.2, locais com concentração de pessoas, como o
  `esc:calc` da rotina); com carga lançada, ψ2 = 0,3 (residencial, padrão da calculadora);
- eixo do apoio DENTRO do lance (viga sob os degraus): o vão vai de eixo a eixo e o trecho para fora do eixo fica fora
  do vão (balanço curto desprezado);
- vínculo de cada ponta: «Engastada» na ligação do apoio (`ApoioEscada.ligacao`) dá engastado; o resto, apoiado;
- fck do pavimento e cobrimento de laje do edifício (os mesmos do ℓb da rotina).

As extensões calculadas (0,15·ℓ na apoiada, x0/cos α + 1,5·d + 10φ ou ℓb,nec na engastada) entram onde o desenho tem
comprimento livre: na armação de partida (lance sem apoios no corte), a negativa vai até a maior extensão das duas
pontas no lugar de 1/4 do vão. Na rotina os comprimentos são os dela (ℓb e ℓr), como o `esc:dim-lance` faz; a
extensão calculada fica conferida e avisada (D-891 item 9).

Unidades: m, kN, kN/m², MPa; As em cm²/m; bitolas em mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import escada_lisa_calculo as ec
from estructo.modelo import escadas as es

BITOLAS_ROTINA = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0)       # mm, `esc:escolher`
REVESTIMENTO_PADRAO = 1.0      # kN/m², o padrão da calculadora (DadosEscadaLisa)
ACIDENTAL_PADRAO = 3.0         # kN/m², NBR 6120:2019 acesso público (D-891 item 2, CONSERVADOR)


def escolher(as_cm2: float, bitola_min: float, s_min_cm: float, s_max_cm: float) -> tuple[float, float] | None:
    """(bitola mm, espaçamento m) da rotina (`esc:escolher`): a primeira bitola ≥ `bitola_min` com
    s = mín(s_max; 2,5·⌊(100·A_barra/As)/2,5⌋) ≥ s_min; None se nenhuma cabe."""
    as_cm2 = max(float(as_cm2), 1e-9)
    for fi in BITOLAS_ROTINA:
        if fi < bitola_min - 1e-9:
            continue
        area = math.pi * (fi / 20.0) ** 2 * 100.0             # cm²·cm por metro de largura
        s = min(s_max_cm, 2.5 * math.trunc(area / as_cm2 / 2.5 + 1e-6))
        if s >= s_min_cm - 1e-9:
            return fi, round(s / 100.0, 4)
    return None


def _area_m(bitola_mm: float, s_m: float) -> float:
    return math.pi * (bitola_mm / 20.0) ** 2 / s_m              # cm²/m


@dataclass
class Dimensionamento:
    dados: ec.DadosEscadaLisa
    resultado: ec.ResultadoEscadaLisa | None       # None: o motor recusou os dados (fica a partida, avisada)
    parametros: el.ParametrosEscada | None
    avisos: list = field(default_factory=list)
    recusa: str | None = None                      # ID.2: o Md que não cabe no lance (ELU, D-1291)


def _eixo(apoios, extremo: str) -> float | None:
    v = next((a for a in apoios if a.extremo == extremo and a.tipo in ("Viga", "Pilar")), None)
    return None if v is None else (v.s0 + v.s1) / 2.0


def _cargas(escada) -> tuple[float, float, bool]:
    """(revestimento, acidental, padrão?) em kN/m² em projeção."""
    cargas = list(getattr(escada, "cargas", None) or ())
    if not cargas:
        return REVESTIMENTO_PADRAO, ACIDENTAL_PADRAO, True
    g = sum(float(c.valor) for c in cargas if c.natureza == "Permanente")
    q = sum(float(c.valor) for c in cargas if c.natureza != "Permanente")
    return g, q, False


def dados_de_calculo(escada, apoios, cobrimento: float, fck: float | None) -> ec.DadosEscadaLisa:
    """Os dados da calculadora para o lance `escada` com os apoios do corte A-A (hipóteses do módulo)."""
    L = es.comprimento(escada)
    ei, ef = _eixo(apoios, "Início"), _eixo(apoios, "Fim")
    ei = 0.0 if ei is None else ei
    ef = L if ef is None else ef
    sobra_pe, sobra_topo = max(0.0, -ei), max(0.0, ef - L)
    lance = L - max(0.0, ei) - max(0.0, L - ef)            # eixo dentro do lance: o vão encurta
    if sobra_pe > 1e-9 and sobra_topo > 1e-9:                # um patamar só: a menor sobra entra como lance
        if sobra_pe >= sobra_topo:
            lance, patamar, lado = lance + sobra_topo, sobra_pe, "pé"
        else:
            lance, patamar, lado = lance + sobra_pe, sobra_topo, "topo"
    elif sobra_pe > 1e-9:
        patamar, lado = sobra_pe, "pé"
    else:
        patamar, lado = sobra_topo, "topo"
    g, q, padrao = _cargas(escada)
    lig = {a.extremo: getattr(a, "ligacao", "Articulada") for a in getattr(escada, "apoios", None) or ()}
    return ec.DadosEscadaLisa(
        nome=escada.nome, vao=round(lance, 6), largura=float(escada.largura), h=float(escada.espessura),
        espelho=float(escada.espelho), piso=float(escada.piso), revestimento=g, acidental=q,
        fck=20.0 if fck is None else float(fck), cobrimento=float(cobrimento), patamar=round(patamar, 6),
        lado_patamar=lado, psi2=0.4 if padrao else 0.3,
        vinculo_pe="engastado" if lig.get("Início") == "Engastada" else "apoiado",
        vinculo_topo="engastado" if lig.get("Fim") == "Engastada" else "apoiado")


def parametros_da_rotina(r: ec.ResultadoEscadaLisa, base: el.ParametrosEscada = el.ParametrosEscada()
                         ) -> el.ParametrosEscada:
    """As bitolas e os espaçamentos do detalhe pelo `esc:dim-lance` da rotina com os As do motor (docstring)."""
    h_cm = 100.0 * r.dados.h
    s_max = min(20.0, 2.0 * h_cm)
    as_pos = r.principal.as_necessaria
    main = escolher(as_pos, 8.0, 10.0, s_max) or (20.0, 0.10)    # a rotina também cai em ø20 C/10 (avisado)
    topo = r.negativos.get("topo")
    if topo is not None and topo.camada.as_necessaria > as_pos:
        main = escolher(topo.camada.as_necessaria, 8.0, 10.0, s_max) or main
    as_min = r.principal.as_min
    as_dist = max(0.2 * _area_m(*main), 0.9, 0.5 * as_min)
    dist = escolher(as_dist, 5.0, 10.0, 30.0) or (base.bitola_distribuicao, base.espacamento_distribuicao)
    pe = r.negativos["pé"]
    neg = escolher(pe.camada.as_necessaria, 6.3, 10.0, s_max) or (base.bitola_negativa, base.espacamento_negativa)
    ext = max(n.extensao for n in r.negativos.values())
    return replace(base, bitola_principal=main[0], espacamento_principal=main[1],
                   bitola_distribuicao=dist[0], espacamento_distribuicao=dist[1],
                   bitola_negativa=neg[0], espacamento_negativa=neg[1],
                   bitola_reforco=neg[0], espacamento_reforco=neg[1],
                   extensao_negativa=round(ext, 4), calculado=True)


def _avisos(escada, r: ec.ResultadoEscadaLisa, par: el.ParametrosEscada, padrao_cargas: bool, arm) -> list:
    """Os avisos do cálculo; `arm` = a armação da rotina (None = a de partida, que já usa a extensão calculada)."""
    nome = escada.nome
    av = [f"{nome} (cálculo da escada): {a}" for a in r.avisos]
    if _area_m(par.bitola_principal, par.espacamento_principal) < r.principal.as_necessaria - 1e-9 or \
            _area_m(par.bitola_negativa, par.espacamento_negativa) < r.negativos["pé"].camada.as_necessaria - 1e-9:
        av.append(f"{nome} (cálculo da escada): nenhuma bitola até ø20 com espaçamento ≥ 10 cm atende o As; "
                  "aumentar h")
    if padrao_cargas:
        av.append(f"{nome} (cálculo da escada): sem carga lançada na escada; adotados revestimento 1,0 kN/m² e "
                  "acidental 3,0 kN/m² (D-891 item 2, CONSERVADOR)")
    if arm is None:
        return av
    for n in r.negativos.values():
        ext = f"{100 * n.extensao:.0f}"
        if n.ponta == "pé":
            lb = el.lb_cm(r.dados.fck, par.bitola_negativa)
            if n.extensao * 100.0 > lb + 1e-6:
                av.append(f"{nome} (cálculo da escada): o negativo do pé pede {ext} cm da face do apoio; a rotina de "
                          f"escadas cruza a N{arm.peca('negativa').marca} para o fundo do lance, ancorada com "
                          f"ℓb = {lb:.0f} cm (D-891 item 9)")
        elif arm.rotina.get("temPS"):
            if n.extensao > par.perna_reforco + 1e-6:
                av.append(f"{nome} (cálculo da escada): o negativo do topo pede {ext} cm da face do apoio; o reforço "
                          f"do canto da rotina tem ℓr = {100 * par.perna_reforco:.0f} cm (D-891 item 9)")
        else:
            av.append(f"{nome} (cálculo da escada): o negativo do topo pede {ext} cm da face do apoio; sem patamar "
                      "superior, a rotina de escadas não tem barra em cima no topo (D-891 item 9)")
    return av


def dimensionar(escada, apoios, cobrimento: float, fck: float | None,
                base: el.ParametrosEscada = el.ParametrosEscada()) -> Dimensionamento | None:
    """O dimensionamento da escada lisa reta do modelo; None quando não se aplica (outro tipo, patamar no meio do
    lance ou pisos diferentes, que o motor não cobre). Quando o motor recusa os dados (Md que não cabe, dado
    inválido), `resultado` e `parametros` ficam None e o aviso diz que o detalhe ficou com a armação de partida SEM
    verificação (revisão do P.12c-escada4: o recuo silencioso ao ø8 C/15 era contra a segurança)."""
    if es.tipo(escada) != "Lisa" or es.indice_do_patamar(escada) is not None \
            or len(es.trechos_da_linha(escada)) != 1:
        return None
    d = dados_de_calculo(escada, tuple(apoios), cobrimento, fck)
    try:
        r = ec.calcular(d)
    except ec.NaoCabe as erro:                     # ID.2: impossível dimensionar (sem a partida, D-1291)
        return Dimensionamento(d, None, None, [f"{escada.nome} (cálculo da escada): {erro}"], recusa=str(erro))
    except (ValueError, ZeroDivisionError) as erro:
        return Dimensionamento(d, None, None, [
            f"{escada.nome} (cálculo da escada): {erro}; o detalhe ficou com a armação de partida, SEM verificação"])
    par = parametros_da_rotina(r, base)
    _vi, ti, _li = el._apoios_da_ponta(tuple(apoios), "Início")
    _vf, tf, _lf = el._apoios_da_ponta(tuple(apoios), "Fim")
    arm = el.armar(escada, cobrimento, par, tuple(apoios), fck) if ti is not None and tf is not None else None
    return Dimensionamento(d, r, par, _avisos(escada, r, par, _cargas(escada)[2], arm))


def com_as_barras(r: ec.ResultadoEscadaLisa, principal: tuple, negativa: tuple,
                  negativa_topo: tuple | None) -> ec.ResultadoEscadaLisa:
    """R.9: o resultado do motor conferido com as barras (bitola mm, espaçamento m) que estão no detalhe, também as ajustadas
    à mão: d = h − c − φ/2 e As de cada camada, VRd1 (19.4.1) e flecha (17.3.2.1) refeitos com elas. `negativa_topo`:
    None = sem barra em cima no topo (As,ef = 0; a ponta engastada fica sem ρ1 no VRd1). ValueError: o Md não cabe."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes.trelicada import vrd1
    d = r.dados

    def camada(c, barra):
        fi, s = barra if barra is not None else (c.bitola, 0.0)
        alt = d.h - d.cobrimento - fi / 2000.0
        return replace(c, bitola=fi, espacamento=s, d=alt, as_calc=dm.as_flexao(c.md, d.h, alt, d.fck, d.fyk), avisos=[])
    pr = camada(r.principal, principal)
    negativos = {ponta: replace(n, camada=camada(n.camada, negativa if ponta == "pé" else negativa_topo))
                 for ponta, n in r.negativos.items()}
    v1 = min([vrd1(1.0, pr.d, pr.as_efetiva, d.fck)]
             + [vrd1(1.0, n.camada.d, n.camada.as_efetiva, d.fck) for n in negativos.values() if n.vinculo == "engastado"])
    alivio = (1.0 - d.psi2) * d.acidental                          # combinação quase permanente (item 7 do motor)
    tr_qp = ec.trechos(d, r.carga - alivio, r.carga_patamar - alivio if d.patamar > 0 else 0.0)
    return replace(r, principal=pr, negativos=negativos, vrd1=v1, flecha=ec._flecha(d, tr_qp, pr))
