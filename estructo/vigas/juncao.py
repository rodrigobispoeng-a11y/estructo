"""Juntar e agrupar ferros no editor de armaduras da viga (pedido do Eng. Rodrigo, 23/11/2026). Sem Qt.

Juntar: os dois ferros da mesma face viram um só, com a geometria dos dois (do começo do que começa antes ao fim do
que termina depois) e a soma das quantidades. Agrupar: a mesma geometria, mas a quantidade do primeiro ferro clicado.
Nos dois, a bitola é a maior das duas. A armação nova volta ao desenho pelo detalhamento de sempre, por isso a
elevação, os croquis e os cortes se refazem com o arranjo das barras na seção pelas regras (`detalhamento.arranjar`:
espaçamento livre, cobrimento, barras por camada).

A edição fica gravada na viga (`Viga.edicoes_armadura`) e é refeita depois de cada cálculo, achando as barras pela face,
pelo trecho e pela bitola. A que não acha mais (o cálculo mudou) vira aviso.

Ponta que vinha do ferro de bitola menor (hipótese conservadora, D-518): ℓb cresce com φ (NBR 6118:2023, 9.4.2.4,
ℓb = φ/4 · fyd/fbd), então
- ponta reta dentro do vão: o trecho reto avança ℓb(φ maior) − ℓb(φ menor), com má aderência (o maior ℓb);
- ponta com gancho: a perna cresce na razão φ maior / φ menor (ℓb,nec − trecho no apoio ≤ razão × perna antiga), até
  o limite h − 2c.
"""
from __future__ import annotations

import dataclasses
import math

from estructo.vigas import armacao as am

MODOS = ("juntar", "agrupar")
MODOS_ESTRIBO = ("faixa_estribo", "dividir_estribo", "editar_estribo", "mover_fronteira_estribo")
MODO_LATERAL = "armadura_lateral"
MODO_DUPLICAR = "duplicar"
MODO_APAGAR = "apagar"
MODO_INSERIR = "inserir"
MODO_EDITAR = "editar"
FOLGA_LATERAL_CM = 2.0                # cm até a camada longitudinal, como a pele do cálculo (`detalhamento.armar_pele`)
TOLERANCIA = 0.03                     # m, para achar a barra de novo depois do cálculo


def especificacao(modo: str, face: str, a: tuple[float, float, float], b: tuple[float, float, float]) -> dict:
    """A edição gravada na viga: modo, face e as duas barras como (s0, s1, φ), a primeira clicada em «a»."""
    if modo not in MODOS:
        raise ValueError(f"modo desconhecido: {modo}")
    return {"modo": modo, "face": face, "a": [round(float(x), 4) for x in a], "b": [round(float(x), 4) for x in b]}


def achar(arm: am.ArmacaoViga, face: str, s0: float, s1: float, phi: float,
          fora=()) -> am.BarraViga | None:
    """A barra da face com o trecho e a bitola dados (a mais perto, até `TOLERANCIA`); None se não há."""
    cand = [b for b in arm.barras if b.face == face and abs(b.phi - phi) < 1e-6 and all(b is not x for x in fora)
            and abs(b.s0 - s0) <= TOLERANCIA and abs(b.s1 - s1) <= TOLERANCIA]
    return min(cand, key=lambda b: abs(b.s0 - s0) + abs(b.s1 - s1)) if cand else None


def juntar(arm: am.ArmacaoViga, res, a: am.BarraViga, b: am.BarraViga, modo: str) -> am.ArmacaoViga:
    """A armação com `a` e `b` trocadas pela barra junta (ver o cabeçalho). `res`: o `ResultadoViga` (concreto, aço,
    cobrimento e altura para as pontas da barra de bitola menor)."""
    if modo not in MODOS:
        raise ValueError(f"modo desconhecido: {modo}")
    if a is b:
        raise ValueError("escolha dois ferros diferentes")
    if a.face != b.face or a.face == am.PELE:
        raise ValueError("só se juntam ferros longitudinais da mesma face (em cima ou embaixo)")
    ent, pv = res.entrada, res.parametros
    phi = max(a.phi, b.phi)
    ini, fim = ent.s_inicio + pv.cobrimento, ent.s_fim - pv.cobrimento
    perna_max = ent.h * am.CM - 2 * pv.cobrimento * am.CM

    def lb(phi_: float) -> float:                    # m, má aderência (conservador)
        return am.lb_cm(am.fck_das_barras(ent, pv, a.face == am.SUPERIOR), phi_, pv.fyk, False, pv.crit) / am.CM

    esq = min((a, b), key=lambda x: (x.s0, -x.phi))
    dir_ = max((a, b), key=lambda x: (x.s1, x.phi))
    s0, ge = esq.s0, esq.gancho_e
    s1, gd = dir_.s1, dir_.gancho_d
    if esq.phi < phi:
        if ge:
            ge = min(math.ceil(ge * phi / esq.phi - 1e-6), perna_max)
        else:
            s0 = max(ini, s0 - (lb(phi) - lb(esq.phi)))
    if dir_.phi < phi:
        if gd:
            gd = min(math.ceil(gd * phi / dir_.phi - 1e-6), perna_max)
        else:
            s1 = min(fim, s1 + (lb(phi) - lb(dir_.phi)))
    grossa = a if a.phi >= b.phi else b
    nova = am.BarraViga(a.face, a.qtd + b.qtd if modo == "juntar" else a.qtd, phi, round(s0, 4), round(s1, 4), ge, gd,
                        a.descricao, max(a.mrd_barra, b.mrd_barra), grossa.papel or a.papel)
    barras = [x for x in arm.barras if x is not a and x is not b]
    barras.insert(next((i for i, x in enumerate(arm.barras) if x is a or x is b), len(barras)), nova)
    novo = dataclasses.replace(arm, barras=barras, marcas={})
    novo.numerar()
    return novo


# --- faixas de estribos (pedido do Eng. Rodrigo, 23/11/2026) -----------------------------------------------------
# «Adicionar faixa de estribos»: dois pontos ao longo da viga; a faixa existente é segmentada e o trecho entre os pontos
# vira uma faixa própria. Um ponto e Enter: a faixa existente se divide ali (a nova fica à direita). Cada faixa se edita
# depois (bitola e espaçamento). Quantidade de cada pedaço como no resto da armação: ⌈trecho / s⌉ posições.

def _cortar_estribos(arm: am.ArmacaoViga, pontos) -> am.ArmacaoViga:
    saida = []
    for e in arm.estribos:
        cortes = sorted(x for x in pontos if e.s0 + 0.005 < x < e.s1 - 0.005)
        if e.suspensao or not cortes:
            saida.append(e)
            continue
        n_velho = max(1, math.ceil((e.s1 - e.s0) * am.CM / e.s - 1e-9))
        por_pos = max(1, e.qtd // n_velho)
        limites = [e.s0, *cortes, e.s1]
        for a, b in zip(limites, limites[1:]):
            n = max(1, math.ceil((b - a) * am.CM / e.s - 1e-9))
            saida.append(dataclasses.replace(e, qtd=n * por_pos, s0=round(a, 4), s1=round(b, 4)))
    novo = dataclasses.replace(arm, estribos=saida, marcas={})
    novo.numerar()
    return novo


FAIXA_MINIMA = 0.05                   # m: a faixa que sobra ao mover a fronteira (a mesma folga do «Adicionar faixa»)


def fronteiras(arm: am.ArmacaoViga) -> list[float]:
    """As fronteiras entre faixas de estribos vizinhas (m, crescentes): o fim de uma faixa onde outra começa."""
    es = [e for e in arm.estribos if not e.suspensao]
    return sorted({round(e.s1, 4) for e in es if any(abs(o.s0 - e.s1) <= 1e-6 for o in es)})


def _mover_fronteira(arm: am.ArmacaoViga, s: float, para: float) -> am.ArmacaoViga:
    """«Mover fronteira» (VIEMF do TQS V26, pedido do Eng. Rodrigo, 28/11/2026): a fronteira entre as duas faixas que se
    encontram em `s` (até `TOLERANCIA`) passa a `para`; bitola e espaçamento de cada faixa ficam, e a quantidade se refaz
    pela regra do resto da armação (⌈trecho / s⌉ posições). Recusa se uma das faixas ficaria com menos de 5 cm."""
    es = [e for e in arm.estribos if not e.suspensao]
    esq = [e for e in es if abs(e.s1 - s) <= TOLERANCIA]
    dir_ = [e for e in es if abs(e.s0 - s) <= TOLERANCIA]
    if not esq or not dir_:
        raise ValueError("não há fronteira entre faixas de estribos nesse ponto")
    if not (max(e.s0 for e in esq) + FAIXA_MINIMA - 1e-9 <= para <= min(e.s1 for e in dir_) - FAIXA_MINIMA + 1e-9):
        raise ValueError("a fronteira passaria da faixa vizinha (cada faixa fica com 5 cm ou mais)")
    saida = []
    for e in arm.estribos:
        lado = "s1" if any(e is x for x in esq) else "s0" if any(e is x for x in dir_) else None
        if lado is None:
            saida.append(e)
            continue
        n_velho = max(1, math.ceil((e.s1 - e.s0) * am.CM / e.s - 1e-9))
        por_pos = max(1, e.qtd // n_velho)
        novo = dataclasses.replace(e, **{lado: round(float(para), 4)})
        n = max(1, math.ceil((novo.s1 - novo.s0) * am.CM / e.s - 1e-9))
        saida.append(dataclasses.replace(novo, qtd=n * por_pos))
    novo = dataclasses.replace(arm, estribos=saida, marcas={})
    novo.numerar()
    return novo


TIPOS_FAIXA = ("Normal", "Fechado", "Em C")      # os da janela «Editar faixa de estribos» do TQS V26 (Duplo C = Em C)


def _largura_externa(grupo, res, x: float) -> float:
    """bw − 2c (cm) do trecho: a do estribo de 2 ramos ou do externo de 6; senão (4 ramos), a da seção do vão."""
    for e in grupo:
        if e.ramos <= 2 or e.papel == "externo":
            return e.b
    if res is None:
        raise ValueError("a largura da viga não está disponível para trocar os ramos")
    ent, c = res.entrada, res.parametros.cobrimento
    v = next((v for v in ent.vaos if v.indice == grupo[0].vao), None)
    if v is None:
        raise ValueError("o vão da faixa não existe mais")
    return ent.secao_vao(v)[0] * am.CM - 2 * c * am.CM


def _faixa_nova(grupo, phi: float, s_cm: float, ramos: int, tipo: str, b_ext: float) -> list:
    """As peças de uma faixa reconfigurada, como `armacao.armar` monta (D-406: 6 ramos = 1 externo + 2 internos; D-413:
    em C só com 2 ramos)."""
    e0 = grupo[0]
    n_pos = max(1, math.ceil((e0.s1 - e0.s0) * am.CM / s_cm - 1e-9))
    aberto = e0.aberto
    fechado = tipo == "Fechado" and not aberto
    em_c = tipo == "Em C"
    if em_c and (ramos != 2 or aberto):
        raise ValueError("estribo em C só com 2 ramos (D-413)")
    base = dict(vao=e0.vao, phi=phi, s=s_cm, h=e0.h, s0=e0.s0, s1=e0.s1, aberto=aberto)
    if ramos == 6:
        return [am.EstriboViga(qtd=n_pos, ramos=6, b=b_ext, gancho=am.gancho_estribo(phi), papel="externo",
                               fechado=fechado, **base),
                am.EstriboViga(qtd=2 * n_pos, ramos=6, b=am.largura_estribo_interno(b_ext, 6, phi),
                               gancho=am.gancho_estribo(phi), papel="interno", **base)]
    por_pos = max(1, ramos // 2)
    return [am.EstriboViga(qtd=n_pos * por_pos * (2 if em_c else 1), ramos=ramos,
                           b=am.largura_estribo(b_ext, ramos, phi), gancho=0.0 if em_c else am.gancho_estribo(phi),
                           fechado=fechado, em_c=em_c, **base)]


def _tipo_da_faixa(grupo) -> str:
    return "Em C" if any(e.em_c for e in grupo) else "Fechado" if any(e.fechado for e in grupo) else "Normal"


def _editar_estribo(arm: am.ArmacaoViga, x: float, phi: float, s_cm: float, ramos: int | None = None,
                    tipo: str | None = None, res=None) -> am.ArmacaoViga:
    """A faixa que contém x com bitola e espaçamento novos; com `ramos` (2, 4, 6) ou `tipo` (TIPOS_FAIXA) diferentes
    dos atuais, as peças da faixa se refazem como no `armar` (janela da faixa do TQS V26, 28/11/2026)."""
    alvo = [e for e in arm.estribos if not e.suspensao and e.s0 - 1e-6 <= x <= e.s1 + 1e-6]
    if not alvo:
        raise ValueError("não há faixa de estribos nesse ponto")
    if s_cm <= 0 or phi <= 0:
        raise ValueError("bitola e espaçamento precisam ser positivos")
    if ramos is not None and ramos not in (2, 4, 6):
        raise ValueError("ramos: 2, 4 ou 6")
    if tipo is not None and tipo not in TIPOS_FAIXA:
        raise ValueError(f"tipo de estribo desconhecido ({tipo})")
    refazer = ((ramos is not None and ramos != alvo[0].ramos) or (tipo is not None and tipo != _tipo_da_faixa(alvo)))
    saida, feito = [], False
    for e in arm.estribos:
        if not any(e is a for a in alvo):
            saida.append(e)
            continue
        if refazer:
            if not feito:
                saida += _faixa_nova(alvo, phi, s_cm, ramos or alvo[0].ramos, tipo or _tipo_da_faixa(alvo),
                                     _largura_externa(alvo, res, x))
                feito = True
            continue
        n_velho = max(1, math.ceil((e.s1 - e.s0) * am.CM / e.s - 1e-9))
        por_pos = max(1, e.qtd // n_velho)
        n = max(1, math.ceil((e.s1 - e.s0) * am.CM / s_cm - 1e-9))
        saida.append(dataclasses.replace(e, phi=phi, s=s_cm, qtd=n * por_pos,
                                         gancho=0.0 if e.em_c else am.gancho_estribo(phi)))
    novo = dataclasses.replace(arm, estribos=saida, marcas={})
    novo.numerar()
    return novo


# --- armadura lateral (pedido do Eng. Rodrigo, 23/11/2026) --------------------------------------------------------
# «Armadura lateral»: ponto inicial e final ao longo da viga; bitola, espaçamento acima e abaixo do CG e dobra ou não em
# cada ponta. A pele do cálculo que cai no trecho sai (os pedaços fora dele ficam). Posições (D-515, hipótese): as
# barras a (k − ½)·s do CG para cima e para baixo, até 2 cm da camada longitudinal (n = ⌊zona/s + ½⌋, o vão até a
# camada fica menor que s); dobra a 90° com ponta reta de 8φ arredondada para cima ao centímetro (9.4.2.3).

def posicoes_lateral(h_cm: float, c_cm: float, s_acima: float, s_abaixo: float) -> list[float]:
    """Alturas (cm, a partir da face de baixo) das barras de uma face lateral, de baixo para cima."""
    zona = h_cm / 2 - c_cm - FOLGA_LATERAL_CM
    if zona <= 0:
        return []
    n_b = int(math.floor(zona / s_abaixo + 0.5)) if s_abaixo > 0 else 0
    n_a = int(math.floor(zona / s_acima + 0.5)) if s_acima > 0 else 0
    return ([h_cm / 2 - (k - 0.5) * s_abaixo for k in range(n_b, 0, -1)]
            + [h_cm / 2 + (k - 0.5) * s_acima for k in range(1, n_a + 1)])


def perna_lateral(phi_mm: float) -> float:
    """cm: ponta reta da dobra a 90° (8φ, 9.4.2.3) arredondada para cima ao centímetro."""
    return float(math.ceil(8 * phi_mm / 10.0 - 1e-9))


def _armadura_lateral(arm: am.ArmacaoViga, res, s0: float, s1: float, phi: float, s_acima: float, s_abaixo: float,
                      dobra_e: bool, dobra_d: bool) -> am.ArmacaoViga:
    if s1 - s0 < 0.05:
        raise ValueError("o trecho da armadura lateral precisa ter pelo menos 5 cm")
    if phi <= 0 or s_acima <= 0 or s_abaixo <= 0:
        raise ValueError("bitola e espaçamentos precisam ser positivos")
    ent, pv = res.entrada, res.parametros
    h = ent.secao(0.5 * (s0 + s1))[1] * am.CM
    c = pv.cobrimento * am.CM + pv.phi_estribo / 10.0
    n_face = len(posicoes_lateral(h, c, s_acima, s_abaixo))
    if n_face == 0:
        raise ValueError("não há altura livre para a armadura lateral com esses espaçamentos")
    barras = []
    for b in arm.barras:
        if b.face != am.PELE or b.s1 <= s0 + 1e-6 or b.s0 >= s1 - 1e-6:
            barras.append(b)
            continue
        if b.s0 < s0 - 0.05:
            barras.append(dataclasses.replace(b, s1=round(s0, 4), gancho_d=0.0))
        if b.s1 > s1 + 0.05:
            barras.append(dataclasses.replace(b, s0=round(s1, 4), gancho_e=0.0))
    perna = perna_lateral(phi)
    nova = am.BarraViga(am.PELE, 2 * n_face, phi, round(s0, 4), round(s1, 4), perna if dobra_e else 0.0,
                        perna if dobra_d else 0.0, "armadura lateral (as duas faces)", 0.0, am.PELE,
                        float(s_acima), float(s_abaixo))
    barras.append(nova)
    novo = dataclasses.replace(arm, barras=barras, marcas={})
    novo.numerar()
    return novo


# --- duplicar ferro (pedido do Eng. Rodrigo, 23/11/2026 12h58–13h00) -----------------------------------------------
# «Ao selecionar o ferro, botão direito: duplicar; uma cópia é criada acima ou abaixo, já inserida na seção transversal
# da viga». A cópia é outra barra igual na armação (mesma face, trecho, ganchos e quantidade): o detalhamento a põe na
# fila seguinte da elevação e o arranjo da seção (`detalhamento.arranjar`) a acomoda nos cortes que ela atravessa. Mesma
# forma, mesmo N (`ArmacaoViga.numerar`, como o VigaCalc); a quantidade da posição soma as duas.

def especificacao_duplicar(face: str, a: tuple[float, float, float], x0: float | None = None) -> dict:
    """`x0` (m): o começo da cópia, o x clicado na camada (Duplicar do TQS V26, 28/11/2026); None = no mesmo trecho."""
    e = {"modo": MODO_DUPLICAR, "face": face, "a": [round(float(x), 4) for x in a]}
    if x0 is not None:
        e["x0"] = round(float(x0), 4)
    return e


def duplicar(arm: am.ArmacaoViga, a: am.BarraViga, x0: float | None = None) -> am.ArmacaoViga:
    """A cópia de `a` (mesma forma e posição). Com `x0`, como o Duplicar do TQS V26: o trecho reto começa no x clicado,
    com o mesmo comprimento; o TQS deixa a cópia passar da viga, aqui ela para nas pontas extremas das barras da viga
    (a borda menos o cobrimento) e recua o que passar, sem mudar o comprimento."""
    if a.face == am.PELE:
        raise ValueError("a armadura lateral se edita pela «Armadura lateral»")
    copia = dataclasses.replace(a)
    if x0 is not None:
        ini = min(b.s0 for b in arm.barras)
        fim = max(b.s1 for b in arm.barras)
        reto = a.s1 - a.s0
        s0 = min(max(float(x0), ini), fim - reto)
        copia = dataclasses.replace(a, s0=s0, s1=s0 + reto)
    barras = list(arm.barras)
    k = next(i for i, x in enumerate(barras) if x is a)
    barras.insert(k + 1, copia)
    novo = dataclasses.replace(arm, barras=barras, marcas={})
    novo.numerar()
    return novo


# --- apagar e inserir ferros (pedido do Eng. Rodrigo, 24/11/2026) ---------------------------------------------------
# «Apagar ou inserir ferros na viga deve mudar a seção transversal correspondente»: como o duplicar, a barra sai da
# armação (ou entra nela) e o detalhamento refaz a elevação, os croquis e os cortes pelo arranjo da seção.

def especificacao_apagar(face: str, a: tuple[float, float, float]) -> dict:
    return {"modo": MODO_APAGAR, "face": face, "a": [round(float(x), 4) for x in a]}


def apagar(arm: am.ArmacaoViga, a: am.BarraViga) -> am.ArmacaoViga:
    novo = dataclasses.replace(arm, barras=[x for x in arm.barras if x is not a], marcas={})
    novo.numerar()
    return novo


def especificacao_inserir(face: str, s0: float, s1: float, phi: float, qtd: int, gancho_e: float = 0.0,
                          gancho_d: float = 0.0) -> dict:
    """A barra desenhada no editor: face, trecho reto (m, medida externa), bitola (mm), quantidade e pernas (cm)."""
    if face not in (am.SUPERIOR, am.INFERIOR):
        raise ValueError("só se inserem ferros longitudinais em cima ou embaixo")
    if not s1 > s0 or int(qtd) < 1 or phi <= 0 or gancho_e < 0 or gancho_d < 0:
        raise ValueError("ferro inserido inválido")
    return {"modo": MODO_INSERIR, "face": face, "s0": round(float(s0), 4), "s1": round(float(s1), 4),
            "phi": float(phi), "qtd": int(qtd), "gancho_e": round(float(gancho_e), 1),
            "gancho_d": round(float(gancho_d), 1)}


def inserir(arm: am.ArmacaoViga, e: dict) -> am.ArmacaoViga:
    """A barra nova entra com o papel da barra da mesma face que mais se sobrepõe a ela (o corte arranja as barras por
    papel, `armacao.cortes`); sem nenhuma, como principal."""
    s0, s1 = float(e["s0"]), float(e["s1"])
    vizinhas = [(min(s1, x.s1) - max(s0, x.s0), x.papel) for x in arm.barras if x.face == e["face"] and x.papel]
    papel = max(vizinhas)[1] if vizinhas and max(vizinhas)[0] > 0 else am.PRINCIPAL
    b = am.BarraViga(face=e["face"], qtd=int(e["qtd"]), phi=float(e["phi"]), s0=s0, s1=s1,
                     gancho_e=float(e.get("gancho_e", 0.0)), gancho_d=float(e.get("gancho_d", 0.0)),
                     descricao="inserida no editor", papel=papel)
    novo = dataclasses.replace(arm, barras=[*arm.barras, b], marcas={})
    novo.numerar()
    return novo


# --- editar a barra no croqui (pedido do Eng. Rodrigo, 24/11/2026) ----------------------------------------------------
# «Os cortes ainda não estão sendo atualizados com o ferro definido/alterado no croqui»: esticar ou encurtar a barra
# pelo grip, criar dobra, trocar a bitola ou a quantidade e quebrar a barra mudam a barra da armação, e o detalhamento
# refaz a elevação (cada barra numa fila livre, sem sobreposição), os croquis e os cortes.

def especificacao_editar(face: str, a: tuple[float, float, float], s0: float, s1: float, phi: float, qtd: int,
                         gancho_e: float | None = None, gancho_d: float | None = None) -> dict:
    """A barra `a` = (s0, s1, φ) de antes passa a ter o trecho reto (m), a bitola (mm), a quantidade e as pernas (cm)
    dadas; perna None fica a da barra."""
    if face not in (am.SUPERIOR, am.INFERIOR):
        raise ValueError("só se editam assim os ferros longitudinais de cima e de baixo")
    if not s1 > s0 or int(qtd) < 1 or phi <= 0 or any(g is not None and g < 0 for g in (gancho_e, gancho_d)):
        raise ValueError("ferro editado inválido")
    return {"modo": MODO_EDITAR, "face": face, "a": [round(float(x), 4) for x in a], "s0": round(float(s0), 4),
            "s1": round(float(s1), 4), "phi": float(phi), "qtd": int(qtd),
            "gancho_e": None if gancho_e is None else round(float(gancho_e), 1),
            "gancho_d": None if gancho_d is None else round(float(gancho_d), 1)}


def editar(arm: am.ArmacaoViga, a: am.BarraViga, e: dict) -> am.ArmacaoViga:
    ge, gd = e.get("gancho_e"), e.get("gancho_d")
    nova = dataclasses.replace(a, qtd=int(e["qtd"]), phi=float(e["phi"]), s0=float(e["s0"]), s1=float(e["s1"]),
                               gancho_e=a.gancho_e if ge is None else float(ge),
                               gancho_d=a.gancho_d if gd is None else float(gd))
    novo = dataclasses.replace(arm, barras=[nova if x is a else x for x in arm.barras], marcas={})
    novo.numerar()
    return novo


def aplicar(arm: am.ArmacaoViga, res, edicoes) -> tuple[am.ArmacaoViga, list[str]]:
    """As edições gravadas na viga, na ordem; (armação, avisos das que não se aplicam mais)."""
    avisos = []
    for e in edicoes or []:
        modo = e.get("modo") if isinstance(e, dict) else None
        if modo == MODO_LATERAL:
            try:
                arm = _armadura_lateral(arm, res, float(e["s0"]), float(e["s1"]), float(e["phi"]),
                                        float(e["s_acima"]), float(e["s_abaixo"]), bool(e.get("dobra_e")),
                                        bool(e.get("dobra_d")))
            except (KeyError, TypeError, ValueError) as erro:
                avisos.append(f"Armadura lateral não aplicada: {erro}")
            continue
        if modo == MODO_DUPLICAR:
            try:
                a = achar(arm, e["face"], *e["a"])
                if a is None:
                    avisos.append("Duplicar ferro: a barra não existe mais no cálculo de agora; a cópia não foi feita")
                else:
                    arm = duplicar(arm, a, e.get("x0"))
            except (KeyError, TypeError, ValueError) as erro:
                avisos.append(f"Duplicar ferro não aplicado: {erro}")
            continue
        if modo == MODO_APAGAR:
            try:
                a = achar(arm, e["face"], *e["a"])
                if a is None:
                    avisos.append("Apagar ferro: a barra não existe mais no cálculo de agora; nada foi apagado")
                else:
                    arm = apagar(arm, a)
            except (KeyError, TypeError, ValueError) as erro:
                avisos.append(f"Apagar ferro não aplicado: {erro}")
            continue
        if modo == MODO_EDITAR:
            try:
                a = achar(arm, e["face"], *e["a"])
                if a is None:
                    avisos.append("Editar ferro: a barra não existe mais no cálculo de agora; a edição não foi aplicada")
                else:
                    arm = editar(arm, a, e)
            except (KeyError, TypeError, ValueError) as erro:
                avisos.append(f"Editar ferro não aplicado: {erro}")
            continue
        if modo == MODO_INSERIR:
            try:
                arm = inserir(arm, e)
            except (KeyError, TypeError, ValueError) as erro:
                avisos.append(f"Inserir ferro não aplicado: {erro}")
            continue
        if modo in MODOS_ESTRIBO:
            try:
                if modo == "faixa_estribo":
                    arm = _cortar_estribos(arm, (float(e["s0"]), float(e["s1"])))
                elif modo == "dividir_estribo":
                    arm = _cortar_estribos(arm, (float(e["s"]),))
                elif modo == "mover_fronteira_estribo":
                    arm = _mover_fronteira(arm, float(e["s"]), float(e["para"]))
                else:
                    arm = _editar_estribo(arm, float(e["s"]), float(e["phi"]), float(e["espacamento"]),
                                          int(e["ramos"]) if e.get("ramos") else None, e.get("tipo"), res)
            except (KeyError, TypeError, ValueError) as erro:
                avisos.append(f"Edição da faixa de estribos não aplicada: {erro}")
            continue
        try:
            a = achar(arm, e["face"], *e["a"])
            b = achar(arm, e["face"], *e["b"], fora=(a,)) if a is not None else None
            if a is None or b is None:
                avisos.append(f"{e['modo'].capitalize()} ferros: as barras editadas não existem mais no cálculo de "
                              "agora; a edição não foi aplicada")
                continue
            arm = juntar(arm, res, a, b, e["modo"])
        except (KeyError, TypeError, ValueError) as erro:
            avisos.append(f"Edição de ferros não aplicada: {erro}")
    return arm, avisos


# --- «Calcular s» e «Calcular ø» da janela da faixa de estribos do TQS V26 (levantamento de 28/11/2026) --------------
# A área de um ramo é π·φ²/4 (mm² → cm²: ÷ 100). A exigida por ramo, `por_ramo` (cm²/cm), é a do dimensionamento
# (torcao.Estribos.por_ramo: Asw/(n·s) + A90/s). As e As,ref da janela em cm²/m, todos os ramos.
def area_ramo_cm2(phi: float) -> float:
    return math.pi * phi ** 2 / 400.0


def as_por_metro(phi: float, ramos: int, s_cm: float) -> float:
    """cm²/m de estribos, todos os ramos: n·A_ramo/s·100."""
    return ramos * area_ramo_cm2(phi) / s_cm * 100.0


def s_para_referencia(phi: float, por_ramo: float, s_max: float) -> float:
    """O maior s (cm, múltiplo de 0,5 para baixo) com A_ramo/s ≥ por_ramo, limitado a s_max."""
    s = area_ramo_cm2(phi) / por_ramo if por_ramo > 0 else s_max
    return min(math.floor(s * 2.0 + 1e-9) / 2.0, s_max)


def phi_para_referencia(s_cm: float, por_ramo: float, bitolas, phi_max: float | None = None) -> float | None:
    """A menor bitola com A_ramo/s ≥ por_ramo (e ≤ phi_max); None se nenhuma atende."""
    for b in sorted(bitolas):
        if phi_max is not None and b > phi_max + 1e-9:
            break
        if area_ramo_cm2(b) / s_cm >= por_ramo - 1e-12:
            return b
    return None
