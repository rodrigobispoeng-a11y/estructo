"""P.7n2: detalhes dos pilares do modelo para a prancha de pilares (formato da 011 do escritório). Sem Qt.

O processamento do edifício-modelo ainda não entrega os esforços dos pilares (o pórtico está bloqueado), então a
armação é a de PARTIDA, sem esforços, como a dos blocos (P.7n1) e a das escadas (P.6g2): a prancha serve para conferir
o desenho (U.13c), não as armaduras. Hipóteses da partida (D-353, todas marcadas):

- lances: os do pilar no modelo, de baixo para cima, com o pavimento tipo aberto nas ocorrências («Tipo 1» a
  «Tipo 6»; `Edificio.instancias`), a seção de cada ocorrência (`pavimento_tipo.ler`, com as exceções dela) e as
  cotas das ocorrências; o nível de cada lance é o nome da ocorrência na cota do topo (como o `_nivel` do U.13b) e o
  nível da base do pilar, o da ocorrência onde ele nasce;
- longitudinais (17.3.5.3): bitola única, a menor de 10, 12,5, 16, 20 e 25 mm (φℓ ≥ 10 mm, 17.3.5.3.1) com
  As ≥ 0,4 % Ac (o mínimo da 17.3.5.3.1 sem o termo de Nd, que a partida não tem); barras nos cantos e, em cada face,
  intermediárias até o espaçamento entre eixos ficar ≤ min(2b, 40 cm) (17.3.5.3.2);
- estribos (18.4.3): φt = o menor de 5, 6,3, 8 e 10 mm com φt ≥ φℓ/4; s = min(20 cm, menor dimensão da seção,
  12 φℓ no CA-50), em cm inteiros para baixo; aço do estribo como no U.13b (CA-60 no φ5);
- barras tratadas como TRACIONADAS em todos os lances (traspasse da 9.5.2.2): sem esforços, não dá para garantir
  barra só comprimida (CONSERVADOR);
- fck: o dos pilares do edifício (`fck_do_pavimento(..., pilares=True)`, o menor das ocorrências); cobrimento: o do
  pilar (`dimensionamento.cobrimento_do_pilar`);
- arranque: embutido na fundação onde o pilar nasce (bloco ou sapata do pavimento de nascimento que lista o pilar),
  até a altura dela menos o cobrimento dela (`modelo.blocos.cobrimento_do_bloco`), com o gancho de 20 cm no pé (D-311);
  pilar sem fundação embaixo (pedido do Eng. Rodrigo de 26/11/2026, D-581): arranque reto, sem gancho e sem estribos
  abaixo do nível, com o comprimento do critério `pilares_arranque_sem_fundacao`: pela bitola, ℓb,nec da 9.4.2.5
  (As,calc/As,ef = 1, α = 1 da barra reta, boa aderência) de 5 em 5 cm para cima, ou o valor fixo; a ancoragem no
  elemento de apoio fica como pendência (não verificada);
- prolongamento acima do último nível = ℓb,nec da barra do último lance (9.4.2.5, As,calc/As,ef = 1, boa aderência),
  de 5 em 5 cm para cima: a ancoragem do topo fica coberta enquanto a D-309 não diz o critério do escritório;
- grampos (18.2.4) pela armação do pilar (U.13e1), com o arranjo (nx, ny) de cada lance.

Com o dimensionamento do modelo (`documentos(..., resultados, esforcos)`), lances, arranjos e estribos vêm do U.13b
(`pilares.armacao_modelo`) e só o embutimento e o prolongamento ficam os da partida; o pilar que o U.13b não cobre sai
com a partida e um aviso. Ficam de fora, com aviso, os pilares que a armação recusa (`armacao.ArmacaoNaoCoberta`: seção
que aumenta numa direção e diminui na outra, forma em L, em U ou outra; U.13e3). Pilares iguais saem num detalhe só, como os blocos («P1=P3», tabela «(X2)»): mesmos
lances (níveis, cotas, seção), mesmo arranjo e as mesmas posições.
"""
from __future__ import annotations

import gc
import math
from dataclasses import replace
from typing import NamedTuple

from estructo.aplicacoes.indicacoes import marcar_multiplicador
from estructo.desenho.montagem import chave_natural
from estructo.modelo.elementos import TRABALHO_PILAR
from estructo.modelo.pre_moldado import fck_final_da_peca
from estructo.tqs import so_tqs
from estructo.pilares.armacao import (TRASPASSE_CONSTANTE, ArmacaoNaoCoberta, LanceArmacao,
                                      armar_pilar, juntar_arranque)

BITOLAS_LONGITUDINAIS = (10.0, 12.5, 16.0, 20.0, 25.0)      # mm (NBR 7480; φℓ ≥ 10 mm, 17.3.5.3.1)
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0)                     # mm (NBR 7480)
TAXA_MINIMA = 0.004                                          # 17.3.5.3.1: As,min ≥ 0,4 % Ac
ESPACAMENTO_MAXIMO = 0.40                                    # m, 17.3.5.3.2 (e ≤ 2b)
S_ESTRIBO_MAXIMO = 0.20                                      # m, 18.4.3
N_PHI_ESTRIBO_CA50 = 12                                      # 18.4.3: s ≤ 12 φℓ no CA-50
PASSO_CM = 5
TOL = 1e-6


def _area(n: int, phi_mm: float) -> float:
    return n * math.pi * (phi_mm / 1000.0) ** 2 / 4.0


def estribo_minimo(phi_l_mm: float) -> float:
    """18.4.3: o menor φt comercial com φt ≥ 5 mm e φt ≥ φℓ/4."""
    return next(p for p in BITOLAS_ESTRIBO if p >= phi_l_mm / 4.0 - TOL)


def barras_por_face(lado: float, menor_lado: float, cobrimento: float, phi_t_mm: float, phi_l_mm: float) -> int:
    """Barras numa face de comprimento `lado` (cantos incluídos) para o espaçamento entre eixos ≤ min(2b, 40 cm)
    (17.3.5.3.2), com os eixos das barras de canto a c + φt + φℓ/2 das faces."""
    d = cobrimento + (phi_t_mm + phi_l_mm / 2.0) / 1000.0
    emax = min(2.0 * menor_lado, ESPACAMENTO_MAXIMO)
    return math.ceil((lado - 2.0 * d) / emax - 1e-9) + 1


def arranjo_de_partida(b: float, h: float, cobrimento: float) -> tuple[float, int, int, float, float]:
    """(φℓ mm, nx, ny, φt mm, s m) da partida (cabeçalho): nx barras na face de largura b, ny na de altura h."""
    menor = min(b, h)
    for phi in BITOLAS_LONGITUDINAIS:
        phi_t = estribo_minimo(phi)
        nx = barras_por_face(b, menor, cobrimento, phi_t, phi)
        ny = barras_por_face(h, menor, cobrimento, phi_t, phi)
        n = 2 * nx + 2 * (ny - 2)
        if _area(n, phi) >= TAXA_MINIMA * b * h - 1e-12:
            s_cm = math.floor(min(S_ESTRIBO_MAXIMO, menor, N_PHI_ESTRIBO_CA50 * phi / 1000.0) * 100.0 + 1e-6)
            return phi, nx, ny, phi_t, s_cm / 100.0
    if so_tqs.ativo():          # T.7c: as barras são as do TQS; a partida só precisa de um arranjo que caiba na seção
        return phi, nx, ny, phi_t, S_ESTRIBO_MAXIMO
    raise ArmacaoNaoCoberta(f"seção {b:g} × {h:g} sem arranjo de partida até φ25")


def _aco_do_estribo(phi_t_mm: float) -> str:
    return "CA-60" if abs(phi_t_mm - 5.0) < 1e-9 else "CA-50"       # como o U.13b (`armacao_modelo.aco_do_estribo`)


def _instancia_na_cota(edificio, cota: float):
    return next((i for i in edificio.instancias() if abs(i.cota - cota) < TOL), None)


def nome_do_nivel_base(edificio, cota: float) -> str:
    """Nome do nível no pé do pilar. EO.5 (07/12/2026, OBRA-3 × entrega real: todo pilar com «TOPO FUN» no pé): o
    pilar que nasce na sapata ou no bloco, abaixo do pavimento mais baixo, ou entre plantas, fica com a ocorrência
    mais alta na cota do pé ou abaixo dela; abaixo de todas, a mais baixa. Antes ficava sem nome."""
    instancias = edificio.instancias()
    if not instancias:
        return ""
    abaixo = [i for i in instancias if i.cota <= cota + TOL]
    return (max(abaixo, key=lambda i: i.cota) if abaixo else min(instancias, key=lambda i: i.cota)).nome


def lances_do_pilar(edificio, pilar, unir: bool = True) -> tuple[list[LanceArmacao], list[tuple[int, int]], str, float]:
    """(lances de armação de baixo para cima, arranjos (nx, ny), nível da base, cobrimento) do pilar do modelo.
    D-1360 (EO.5): os lances que atravessam um nível sem viga nem laje (`modelo.travamento_pilar`) saem num lance
    contínuo, da base do de baixo ao topo do de cima, com o nome do nível de cima (`unir`: critério
    `pilares_unir_lances_sem_travamento`)."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares import armacao_modelo as am
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    # T.7e: no «só com as armaduras do TQS» a partida só dá os lances e a seção; as barras e os estribos são os do desenho
    # do TQS, e a circular e o «Poligonal» retangular (D-2061) também entram
    circular = so_tqs.ativo() and pilar.forma == "Circular"
    geo = pilar
    if so_tqs.ativo() and pilar.forma == "Poligonal":
        from estructo.pilares.poligono_equivalente import equivalente
        geo = equivalente(pilar, pilar.lances[0])[0] if pilar.lances else pilar
    # T.7f: a L, a U, o T e o polígono sem nome também: a partida é a caixa da seção, com a forma dela, e o contorno, as barras,
    # os estribos e os grampos vêm da seção lida do desenho (`armacao_importada`)
    if geo.forma != "Retangular" and not so_tqs.ativo():
        raise ArmacaoNaoCoberta(f"pilar {pilar.forma.lower()} (U.13e)")
    from estructo.modelo.travamento_pilar import grupos_de_trechos
    lances, arranjos, cobs = [], [], set()
    esticar = am._ao_longo_do_eixo(edificio, pilar)          # D-576: o inclinado em verdadeira grandeza
    for g in grupos_de_trechos(edificio, pilar, unir):   # D-590: o lance guardado na ocorrência do topo
        inst, topo = g[0].base, g[-1].topo
        ocorrencia = pt.ler(pilar, topo.pavimento_id, topo.indice)
        sec = ocorrencia.lance(topo.pavimento_id)
        if sec is None:
            continue
        cob = cobrimento_do_pilar(edificio, ocorrencia)
        cobs.add(round(cob, 6))
        if circular:
            lances.append(LanceArmacao(topo.nome, esticar(inst.cota), esticar(topo.cota), sec.b, sec.b, 6, 10.0, 5.0, 0.12,
                                       tracionadas=True, aco_estribo=_aco_do_estribo(5.0), forma="circular",
                                       numeros=am.numeros_do_lance(edificio, inst.cota, topo.cota)))
            arranjos.append((0, 0))
            continue
        geo_l = ocorrencia
        if so_tqs.ativo() and pilar.forma == "Poligonal":
            geo_l, sec = equivalente(ocorrencia, sec)                # cada lance com a forma dele: a L pode virar retângulo
        forma = _FORMA_DO_LANCE.get(geo_l.forma, "poligonal")
        b, h = _caixa_da_secao(sec) if forma != "retangular" else (sec.b, sec.h)
        phi, nx, ny, phi_t, s = arranjo_de_partida(b, h, cob)
        lances.append(LanceArmacao(topo.nome, esticar(inst.cota), esticar(topo.cota), b, h, 2 * nx + 2 * (ny - 2), phi, phi_t,
                                   s, tracionadas=True, aco_estribo=_aco_do_estribo(phi_t), arranjo=(nx, ny), forma=forma,
                                   origem=am.origem_do_lance(geo_l, b, h) if forma == "retangular" else (0.0, 0.0),   # fatia 5
                                   numeros=am.numeros_do_lance(edificio, inst.cota, topo.cota)))   # D-1360
        arranjos.append((nx, ny))
    if not lances:
        raise ArmacaoNaoCoberta("sem lances")
    if len(cobs) > 1:
        raise ArmacaoNaoCoberta("cobrimento diferente entre os lances (U.13e)")
    return lances, arranjos, nome_do_nivel_base(edificio, lances[0].cota_base), next(iter(cobs))


_FORMA_DO_LANCE = {"Retangular": "retangular", "Em L": "L", "Em U": "U", "Em T": "T"}


def _caixa_da_secao(sec) -> tuple[float, float]:
    """(b, h) da caixa da seção do lance: a do polígono, ou a do lance (na L, na U e no T, b e h já são a caixa)."""
    if not getattr(sec, "poligono", None):
        return sec.b, sec.h
    xs, ys = zip(*sec.poligono)
    return max(xs) - min(xs), max(ys) - min(ys)


def fundacao_do_pilar(edificio, pilar):
    """O bloco, a sapata ou o tubulão do pavimento de nascimento que lista o pilar; None sem fundação."""
    pav = next((p for p in edificio.pavimentos if p.id == pilar.nasce_pavimento_id), None)
    for chave in ("blocos", "sapatas", "tubuloes"):
        for f in getattr(pav, chave, None) or []:
            if pilar.id in (getattr(f, "pilares", None) or []):
                return f
    return None


def fundacao_no_detalhe(edificio, pilar) -> dict | None:
    """D-933: {"contorno", "cobrimento"} da sapata ou do bloco sob o pilar no sistema do detalhe
    (`colocacao.barras_pilar`: x ao longo de b, y ao longo de h, origem no centro da seção do primeiro lance, m),
    para o 3D virar o gancho do arranque que sairia dela (sapata de divisa). None sem fundação, ou no pilar que a
    colocação não monta (poligonal, L, U, T, inclinado)."""
    from estructo.geometria.solidos import retangulo_pilar
    from estructo.modelo.blocos import cobrimento_do_bloco
    f = fundacao_do_pilar(edificio, pilar)
    la = (getattr(pilar, "lances", None) or [None])[0]
    if f is None or la is None or not getattr(f, "contorno", None) or getattr(la, "poligono", None) or \
            getattr(la, "abas", None) or getattr(pilar, "inclinado", False) or \
            getattr(pilar, "forma", "Retangular") not in ("Retangular", "Circular"):
        return None
    h = la.b if pilar.forma == "Circular" else la.h
    q = retangulo_pilar(float(pilar.x), float(pilar.y), float(la.b), float(h), float(pilar.angulo or 0.0),
                        pilar.insercao)
    cx, cy = sum(p[0] for p in q) / 4.0, sum(p[1] for p in q) / 4.0
    ca, sa = math.cos(float(pilar.angulo or 0.0)), math.sin(float(pilar.angulo or 0.0))
    (ox, oy), af = f.origem, float(getattr(f, "angulo", 0.0) or 0.0)
    cf, sf = math.cos(af), math.sin(af)
    contorno = []
    for u, v in f.contorno:
        X, Y = ox + u * cf - v * sf - cx, oy + u * sf + v * cf - cy        # planta, relativo ao centro do pilar
        contorno.append([round(X * ca + Y * sa, 6), round(-X * sa + Y * ca, 6)])
    return {"contorno": contorno, "cobrimento": float(cobrimento_do_bloco(edificio, f))}


def embutimento_de_partida(edificio, pilar) -> float | None:
    """m: altura da fundação menos o cobrimento dela (cabeçalho); None sem fundação embaixo."""
    from estructo.modelo.blocos import cobrimento_do_bloco
    f = fundacao_do_pilar(edificio, pilar)
    if f is None or not getattr(f, "altura", None):
        return None
    return round(float(f.altura) - cobrimento_do_bloco(edificio, f), 6)


ARRANQUE_PELA_BITOLA, ARRANQUE_VALOR_FIXO = "Pela bitola (ℓb,nec)", "Valor fixo"     # D-581


def arranque_sem_fundacao_m(fck: float, phi_mm: float, arranque: dict | None = None, aco: str = "CA-50") -> float:
    """m: comprimento do arranque do pilar sem fundação lançada (D-581, cabeçalho): critério
    `pilares_arranque_sem_fundacao` (`sem_fundacao` nas `opcoes_de_arranque`) e o valor fixo
    `pilares_arranque_sem_fundacao_comprimento` (`sem_fundacao_m`); o que faltar = o padrão dos critérios."""
    from estructo import criterios as cr
    a = arranque or {}
    modo = a.get("sem_fundacao", cr.POR_CHAVE["pilares_arranque_sem_fundacao"].padrao)
    if modo == ARRANQUE_VALOR_FIXO:
        return float(a.get("sem_fundacao_m", cr.POR_CHAVE["pilares_arranque_sem_fundacao_comprimento"].padrao))
    return prolongamento_de_partida(fck, phi_mm, aco)        # ℓb,nec reta (α = 1), de 5 em 5 cm para cima


def base_tracionada(edificio, pilar, esforcos) -> bool:
    """SE.6d: em alguma combinação de ELU, parte da seção da base do pilar traciona (flexão composta elástica)? Sem esforços, não."""
    from estructo.fundacoes import topo_tubulao as tt
    from estructo.modelo.blocos import secao_do_pilar
    na_base = [e for e in esforcos or () if e.pilar == pilar.id and e.estado_limite == "ELU" and e.estacao == "base"]
    if not na_base:
        return False
    cota, secao = min(e.cota for e in na_base), secao_do_pilar(edificio, pilar, pilar.nasce_pavimento_id)
    return any(tt.contato(tt.CargaDoPilar(pilar.nome, tuple(secao), e.N, e.Mx, e.My), 1.0, 1.0).tracionado for e in na_base if e.cota < cota + 1e-6)


def _distancia_a_gaiola(edificio, pilar, tubulao, cobrimento: float) -> float:
    """m: o que separa, no máximo, a barra do pilar da barra da gaiola: o raio dela sem o cobrimento menos o da barra mais próxima do eixo."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo.blocos import secao_do_pilar
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    (x0, y0), secao = tubulao.origem, [(float(x), float(y)) for x, y in secao_do_pilar(edificio, pilar, pilar.nasce_pavimento_id)]
    perto = min(pg.distancia_ponto_segmento((x0, y0), a, b) for a, b in zip(secao, secao[1:] + secao[:1])) \
        if pg.ponto_no_poligono((x0, y0), secao) == "dentro" else 0.0
    return float(tubulao.fuste) / 2.0 - cobrimento - max(perto - cobrimento_do_pilar(edificio, pilar), 0.0)


def _arranque_no_tubulao(edificio, pilar, fck: float, phi_mm: float, tracionado: bool = False, alfa_0t: float | None = None) -> tuple[float, list[str]] | None:
    """(m, pendências): SE.6c, a barra reta do pilar que nasce no fuste do tubulão: max(40φ; ℓb,nec) (`armacao.entrada_curta_cm`), com o menor fck dos dois, no máximo
    até o fundo menos o cobrimento. None sem tubulão. SE.6d (D-2846): `tracionado`, a barra emenda com as da gaiola por traspasse: cobrimento do topo, onde a gaiola
    começa, mais ℓ0t (9.5.2.2.1), mais a distância livre entre as barras quando passa de 4φ (9.5.2)."""
    from estructo.modelo.blocos import cobrimento_do_bloco
    from estructo.modelo.elementos import Tubulao
    from estructo.pilares.armacao import entrada_curta_cm, traspasse_tracao_cm
    f = fundacao_do_pilar(edificio, pilar)
    if not isinstance(f, Tubulao):
        return None
    fck_f = float(f.fck if f.fck is not None else getattr(edificio, "fck_fundacoes", fck))
    c = cobrimento_do_bloco(edificio, f)
    pede, cabe = entrada_curta_cm(min(float(fck), fck_f), phi_mm) / 100.0, float(f.comprimento) - c
    if tracionado:
        livre = _distancia_a_gaiola(edificio, pilar, f, c)
        l0t = traspasse_tracao_cm(min(float(fck), fck_f), phi_mm, alfa_0t=tirante_alfa_0t(None) if alfa_0t is None else alfa_0t) / 100.0
        pede = math.ceil((c + l0t + (livre if livre > 4.0 * phi_mm / 1000.0 else 0.0)) * 100.0 / PASSO_CM - 1e-6) * PASSO_CM / 100.0
    return (pede, []) if pede <= cabe + 1e-9 else (
        cabe, [f"{f.nome}: o tubulão tem {cabe * 100:.0f} cm para o arranque do pilar, que pede {pede * 100:.0f} cm; ancoragem não verificada"])


def arranque_do_pilar(edificio, pilar, fck: float, phi_mm: float, arranque: dict | None = None, esforcos=None):
    """(embutimento em m, gancho em cm, estribos na fundação, pendências) do arranque: na fundação lançada, o da
    partida (D-311, D-420); sem ela, o reto da D-581 (cabeçalho), com a pendência da ancoragem no apoio. `esforcos`: [`EsforcoPilar`] do
    dimensionamento, para o pilar de base tracionada no tubulão (SE.6d)."""
    from estructo.modelo.elementos import Tubulao
    from estructo.pilares.armacao import GANCHO_ARRANQUE_CM
    emb = embutimento_de_partida(edificio, pilar)
    if emb is not None:
        return emb, GANCHO_ARRANQUE_CM, True, []
    no_tubulao = None
    if isinstance(fundacao_do_pilar(edificio, pilar), Tubulao):              # SE.6c, D-2845
        no_tubulao = _arranque_no_tubulao(edificio, pilar, fck, phi_mm, base_tracionada(edificio, pilar, esforcos), tirante_alfa_0t(arranque))
    if no_tubulao is not None:
        return no_tubulao[0], 0, True, no_tubulao[1]
    na_viga = arranque_em_viga(edificio, pilar, fck, phi_mm, arranque)        # FR.2c1, D-1161
    if na_viga is not None:
        return na_viga[0], 0, False, na_viga[1]
    emb = arranque_sem_fundacao_m(fck, phi_mm, arranque)
    return emb, 0, False, [f"sem bloco ou sapata lançados embaixo: arranque reto de {emb * 100:.0f} cm (D-581); "
                           "ancoragem no elemento de apoio não verificada"]


def prolongamento_de_partida(fck: float, phi_mm: float, aco: str = "CA-50") -> float:
    """m: ℓb,nec (9.4.2.5, As,calc/As,ef = 1, α = 1, boa aderência) de 5 em 5 cm para cima."""
    from estructo.concreto import ancoragem as anc
    cm = anc.lb_nec(fck, phi_mm, 1.0, 1.0, aco, True) / 10.0
    return math.ceil(cm / PASSO_CM - 1e-9) * PASSO_CM / 100.0


def _fck(edificio, pilar) -> float:
    fck = fck_final_da_peca(edificio, pilar, "Pilar") or pilar.fck                    # PRE.6d (D-2920)
    if fck is not None:
        return float(fck)
    fcks = [edificio.fck_do_pavimento(p, pilares=True) for p in edificio.pavimentos
            if any(la.pavimento_id == p.id for la in pilar.lances)]
    return float(min(fcks))


def arranque_junto(lances, arranque: dict | None) -> bool:
    """U.13e3f (D-317): o arranque sai junto com as barras do primeiro lance? `arranque`: os critérios
    `pilares_juntar_arranque` (`criterio`), `pilares_juntar_arranque_bitola_min` (`bitola_min_mm`) e
    `pilares_juntar_arranque_pe_direito_max` (`pe_direito_max`); o que faltar = o padrão dos critérios (Eng. Rodrigo,
    19/11/2026: separado, barra curta saindo da fundação, e junto só até o pé-direito limite; D-421)."""
    from estructo import criterios as cr
    padrao = {"criterio": cr.POR_CHAVE["pilares_juntar_arranque"].padrao,
              "bitola_min_mm": float(cr.POR_CHAVE["pilares_juntar_arranque_bitola_min"].padrao),
              "pe_direito_max": float(cr.POR_CHAVE["pilares_juntar_arranque_pe_direito_max"].padrao)}
    a = {**padrao, **{k: v for k, v in (arranque or {}).items() if k not in ("traspasse_escritorio", "fim_no_topo",
                                                                          "variacao_secao", "estribo_parede", "grampos",
                                                                          "tirante_gama_f", "tirante_alfa_0t",
                                                                          "sem_fundacao", "sem_fundacao_m",
                                                                          "acrescimo_sapata",
                                                                          "traspasse_reservatorio",
                                                                          "emenda_alternada",
                                                                          "emenda_alternada_pe_direito",
                                                                          "emenda_alternada_folga",
                                                                          "traspasse_balanco",
                                                                          "arranque_viga",
                                                                          "arranque_bloco_alto",
                                                                          "arranque_bloco_alto_altura",
                                                                          "unir_lances")}}
    la = lances[0]
    return juntar_arranque(a.pop("criterio"), la.bitola_max_mm, la.altura, **a)


def traspasse_do_escritorio(arranque: dict | None) -> bool:
    """D-422: critério `pilares_traspasse_escritorio` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    a = arranque or {}
    return bool(a.get("traspasse_escritorio", cr.POR_CHAVE["pilares_traspasse_escritorio"].padrao))


def fim_no_topo(arranque: dict | None) -> bool:
    """D-309: critério `pilares_fim_no_topo` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    a = arranque or {}
    return bool(a.get("fim_no_topo", cr.POR_CHAVE["pilares_fim_no_topo"].padrao))


def acrescimo_sapata_cm(edificio, pilar, arranque: dict | None) -> int:
    """FR.2a (procedimento França 9300, D-1063): o acréscimo nas barras do 1º lance do pilar que nasce em sapata
    lançada (critério `pilares_acrescimo_sapata`, padrão 0); 0 no pilar sobre bloco ou sem fundação."""
    from estructo import criterios as cr
    from estructo.modelo.elementos import Sapata
    v = float((arranque or {}).get("acrescimo_sapata", cr.POR_CHAVE["pilares_acrescimo_sapata"].padrao))
    if v <= 0.0 or not isinstance(fundacao_do_pilar(edificio, pilar), Sapata):
        return 0
    return round(v * 100.0)


def morre_no_reservatorio(edificio, pilar) -> bool:
    """O pilar morre numa planta do tipo Reservatório. HIPÓTESE (D-1069): essa planta é o FUNDO da caixa, como no
    edifício-modelo (os pilares do núcleo sobem até o fundo do reservatório); o modelo não marca fundo nem tampa."""
    pav = next((p for p in edificio.pavimentos if p.id == pilar.morre_pavimento_id), None)
    return getattr(pav, "tipo", "") == "Reservatório"


def topo_reservatorio_cm(edificio, pilar, arranque: dict | None) -> int:
    """FR.2a (procedimento França 9300, D-1069): quanto as barras do pilar que morre no fundo do reservatório sobem
    acima do nível (critério `pilares_traspasse_reservatorio`, padrão 1,00 m); 0 nos outros pilares."""
    from estructo import criterios as cr
    v = float((arranque or {}).get("traspasse_reservatorio", cr.POR_CHAVE["pilares_traspasse_reservatorio"].padrao))
    if v <= 0.0 or not morre_no_reservatorio(edificio, pilar):
        return 0
    return round(v * 100.0)


TAXA_MAXIMA_NA_EMENDA = 0.08        # NBR 6118:2023, 17.3.5.3.2: 8 % de Ac, inclusive na região da emenda


def emenda_alternada(arranque: dict | None) -> tuple | None:
    """FR.2b (procedimento França 9300, D-1160): (pé-direito mínimo m, folga mínima m, taxa máxima) da emenda alternada
    pelos critérios `pilares_emenda_alternada*` (vêm com as `opcoes_de_arranque`); None = «Nunca»."""
    from estructo import criterios as cr
    a = arranque or {}
    if a.get("emenda_alternada", cr.POR_CHAVE["pilares_emenda_alternada"].padrao) == "Nunca":
        return None
    return (float(a.get("emenda_alternada_pe_direito", cr.POR_CHAVE["pilares_emenda_alternada_pe_direito"].padrao)),
            float(a.get("emenda_alternada_folga", cr.POR_CHAVE["pilares_emenda_alternada_folga"].padrao)),
            TAXA_MAXIMA_NA_EMENDA)


FLAMBAGEM_BALANCO = 2.0           # β do pilar em balanço (15.6, ℓe = 2ℓ); β ≥ 2 numa direção = sem travamento nela
TRABALHO_2LB = ("Tração e compressão", "Compatibilização")         # `elementos.TRABALHO_PILAR`, D-1161
FRANCA = "Pelo procedimento França"


def traspasse_2lb(pilar, arranque: dict | None) -> bool:
    """FR.2c1 (procedimento França 9300, critério `pilares_traspasse_balanco`, D-1161): emendas com 2·ℓb no pilar em
    balanço ou travado numa só direção (coeficiente de flambagem β ≥ 2 em alguma direção, o que o usuário marca no
    pilar; HIPÓTESE: o travamento pelas vigas que chegam não é lido) ou com o trabalho «Tração e compressão» ou
    «Compatibilização». O tirante («Só tração») já tem o seu traspasse (fatia 7)."""
    from estructo import criterios as cr
    a = arranque or {}
    if a.get("traspasse_balanco", cr.POR_CHAVE["pilares_traspasse_balanco"].padrao) != FRANCA:
        return False
    beta = max(float(getattr(pilar, "flambagem_x", 1.0) or 1.0), float(getattr(pilar, "flambagem_y", 1.0) or 1.0))
    return beta >= FLAMBAGEM_BALANCO - 1e-9 or getattr(pilar, "trabalho", "") in TRABALHO_2LB


def arranque_em_viga(edificio, pilar, fck: float, phi_mm: float, arranque: dict | None):
    """FR.2c1 (procedimento França 9300, critério `pilares_arranque_viga`, D-1161): (embutimento m, pendências) do
    arranque do pilar que nasce em viga: mín(40φ de 5 em 5 cm para cima; do nível ao fundo da viga menos o cobrimento
    dela, com o desnível do topo). Menor que ℓb,nec (9.4.2.5): pendência «rever o número de barras». None quando o
    pilar não nasce em viga, o critério está em «Como sem fundação» ou não há viga sob o centro do pilar."""
    from estructo import criterios as cr
    from estructo.pilares.armacao import TRASPASSE_N_PHI, traspasse_do_escritorio_cm
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    a = arranque or {}
    if getattr(pilar, "nasce_em", "") != "Viga" or \
            a.get("arranque_viga", cr.POR_CHAVE["pilares_arranque_viga"].padrao) != FRANCA:
        return None
    lances = getattr(pilar, "lances", None) or []
    pav_id = getattr(pilar, "nasce_pavimento_id", None) or (lances[0].pavimento_id if lances else None)
    achada = _viga_no_centro(edificio, pav_id, _centro_do_pilar(edificio, pilar)) if pav_id else None
    if achada is None:
        return None
    v, h, dfs = achada
    na_viga = round(dfs + h - cobrimento_do_pilar(edificio, v), 6)
    emb = min(traspasse_do_escritorio_cm(phi_mm, TRASPASSE_N_PHI) / 100.0, na_viga)
    lb_nec = prolongamento_de_partida(fck, phi_mm)
    pend = []
    if emb < lb_nec - 1e-9:
        pend.append(f"arranque na viga {v.nome}: entra {emb * 100:.0f} cm, menos que ℓb,nec = {lb_nec * 100:.0f} cm "
                    "(9.4.2.5); rever o número de barras (procedimento França 9300, D-1161)")
    return emb, pend


def arranque_curto_cm(edificio, pilar, fck: float, phi_mm: float, arranque: dict | None) -> int:
    """FR.2c2 (procedimento França 9300, critérios `pilares_arranque_bloco_alto` e `..._altura`, D-1162): quanto o grupo
    curto do arranque entra na fundação (bloco ou sapata lançados) mais alta que o limite (padrão 2,00 m), cm:
    máx(40φ; ℓb,nec) (`armacao.entrada_curta_cm`), com o menor fck entre o do pilar e o da fundação (o do bloco ou
    da sapata, ou o das fundações do edifício; CONSERVADOR: a barra se ancora no concreto da fundação). 0 = todas as barras até o fundo."""
    from estructo import criterios as cr
    from estructo.pilares.armacao import entrada_curta_cm
    a = arranque or {}
    if a.get("arranque_bloco_alto", cr.POR_CHAVE["pilares_arranque_bloco_alto"].padrao) != FRANCA:
        return 0
    limite = float(a.get("arranque_bloco_alto_altura", cr.POR_CHAVE["pilares_arranque_bloco_alto_altura"].padrao))
    f = fundacao_do_pilar(edificio, pilar)
    if f is None or not getattr(f, "altura", None) or float(f.altura) <= limite + 1e-9:
        return 0
    # fck da fundação como o cálculo dela (`modelo.blocos.para_contrato`, `sapatas.calculo.materiais`): o próprio, ou o
    # das fundações do edifício
    fck_f = getattr(f, "fck", None)
    fck_f = float(fck_f) if fck_f is not None else float(getattr(edificio, "fck_fundacoes", fck))
    return entrada_curta_cm(min(float(fck), fck_f), phi_mm)


def variacao_secao(arranque: dict | None) -> str:
    """Fatia 5: critério `pilares_variacao_secao` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    a = arranque or {}
    return str(a.get("variacao_secao", cr.POR_CHAVE["pilares_variacao_secao"].padrao))


def estribo_parede(arranque: dict | None) -> str:
    """Fatia 6: critério `pilares_estribo_parede` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    a = arranque or {}
    return str(a.get("estribo_parede", cr.POR_CHAVE["pilares_estribo_parede"].padrao))


def grampos(arranque: dict | None) -> str:
    """D-425: critério `pilares_grampos` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    a = arranque or {}
    return str(a.get("grampos", cr.POR_CHAVE["pilares_grampos"].padrao))


def _viga_no_centro(edificio, pav_id: str, centro):
    """(viga, h no trecho, dfs no trecho) da planta `pav_id` cuja faixa (eixo a até b/2) contém o `centro`; None se
    nenhuma (D-798: o desnível do topo do trecho)."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo.consistencia_planta import TOL_CONTATO, _trechos
    from estructo.modelo.elementos import dfs_do_trecho
    pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
    for v in getattr(pav, "vigas", None) or []:
        for i, (a, b) in enumerate(_trechos(v)):
            if pg.distancia_ponto_segmento(centro, a, b) <= v.b / 2.0 + TOL_CONTATO:
                h = next((float(t["h"]) for t in v.secoes_trecho if t.get("trecho") == i and "h" in t), float(v.h))
                return v, h, dfs_do_trecho(v, i)
    return None


def _centro_do_pilar(edificio, pilar):
    from estructo.modelo.consistencia_planta import _centro_da_secao
    for la in pilar.lances:
        pav = next((p for p in edificio.pavimentos if p.id == la.pavimento_id), None)
        c = _centro_da_secao(edificio, pilar, pav) if pav is not None else None
        if c is not None:
            return c
    return (float(pilar.x), float(pilar.y))


def tirante_do_pilar(edificio, pilar, lances, fck: float, esforcos=None, alfa_0t: float | None = None):
    """Fatia 7 (`pilares.tirante`, D-426): `TiranteArmacao` do pilar tracionado, None se não é tirante, e as pendências
    da ancoragem. Viga sustentada: a da planta da base do primeiro lance com a faixa sobre o centro do pilar; o
    embutimento vai do nível até o fundo dela menos o cobrimento dela (com o desnível do topo, `dfs`). Viga de cima: a
    da planta do topo do último lance; com desnível no topo, pendência (as barras param no nível menos o cobrimento)."""
    from estructo.pilares import tirante as tr
    from estructo.pilares.armacao import TiranteArmacao
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    normais = [e.N for e in (esforcos or ()) if e.pilar == pilar.id and e.estado_limite == "ELU"]
    if not tr.eh_tirante(pilar.trabalho, normais):
        return None, []
    pend = []
    centro = _centro_do_pilar(edificio, pilar)
    phi_pe, phi_topo = lances[0].bitola_max_mm, lances[-1].bitola_max_mm
    emb = None
    base = _instancia_na_cota(edificio, lances[0].cota_base)
    achada = _viga_no_centro(edificio, base.pavimento_id, centro) if base is not None else None
    if achada is not None:
        v, h, dfs = achada
        emb = round(dfs + h - cobrimento_do_pilar(edificio, v), 6)
    topo = _instancia_na_cota(edificio, lances[-1].cota_topo)
    acima = _viga_no_centro(edificio, topo.pavimento_id, centro) if topo is not None else None
    if acima is None:
        pend.append("tirante sem viga de cima no topo: a dobra de ancoragem no topo fica sem viga (D-426)")
    elif abs(acima[2]) > 1e-6:
        pend.append(f"tirante: a viga de cima ({acima[0].nome}) tem desnível no topo; as barras param no nível menos "
                    "o cobrimento (conferir a dobra; D-426)")
    return TiranteArmacao(emb, tr.ancoragem_cm(fck, phi_pe, boa_aderencia=True),
                          tr.ancoragem_cm(fck, phi_topo, boa_aderencia=False),
                          tirante_alfa_0t(None) if alfa_0t is None else alfa_0t), pend


def fissuracao_do_tirante(pilar, lances, cobrimento: float, esforcos, gama_f: float | None = None) -> list[str]:
    """Pendências da fissuração do tirante (17.3.3.3, Tabela 17.2, e 15φ; `pilares.tirante`), lance a lance."""
    from estructo.pilares import tirante as tr
    pend = []
    for la in lances:
        nk = tr.tracao_de_servico(esforcos or (), pilar.id, la.cota_base, la.cota_topo,
                                  tirante_gama_f(None) if gama_f is None else gama_f)
        if nk is None:
            continue
        if la.arranjo is None:
            pend.append(f"tirante, lance {la.nivel}: fissuração não verificada (arranjo das barras não informado)")
            continue
        s = tr.espacamento_entre_eixos_cm(la.b, la.h, *la.arranjo, cobrimento, la.estribo_mm, la.bitola_mm)
        pend += tr.fissuracao_tirante(nk[0], la.n_barras, la.bitola_mm, s, nk[1]).pendencias(la.nivel)
    return pend


def tirante_gama_f(arranque: dict | None) -> float:
    """D-426: critério `pilares_tirante_gama_f` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    return float((arranque or {}).get("tirante_gama_f", cr.POR_CHAVE["pilares_tirante_gama_f"].padrao))


def tirante_alfa_0t(arranque: dict | None) -> float:
    """D-426: critério `pilares_tirante_alfa_0t` (vem com as `opcoes_de_arranque`); o padrão dele sem elas."""
    from estructo import criterios as cr
    return float((arranque or {}).get("tirante_alfa_0t", cr.POR_CHAVE["pilares_tirante_alfa_0t"].padrao))


def unir_lances(arranque: dict | None) -> bool:
    """Critério `pilares_unir_lances_sem_travamento` (D-1360) das opções do detalhamento; padrão ligado."""
    return bool((arranque or {}).get("unir_lances", True))


def armar(edificio, pilar, estribos_traspasse: str = TRASPASSE_CONSTANTE, arranque: dict | None = None):
    """(lances, arranjos, nível da base, cobrimento, armação) da PARTIDA do pilar (cabeçalho). `estribos_traspasse`:
    critério `pilares_estribos_traspasse` (padrão: faixa constante no lance, D-356); `arranque`: ver `arranque_junto`."""
    lances, arranjos, nivel_base, cob = lances_do_pilar(edificio, pilar, unir_lances(arranque))
    fck = _fck(edificio, pilar)
    emb, gancho, na_fundacao, pend_arr = arranque_do_pilar(edificio, pilar, fck, lances[0].bitola_max_mm,
                                                           arranque)                   # D-581
    tir, pend = tirante_do_pilar(edificio, pilar, lances, fck, alfa_0t=tirante_alfa_0t(arranque))   # fatia 7
    # T.7f: a partida da seção em L, U, T ou poligonal só dá os lances, pela caixa dela; as posições são trocadas pelas do TQS
    na_caixa = [la if la.forma == "circular" else replace(la, forma="retangular") for la in lances]
    arm = armar_pilar(na_caixa, fck=fck, cobrimento=cob, prolongamento_topo=prolongamento_de_partida(
        fck, lances[-1].bitola_mm), embutimento_arranque=emb, gancho_arranque_cm=gancho,
        estribos_traspasse=estribos_traspasse,
        arranque_junto=arranque_junto(lances, arranque), estribos_fundacao=na_fundacao,  # D-420
        traspasse_escritorio=traspasse_do_escritorio(arranque),                       # D-422
        fim_no_topo=fim_no_topo(arranque),                                             # D-309
        variacao_secao=variacao_secao(arranque),                             # fatia 5
        estribo_parede=estribo_parede(arranque),                             # fatia 6
        grampos=grampos(arranque),                                           # D-425
        tirante=tir,                                                         # fatia 7
        acrescimo_sapata_cm=acrescimo_sapata_cm(edificio, pilar, arranque),  # FR.2a, D-1063
        topo_reservatorio_cm=topo_reservatorio_cm(edificio, pilar, arranque),  # FR.2a, D-1069
        emenda_alternada=emenda_alternada(arranque),                         # FR.2b, D-1160
        traspasse_2lb=traspasse_2lb(pilar, arranque),                          # FR.2c1, D-1161
        arranque_curto_cm=arranque_curto_cm(edificio, pilar, fck, lances[0].bitola_mm, arranque))   # FR.2c2, D-1162
    if tir is None and pend_arr:
        arm = replace(arm, pendencias=arm.pendencias + tuple(pend_arr))
    if tir is not None:
        pend.append("tirante: fissuração (17.3.3.3) não verificada na armação de partida, sem esforços (D-426)")
        arm = replace(arm, pendencias=arm.pendencias + tuple(pend))
    return lances, arranjos, nivel_base, cob, arm


def armar_dimensionado(edificio, pilar, resultados: dict, esforcos, estribos_traspasse: str = TRASPASSE_CONSTANTE,
                       arranque: dict | None = None):
    """(lances, arranjos, nível da base, cobrimento, armação) pelo dimensionamento do modelo: lances, arranjos e
    estribos do U.13b (`armacao_modelo`), com o embutimento do arranque e o prolongamento do topo da partida (D-353,
    até a D-309)."""
    from estructo.pilares import armacao_modelo as am
    lances, cob = am.lances_de_armacao(edificio, pilar, resultados, esforcos)
    arranjos = am.arranjos_do_modelo(edificio, pilar, resultados, esforcos)
    fck = _fck(edificio, pilar)
    emb, gancho, na_fundacao, pend_arr = arranque_do_pilar(edificio, pilar, fck, lances[0].bitola_max_mm,
                                                           arranque, esforcos)         # D-581, SE.6d
    tir, pend = tirante_do_pilar(edificio, pilar, lances, fck, esforcos, tirante_alfa_0t(arranque))  # fatia 7
    arm = am.armar_pilar_do_modelo(edificio, pilar, resultados, esforcos,
                                   prolongamento_topo=prolongamento_de_partida(fck, lances[-1].bitola_mm),
                                   embutimento_arranque=emb, gancho_arranque_cm=gancho,
                                   estribos_traspasse=estribos_traspasse,
                                   arranque_junto=arranque_junto(lances, arranque),
                                   estribos_fundacao=na_fundacao,                       # D-420
                                   traspasse_escritorio=traspasse_do_escritorio(arranque),  # D-422
                                   fim_no_topo=fim_no_topo(arranque),                       # D-309
                                   variacao_secao=variacao_secao(arranque),       # fatia 5
                                   estribo_parede=estribo_parede(arranque),       # fatia 6
                                   grampos=grampos(arranque),                     # D-425
                                   tirante=tir,                                   # fatia 7
                                   acrescimo_sapata_cm=acrescimo_sapata_cm(edificio, pilar, arranque),   # D-1063
                                   topo_reservatorio_cm=topo_reservatorio_cm(edificio, pilar, arranque),  # D-1069
                                   emenda_alternada=emenda_alternada(arranque),                      # D-1160
                                   traspasse_2lb=traspasse_2lb(pilar, arranque),                          # FR.2c1, D-1161
                                   arranque_curto_cm=arranque_curto_cm(edificio, pilar, fck, lances[0].bitola_mm,
                                                                       arranque))                  # FR.2c2, D-1162
    if tir is None and pend_arr:
        arm = replace(arm, pendencias=arm.pendencias + tuple(pend_arr))
    if tir is not None:
        pend += fissuracao_do_tirante(pilar, lances, cob, esforcos, tirante_gama_f(arranque))
        arm = replace(arm, pendencias=arm.pendencias + tuple(pend))
    return lances, arranjos, nome_do_nivel_base(edificio, lances[0].cota_base), cob, arm


def assinatura(lances, arranjos, nivel_base, arm) -> tuple:
    """O que precisa coincidir para dois pilares saírem no mesmo detalhe (sem o nome)."""
    ls = tuple((la.nivel, round(la.cota_base, 4), round(la.cota_topo, 4), round(la.b, 4), round(la.h, 4), la.n_barras,
                la.bitola_mm, la.estribo_mm, round(la.s_estribo, 4), la.forma,
                tuple(tuple(round(v, 3) for v in p) for p in (*la.caixas, *la.contorno, *la.barras_xy, *la.grampos_xy,
                                                                *(q for _n, pts in la.estribos_xy for q in pts))))      # T.7f
               for la in lances)
    ps = tuple((p.tipo, p.bitola_mm, p.comprimento_cm, p.quantidade, tuple(p.lances), p.medidas_cm,
                p.espacamento_cm) for p in arm.posicoes)
    return ls, tuple(arranjos), nivel_base, ps, arm.embutimento_arranque


def portico_resolvido(projeto, edificio, quem: str = "pilares", extras: bool = True,
                      soltar_grelhas: bool = False, antes_das_grelhas=None, etapa=None) -> tuple:
    """(snapshot, resultados dos casos, combinações, avisos): o pórtico do edifício com as cargas (`analitico.portico`
    e `cargas`, com a transferência das grelhas quando ela monta), os casos resolvidos e as combinações dos critérios.
    É a parte comum do processamento de pilares e de sapatas (fatia de sapatas, 19/11/2026).
    `extras=False` (IU.F10, 05/12/2026): sem o pórtico enrijecido (D-996) e sem o VTN (D-1054), que só o
    dimensionamento usa; os quatro valores da tupla são os mesmos.
    `soltar_grelhas` (PG.55): as grelhas guardadas no contexto (`analitico.grelha.mesas_guardadas`) saem depois da
    transferência; só o processo de trabalho do pórtico pede (no processo principal as plantas as reaproveitam).
    `antes_das_grelhas` (RR.25): chamada sem argumentos depois de montar e carregar o pórtico e antes do que lê as
    grelhas (hiperestático das RPUs e transferência): o processo do pórtico monta o dele enquanto as grelhas rodam.
    Só na 1ª volta (D-2335): na 2ª as grelhas já chegaram.
    `etapa` (PRE.10): `edificio` é o da etapa de montagem, com as cargas nas frações dela; sem ela, o edifício com etapas sai com o
    cálculo delas em `portico.etapas` quando pede os `extras`."""
    # a 1ª volta sem o VTN (só a normal do enrijecido interessa a ela)
    # RR.27 (16/12/2026): a 2ª volta parte do pórtico carregado e com o hiperestático da 1ª (`carregado`): o mesmo
    carregado = {} if _normal_na_transferencia(projeto, edificio) else None
    montado = montar_volta(projeto, edificio, quem, soltar_grelhas and carregado is None, None, antes_das_grelhas,
                           carregado, etapa)
    saida = resolver_voltas(projeto, edificio, quem, extras, soltar_grelhas, montado, carregado, etapa)
    if extras and etapa is None:
        from estructo.aplicacoes import etapas_no_calculo as ec
        ec.com_etapas(projeto, edificio, saida)
    return saida


def resolver_voltas(projeto, edificio, quem, extras, soltar_grelhas, montado, carregado, etapa=None):
    """O resto de `portico_resolvido` com a 1ª volta montada (`montar_volta`); `carregado` None: uma volta só."""
    duas_voltas = carregado is not None
    saida = resolver_volta(projeto, edificio, montado, extras and not duas_voltas)
    if duas_voltas and saida.transferido[1] is None:
        # VI.11z11 (D-2335): a grelha que vai ao pórtico leva o pilar que nasce em viga pela normal do pórtico
        # enrijecido, como o FOR*M.GRE do TQS (a «carga estimada nas vigas de transição», obra-padrão: P16 na V5 da
        # Transição): o pórtico se resolve de novo com a transferência refeita pela normal do primeiro (uma volta só)
        normais, enrijecido = normais_da_volta(projeto, edificio, saida)
        if normais:
            del saida, enrijecido          # PG.57: os resultados da 1ª volta não ficam vivos durante a 2ª
            del montado
            return _portico_resolvido(projeto, edificio, quem, extras, soltar_grelhas, normais, carregado, etapa)
        fechar_primeira_volta(projeto, edificio, saida, extras, enrijecido)
    elif duas_voltas:                     # a transferência falhou: sem a 2ª volta, os extras desta
        fechar_primeira_volta(projeto, edificio, saida, extras)
    if duas_voltas and soltar_grelhas:
        from estructo.analitico import grelha as _grelha
        _grelha.esquecer_grelhas()
    return saida


def normais_da_volta(projeto, edificio, saida, pronto: tuple | None = None) -> tuple:
    """D-2335: (normais dos pilares que nascem em viga no pórtico enrijecido da 1ª volta, o enrijecido)."""
    from estructo.analitico import pilares_nascendo as pn
    primeiro = PorticoResolvido(tuple(saida))
    primeiro.enrijecido = _enrijecido(projeto, edificio, saida[0], saida[1], pronto)
    em_viga = {c for p in edificio.pilares if getattr(p, "nasce_em", "") == "Viga" for c in (p.id, pn.chave_do_topo(p.id))}
    return ({p: n for p, n in pn.normais_do_portico(edificio, primeiro).items() if p in em_viga}, primeiro.enrijecido)


_POR_FAZER = object()


def fechar_primeira_volta(projeto, edificio, saida, extras, enrijecido=_POR_FAZER) -> None:
    """A 1ª volta que fica como o pórtico (sem normal a levar à 2ª): os extras dela, que tinham ficado para depois."""
    if extras:
        saida.enrijecido = _enrijecido(projeto, edificio, saida[0], saida[1]) if enrijecido is _POR_FAZER else enrijecido
        saida.vtn, saida.com_extras = _vtn(saida[0], saida[1]), True


def _normal_na_transferencia(projeto, edificio) -> bool:
    """D-2335: critério `grelha_transferencia_normal_portico` (1, como o TQS) com algum pilar que nasce em viga e a
    carga dele na grelha da transferência (`grelha_transferencia_pilar_nascendo_viga`, D-1934) pela normal do pórtico
    (`grelha_transicao_normal_portico`, D-1055).
    PG.60 (24/12/2026): falso no Modelo VI, em que não há grelha de transferência a refazer: as lajes estão no pórtico,
    com o pilar nelas (`modelo_vi.transferir_vi` não usa `normais`), e a 2ª volta montava e resolvia o mesmo pórtico
    (mesmo hash na OBRA-7, ~800 s)."""
    from estructo import criterios as cr
    if getattr(edificio, "modelo_estrutural", "IV") == "VI":
        return False
    # D-3853: o pilar de tração não põe carga em grelha nenhuma (o tirante põe, na viga de cima)
    if not any(getattr(p, "nasce_em", "") == "Viga" and p.trabalho != TRABALHO_PILAR[1]
               for p in edificio.pilares):
        return False

    def ligado(chave):
        return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor) >= 0.5
    return (ligado("grelha_transferencia_normal_portico") and ligado("grelha_transferencia_pilar_nascendo_viga")
            and ligado("grelha_transicao_normal_portico"))


def _portico_resolvido(projeto, edificio, quem, extras, soltar_grelhas, normais, carregado: dict | None = None, etapa=None):
    """Uma volta inteira de `portico_resolvido`: `montar_volta` e `resolver_volta`."""
    return resolver_volta(projeto, edificio, montar_volta(projeto, edificio, quem, soltar_grelhas, normais,
                                                          carregado=carregado, etapa=etapa), extras)


def montar_volta(projeto, edificio, quem, soltar_grelhas, normais, antes_das_grelhas=None,
                 carregado: dict | None = None, etapa=None) -> tuple:
    """Uma volta de `portico_resolvido` até antes dos casos: (pórtico com todas as cargas, `transferido`, avisos).
    `normais` (D-2335) vai à transferência (`transferencia.transferir_edificio`).
    `carregado` (RR.27): vazio, recebe o pórtico carregado e com o hiperestático (e os avisos até ali); cheio, a volta
    parte dele em vez de gerar, carregar e calcular o hiperestático de novo (dão o mesmo pórtico)."""
    from estructo.analitico import cargas, portico, transferencia
    from estructo.lajes import hiperestatico as hp
    if carregado:
        snap, avisos = carregado["snap"], list(carregado["avisos"])
    else:
        avisos = []
        snap = cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
        if snap.erros:
            raise ValueError(f"o pórtico não monta ({snap.erros[0].mensagem}, {snap.erros[0].codigo})")
        if antes_das_grelhas is not None:
            antes_das_grelhas()
        try:                               # VI.10b3d (D-1663): o hiperestático de protensão das RPUs no pórtico
            snap = hp.portico_com_hiperestatico(projeto, edificio, snap)
        except Exception as erro:          # noqa: BLE001 (RPU que não calcula: o pórtico segue sem o caso, avisado)
            avisos.append(f"{quem} sem o hiperestático de protensão ({str(erro)[:120]})")
        if carregado is not None:
            carregado.update(snap=snap, avisos=list(avisos))
    falha = None
    try:
        snap = transferencia.transferir_edificio(projeto, edificio, snap, normais=normais).portico
        avisos += transferencia.avisos_de_fora(edificio, snap, quem)   # VI.10d3a: só a planta que falha fica de fora
    except Exception as erro:              # falha fora das grelhas: segue o pórtico com as cargas diretas, avisado
        falha = str(erro)
        avisos.append(f"{quem} sem a transferência das grelhas ({falha[:120]})")
    if etapa is not None:                  # PRE.10: as frações da etapa, antes do vento e do desaprumo
        from estructo.aplicacoes import etapas_no_calculo as ec
        snap = ec.com_as_fracoes(snap, etapa)
    transferido = (snap, falha)
    if soltar_grelhas:
        from estructo.analitico import grelha as _grelha
        _grelha.esquecer_grelhas()
    from estructo.analitico import molas_blocos
    snap, av = molas_blocos.refeitas(projeto, edificio, snap, quem)      # antes das ações horizontais, também para a estabilidade global
    avisos += av
    transferido = (snap, falha)
    from estructo.analitico import vento
    # D-368: só com o critério ligado; PG.60: sem o hash do pórtico só com o vento (sai o do pórtico pronto, abaixo)
    snap, av_h = vento.acoes_horizontais(projeto, edificio, snap, _hash=False)
    avisos += av_h
    from estructo.analitico import sobrecarga_reduzida as sr
    snap = sr.com_variavel_reduzida(projeto, edificio, snap)      # D-2079: ACID_R do TQS (pilares e fundações)
    if not snap.hash:                      # sem a «Variável reduzida»
        from estructo.analitico import contrato as ct
        snap = ct.com_hash(snap)
    return snap, transferido, avisos


def resolver_volta(projeto, edificio, montado: tuple, extras: bool, prontos: dict | None = None):
    """O pórtico de uma volta montada (`montar_volta`): os casos, as combinações e, com `extras`, o enrijecido e o VTN. `prontos`
    (PG.58, `portico_em_etapas`): {"principal" | "enrijecido" | "vtn": (hash do pórtico, {caso: resultado})}."""
    from estructo.analitico import combinacoes as cm
    from estructo.lajes import hiperestatico as hp
    snap, transferido, avisos = montado
    prontos = prontos or {}
    resultados = prontos["principal"][1] if "principal" in prontos else cm.resolver_casos(snap)
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    combs, av = cm.combinacoes(snap.casos, coef, psi, excepcional=cm.excepcionais_do_projeto(projeto, edificio),
                                pares_que_somam=cm.pares_do_projeto(projeto, edificio),
                                variaveis_sempre=cm.variaveis_sempre_do_projeto(projeto, edificio))     # D-469; D-376: tipo e ψ do caso do usuário
    if any(c.id == hp.CASO for c in snap.casos):      # VI.10b3d: γp 1,2 e, repetidas, 0,9 no ELU (11.7.1)
        combs = hp.combinacoes_com_hiperestatico(combs, *hp.gamas(projeto, edificio, None))
    saida = PorticoResolvido((snap, resultados, combs, avisos + list(av)))
    saida.transferido = transferido
    from estructo.analitico import deslocamento_absurdo as da
    saida.deslocamentos_absurdos = da.diagnosticos(projeto, edificio, snap, resultados, da.PORTICO)
    saida.com_extras = bool(extras)       # RR.10: o guardado serve a quem pede o enrijecido e o VTN
    if extras:            # IU.F10: o visualizador de esforços não usa os dois (VTN: 6,7 s no edifício-modelo)
        saida.enrijecido = _enrijecido(projeto, edificio, snap, resultados, prontos.get("enrijecido"))
        saida.vtn = _vtn(snap, resultados, prontos.get("vtn"))
    from estructo.analitico.solver import nucleo
    nucleo.soltar_memorias_grandes()        # PG.29: as matrizes do pórtico não ficam presas depois dele
    from estructo.analitico.solver import snapshot as _ss
    _ss.soltar_memoria_eixos()              # PG.55: a dos eixos locais também
    return saida


class PorticoResolvido(tuple):
    """(snapshot, resultados, combinações, avisos), como antes, e `enrijecido`: (snapshot, resultados) do pórtico com
    as vigas de transição enrijecidas (D-996) ou None; `vtn`: (snapshot, resultados) do pórtico com a área dos pilares
    × MULAXI nas verticais (D-1054) ou None; `transferido` (IU.F13): (snapshot carregado e com a transferência das
    grelhas, antes das ações horizontais; texto do erro da transferência ou None), o ponto de partida da estabilidade
    global. `com_extras` (RR.10): True quando o enrijecido e o VTN foram calculados (None neles quer dizer então que
    o critério não os pede), para o pórtico guardado servir a quem precisa deles."""
    enrijecido = None
    vtn = None
    transferido = None
    com_extras = False
    deslocamentos_absurdos = ()            # D-2911: diagnósticos para a Central
    etapas = ()                            # PRE.10: `etapas_no_calculo.CalculoDaEtapa` do pré-moldado

    def __getstate__(self):
        """Sem as contas parciais do FAVt (D-2623), que não interessam a quem recebe o pickle do pórtico (processos e
        memória entre globais); os fatores prontos das vigas vão, como antes."""
        estado = dict(self.__dict__)
        estado.pop("favt_dos_porticos", None)
        estado.pop("carga_concentrada_nas_vigas", None)                    # AS.9i4: refaz-se onde o pórtico chegar
        return estado


def _vtn(snap, resultados, pronto: tuple | None = None):
    """D-1054: o VTN do TQS (verticais com a área dos pilares × MULAXI) resolvido; None com o critério `portico_vtn`
    desligado ou sem diferença entre os fatores."""
    from estructo.analitico import vtn as vt
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    s2 = vt.portico_vtn(snap, pronto and pronto[0])
    if s2 is None:
        return None
    if pronto:                             # PG.58: os casos dele vieram resolvidos de outro processo
        return s2, vt.resolver_vtn(snap, resultados, s2, lambda _s, caso: pronto[1][caso])
    from estructo.analitico.solver import nucleo
    nucleo.esquecer_fatores()              # PG.57: o VTN tem outra rigidez; as fatorações do pórtico já serviram
    return s2, vt.resolver_vtn(snap, resultados, s2, ResolvedorDeCasos())


def _enrijecido(projeto, edificio, snap, resultados, pronto: tuple | None = None):
    """D-996: o pórtico com a inércia das vigas de transição multiplicada (critério `portico_transicao_multiplicador`)
    e os casos verticais resolvidos nele; None sem transição ou com o critério em 1."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    enr = snapshot_enrijecido(projeto, edificio, snap, pronto and pronto[0])
    if enr is None:
        return None
    if pronto:                             # PG.58: os casos dele vieram resolvidos de outro processo
        return enr, pn.resolver_enrijecido(snap, resultados, enr, lambda _s, caso: pronto[1][caso])
    from estructo.analitico.solver import nucleo
    nucleo.esquecer_fatores()              # PG.57: o enrijecido tem outra rigidez
    return enr, pn.resolver_enrijecido(snap, resultados, enr, ResolvedorDeCasos())


def snapshot_enrijecido(projeto, edificio, snap, hash_: str | None = None):
    """O pórtico enrijecido de `_enrijecido`, sem resolver; `hash_`: o dele, quando já se conhece."""
    from estructo import criterios as cr
    from estructo.analitico import pilares_nascendo as pn
    fator = float(cr.valor_efetivo("portico_transicao_multiplicador", projeto.criterios, edificio.norma,
                                   edificio=edificio.id).valor)
    extensao = cr.valor_efetivo("portico_transicao_extensao", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    trechos = pn.trechos_de_transicao(edificio) if fator > 1.0 else {}
    return pn.portico_enrijecido(snap, set(trechos) if extensao == pn.VIGA_INTEIRA else trechos, fator, hash_=hash_)


def dimensionar(projeto, edificio, processos: int = 1, portico=None, andamento=None) -> tuple[dict, list, list[str]]:
    """(resultados, esforços de ELU, avisos) do processamento dos pilares do edifício: pórtico com as cargas
    (`analitico.portico` e `cargas`, com a transferência das grelhas quando ela monta), casos resolvidos, combinações
    dos critérios, 2ª ordem global (γz, 15.5.3) e `pilares.dimensionamento.processar_pilares`. Pode levar dezenas de
    minutos no edifício-modelo (integração da seção em Python): quem chama decide quando. `processos` > 1: lances em
    paralelo (#523), mesmo resultado do serial. `portico`: a saída de `portico_resolvido` já pronta (processamento
    global, 22/11/2026: o pórtico se resolve uma vez para pilares, sapatas e blocos); `andamento(feitos, total)` por
    lance (`pilares.dimensionamento.dimensionar_pilares`)."""
    from estructo.pilares.dimensionamento import processar_esforcos
    esforcos, avisos, _p_delta = esforcos_do_dimensionamento(projeto, edificio, portico)
    return processar_esforcos(projeto, edificio, esforcos, processos=processos, andamento=andamento), esforcos, avisos


def esforcos_do_dimensionamento(projeto, edificio, portico=None) -> tuple[list, list[str], bool]:
    """A parte de `dimensionar` que lê o pórtico: (esforços de ELU dos lances, avisos, se a 2ª ordem criou casos do P-Δ).
    Depois dela os lances só precisam dos esforços (PG.63: o global solta o pórtico enquanto eles são calculados)."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import sobrecarga_reduzida as sr
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.pilares.dimensionamento import com_o_quase_permanente, lances_unidos, unir_lances_sem_travamento
    portico = portico if portico is not None else portico_resolvido(projeto, edificio, "pilares")
    snap, dos_casos, combs, avisos = portico
    avisos = list(avisos)
    combs = sr.combinacoes_de_pilares(snap, combs)          # D-2079: a variável reduzida, como o ELU2 do TQS
    mapa, resultados, av = segunda_ordem_do_projeto(projeto, edificio, snap, dos_casos, combs, portico=portico)
    avisos += av
    # PG.65 (24/12/2026): um pórtico de cada vez, e os índices dele saem antes do seguinte (OBRA-7: ~1 GB em cada um dos
    # três). Os avisos ficam na ordem de sempre: os dos dois mapas, a transição e o VTN
    enrijecido, vtn = getattr(portico, "enrijecido", None), getattr(portico, "vtn", None)
    av_mapas, av_extras = [], []
    _soltar_indices(snap)
    mapa_e = mapa_do_auxiliar(projeto, edificio, portico, "enrijecido", combs, mapa, av_mapas)
    extras = esforcos_da_transicao(edificio, enrijecido, combs, mapa_e, av_extras)
    combs_elastico = combinacoes_do_elastico(projeto, edificio, combs, mapa, extras)            # D-2020
    _soltar_indices(enrijecido and enrijecido[0])
    mapa_v = mapa_do_auxiliar(projeto, edificio, portico, "vtn", combs, mapa, av_mapas)
    extras += esforcos_do_vtn(vtn, combs, mapa_v, av_extras)
    _soltar_indices(vtn and vtn[0])
    avisos += av_mapas + av_extras
    # D-996: `extras` são esforços de outro modelo (transição enrijecida, VTN) que entram na envoltória junto com os deste
    esforcos = cm.esforcos_de_pilares(snap, resultados, [c for c in combs_elastico if c.finalidade == ELU], mapa) + extras
    esforcos = com_o_quase_permanente(snap, resultados, combs, esforcos)    # D-3511
    # MET.20b2: o lance em perfil de aço não passa pelo dimensionamento de concreto
    de_aco = {(p.id, lc.pavimento_id) for p in edificio.pilares for lc in p.lances if lc.perfil}
    if de_aco:
        esforcos = [x for x in esforcos if (x.pilar, x.lance.partition("#")[0]) not in de_aco]
    from estructo.analitico import carga_concentrada_piso
    esforcos += carga_concentrada_piso.nos_pilares(edificio, snap, combs, esforcos, cm.coeficientes_do_projeto(projeto, edificio)[0].gama_q,
                                                   lances_unidos(projeto, edificio, esforcos), carga_concentrada_piso.dos_outros(portico))                                  # AS.9i4 (D-4220)
    from estructo.aplicacoes import etapas_no_calculo as ec
    esforcos += [x for x in ec.esforcos_dos_pilares(portico) if (x.pilar, x.lance.partition("#")[0]) not in de_aco]      # PRE.10
    esforcos = unir_lances_sem_travamento(projeto, edificio, esforcos)      # EO.5, D-1360
    return esforcos, avisos, len(resultados) > len(dos_casos)


def _soltar_indices(snap) -> None:
    """PG.65: os índices de um pórtico grande (o pequeno fica com os dele, que custam pouco e servem depois). PG.68: com a
    coleta de ciclos, porque a 2ª ordem em matrizes roda com o coletor parado (PG.71) e deixa ~1 GB à espera dele."""
    from estructo.aplicacoes.portico_em_etapas import grande
    if snap is not None and grande(snap):
        snap.soltar_indices()
        gc.collect()


def soltar_contas_do_portico(portico) -> dict | None:
    """PG.63: esquece a 2ª ordem guardada, que segura o pórtico, e devolve as contas do FAVt dele (uns kB), que
    `retomar_contas_do_portico` põe no mesmo pórtico relido do arquivo, para as fundações não as repetirem."""
    from estructo.analitico import estabilidade as es
    from estructo.analitico import sobrecarga_reduzida as sr
    _SEGUNDA_ORDEM[0] = None
    sr.esquecer()
    return getattr(portico, es.CACHE_FAVT, None)


def retomar_contas_do_portico(portico, contas: dict | None) -> None:
    from estructo.analitico import estabilidade as es
    if contas is not None:
        setattr(portico, es.CACHE_FAVT, contas)


def esforcos_da_transicao(edificio, enrijecido, combs, mapa, avisos: list) -> list:
    """D-996: os esforços de ELU de todos os pilares no pórtico com a viga de transição enrijecida. Entram na envoltória
    do dimensionamento com o nome da combinação marcado. Combinação de 2ª ordem que não se monta no enrijecido (casos do
    P-Δ só do elástico) fica fora, com aviso.
    D-1846 (VI.10b4e, OBRA-3 R02, PILAR/0021/PARTEPL.LST do TQS V22 sobre o pórtico V26): o TQS-Pilar dimensiona TODOS os
    pilares pelos casos principais (11/12 = PP+PERM+HIPER+ACID, com a transição × MULETR) e pelos VTN (16/17). Era só
    para os que nascem em viga («os vizinhos ganham no elástico»), mas o vizinho também ganha no enrijecido: o P21, a
    0,97 m do P109 que nasce na V118, leva 10,4 tf no enrijecido (TQS 10,4) e 7,3 no elástico."""
    from dataclasses import replace as _replace
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos.cargas import ELU
    if enrijecido is None:
        return []
    alvo = {p.id for p in edificio.pilares}                     # D-1846: todos, como o TQS-Pilar
    if not alvo:
        return []
    s2, r2 = enrijecido
    try:
        todos = cm.esforcos_de_pilares(s2, r2, [c for c in combs if c.finalidade == ELU], mapa)
    except (KeyError, ValueError) as erro:
        avisos.append(f"pilares de transição sem o pórtico enrijecido ({str(erro)[:120]}; D-996)")
        return []
    return [_replace(e, combinacao=f"{e.combinacao} (transição enrijecida)") for e in todos if e.pilar in alvo]


def combinacoes_do_elastico(projeto, edificio, combs, mapa, extras_transicao) -> list:
    """D-2020: as combinações do pórtico elástico que entram na envoltória dos pilares. Com a transição enrijecida na
    envoltória (`extras_transicao` não vazio) e o critério `pilares_envoltoria_elastico_com_transicao` desligado, o
    elástico só fica com as combinações que o enrijecido não monta (2ª ordem pelo P-Δ, casos que só o elástico tem),
    como o TQS-Pilar (PARTEPL.LST da OBRA-3 R02: casos principais com a transição × MULETR e os do VTN, D-1846). O
    cenário da viga de transição que desce sem enrijecer continua coberto pelo VTN, que não enrijece a transição."""
    from estructo import criterios as cr
    if not extras_transicao:
        return list(combs)
    if cr.valor_efetivo("pilares_envoltoria_elastico_com_transicao", projeto.criterios, edificio.norma,
                        edificio=edificio.id).valor:
        return list(combs)
    montadas = {e.combinacao.removesuffix(" (transição enrijecida)") for e in extras_transicao}
    return [c for c in combs if c.nome not in montadas]


def esforcos_do_vtn(vtn, combs, mapa, avisos: list) -> list:
    """D-1054: os esforços de ELU de todos os pilares no VTN (verticais com a área × MULAXI), na envoltória do
    dimensionamento com o nome da combinação marcado, como o TQS. A combinação de 2ª ordem pelo P-Δ (casos que só o
    pórtico principal tem) fica fora: no TQS o P-Δ também só usa os casos principais."""
    from dataclasses import replace as _replace
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos.cargas import ELU
    if vtn is None:
        return []
    s2, r2 = vtn
    elu = [c for c in combs if c.finalidade == ELU]
    so, fora = {}, []
    for c in elu:
        par = (mapa or {}).get(c.nome)
        if par is not None and par[0] is not None and any(k not in r2 for k, _f in par[0].parcelas):
            fora.append(c.nome)
            continue
        if par is not None:
            so[c.nome] = par
    if fora:
        avisos.append(f"VTN (D-1054): {len(fora)} combinação(ões) com P-Δ só no pórtico principal, como o TQS")
    try:
        todos = cm.esforcos_de_pilares(s2, r2, [c for c in elu if c.nome not in fora], so)
    except (KeyError, ValueError) as erro:
        avisos.append(f"pilares sem a envoltória do VTN ({str(erro)[:120]}; D-1054)")
        return []
    return [_replace(e, combinacao=f"{e.combinacao} (VTN)") for e in todos]


def combinacoes_do_vtn(vtn, combs, mapa) -> tuple[list, dict, list[str]]:
    """S.11e3g2 (D-1054): as combinações para a envoltória do VTN nas fundações: (combinações com o nome marcado
    «(VTN)», o mapa de 2ª ordem pelo γz com os mesmos nomes, nomes deixados de fora). A combinação de 2ª ordem pelo P-Δ
    fica de fora (casos só do pórtico principal, como no TQS); sem VTN, tudo vazio."""
    return _combinacoes_marcadas(vtn, combs, mapa, " (VTN)")


SUFIXO_ENRIJECIDO = " (transição enrijecida)"


def combinacoes_do_enrijecido(enrijecido, combs, mapa) -> tuple[list, dict, list[str]]:
    """D-2022 (C5, fundações da OBRA-3): as combinações para a envoltória do pórtico com a transição enrijecida (D-996)
    nas fundações, como `combinacoes_do_vtn`: (combinações com o nome marcado «(transição enrijecida)», o mapa de 2ª
    ordem pelo γz com os mesmos nomes, nomes deixados de fora pelo P-Δ, que só o elástico monta)."""
    return _combinacoes_marcadas(enrijecido, combs, mapa, SUFIXO_ENRIJECIDO)


def _combinacoes_marcadas(outro, combs, mapa, sufixo: str) -> tuple[list, dict, list[str]]:
    from dataclasses import replace as _replace
    if outro is None:
        return [], {}, []
    _s2, r2 = outro
    saida, novo, fora = [], {}, []
    for c in combs:
        par = (mapa or {}).get(c.nome)
        if par is not None and par[0] is not None and any(k not in r2 for k, _f in par[0].parcelas):
            fora.append(c.nome)
            continue
        nome = f"{c.nome}{sufixo}"
        saida.append(_replace(c, nome=nome))
        if par is not None:
            novo[nome] = (_replace(par[0], nome=nome) if par[0] is not None else None, par[1])
    return saida, novo, fora


def _majorada_no_auxiliar(mapa, c, casos) -> bool:
    """A combinação tem 0,95·γz no principal e só casos que o pórtico auxiliar também tem."""
    par = mapa.get(c.nome)
    return not (par is None or par[0] is None or par[0] is c or any(n not in casos for n, _f in par[0].parcelas))


def mapa_do_auxiliar(projeto, edificio, portico, qual: str, combs, mapa, avisos: list) -> dict:
    """D-2623: o mapa de 2ª ordem do pórtico `qual` ("enrijecido" ou "vtn"): o do principal, com o 0,95·γz das combinações
    de um caso de vento pelo FAVt do próprio pórtico (`estabilidade.favt_do_auxiliar`), como o MultH do TQS.
    Fica o par do principal onde ele não é 0,95·γz: P-Δ (casos que só o principal tem) ou recusada. FAVt do pórtico acima
    de 1,3 com o do principal até 1,3: 0,95·γz mesmo assim, com aviso (o P-Δ só se monta no principal, e recusar tiraria a
    combinação da envoltória); FAVt não aplicável: o do principal, com aviso."""
    from dataclasses import replace as _replace
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import estabilidade as es
    if not mapa or projeto is None:
        return mapa
    favt = es.favt_do_auxiliar(projeto, edificio, portico, qual)
    if favt is None:
        return mapa
    snap = getattr(portico, qual)[0]
    casos = {k.id for k in snap.casos}
    limite = dp.limite_do_projeto(projeto, edificio)
    with cm.deslocamentos_guardados():           # PG.65: as cargas e os deslocamentos de cada caso, uma vez para todas
        favts = {c.nome: favt(c) for c in combs if _majorada_no_auxiliar(mapa, c, casos)}
    saida, acima, sem = dict(mapa), [], []
    for c in combs:
        f = favts.get(c.nome)
        if f is None:
            continue
        if f[0] is None:
            sem.append(c.nome)
            continue
        g = dp.GamaZ(c.nome, (0.0, 0.0), 0.0, 0.0, f[0], ())
        maj = dp.majorada(snap, c, g, limite)
        if maj is None:
            maj = dp.majorada_acima_do_limite(snap, c, g)
            acima.append(c.nome)
        saida[c.nome] = (_replace(maj, regra=f"{maj.regra}; FAVt do pórtico {ROTULO_AUXILIAR[qual]} (D-2623)"), f[0])
    if acima:
        avisos.append(f"FAVt do pórtico {ROTULO_AUXILIAR[qual]} acima de {dp.GAMA_Z_LIMITE:g} em {len(acima)} combinação(ões) "
                      f"({acima[0]}…): horizontais × {dp.nome_do_multiplicador(math.inf, dp.gama_z_inteiro_acima(snap))} mesmo assim; a 15.7.2 pede outro processo (D-2623)")
    if sem:
        avisos.append(f"FAVt do pórtico {ROTULO_AUXILIAR[qual]} não aplicável em {len(sem)} combinação(ões) ({sem[0]}…): fica o "
                      "do pórtico principal (D-2623)")
    return saida


ROTULO_AUXILIAR = {"enrijecido": "da transição enrijecida", "vtn": "VTN"}


def acoes_das_fundacoes(projeto, edificio, portico, snap, resultados, combs, mapa, avisos: list | None = None
                        ) -> tuple[list, dict]:
    """(combinações, ações {combinação: {pilar: Esforcos}}) da envoltória das fundações (sapatas e blocos).
    D-2022 (C5, OBRA-3 R02, ESPACIAL/FLCARRPO.LST do TQS: grupo ELU2 «Pilares e fundações» = combinações 11/12 dos
    casos principais, com a transição × MULETR, e 23/24 do VTN; FUNDAC/PRESAP.LST usa só essas): como nos pilares
    (D-1846, D-2020), as fundações tomam o pórtico com a transição enrijecida e o VTN. O pórtico elástico só fica com as
    combinações que o enrijecido não monta (P-Δ), salvo com o critério `fundacoes_envoltoria_elastico_com_transicao`
    ligado. Sem transição (ou sem o enrijecido), o elástico inteiro e o VTN, como antes. Antes desta dúvida a fundação
    sob o pilar que leva a carga da transição ficava sem o caso enrijecido (OBRA-3: S2 22,9 tf na envoltória × TQS 27,0;
    S21 9,1 × 12,0)."""
    from estructo import criterios as cr
    from estructo.aco import tirantes_na_fundacao as tn                                          # MET.39d
    combs = list(combs)
    avisos = avisos if avisos is not None else []
    acoes: dict = {}
    extras: list = []
    mapa_e, mapa_v = (mapa_do_auxiliar(projeto, edificio, portico, q, combs, mapa, avisos) for q in ("enrijecido", "vtn"))
    ce, me, fora_e = combinacoes_do_enrijecido(getattr(portico, "enrijecido", None), combs, mapa_e)
    elasticas = combs
    if ce:
        try:
            acoes.update(tn.acoes(edificio, portico.enrijecido[0], portico.enrijecido[1], ce, me))
            extras += ce
            if not cr.valor_efetivo("fundacoes_envoltoria_elastico_com_transicao", projeto.criterios, edificio.norma,
                                    edificio=edificio.id).valor:
                elasticas = [c for c in combs if c.nome in fora_e]
        except (KeyError, ValueError) as erro:
            avisos.append(f"fundações sem o pórtico enrijecido ({str(erro)[:120]}; D-996, D-2022)")
    acoes.update(tn.acoes(edificio, snap, resultados, elasticas, mapa))
    cv, mv, fora = combinacoes_do_vtn(getattr(portico, "vtn", None), combs, mapa_v)
    if cv:
        acoes.update(tn.acoes(edificio, portico.vtn[0], portico.vtn[1], cv, mv))
        extras += cv
    if fora:
        avisos.append(f"VTN (D-1054): {len(fora)} combinação(ões) com P-Δ só no pórtico principal, como o TQS")
    return elasticas + extras, acoes


class AcoesNasFundacoes(NamedTuple):
    """PG.64: tudo o que as sapatas ou os blocos leem do pórtico: a envoltória das ações na base dos pilares
    (`acoes_das_fundacoes`), o tipo de cada caso e os avisos do pórtico e da 2ª ordem. Pequeno: o global o calcula junto
    com os esforços dos pilares e solta o pórtico."""
    combinacoes: list
    acoes: dict
    tipos: dict
    avisos: tuple


def acoes_nas_fundacoes(projeto, edificio, portico, finalidades) -> AcoesNasFundacoes:
    """As `AcoesNasFundacoes` das combinações de `finalidades`, nessa ordem de grupos."""
    from estructo.analitico import carga_concentrada_piso
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import sobrecarga_reduzida as sr
    snap, resultados, combs, avisos = portico
    avisos = list(avisos)
    combs = sr.combinacoes_de_pilares(snap, combs)          # D-2079: a variável reduzida, como o ELU2 do TQS
    mapa, resultados, av = segunda_ordem_do_projeto(projeto, edificio, snap, resultados, combs, portico=portico)   # S.11e4, D-374
    avisos += av
    uteis = [c for grupo in finalidades for c in combs if c.finalidade in grupo]
    # S.11e3g2 (D-1054) e D-2022: a envoltória com o VTN (área dos pilares × MULAXI nas verticais) e com a transição
    # enrijecida (D-996), como o grupo ELU2 «Pilares e fundações» do TQS
    todas, acoes = acoes_das_fundacoes(projeto, edificio, portico, snap, resultados, uteis, mapa, avisos)
    from estructo.aplicacoes import etapas_no_calculo as ec
    das_etapas, acoes_das_etapas = ec.nas_fundacoes(portico, finalidades)                                               # PRE.10
    todas, acoes = [*todas, *das_etapas], {**acoes, **acoes_das_etapas}
    tipos = {**cm.TIPO_DO_CASO, **{c.id: getattr(c, "tipo", None) for c in snap.casos if getattr(c, "tipo", None)}}
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    novas, mais, dos_casos = carga_concentrada_piso.na_fundacao(edificio, snap, todas, acoes, tipos, coef.gama_q, psi[1],
                                                                carga_concentrada_piso.dos_outros(portico))      # AS.9i3 (D-4129)
    return AcoesNasFundacoes([*todas, *novas], {**acoes, **mais}, {**tipos, **dos_casos}, tuple(avisos))


def segunda_ordem_do_projeto(projeto, edificio, snap, resultados, combs, portico=None):
    """S.11e2/S.11e4 (ADR-0015): a 2ª ordem global do dimensionamento (pilares e fundações), pelo γz (0,95·γz até 1,3,
    15.7.2) ou pelo P-Δ, critério `p_delta_aplicar`. Devolve (mapa {combinação: (combinação, γz ou RM2M1)}, resultados
    com os casos do P-Δ, avisos). `portico`: o pórtico resolvido de `snap`, só para guardar nele a conta do FAVt."""
    from estructo import criterios as cr
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import p_delta as pd
    modo = cr.valor_efetivo("p_delta_aplicar", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    limite = dp.limite_do_projeto(projeto, edificio)
    # PG.23 (10/12/2026): pilares, sapatas e blocos do mesmo global pedem a mesma 2ª ordem do mesmo pórtico (OBRA-4: ~40 s
    # cada); a última conta fica guardada pela identidade das entradas e pelos parâmetros que ela lê
    from estructo.analitico import estabilidade as es
    favt = es.favt_do_projeto(projeto, edificio, snap, resultados,        # D-1711: FAVt como o TQS (critério)
                              cache=es.cache_do_portico(portico) if portico is not None else None)
    chave = (modo, limite, favt is None, es.fracoes_do_projeto(projeto, edificio))
    ult = _SEGUNDA_ORDEM[0]
    if ult is not None and ult[0] is snap and ult[1] is resultados and ult[2] == tuple(map(id, combs)) and \
            ult[3] == chave and ult[4] is combs:
        mapa, res, av = ult[5]
        return dict(mapa), dict(res), list(av)
    gamas, mapa, res, av = pd.segunda_ordem(snap, resultados, combs, limite, modo, favt=favt)
    from estructo.analitico import estabilidade_pre_moldada as e7
    av = [*av, *e7.avisos_do_gama_z(projeto, edificio, gamas)]                                 # PRE.7
    _SEGUNDA_ORDEM[0] = (snap, resultados, tuple(map(id, combs)), chave, combs, (dict(mapa), dict(res), list(av)))
    return mapa, res, av


_SEGUNDA_ORDEM: list = [None]      # PG.23: a última 2ª ordem calculada (uma entrada só, sem crescer)


def opcoes_de_detalhamento(projeto, edificio) -> dict:
    """Os critérios do detalhamento de pilares (modelo do escritório, 15/11/2026) em parâmetros de
    `pilar_detalhe.documentos`: modelo, posição do estribo rebatido e as escalas da seção e da vertical."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()

    def v(nome):
        return cr.valor_efetivo(nome, crit, edificio.norma, edificio=edificio.id).valor

    def n(txt):
        return int(str(txt).split(":")[-1])
    return {"igualar": bool(v("pilares_igualar_iguais")),
            "modelo": v("pilares_modelo_detalhamento"), "posicao_estribo": v("pilares_posicao_estribo"),
            "escala_secao": n(v("pilares_escala_secao")), "escala_elevacao": n(v("pilares_escala_elevacao")),
            "secoes_iguais": str(v("pilares_secoes_iguais")),                # T.7l
            "nome_nivel": str(v("detalhamento_nome_nivel"))}                 # 26/11/2026


def opcoes_de_arranque(projeto, edificio) -> dict:
    """Os critérios da armadura longitudinal do detalhamento: junção do arranque com o primeiro lance (U.13e3f, D-317,
    D-421, `arranque_junto`), traspasse do escritório (D-422) e fim das barras no topo (D-309)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()

    def v(nome):
        return cr.valor_efetivo(nome, crit, edificio.norma, edificio=edificio.id).valor
    return {"criterio": v("pilares_juntar_arranque"), "bitola_min_mm": float(v("pilares_juntar_arranque_bitola_min")),
            "pe_direito_max": float(v("pilares_juntar_arranque_pe_direito_max")),
            "traspasse_escritorio": bool(v("pilares_traspasse_escritorio")),          # D-422
            "fim_no_topo": bool(v("pilares_fim_no_topo")),                            # D-309
            "unir_lances": bool(v("pilares_unir_lances_sem_travamento")),             # EO.5, D-1360
            "variacao_secao": str(v("pilares_variacao_secao")),            # fatia 5
            "estribo_parede": str(v("pilares_estribo_parede")),            # fatia 6
            "grampos": str(v("pilares_grampos")),                          # D-425
            "tirante_gama_f": float(v("pilares_tirante_gama_f")),           # D-426
            "tirante_alfa_0t": float(v("pilares_tirante_alfa_0t")),        # D-426
            "sem_fundacao": str(v("pilares_arranque_sem_fundacao")),        # D-581
            "sem_fundacao_m": float(v("pilares_arranque_sem_fundacao_comprimento")),   # D-581
            "acrescimo_sapata": float(v("pilares_acrescimo_sapata")),                  # FR.2a, D-1063
            "traspasse_reservatorio": float(v("pilares_traspasse_reservatorio")),      # FR.2a, D-1069
            "emenda_alternada": str(v("pilares_emenda_alternada")),                    # FR.2b, D-1160
            "emenda_alternada_pe_direito": float(v("pilares_emenda_alternada_pe_direito")),
            "emenda_alternada_folga": float(v("pilares_emenda_alternada_folga")),
            "traspasse_balanco": str(v("pilares_traspasse_balanco")),                  # FR.2c1, D-1161
            "arranque_viga": str(v("pilares_arranque_viga")),
            "arranque_bloco_alto": str(v("pilares_arranque_bloco_alto")),              # FR.2c2, D-1162
            "arranque_bloco_alto_altura": float(v("pilares_arranque_bloco_alto_altura"))}


def _altura_util_cm() -> float:
    """Altura útil (cm de papel) da folha A1 de armação de pilares, menos 1 cm de folga: a prumada maior se divide."""
    from estructo.desenho import folha as fl
    p = fl.papel("A1", None, "Armação de pilares")
    return (p.moldura[3] - p.moldura[1]) / 10.0 - 1.0


def documentos(edificio, resultados: dict | None = None, esforcos=None,
               estribos_traspasse: str = TRASPASSE_CONSTANTE, detalhe: dict | None = None,
               arranque: dict | None = None, so_do_detalhe: str | None = None,
               fora=frozenset(), so_pilares: frozenset | None = None) -> tuple[list, list[str]]:
    """(documentos "armadura_pilar" em ordem crescente, avisos). Folha do edifício (sem pavimento); `multiplicador`
    dos pilares iguais. Com `resultados` e `esforcos` (`pilares.dimensionamento.processar_pilares` e os `EsforcoPilar`
    de ELU que o geraram), a armação é a dimensionada (U.13b); o pilar que ela não cobre sai com a de PARTIDA e um
    aviso; sem eles, todos com a de partida. O pilar que nem a partida detalha vira aviso com o nome dele. O pilar que o
    dimensionamento recusou (ERRO de algum lance na Central) sai só com a seção e a tarja «IMPOSSÍVEL DIMENSIONAR»
    (`impossivel_dimensionar`, Eng. Rodrigo, 07/12/2026), não com a partida.
    `estribos_traspasse`: critério `pilares_estribos_traspasse` (D-356). `detalhe`: `opcoes_de_detalhamento` (sem ele,
    os padrões dos critérios: prumada inteira, estribo embaixo, 1:25 e 1:35); no lance isolado, um documento por lance.
    `detalhe["igualar"]` (critério `pilares_igualar_iguais`, padrão desligado, 19/11/2026): os pilares iguais (mesma
    seção, pé-direito e armadura) saem num detalhe só («P1=P2»); desligado, um detalhe por pilar. `arranque`: a
    junção do arranque com o primeiro lance (`arranque_junto`, `opcoes_de_arranque`). `so_do_detalhe`: o nome de um
    detalhe («P1», «P1=P2 Lances 1 - 6»): só o pilar ou o grupo dele é desenhado («Refazer pelo cálculo», revisão do
    editor de 27/11/2026; antes desenhava todos os pilares do edifício para refazer um). `fora`: ids dos pilares já desenhados
    por peça inteira (PRE.16b). `so_pilares`: só estes pilares (nomes; G.9, o pavimento isolado), com os igualados a eles
    (`detalhar.pilares_do_pavimento`).
    """
    from estructo.aplicacoes import pilar_detalhe as pdt
    from estructo.desenho.tarja_igualado import tarjar
    from estructo.aplicacoes import impossivel_dimensionar as imp
    detalhe = dict(detalhe or {})
    igualar = detalhe.pop("igualar", False)         # padrão do critério: um detalhe por pilar
    recusados: list = []
    from estructo.pilares import armacao_modelo as am
    with am.tracionadas_guardadas():                 # PG.25: o equilíbrio das seções uma vez por lance
        feitos, avisos = _armados(edificio, resultados, esforcos, estribos_traspasse, arranque, recusados, fora, so_pilares)
    chaves = {p.id: assinatura(lances, arranjos, nivel_base, arm) for p, lances, arranjos, nivel_base, _c, arm in feitos}
    grupos: dict[tuple, list] = {}
    for p, lances, arranjos, nivel_base, cob, arm in feitos:
        if igualar:
            chave = chaves[p.id]
        else:
            # «Igualar elementos similares» (Eng. Rodrigo, 21/11/2026): o grupo do primeiro, se ainda for igual a ele
            cabeca = getattr(p, "igualado", "") or p.id
            if cabeca != p.id and chaves.get(cabeca) != chaves[p.id]:
                avisos.append(f"{p.nome}: igualado, mas não tem mais a mesma seção e armação do primeiro do grupo; "
                              "sai no detalhe próprio")
                cabeca = p.id
            chave = ("pilar", cabeca)
        grupos.setdefault(chave, []).append((p.nome, lances, arranjos, nivel_base, cob, arm))
    docs = []

    por_nome = {p.nome: p for p, *_r in feitos}

    def detalhar(nome, membros_n, lances, arranjos, nivel_base, cob, arm):
        docs_ = pdt.documentos(nome, lances, arm, nivel_base=nivel_base, cobrimento=cob, arranjos=arranjos,
                               vezes=membros_n, altura_max_cm=_altura_util_cm(), **detalhe)
        # D-933: as fundações de todos os pilares do detalhe, para o gancho do arranque no 3D ficar dentro delas
        funds = [f for f in (fundacao_no_detalhe(edificio, por_nome[n]) for n in nome.split("=") if n in por_nome)
                 if f is not None]
        if funds:
            for d in docs_:
                if (d.aplicacao or {}).get("dados") is not None:
                    d.aplicacao["dados"]["fundacoes"] = funds
        if resultados is not None:                   # P.15d3b: o As pedido pelo cálculo, para a conferência
            _guardar_exigido(docs_, lances, arm, [por_nome[n] for n in nome.split("=") if n in por_nome], resultados)
        # as ferramentas de seção do editor gravadas no pilar voltam ao desenho (22/11/2026)
        dono = por_nome.get(nome.split("=")[0])
        if dono is not None and getattr(dono, "inclinado", False) and getattr(dono, "estiramento", None):
            # D-576 (Eng. Rodrigo, 27/11/2026 23h40): o detalhe desenhado na mesma inclinação do pilar
            from estructo.modelo import pilar_inclinado as pinc
            from estructo.pilares.detalhe_inclinado import anotar, inclinar
            # o lado real do topo (Eng. Rodrigo, 27/11/2026 23h46): α negativo desenha para a esquerda
            alfa = pinc.geometria(edificio, dono)["alfa"] * pinc.sentido_no_detalhe(dono)
            for d in docs_:
                nv = (d.aplicacao or {}).get("niveis") or [{"cota": lances[0].cota_base}]
                inclinar(d, alfa, float(nv[0]["cota"]))
                anotar(d, alfa, dono.topo_dx, dono.topo_dy,         # nota «PILAR INCLINADO» (23h55)
                       escala=float(detalhe.get("escala_elevacao") or 35.0))
        ops = getattr(dono, "secao_editor", None)
        if ops:
            from estructo.pilares import editor_secao as es
            for d in docs_:
                avisos.extend(f"{nome}: {a}" for a in es.reaplicar(d, ops))
        return docs_

    def pedido(nome: str) -> bool:
        return so_do_detalhe is None or so_do_detalhe == nome or so_do_detalhe.startswith(nome + " ")

    def detalhar_ou_avisar(nome, membros_n, lances, arranjos, nivel_base, cob, arm):
        # T.10 (05/12/2026, aceite na OBRA-5): um pilar que não se desenha (ex.: armadura do TQS sem estribo num
        # lance) vira aviso com o nome dele; antes derrubava o Detalhar do edifício inteiro
        try:
            return detalhar(nome, membros_n, lances, arranjos, nivel_base, cob, arm)
        except ValueError as erro:
            dono = por_nome.get(nome.split("=")[0])
            origem = " do TQS" if getattr(dono, "armadura_tqs", None) else ""
            avisos.append(f"{nome}: detalhe não desenhado, a armadura{origem} não se desenha ({erro})")
            return []

    for chave, membros in grupos.items():
        nome = "=".join(m[0] for m in membros)
        _n, lances, arranjos, nivel_base, cob, arm = membros[0]
        for doc in (detalhar_ou_avisar(nome, len(membros), lances, arranjos, nivel_base, cob, arm) if pedido(nome)
                    else ()):
            doc.multiplicador = len(membros)
            if (doc.aplicacao or {}).get("formato") != pdt.FORMATO_TQS:   # o modelo TQS já põe o «nX» no título
                marcar_multiplicador(doc)
            docs.append(doc)
        avisos += [f"{nome}: {x}" for x in arm.pendencias]
        if chave[0] == "pilar":                      # os igualados ao primeiro: o detalhe próprio com a tarja
            for n, la, ar_, nb, cb, am in membros[1:]:
                for doc in (detalhar_ou_avisar(n, 1, la, ar_, nb, cb, am) if pedido(n) else ()):
                    tarjar(doc, nome)
                    docs.append(doc)
    for p, motivo in recusados:              # «IMPOSSÍVEL DIMENSIONAR» (07/12/2026): a seção com a tarja
        if pedido(p.nome):
            try:
                docs.append(imp.de_pilar(p, motivo))
            except ValueError as erro:
                avisos.append(f"{p.nome}: {erro}")
    docs.sort(key=lambda d: chave_natural(d.nome))
    return docs, avisos


def _guardar_exigido(docs, lances, arm, pilares, resultados: dict) -> None:
    """P.15d3b: `aplicacao["exigido"]` dos detalhes do pilar (ou do grupo de iguais) com a armadura do cálculo."""
    from estructo.aplicacoes import conferencia_pilar as cp
    if any(getattr(p, "armadura_tqs", None) or getattr(p, "inclinado", False) for p in pilares):
        return
    membros = []
    for p in pilares:
        do_pilar = [resultados.get((p.id, la.lance_id)) for la in lances]
        if any(getattr(r, "escolha", None) is None for r in do_pilar):
            return
        membros.append(do_pilar)
    fracoes: dict = {}
    for doc in docs:
        exigido = cp.exigencias(doc, lances, arm, membros, fracoes)
        if exigido:
            doc.aplicacao["exigido"] = exigido


def _armados(edificio, resultados=None, esforcos=None, estribos_traspasse: str = TRASPASSE_CONSTANTE,
             arranque: dict | None = None, recusados: list | None = None,
             fora=frozenset(), so_pilares: frozenset | None = None) -> tuple[list, list[str]]:
    """[(pilar, lances, arranjos, nível da base, cobrimento, armação)] em ordem natural e os avisos (ver `documentos`).
    `recusados`: recebe (pilar, motivo) dos pilares que o dimensionamento recusou (algum lance com ERRO na Central,
    07/12/2026); eles não saem com a armação de partida."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    pilares = [p for pav in edificio.pavimentos for p in getattr(pav, "pilares", [])] or list(
        getattr(edificio, "pilares", []))
    feitos, avisos = [], []
    for p in sorted(pilares, key=lambda p: chave_natural(p.nome)):
        if p.id in fora:
            continue
        if getattr(p, "apoio_na_planta", False):
            continue                     # IP.1 (D-1370): apoio elástico na planta, sem lance: nada a detalhar
        if any(lc.perfil for lc in getattr(p, "lances", ())):
            if not all(lc.perfil for lc in p.lances):
                avisos.append(f"{p.nome}: pilar com lances de concreto e de aço, sem detalhe da armadura")
            continue                     # MET.20b2
        if getattr(p, "estaca_broca", False) and not (so_tqs.ativo() and getattr(p, "armadura_tqs", None)):
            continue                     # BR.1 (D-1400): a broca sai como estaca, na prancha de fundações; a armada
            #                              no TQS sai como pilar, com os ferros dele, no «só com as armaduras do TQS» (T.7e)
        if so_pilares is not None and p.nome not in so_pilares:
            continue
        if so_tqs.ativo() and not getattr(p, "armadura_tqs", None):       # T.7e: fora, sem armação de partida
            continue
        feito = None
        if recusados is not None and resultados is not None and not getattr(p, "armadura_tqs", None):
            motivo = imp.recusa_pilar(None, edificio, resultados, p.id)
            if motivo is not None:
                avisos.append(f"{p.nome}: impossível dimensionar ({motivo})")
                recusados.append((p, motivo))
                continue
        if resultados is not None:
            try:
                feito = armar_dimensionado(edificio, p, resultados, esforcos, estribos_traspasse, arranque)
            except (ArmacaoNaoCoberta, ValueError, KeyError) as erro:
                avisos.append(f"{p.nome}: sem a armação dimensionada ({erro}); vai a de partida (D-353)")
        if feito is None:
            try:
                feito = armar(edificio, p, estribos_traspasse, arranque)
            except (ArmacaoNaoCoberta, ValueError) as erro:
                # OBRA-9 P23 (11/12/2026, D-1985): o pilar com a armadura do TQS fica fora da recusa de cima; se nem o
                # dimensionamento nem a partida o armam (circular de lance sem arranjo que passe), vai à Central e à
                # prancha como «IMPOSSÍVEL DIMENSIONAR», em vez de sumir da prancha só com o aviso
                motivo = (imp.recusa_pilar(None, edificio, resultados, p.id)
                          if recusados is not None and resultados is not None else None)
                if motivo is not None:
                    avisos.append(f"{p.nome}: impossível dimensionar ({motivo})")
                    recusados.append((p, motivo))
                elif so_tqs.ativo():
                    so_tqs.anotar(so_tqs.FORA, "Pilares", "", p.nome, "armadura do TQS lida, mas o detalhe do pilar "
                                  f"{p.forma.lower()} ainda não se desenha sem o processamento" if "U.13e" in str(erro)
                                  else f"armadura do TQS lida, mas o detalhe não se desenha com ela ({erro})")
                else:
                    avisos.append(f"{p.nome}: {erro}")
                continue
        lances, arranjos, nivel_base, cob, arm = feito
        if getattr(p, "armadura_tqs", None):         # T.5N3: posições do desenho do pilar do TQS
            from estructo.tqs.armadura_pilares import armacao_importada
            niveis = [la.nivel for la in lances]
            try:
                lances, arm, _av = armacao_importada(lances, arm, p.armadura_tqs, [i.nome for i in edificio.instancias()])
            except so_tqs.ErroSoTQS as erro:
                so_tqs.anotar(so_tqs.FORA, "Pilares", "", p.nome, str(erro))
                continue
            if so_tqs.ativo() and (faltam := [n for n in niveis if n not in {la.nivel for la in lances}]):
                so_tqs.anotar(so_tqs.INCOMPLETO, "Pilares", "", p.nome,
                              "sem a armadura do TQS nos lances " + ", ".join(faltam) + " (desenhados à parte ou não lidos)")
            # o circular, a L, a U e o T não têm arranjo por face: (0, 0), como em `arranjos_do_modelo` (OBRA-9 P23,
            # 11/12/2026: o None do lance circular derrubava o detalhe de todos os pilares da obra)
            arranjos = [la.arranjo if la.arranjo is not None or la.forma == "retangular" else (0, 0) for la in lances]
            if p.armadura_tqs.get("cobrimento"):     # o do desenho do TQS (2,5 no Mod-Padrão), como na viga
                cob = p.armadura_tqs["cobrimento"] / 100.0
        feitos.append((p, lances, arranjos, nivel_base, cob, arm))
    return feitos, avisos


def chaves_de_igualacao(edificio, resultados=None, esforcos=None, estribos_traspasse: str = TRASPASSE_CONSTANTE,
                        arranque: dict | None = None) -> dict[str, tuple]:
    """«Igualar elementos similares» (21/11/2026): id do pilar → `assinatura` (seção, pé-direito e armação)."""
    feitos, _ = _armados(edificio, resultados, esforcos, estribos_traspasse, arranque)
    return {p.id: assinatura(la, ar_, nb, arm) for p, la, ar_, nb, _c, arm in feitos}
