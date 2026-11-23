"""Cálculo completo de uma viga a partir dos dados da tela: flexão (dimensionamento ou verificação
com o detalhamento das barras e a armadura de pele), cortante, torção, estribos e os
estados-limites de serviço (fissuração e flecha). Sem Streamlit:
as páginas e o memorial em PDF chamam as mesmas funções, com os mesmos números.

Os dados são os campos de VIGA (as chaves "v_" da sessão, sem o prefixo), nas unidades da tela:
cm, MPa, tf e tf·m. O cálculo interno é em kN e cm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

from . import armacao as am
from . import cortante as ct
from . import detalhamento as dt
from . import els
from . import esforcos as ef
from . import flexao as fx
from . import furos as fu
from . import parametros as pm
from . import torcao as tc

TOL_DL = 0.1          # cm: diferença de d′ que pede para recalcular com o detalhamento

# viga do exemplo inicial: unidades da tela (cm, MPa, tf·m)
VIGA = {
    "nome": "V1", "secao": pm.RETANGULAR, "bw": 20.0, "h": 50.0, "bf": 60.0, "hf": 10.0,
    "dl": 5.0, "dlc": 5.0, "fck": 25.0, "aco": "CA-50", "mk": 10.0,
    # cargas na viga (Mk e Vk calculados): tramos {"l": m, "g": tf/m, "q": tf/m} da esquerda
    # para a direita, extremidades (esforcos.EXTREMIDADES), pontuais {"x": m, "p": tf, "tipo":
    # "g" ou "q"} e distribuídas parciais {"x1", "x2": m, "w1", "w2": tf/m, "tipo"}, com x a
    # partir da extremidade esquerda; o Mk sai do tramo "tramo_mk" (1 = o primeiro)
    "origem": "informado", "tramos": [{"l": 5.0, "g": 2.24, "q": 0.96}],
    "ext_e": ef.SIMPLES, "ext_d": ef.SIMPLES, "pontuais": [], "distribuidas": [],
    "tramo_mk": 1, "secao_mk": ef.VAO, "alternar": True, "reduzir_v": False,
    # peso próprio somado ao g de cada tramo (D49): γ do concreto armado em tf/m³ (NBR 6120,
    # Tabela 1: 25 kN/m³) e, na seção T de bf informado, se a mesa entra (a laje que forma a
    # mesa costuma já estar nas cargas da laje). Desligado no motor (os gabaritos e os arquivos
    # antigos trazem g com o peso próprio); a viga nova da tela abre com ele ligado
    "peso_proprio": False, "gama_pp": 2.5, "pp_mesa": False,
    # pilares nas extremidades (14.6.7.1): dimensão perpendicular à viga (cm) e alturas dos
    # lances de cima e de baixo (m); a dimensão na direção da viga é a largura do apoio
    "pil_b_e": 20.0, "pil_ls_e": 3.0, "pil_li_e": 3.0,
    "pil_b_d": 20.0, "pil_ls_d": 3.0, "pil_li_d": 3.0,
    # redistribuição dos momentos dos apoios (14.6.4.3) e arredondamento sobre o apoio (14.6.3)
    "delta": 1.0, "nos_moveis": False, "arredondar": False,
    # largura colaborante (14.6.2.2)
    "bf_auto": False, "vao": 5.0, "tramo": "biapoiado", "lado_e": pm.LAJE_INTERNA, "b_e": 300.0,
    "lado_d": pm.LAJE_INTERNA, "b_d": 300.0,
    # armaduras e detalhamento
    "modo": "dimensionar", "c": 2.5, "phit": 5.0, "brita": 19.0, "phi": 16.0, "phic": 12.5,
    "n": 4, "nc": 0, "phip": 8.0,
    # cortante e torção (o estribo Ø, o cobrimento e d vêm dos campos acima)
    "vk": 10.0, "tk": 0.0, "modelo": "I", "theta": 30.0, "alpha": 90.0, "aco_t": "CA-50",
    "ramos": 2, "he_auto": True, "he": 8.0, "t_compat": False,
    # estados-limites de serviço (o vão e o tramo são os da largura colaborante)
    "frac_q": 30.0, "uso": "residencial", "caa": "II", "agregado": "granito", "t0": 1.0,
    "lim_flecha": 250, "contraflecha": 0.0, "ei_ponderada": True, "vibracao": "",
    # apoios (um por nó, da esquerda para a direita): nome e largura t na direção da viga (cm);
    # Ø dos porta-estribos (mm)
    "apoios": [], "phi_porta": 10.0,
    # furos na direção da largura (13.2.5.1): x (m, origem das cargas), z do centro acima da
    # face inferior (cm) e dimensão (cm)
    "furos": [],
    # armadura de suspensão (18.3.6): um cruzamento de vigas por linha, com a outra viga (nome),
    # o papel desta (cortante.PAPEIS), o nível das faces (cortante.NIVEIS), a reação
    # característica transmitida F (tf), a altura h e a largura b da outra viga (cm) e se esta
    # viga continua além do cruzamento
    "suspensao": [],
    # barras dobradas (cavaletes) somadas aos estribos junto aos apoios (17.4.1.1.3, 18.3.3.3,
    # D47): Ø (mm, do aço da armadura longitudinal), barras por plano, inclinação α (°) e
    # espaçamento entre planos s (cm; 0 = o máximo de 18.3.3.3.2)
    "dobradas": False, "phi_dob": 12.5, "n_dob": 2, "alpha_dob": 45.0, "s_dob": 0.0,
}


ORIGENS = {"informado": "Informar Mk e Vk", "cargas": "Calcular pelas cargas"}


def dados(valores: dict | None = None) -> SimpleNamespace:
    """Dados da viga com acesso por atributo (v.bw); os campos ausentes ficam com o exemplo."""
    return SimpleNamespace(**{**VIGA, **(valores or {})})


def _num(val) -> float | None:
    """Número de uma célula da tela; vazio (None ou NaN) vira None."""
    if val is None:
        return None
    try:
        val = float(val)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(val) else val


def pontuais(v: SimpleNamespace) -> list[ef.Pontual]:
    """Cargas pontuais da tela; linhas incompletas ou com P = 0 ficam de fora."""
    saida = []
    for c in v.pontuais or []:
        x, p = _num(c.get("x")), _num(c.get("p"))
        if x is None or not p:
            continue
        saida.append(ef.Pontual(x, p, c.get("tipo") or ef.G))
    return saida


def distribuidas(v: SimpleNamespace) -> list[ef.Distribuida]:
    """Cargas distribuídas parciais da tela; sem x1, x2 ou com w1 = w2 = 0 ficam de fora (w2
    vazio repete w1: carga uniforme no trecho)."""
    saida = []
    for c in v.distribuidas or []:
        x1, x2, w1, w2 = (_num(c.get(k)) for k in ("x1", "x2", "w1", "w2"))
        w1 = w1 or 0.0
        w2 = w1 if w2 is None else w2
        if x1 is None or x2 is None or (not w1 and not w2):
            continue
        saida.append(ef.Distribuida(x1, x2, w1, w2, c.get("tipo") or ef.G))
    return saida


def area_pp(v: SimpleNamespace) -> float:
    """Área da seção que entra no peso próprio (m²): bw·h e, na seção T com a mesa incluída e
    bf informado, mais (bf − bw)·hf."""
    area = v.bw * v.h
    if mesa_no_pp(v):
        area += max(v.bf - v.bw, 0.0) * min(v.hf, v.h)
    return area / 1e4


def mesa_no_pp(v: SimpleNamespace) -> bool:
    """A mesa da seção T entra no peso próprio (só com bf informado: o bf calculado pela NBR é
    uma largura colaborante, não a da peça)."""
    return v.secao == pm.SECAO_T and bool(v.pp_mesa) and not v.bf_auto


def peso_proprio(v: SimpleNamespace) -> float:
    """Peso próprio da viga (tf/m) somado ao g de cada tramo; 0 com a opção desligada."""
    if not v.peso_proprio:
        return 0.0
    return max(_num(v.gama_pp) or 0.0, 0.0) * area_pp(v)


def tramos(v: SimpleNamespace) -> list[ef.Tramo]:
    """Tramos da tela, com o peso próprio somado ao g; linhas sem vão ficam de fora."""
    pp = peso_proprio(v)
    saida = []
    for t in v.tramos or []:
        vao = _num(t.get("l"))
        if vao:
            saida.append(ef.Tramo(vao, (_num(t.get("g")) or 0.0) + pp, _num(t.get("q")) or 0.0))
    return saida


def apoios(v: SimpleNamespace, n: int | None = None) -> list[tuple[str, float]]:
    """(nome, largura t em cm) de cada nó; sem nome, P1, P2, ... na ordem dos apoios (a ponta
    livre do balanço não conta) e 20 cm. Na viga de Mk informado (um tramo), o primeiro e o
    último da lista."""
    lista = [(str(a.get("nome") or ""), _num(a.get("t")) or 20.0) for a in v.apoios or []]
    if n is None:
        n = len(tramos(v)) if v.origem == "cargas" else 1
    if n == 1 and len(lista) > 2:
        lista = [lista[0], lista[-1]]
    lista = (lista + [("", 20.0)] * (n + 1))[:n + 1]
    livre_e = v.origem == "cargas" and v.ext_e == ef.LIVRE
    saida = []
    for j, (nome, t) in enumerate(lista):
        if not nome:
            nome = "ponta" if livre_e and j == 0 else f"P{j + (0 if livre_e else 1)}"
        saida.append((nome, t))
    return saida


def modelo(v: SimpleNamespace) -> ef.Modelo:
    """Viga contínua da tela: tramos, extremidades, pilares e cargas."""
    ts = tramos(v)
    larg = apoios(v, max(len(ts), 1))
    pil = []
    for lado, j in (("e", 0), ("d", -1)):
        pil.append(ef.Pilar(getattr(v, f"pil_b_{lado}"), larg[j][1],
                            getattr(v, f"pil_ls_{lado}"), getattr(v, f"pil_li_{lado}")))
    return ef.Modelo(ts, (v.ext_e, v.ext_d), pontuais(v), distribuidas(v), tuple(pil),
                     v.bw * v.h ** 3 / 12.0 / 1e8)


def delta_minimo(v: SimpleNamespace) -> float:
    """δ ≥ 0,75 em estruturas de nós fixos e ≥ 0,90 nas de nós móveis (14.6.4.3)."""
    return 0.90 if v.nos_moveis else 0.75


def xd_redistribuicao(delta: float, fck: float) -> float:
    """x/d ≤ (δ − 0,44)/1,25 até C50 e (δ − 0,56)/1,25 de C55 a C90 (14.6.4.3)."""
    return (delta - (0.44 if fck <= 50 else 0.56)) / 1.25


def esforcos(v: SimpleNamespace) -> ef.Esforcos:
    """Reações e diagramas das cargas da viga (tf, m), com a redistribuição e o arredondamento."""
    if v.delta < delta_minimo(v) - 1e-9 or v.delta > 1.0:
        raise fx.ErroEntrada(f"O coeficiente de redistribuição δ deve ficar entre "
                             f"{fmt(delta_minimo(v))} e 1 (14.6.4.3, estrutura de nós "
                             f"{'móveis' if v.nos_moveis else 'fixos'}).")
    m = modelo(v)
    try:
        r = ef.calcular_viga(m, int(v.tramo_mk) - 1, v.secao_mk, v.delta, bool(v.arredondar),
                             bool(v.alternar), [t for _, t in apoios(v, m.n)],
                             getattr(v, "no_mk", None))
    except ef.ErroCargas as erro:
        raise fx.ErroEntrada(str(erro)) from None
    if r.delta < 1.0:
        lim = xd_redistribuicao(r.delta, v.fck)
        if r.secao == ef.VAO:
            r.avisos.append(f"Momentos dos apoios redistribuídos com δ = {fmt(r.delta)}: "
                            f"dimensione as seções dos apoios com x/d ≤ {fmt(lim, 3)} "
                            "(14.6.4.3).")
    return r


def _xd_lim(v: SimpleNamespace) -> float | None:
    """Limite de x/d da seção do engaste com o momento redistribuído; None nos demais casos."""
    if v.origem != "cargas" or v.delta >= 1.0 or v.mk >= 0:
        return None
    r = esforcos(v)
    if r.delta < 1.0 and r.secao == ef.APOIO and r.modelo.redistribuivel(r.no_sec):
        return xd_redistribuicao(r.delta, v.fck)
    return None


def apoios_tramo(v: SimpleNamespace) -> tuple[tuple[str, float], tuple[str, float]]:
    """(nome, largura) dos apoios do tramo calculado: o da seção do Mk, pelas cargas."""
    if v.origem != "cargas":
        a = apoios(v, 1)
        return a[0], a[1]
    n = max(len(tramos(v)), 1)
    k = min(max(int(v.tramo_mk) - 1, 0), n - 1)
    a = apoios(v, n)
    return a[k], a[k + 1]


def com_cargas(v: SimpleNamespace) -> SimpleNamespace:
    """Os dados com Mk e Vk das cargas, quando a viga é calculada pelas cargas; o vão e a
    vinculação passam a ser os do tramo da seção do Mk."""
    if v.origem != "cargas":
        return v
    r = esforcos(v)
    return SimpleNamespace(**{**vars(v), "mk": r.mk, "vk": r.vk, "vao": r.vao,
                              "tramo": r.esquema})


def linhas_secao(r: ef.Esforcos) -> list[tuple[str, str]]:
    """Etapas do Mk e do Vk do tramo escolhido (tela e memorial)."""
    tramo = f"{r.k + 1} de {r.n}" if r.n > 1 else "único"
    linhas = [("Tramo", f"{tramo}, ℓ = {fmt(r.vao)} m"),
              ("Seção do Mk", f"{ef.SECOES[r.secao].lower()}, x = {fmt(r.x_sec)} m")]
    if r.alternar:
        linhas.append(("q nos tramos", ", ".join(str(i + 1) for i in r.carregados) or "nenhum"))
    linhas.append(("Mk = Mg + Mq", f"{fmt(r.mg)} + {fmt(r.mq)} = {fmt(r.mg + r.mq)} tf·m"))
    if r.delta < 1.0:
        linhas += [("Redistribuição (14.6.4.3)", f"δ = {fmt(r.delta)} nos momentos dos apoios"),
                   ("Mk no serviço (elástico)", f"{fmt(r.mg_els + r.mq_els)} tf·m")]
    if r.delta_m:
        linhas.append(("Arredondamento (14.6.3)", f"ΔM = R·t/8 = {fmt(abs(r.reacao_sec))}·"
                                                  f"{fmt(r.t_apoio / 100)}/8 = "
                                                  f"{fmt(r.delta_m, 3)} tf·m"))
    if r.minimo_governa:
        linhas.append(("Mínimo (14.6.7.1)", f"engaste nos apoios internos: "
                                            f"{fmt(r.m_minimo)} tf·m"))
    if r.delta < 1.0 or abs(r.mk - (r.mg + r.mq)) > 1e-9:
        linhas.append(("Mk de cálculo (ELU)", f"{fmt(r.mk)} tf·m"))
    linhas.append(("Vk (maior |V| do tramo)", f"{fmt(r.vk)} tf"))
    return linhas


def linhas_apoios(r: ef.Esforcos, nomes: list[str]) -> list[tuple[str, ...]]:
    """(apoio, x, R de g, R de g + q, R máxima com q alternada, momento) de cada apoio."""
    m = r.modelo
    rg, rt, rmax = r.dg.reacoes, r.reacoes_tot(), r.reacoes_max()
    mmin = r.m_min()
    linhas = []
    for j in range(m.n + 1):
        if not m.apoiado(j):
            continue
        i = r.dg.faixas[min(j, m.n - 1)][0 if j < m.n else 1]
        linhas.append((nomes[j], fmt(m.nos[j]), fmt(rg[j]), fmt(rt[j]),
                       fmt(rmax[j]) if r.alternar else "—", fmt(min(mmin[i], 0.0))))
    return linhas


# ---------------------------------------------------------------- formatação


def fmt(v: float | None, casas: int = 2) -> str:
    """Número no formato brasileiro (vírgula decimal, ponto nos milhares)."""
    if v is None:
        return "—"
    if not math.isfinite(v):
        return "∞"
    if round(v, casas) == 0:
        v = 0.0                                     # sem "−0,00"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def curto(v: float) -> str:
    """Uma casa decimal, sem ",0": 50, 22,5."""
    return fmt(v, 1).removesuffix(",0")


# ---------------------------------------------------------------- verificações iniciais


@dataclass
class Verificacao:
    """Uma condição de dimensão mínima ou de durabilidade conferida antes do cálculo."""
    grupo: str                   # "Dimensões" ou "Durabilidade"
    rotulo: str
    valor: str
    limite: str
    item: str                    # item da NBR 6118
    ok: bool
    nota: str = ""               # o que fazer quando não atende

    def aviso(self) -> str:
        return f"{self.rotulo} ({self.item}): {self.valor}, limite {self.limite}. {self.nota}"


def vaos_verificados(v: SimpleNamespace) -> list[tuple[str, float, str]]:
    """(rótulo, vão ℓ em cm, tipo) de cada tramo: "biapoiado", "continuo" ou "balanco"."""
    if v.origem != "cargas":
        tipo = {"biapoiado": "biapoiado", "balanco": "balanco"}.get(v.tramo, "continuo")
        return [("Vão", v.vao * 100.0, tipo)]
    ts = tramos(v)
    n, saida = len(ts), []
    for k, t in enumerate(ts):
        if (k == 0 and v.ext_e == ef.LIVRE) or (k == n - 1 and v.ext_d == ef.LIVRE):
            tipo = "balanco"
        elif n == 1 and v.ext_e == ef.SIMPLES and v.ext_d == ef.SIMPLES:
            tipo = "biapoiado"
        else:
            tipo = "continuo"
        saida.append((f"Tramo {k + 1}" if n > 1 else "Vão", t.vao * 100.0, tipo))
    return saida


LIM_VIGA_PAREDE = {"biapoiado": 2.0, "continuo": 3.0, "balanco": 1.0}


def verificacoes_iniciais(v: SimpleNamespace) -> list[Verificacao]:
    """Dimensões mínimas (13.2.2), viga-parede (22.4.1), estabilidade lateral (15.10) e
    durabilidade pela classe de agressividade (Tabelas 7.1 e 7.2, 7.4.7.5 e 7.4.7.6). São
    avisos: não mudam o dimensionamento, mas indicam que a viga sai do campo de validade do
    cálculo ou da norma."""
    lista: list[Verificacao] = []
    dim, dur = "Dimensões", "Durabilidade"
    bw = v.bw
    if bw >= pm.BW_MIN - 1e-9:
        lista.append(Verificacao(dim, "Largura mínima", f"bw = {curto(bw)} cm",
                                 f"{curto(pm.BW_MIN)} cm", "13.2.2", True))
    else:
        exc = bw >= pm.BW_MIN_EXCECAO - 1e-9
        lista.append(Verificacao(
            dim, "Largura mínima", f"bw = {curto(bw)} cm", f"{curto(pm.BW_MIN)} cm", "13.2.2",
            False, "Só em casos excepcionais, até 10 cm, com o alojamento das armaduras e a "
            "concretagem garantidos (13.2.2 a e b)." if exc else
            "Abaixo de 10 cm a norma não admite a viga, nem em caso excepcional."))

    tramos_ = vaos_verificados(v)
    for rot, vao, tipo in tramos_:
        lim = LIM_VIGA_PAREDE[tipo]
        rel = vao / v.h if v.h else 0.0
        nome = {"biapoiado": "biapoiada", "continuo": "contínua", "balanco": "balanço"}[tipo]
        nota = ("A viga se comporta como consolo (22.5): o modelo de biela e tirante substitui "
                "a teoria de viga." if tipo == "balanco" else
                "É viga-parede (22.4): as seções não ficam planas e o cálculo por flexão e "
                "cortante deste app não vale; use biela e tirante.")
        lista.append(Verificacao(dim, f"Esbeltez ℓ/h, {rot.lower()} ({nome})",
                                 f"ℓ/h = {fmt(rel)}", f"≥ {curto(lim)}",
                                 "22.5" if tipo == "balanco" else "22.4.1",
                                 rel >= lim - 1e-9, nota))

    # 15.10: b é a largura da zona comprimida
    t = v.secao == pm.SECAO_T
    try:
        vc = com_cargas(v)
    except fx.ErroEntrada:
        vc = v
    if t and vc.mk >= 0:
        b = mesa(vc).bf if v.bf_auto else v.bf
        zona = "bf"
    else:
        b, zona = bw, "bw"
    trava = ("Atende se a laje ligada à face comprimida travar a viga lateralmente (o ℓ0 passa "
             "a ser a distância entre travamentos); senão, aumente a largura ou crie "
             "travamentos.")
    l0 = max(vao for _, vao, _ in tramos_) if tramos_ else 0.0
    lista.append(Verificacao(dim, "Estabilidade lateral, b ≥ ℓ0/50",
                             f"b = {zona} = {curto(b)} cm", f"ℓ0/50 = {fmt(l0 / 50.0, 1)} cm",
                             "15.10", b >= l0 / 50.0 - 1e-9, trava))
    lista.append(Verificacao(dim, "Estabilidade lateral, b ≥ βfl·h",
                             f"b = {zona} = {curto(b)} cm",
                             f"{fmt(pm.BETA_FL, 2)}·{curto(v.h)} = {fmt(pm.BETA_FL * v.h, 1)} cm",
                             "15.10", b >= pm.BETA_FL * v.h - 1e-9, trava))

    caa = v.caa
    fck_min = pm.FCK_MIN_CAA[caa]
    lista.append(Verificacao(dur, f"Classe do concreto, CAA {caa}", f"C{curto(v.fck)}",
                             f"C{curto(fck_min)}", "Tabela 7.1", v.fck >= fck_min - 1e-9,
                             "Aumente o fck ou reveja a classe de agressividade."))
    cnom = pm.CNOM_VIGA_CAA[caa]
    ok_c = v.c >= cnom - 1e-9
    reduzido = not ok_c and v.c >= cnom - pm.DELTA_C_REDUZIDO - 1e-9
    lista.append(Verificacao(
        dur, f"Cobrimento nominal, CAA {caa}", f"c = {curto(v.c)} cm", f"{curto(cnom)} cm",
        "Tabela 7.2", ok_c,
        "Vale só com controle de qualidade rígido e limites de tolerância exigidos no projeto "
        "(Δc = 5 mm, 7.4.7.4)." if reduzido else "Aumente o cobrimento (campo c da Flexão)."))
    phil = float(v.phi)
    cob_l = v.c + v.phit / 10.0
    lista.append(Verificacao(
        dur, "Cobrimento ≥ Ø da barra",
        f"c = {curto(v.c)} cm (estribo); c + Øt = {fmt(cob_l, 1)} cm (longitudinal)",
        f"Øt = {fmt(v.phit / 10.0, 2)} cm; Ø = {fmt(phil / 10.0, 2)} cm", "7.4.7.5",
        v.c >= v.phit / 10.0 - 1e-9 and cob_l >= phil / 10.0 - 1e-9,
        "Aumente o cobrimento."))
    lim_d = 1.2 * v.c * 10.0
    lista.append(Verificacao(dur, "Agregado ≤ 1,2·c", f"dmáx = {curto(v.brita)} mm",
                             f"1,2·{curto(v.c * 10)} = {fmt(lim_d, 1)} mm", "7.4.7.6",
                             v.brita <= lim_d + 1e-9,
                             "Use brita menor ou aumente o cobrimento."))
    return lista


def avisos_iniciais(v: SimpleNamespace) -> list[str]:
    """As verificações iniciais que não atendem, como texto de aviso."""
    try:
        return [x.aviso() for x in verificacoes_iniciais(v) if not x.ok]
    except (fx.ErroEntrada, ZeroDivisionError, KeyError):
        return []


# ---------------------------------------------------------------- flexão


@dataclass
class Calculo:
    sec: fx.Secao
    positivo: bool
    mesa: fx.Mesa | None
    r: fx.ResultadoFlexao | None          # só no modo Dimensionar
    v: fx.ResultadoVerificacao
    arr_t: dt.Arranjo
    arr_c: dt.Arranjo | None
    pele: float | None
    pele_arr: dt.Pele | None = None
    avisos: list[str] = field(default_factory=list)

    @property
    def dl_real(self) -> float:
        return self.arr_t.prof_cg

    @property
    def dlc_real(self) -> float | None:
        return self.arr_c.prof_cg if self.arr_c and self.arr_c.n else None

    @property
    def ok(self) -> bool:
        if self.r is not None:
            return self.r.ok and self.v.md <= self.v.mrd * (1 + 1e-9)
        return self.v.ok


def mesa(v: SimpleNamespace) -> fx.Mesa:
    return fx.largura_colaborante(v.bw, v.vao * 100.0, v.tramo,
                                  ((v.lado_e, v.b_e), (v.lado_d, v.b_d)))


def _camadas(arr: dt.Arranjo, h: float, tracao: bool) -> list[fx.Camada]:
    """Camadas do arranjo com profundidade a partir da fibra comprimida."""
    por_prof: dict[float, int] = {}
    for b in arr.barras:
        por_prof[round(b.prof, 6)] = por_prof.get(round(b.prof, 6), 0) + 1
    a1 = pm.area_barra(arr.phi)
    return [fx.Camada(k * a1, h - p if tracao else p) for p, k in por_prof.items()]


def calcular_flexao(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO,
                    xd_lim: float | None = None) -> Calculo:
    """Flexão da seção de Mk; xd_lim limita x/d (seção redistribuída do detalhamento)."""
    v = com_cargas(v)
    conc, a = fx.concreto(v.fck, crit), fx.aco(pm.ACOS[v.aco], crit)
    xd_lim = min((x for x in (_xd_lim(v), xd_lim) if x is not None), default=None)
    if xd_lim is not None:
        if xd_lim <= 0:
            raise fx.ErroEntrada("δ pequeno demais para o concreto: x/d ficaria ≤ 0.")
        conc = replace(conc, xd_lim=min(conc.xd_lim, xd_lim))
    mk = v.mk * crit.kn_por_tf * 100.0
    positivo = mk >= 0
    t = v.secao == pm.SECAO_T
    m = mesa(v) if t and v.bf_auto else None
    bf, hf = ((m.bf if m else v.bf), v.hf) if t else (None, None)
    sec = fx.secao(v.bw, v.h, bf, hf)

    def arranjo(n: int, phi: float) -> dt.Arranjo:
        return dt.arranjar(n, phi, v.bw, v.c, v.phit, v.brita)

    r = None
    if v.modo == "dimensionar":
        r = fx.dimensionar(bw=v.bw, h=v.h, d_linha=v.dl, d_linha_comp=v.dlc, fck=v.fck,
                           fyk=pm.ACOS[v.aco], mk=mk, bf=bf, hf=hf, crit=crit, xd_lim=xd_lim)
        arr_t = arranjo(dt.barras_para_area(r.as_adotada, v.phi), v.phi)
        arr_c = (arranjo(dt.barras_para_area(r.as_comp, v.phic), v.phic)
                 if r.armadura_dupla else None)
    else:
        arr_t = arranjo(int(v.n), v.phi)
        arr_c = arranjo(int(v.nc), v.phic) if v.nc else None

    camadas = _camadas(arr_t, v.h, True)
    if arr_c:
        camadas += _camadas(arr_c, v.h, False)
    if arr_c and arr_t.prof_cg + arr_c.prof_cg >= v.h:
        raise fx.ErroEntrada("As camadas de As e As′ se sobrepõem: a altura não comporta o "
                             "arranjo.")
    ver = fx.verificar(sec, camadas, conc, a, positivo=positivo, mk=mk, crit=crit)
    c = Calculo(sec, positivo, m, r, ver, arr_t, arr_c, dt.armadura_pele(v.bw, v.h))
    if c.pele is not None:
        c.pele_arr = _pele(c, v)
    for arr, nome in ((arr_t, "As"), (arr_c, "As′")):
        if arr and arr.n and arr.ah < arr.ah_min - 1e-9:
            c.avisos.append(f"Espaçamento livre de {nome} ({fmt(arr.ah)} cm) menor que "
                            f"ah,min = {fmt(arr.ah_min)} cm (18.3.2.2).")
    if r is not None:
        dif = [abs(c.dl_real - v.dl) > TOL_DL]
        if r.armadura_dupla and c.dlc_real is not None:
            dif.append(abs(c.dlc_real - v.dlc) > TOL_DL)
        if any(dif):
            c.avisos.append(f"O detalhamento dá d′ = {fmt(c.dl_real)} cm"
                            + (f" e d′c = {fmt(c.dlc_real)} cm" if r.armadura_dupla else "")
                            + ", diferente do estimado. A verificação abaixo já usa o d real; "
                              "para redimensionar com ele, use o botão.")
    return c


def profundidades(c: Calculo, h: float) -> list[tuple[float, float, float, bool]]:
    """Barras de As e As′ com a profundidade a partir da face superior: (x, prof, Ø,
    tracionada)."""
    barras = []
    for arr, tracao in ((c.arr_t, True), (c.arr_c, False)):
        if not arr or not arr.n:
            continue
        na_base = tracao == c.positivo
        barras += [(b.x, h - b.prof if na_base else b.prof, b.phi, tracao) for b in arr.barras]
    return barras


def porta_estribos(c: Calculo, v: SimpleNamespace) -> list[tuple[float, float, float]]:
    """Os 2 porta-estribos (Ø v.phi_porta) nos cantos da face comprimida, quando não há As′:
    (x, profundidade a partir da face superior, Ø)."""
    if c.arr_c is not None and c.arr_c.n:
        return []
    phi = float(v.phi_porta)
    e = v.c + v.phit / 10.0 + phi / 20.0
    prof = e if c.positivo else v.h - e
    return [(e, prof, phi), (v.bw - e, prof, phi)]


def pele_estribos(v: SimpleNamespace, phi_t: float) -> dt.Pele | None:
    """Pele da seção da cortante (h > 60 cm), entre o porta-estribos e as barras de As, com o
    estribo Ø phi_t; None quando dispensada."""
    area = dt.armadura_pele(v.bw, v.h)
    if area is None:
        return None
    phi_sup, phi_inf = (float(v.phi_porta), float(v.phi)) if v.mk >= 0 else \
        (float(v.phi), float(v.phi_porta))
    borda = v.c + phi_t / 10.0
    return dt.armar_pele(area, v.phip, v.bw, v.c, phi_t, borda + phi_sup / 20.0,
                         v.h - borda - phi_inf / 20.0)


def _pele(c: Calculo, v: SimpleNamespace) -> dt.Pele:
    """Pele entre a camada superior e a inferior mais próximas da meia altura; sem barras numa
    das faces, a referência é a posição dos porta-estribos (c + Øt + Ø/2)."""
    h, phi = v.h, v.phip
    ys = [y for _, y, _, _ in profundidades(c, h)]
    borda = v.c + v.phit / 10.0 + phi / 20.0
    cima = [y for y in ys if y < h / 2]
    baixo = [y for y in ys if y >= h / 2]
    y_sup = max(cima) if cima else borda
    y_inf = min(baixo) if baixo else h - borda
    return dt.armar_pele(c.pele, phi, v.bw, v.c, v.phit, y_sup, y_inf)


# ---------------------------------------------------------------- cortante e torção


@dataclass
class CalculoCortante:
    cort: ct.ResultadoCortante
    tor: tc.ResultadoTorcao | None
    est: tc.Estribos
    flex: Calculo | None                  # None quando a flexão não tem solução
    tsd: float                            # kN·cm, mesmo com a torção desprezada
    d_estimado: bool                      # d = h − d′ (sem o detalhamento da flexão)
    avisos: list[str] = field(default_factory=list)
    # seção T (17.5.1.4.2, D37): (retângulo, fração, TSd,i) e a torção de cada aba da mesa
    reparticao: list[tuple[tc.Retangulo, float, float]] = field(default_factory=list)
    abas: list[tuple[tc.Retangulo, tc.ResultadoTorcao]] = field(default_factory=list)
    # seção T: plano de ligação aba-alma (18.3.7, D41) ou, quando não se aplica, o motivo
    mesa_alma: ct.LigacaoMesaAlma | None = None
    nota_mesa_alma: str | None = None
    # cruzamentos com outras vigas: armadura de suspensão (18.3.6, D42)
    suspensao: list[ct.Suspensao] = field(default_factory=list)
    # barras dobradas (D47) e a cortante que fica para os estribos (a própria cort sem elas)
    dobradas: ct.BarrasDobradas | None = None
    cort_est: ct.ResultadoCortante | None = None

    @property
    def cort_estribos(self) -> ct.ResultadoCortante:
        """Cortante com que os estribos são calculados: sem a parcela das barras dobradas."""
        return self.cort_est if self.cort_est is not None else self.cort

    @property
    def ok(self) -> bool:
        return (self.cort.ok and (self.tor is None or self.tor.ok)
                and all(t.ok for _, t in self.abas)
                and (self.mesa_alma is None or self.mesa_alma.ok))


def _sugestao(cort: ct.ResultadoCortante, est: tc.Estribos) -> str:
    """Menor bitola (até bw/10) que dá espaçamento de pelo menos 10 cm com os mesmos ramos."""
    for phi in pm.BITOLAS_MM:
        if phi <= est.phi or phi > est.phi_max:
            continue
        a1 = pm.area_barra(phi)
        s = min(a1 / est.por_ramo, cort.s_max)
        if s >= 10.0:
            return f" Por exemplo, Ø{curto(phi)} c/{curto(math.floor(s * 2) / 2)}."
    return ""


def _avisos_estribos(v: SimpleNamespace, cort: ct.ResultadoCortante, est: tc.Estribos,
                     tsd: float, crit: pm.Criterios) -> list[str]:
    a = []
    if est.phi > est.phi_max + 1e-9:
        a.append(f"Estribo Ø{curto(est.phi)} maior que bw/10 = {fmt(est.phi_max, 1)} mm "
                 "(18.3.3.2).")
    if est.st > est.st_max + 1e-9:
        a.append(f"Distância entre ramos {fmt(est.st, 1)} cm maior que st,máx = "
                 f"{fmt(est.st_max, 1)} cm (18.3.3.2): aumente o número de ramos.")
    if est.s < 7.0:
        a.append(f"Espaçamento de {fmt(est.s, 1)} cm pequeno para a passagem do vibrador: "
                 "aumente o diâmetro ou os ramos do estribo." + _sugestao(cort, est))
    if tsd and v.t_compat:
        lim = 0.7 * cort.vrd2
        a.append("Torção de compatibilidade desprezada (17.5.1.2): os demais esforços devem "
                 "ter sido calculados sem a rigidez à torção. Onde o trecho sob torção tiver "
                 "comprimento ≤ 2h, respeite a armadura mínima de torção e VSd ≤ 0,7·VRd2 = "
                 f"{fmt(lim / crit.kn_por_tf)} tf"
                 + (" (atendido)." if cort.vsd <= lim else " (NÃO atendido)."))
    return a


def retangulos_t(v: SimpleNamespace) -> list[tc.Retangulo]:
    """Alma bw × h e abas da mesa (largura × hf) da seção T, com as abas da largura
    colaborante (14.6.2.2) ou, com bf informado, iguais dos dois lados."""
    saida = [tc.Retangulo("alma", v.bw, v.h)]
    for nome, b in zip(("aba esquerda", "aba direita"), abas_mesa(v)):
        if b > 1e-6:
            saida.append(tc.Retangulo(nome, b, v.hf))
    return saida


def vk_junto_aos_apoios(v: SimpleNamespace, k: int | None = None):
    """Função d (cm) → Vk (tf) dos estribos do tramo k com as reduções junto aos apoios diretos
    (17.4.1.2.1), ou None quando a viga não é calculada pelas cargas ou a opção está desligada."""
    if v.origem != "cargas" or not v.reduzir_v:
        return None
    r = esforcos(v)
    k = r.k if k is None else k
    larguras = [t / 100.0 for _, t in apoios(v, r.n)]
    return lambda d: ef.cortante_junto_aos_apoios(r, k, d / 100.0, larguras)


def calcular_cortante(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO) -> CalculoCortante:
    """Cortante, torção e estribos; d vem do detalhamento da flexão quando ele é possível."""
    reduzida = getattr(v, "vk_apoio", None) or vk_junto_aos_apoios(v)
    v = com_cargas(v)
    conc = fx.concreto(v.fck, crit)
    fywk = pm.ACOS[v.aco_t]
    flex = None
    try:
        flex = calcular_flexao(v, crit)
        d = flex.v.d
    except (fx.ErroEntrada, dt.ErroDetalhamento):
        d = v.h - v.dl
    theta = 45.0 if v.modelo == ct.MODELO_I else v.theta
    vsd = crit.gama_f * abs(v.vk) * crit.kn_por_tf
    vsd_asw = crit.gama_f * reduzida(d) * crit.kn_por_tf if reduzida else None
    cort = ct.dimensionar(v.bw, d, conc, vsd, v.modelo, theta, v.alpha, fywk, crit, vsd_asw)
    tor = None
    tsd = crit.gama_f * abs(v.tk) * crit.kn_por_tf * 100.0
    repart, abas, avisos_t = [], [], []
    if tsd and not v.t_compat:
        c1 = v.c + v.phit / 10.0 + v.phi / 20.0
        tsd_alma = tsd
        if v.secao == pm.SECAO_T:
            repart, abas, avisos_t = _torcao_nas_abas(v, conc, tsd, cort.theta, fywk, crit)
            if abas:
                tsd_alma = repart[0][2]
            else:
                repart = []
        tor = tc.dimensionar(v.bw, v.h, conc, tsd_alma, cort.theta, c1,
                             None if v.he_auto else v.he, cort, fywk, crit)
    dob, cort_est, avisos_d = _dobradas(v, cort, crit)
    est = tc.estribos(cort_est, tor, v.phit, int(v.ramos), v.c)
    r = CalculoCortante(cort, tor, est, flex, tsd, flex is None, reparticao=repart, abas=abas,
                        dobradas=dob, cort_est=cort_est if dob is not None and dob.uteis else None)
    avisos_m = []
    if v.secao == pm.SECAO_T:
        r.mesa_alma, r.nota_mesa_alma = ligacao_mesa_alma(v, flex, cort, fywk, crit)
        lm = r.mesa_alma
        if lm is not None and not lm.ok:
            avisos_m.append(f"Ligação mesa-alma (18.3.7): τSd = {fmt(10 * lm.tau_sd)} MPa passa "
                            f"de τRd2 = {fmt(10 * lm.tau_rd2)} MPa: as bielas da mesa esmagam. "
                            "Aumente hf ou o fck.")
    r.suspensao, avisos_s = suspensoes(v, est, fywk, crit)
    r.avisos = cort.avisos + (tor.avisos if tor else []) + avisos_t + avisos_m + \
        _avisos_estribos(v, cort_est, est, tsd, crit) + avisos_s + avisos_d
    return r


def _dobradas(v: SimpleNamespace, cort: ct.ResultadoCortante, crit: pm.Criterios
              ) -> tuple[ct.BarrasDobradas | None, ct.ResultadoCortante, list[str]]:
    """Barras dobradas da tela (D47): o resultado, a cortante dos estribos e os avisos."""
    if not getattr(v, "dobradas", False):
        return None, cort, []
    dob = ct.barras_dobradas(cort, float(v.phi_dob), int(v.n_dob), float(v.alpha_dob),
                             v.aco, _num(v.s_dob) or None, crit)
    avisos = []
    if not dob.uteis:
        avisos.append("Barras dobradas: VSd ≤ Vc, a armadura mínima de estribos resiste à "
                      "cortante sozinha; as dobradas são desnecessárias e ficam de fora.")
        return dob, cort, avisos
    if not dob.s_ok:
        avisos.append(f"Barras dobradas: s = {fmt(dob.s, 1)} cm entre planos passa de "
                      f"0,6·d·(1 + cotg α) = {fmt(dob.s_max, 1)} cm (18.3.3.3.2).")
    if dob.limitada:
        avisos.append(f"Barras dobradas: os planos resistiriam a {fmt(100 * dob.vsb / dob.vsw, 0)}"
                      " % de Vsw; só 60 % contam (17.4.1.1.3). Reduza a bitola ou as barras por "
                      "plano, ou aumente s.")
    if cort.usa_minima:
        avisos.append("Barras dobradas: mesmo sem elas os estribos já ficam na armadura mínima, "
                      "que é só de estribos (17.4.1.1.1); as dobradas não os reduzem.")
    return dob, ct.com_dobradas(cort, dob), avisos


@dataclass
class PlanosDobradas:
    """Planos de barras dobradas junto a um apoio do tramo (D47): o primeiro centrado a s/2 da
    face e os seguintes a cada s, até a cortante cair abaixo do que os estribos resistem."""
    lado: int                # +1: apoio à esquerda do tramo (o vão fica à direita); −1: à direita
    apoio: str
    planos: int
    alcance: float           # cm a partir da face: planos·s
    v_face: float            # kN, VSd na face do apoio
    v_fim: float             # kN, maior VSd além da zona dos planos
    v_estribos: float        # kN, o que os estribos (e o concreto) resistem sozinhos
    limite: float            # cm, até onde os planos podem ir (meio do vão livre ou balanço)

    @property
    def ok(self) -> bool:
        return self.v_fim <= self.v_estribos * (1 + 1e-6)


def _perfis_cortante(v: SimpleNamespace, cc: CalculoCortante, crit: pm.Criterios,
                     k: int | None = None) -> list[tuple[int, str, list[float], list[float],
                                                         float]]:
    """|VSd| (kN) a partir da face de cada apoio do tramo: (lado, apoio, distâncias em cm,
    VSd, limite em cm). Pelas cargas, a envoltória do tramo k; com Vk informado, a reta que
    zera no meio do vão livre (no fim do balanço), como na carga uniforme (D47)."""
    if v.origem == "cargas":
        r = esforcos(v)
        m = r.modelo
        k = r.k if k is None else k
        sup = apoios(v, m.n)
        i0, i1 = r.dg.faixas[k]
        xs = r.x[i0:i1 + 1]
        vs = [max(abs(a), abs(b)) * crit.gama_f * crit.kn_por_tf
              for a, b in zip(r.v_max()[i0:i1 + 1], r.v_min()[i0:i1 + 1])]
        f_e = m.nos[k] + (sup[k][1] / 200.0 if m.apoiado(k) else 0.0)
        f_d = m.nos[k + 1] - (sup[k + 1][1] / 200.0 if m.apoiado(k + 1) else 0.0)
        l0 = (f_d - f_e) * 100.0
        saida = []
        if m.apoiado(k):
            lim = l0 if not m.apoiado(k + 1) else l0 / 2.0
            pts = [((x - f_e) * 100.0, q) for x, q in zip(xs, vs) if x >= f_e - 1e-9]
            saida.append((1, sup[k][0], [p[0] for p in pts], [p[1] for p in pts], lim))
        if m.apoiado(k + 1):
            lim = l0 if not m.apoiado(k) else l0 / 2.0
            pts = sorted(((f_d - x) * 100.0, q) for x, q in zip(xs, vs) if x <= f_d + 1e-9)
            saida.append((-1, sup[k + 1][0], [p[0] for p in pts], [p[1] for p in pts], lim))
        return saida
    (n_e, t_e), (n_d, t_d) = apoios_tramo(v)
    balanco = v.tramo == "balanco"
    l0 = am.vao_livre(v.vao * 100.0, t_e, 0.0 if balanco else t_d, v.h, balanco)
    vsd = cc.cort.vsd
    if balanco:
        return [(1, n_e, [0.0, l0], [vsd, 0.0], l0)]
    meio = l0 / 2.0
    return [(1, n_e, [0.0, meio], [vsd, 0.0], meio), (-1, n_d, [0.0, meio], [vsd, 0.0], meio)]


def planos_dobradas(v: SimpleNamespace, cc: CalculoCortante, crit: pm.Criterios = pm.PADRAO,
                    k: int | None = None) -> list[PlanosDobradas]:
    """Planos de barras dobradas de cada apoio do tramo (D47); vazio sem dobradas úteis."""
    dob = cc.dobradas
    if dob is None or not dob.uteis or cc.cort_est is None:
        return []
    v_est = ct.capacidade(cc.cort_est, cc.cort_est.asw)
    saida = []
    for lado, nome, ds, vs, lim in _perfis_cortante(v, cc, crit, k):
        if not ds:
            continue

        def alem(a: float) -> float:
            """Maior VSd de a até o limite."""
            dentro = [q for x, q in zip(ds, vs) if a - 1e-6 <= x <= lim + 1e-6]
            return max([ef._interp(ds, vs, min(a, lim))] + dentro)

        n_max = max(1, math.floor(lim / dob.s + 1e-9))
        n = 0
        while n < n_max and alem(n * dob.s) > v_est * (1 + 1e-6):
            n += 1
        saida.append(PlanosDobradas(lado, nome, n, n * dob.s, vs[0],
                                    alem(n * dob.s) if n * dob.s < lim else 0.0, v_est, lim))
    return saida


def suspensoes(v: SimpleNamespace, est: tc.Estribos, fywk: float,
               crit: pm.Criterios = pm.PADRAO) -> tuple[list[ct.Suspensao], list[str]]:
    """Armadura de suspensão de cada cruzamento da tela (18.3.6, D42); linhas sem F ou sem h
    ficam de fora. Devolve os cruzamentos e os avisos."""
    saida, avisos = [], []
    for i, c in enumerate(getattr(v, "suspensao", None) or []):
        f, h = _num(c.get("f")), _num(c.get("h"))
        if not f or not h:
            continue
        nome = str(c.get("nome") or "").strip() or f"cruzamento {i + 1}"
        papel = c.get("papel") or ct.APOIADA
        try:
            s = ct.suspensao(nome, papel, c.get("nivel") or ct.INFERIORES,
                             abs(f) * crit.kn_por_tf, v.h, h, _num(c.get("b")) or 0.0,
                             bool(c.get("continua")), fywk, crit)
        except fx.ErroEntrada as erro:
            avisos.append(str(erro))
            continue
        avisos += s.avisos
        _, sp, _ = s.regiao(est)
        if sp < ct.S_PRATICO:
            avisos.append(f"Suspensão ({nome}): os estribos da faixa do cruzamento ficam a "
                          f"{fmt(sp, 1)} cm; aumente o diâmetro ou os ramos, ou use estribos "
                          "sobrepostos, para não prejudicar a concretagem.")
        saida.append(s)
    return saida, avisos


def abas_mesa(v: SimpleNamespace) -> tuple[float, float]:
    """Larguras das abas (esquerda, direita) em cm: as da largura colaborante (14.6.2.2) ou, com
    bf informado, (bf − bw)/2 de cada lado."""
    if v.bf_auto:
        m = mesa(v)
        return m.b_esq, m.b_dir
    return ((v.bf - v.bw) / 2.0,) * 2


def ligacao_mesa_alma(v: SimpleNamespace, flex: Calculo | None, cort: ct.ResultadoCortante,
                      fywk: float, crit: pm.Criterios = pm.PADRAO
                      ) -> tuple[ct.LigacaoMesaAlma | None, str | None]:
    """Plano de ligação da aba mais larga com a alma (18.3.7, D41), com a resultante de
    compressão e o braço de alavanca do ELU da flexão. Devolve (resultado, None) ou, quando a
    verificação não se aplica, (None, motivo)."""
    if flex is None:
        return None, ("a flexão não tem solução, e o fluxo de cisalhamento depende da "
                      "resultante de compressão da mesa.")
    if not flex.positivo:
        return None, ("na seção do Mk o momento é negativo: a mesa fica tracionada e as barras "
                      "de As estão na alma, de modo que o plano aba-alma não transmite força. "
                      "Se parte do negativo for posta na laje, fora da alma, verifique o plano "
                      "com a fração As,aba/As no lugar de Fc,aba/Fc.")
    b_aba = max(abas_mesa(v))
    if b_aba <= 1e-6:
        return None, "a mesa não tem abas (bf = bw)."
    ver = flex.v
    fc = sum(c.area * -s for c, s in zip(ver.camadas, ver.sigma) if s < 0)
    y = ver.bloco.y
    fc_aba = ver.conc.sigma_cd * b_aba * min(y, ver.sec.hf)
    return ct.ligacao_mesa_alma(cort.vsd, ver.mrd, fc, fc_aba, b_aba, ver.sec.bf, ver.sec.hf,
                                not ver.bloco.na_alma, ver.conc, fywk, crit), None


def _torcao_nas_abas(v: SimpleNamespace, conc: fx.Concreto, tsd: float, theta: float,
                     fywk: float, crit: pm.Criterios):
    """Repartição da torção da seção T pela rigidez a³·b (17.5.1.4.2) e a verificação de cada
    aba com a sua seção vazada. Se uma aba não comporta a parede equivalente, a torção volta
    toda para a alma (como antes, a favor da segurança)."""
    repart = tc.repartir(retangulos_t(v), tsd)
    c1 = v.c + v.phit / 10.0 + float(v.phi_porta) / 20.0
    abas = []
    for ret, _, t_i in repart[1:]:
        try:
            abas.append((ret, tc.dimensionar(ret.menor, ret.maior, conc, t_i, theta, c1,
                                             None, None, fywk, crit)))
        except fx.ErroEntrada as erro:
            return repart, [], [f"Seção T: a {ret.nome} ({fmt(ret.b, 0)} × {fmt(ret.h, 0)} cm) "
                                f"não comporta a seção vazada ({erro}). O momento torçor foi "
                                "atribuído todo à alma bw × h, a favor da segurança."]
    fr = "; ".join(f"{r.nome} {fmt(100 * f, 1)} %" for r, f, _ in repart)
    avisos = [f"Seção T: o momento torçor foi repartido pela rigidez a³·b dos retângulos "
              f"(17.5.1.4.2): {fr}. A mesa precisa de estribos fechados e barras longitudinais "
              "de torção próprios (tabela das abas)."]
    for ret, t in abas:
        if not t.ok:
            avisos.append(f"Seção T: na {ret.nome}, TSd = {fmt(t.tsd / 100 / crit.kn_por_tf)} "
                          f"tf·m passa de TRd2 = {fmt(t.trd2 / 100 / crit.kn_por_tf)} tf·m: "
                          "aumente hf ou o fck.")
    return repart, abas, avisos


def longitudinal_por_face(r: CalculoCortante) -> list[tuple[str, float | None, float]]:
    """Armadura longitudinal por face, flexão + torção (17.7.3, D14): (face, As da flexão ou
    None, parcela da torção), para as faces tracionada, comprimida e cada lateral."""
    tor, flex = r.tor, r.flex
    horiz, vert = tor.asl_face(True), tor.asl_face(False)
    as_t = as_c = None
    if flex is not None:
        if flex.r is not None:
            as_t, as_c = flex.r.as_adotada, flex.r.as_comp
        else:
            as_t = flex.arr_t.area
            as_c = flex.arr_c.area if flex.arr_c else 0.0
    positivo = flex.positivo if flex is not None else True
    nome_t, nome_c = ("inferior", "superior") if positivo else ("superior", "inferior")
    return [(nome_t, as_t, horiz), (nome_c, as_c, horiz), ("lateral", None, vert)]


# ---------------------------------------------------------------- estados-limites de serviço


@dataclass
class CalculoEls:
    flex: Calculo
    mk: float                             # kN·cm, com sinal
    mg: float
    mq: float
    psi1: float
    psi2: float
    mod: els.Modulo
    fiss: els.Fissuracao
    flecha: els.Flecha | None
    sem_flecha: str | None                # motivo, quando a flecha não se aplica
    cargas: ef.Esforcos | None = None     # com Mk calculado pelas cargas
    vib: els.Vibracao | None = None       # vibrações excessivas (23.3), quando pedido

    @property
    def m_freq(self) -> float:
        return self.mg + self.psi1 * self.mq

    @property
    def m_qp(self) -> float:
        return self.mg + self.psi2 * self.mq

    @property
    def ok(self) -> bool:
        return (self.fiss.ok and (self.flecha is None or self.flecha.ok)
                and (self.vib is None or self.vib.ok))


def armadura_els(c: Calculo, h: float) -> els.Armadura:
    """As no centroide das barras tracionadas e As′ das barras de compressão (D20); d1 da
    camada tracionada mais afastada da LN para o σs da fissuração (D43)."""
    as_c = c.arr_c.area if c.arr_c and c.arr_c.n else 0.0
    dc = c.arr_c.prof_cg if as_c else 0.0
    profs = [b.prof for b in c.arr_t.barras]
    return els.Armadura(c.arr_t.area, h - c.arr_t.prof_cg, as_c, dc, c.arr_t.phi,
                        max(profs), h - min(profs))


def calcular_els(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO) -> CalculoEls:
    """Fissuração (combinação frequente) e flecha (quase permanente) com as barras da flexão.
    Pelas cargas, Mg e Mq saem da seção do Mk e a flecha, da deformada (D25); com Mk informado,
    Mk é dividido pela parcela variável (D19)."""
    cargas = esforcos(v) if v.origem == "cargas" else None
    v = com_cargas(v)
    if cargas is None and not 0.0 <= v.frac_q <= 100.0:
        raise fx.ErroEntrada("A parcela variável da carga deve ficar entre 0 e 100 %.")
    c = calcular_flexao(v, crit)
    conc = fx.concreto(v.fck, crit)
    un = crit.kn_por_tf * 100.0                       # tf·m → kN·cm
    psi1, psi2, _ = els.USOS[v.uso]
    if cargas is None:
        mk = v.mk * un
        mq = mk * v.frac_q / 100.0
        mg = mk - mq
    else:
        mg, mq = cargas.mg_els * un, cargas.mq_els * un   # serviço: elásticos
        mk = mg + mq
    mod = els.modulo(v.fck, v.agregado)
    es = crit.es / 10.0
    arm = armadura_els(c, v.h)
    ae = es / (mod.ecs / 10.0)
    fiss = els.fissuracao(c.sec, c.positivo, arm, mg + psi1 * mq, conc, ae, es,
                          els.ETA1[v.aco], els.CAA[v.caa])
    sem_flecha = els.flecha_aplicavel(v.tramo, c.positivo)
    flecha = None
    if sem_flecha is None:
        beta = None
        if cargas is not None and not cargas.minimo_governa:
            try:
                beta = ef.beta_equivalente(cargas, psi2)[0]
            except ef.ErroCargas as erro:
                raise fx.ErroEntrada(str(erro)) from None
        trechos = None
        if cargas is not None and v.ei_ponderada and not cargas.minimo_governa:
            trechos = _trechos_apoio(v, cargas, conc, mod, ae, psi2, crit)
        flecha = els.flecha(c.sec, c.positivo, arm, mg + psi2 * mq, conc, mod, es, v.tramo,
                            v.vao * 100.0, v.t0, int(v.lim_flecha), beta,
                            float(v.contraflecha or 0.0), trechos)
    vib = None
    if v.vibracao and sem_flecha is None:
        vib = _vibracao(v, cargas, c, arm, mg + psi1 * mq, conc, mod, es, psi1)
    return CalculoEls(c, mk, mg, mq, psi1, psi2, mod, fiss, flecha, sem_flecha, cargas, vib)


def _trechos_apoio(v: SimpleNamespace, cargas: ef.Esforcos, conc: fx.Concreto,
                   mod: els.Modulo, ae: float, psi2: float, crit: pm.Criterios
                   ) -> list[els.TrechoApoio]:
    """Trechos de momento negativo junto aos apoios do tramo para a rigidez ponderada da
    Figura 17.3 (D38): Ma = Mqp no apoio, comprimento até o momento nulo da combinação quase
    permanente e (EI)eq com a armadura negativa dimensionada pela envoltória do apoio."""
    un = crit.kn_por_tf * 100.0
    mqp = cargas.m_comb(psi2)
    xs = cargas.x
    a, b = cargas.faixa
    m_min = cargas.m_min()
    nomes = [nome for nome, _ in apoios(v, cargas.n)]
    ecs = mod.ecs / 10.0
    saida = []
    for idx, passo, no in ((a, 1, cargas.k), (b, -1, cargas.k + 1)):
        if mqp[idx] >= -1e-9 or m_min[idx] >= -1e-9:
            continue
        i = idx
        while a <= i + passo <= b and mqp[i + passo] < 0:
            i += passo
        j = i + passo
        if not a <= j <= b:
            continue
        m1, m2 = mqp[i], mqp[j]
        x0 = xs[i] + (xs[j] - xs[i]) * m1 / (m1 - m2)
        comp = abs(x0 - xs[idx]) * 100.0
        w = SimpleNamespace(**{**vars(v), "origem": "informado", "mk": m_min[idx],
                               "modo": "dimensionar"})
        try:
            cal = calcular_flexao(w, crit)
        except (fx.ErroEntrada, dt.ErroDetalhamento):
            continue
        arm = armadura_els(cal, v.h)
        mr = els.momento_fissuracao(cal.sec, False, conc.fctm)
        e2 = els.estadio2(cal.sec, False, ae, arm.as_t, arm.d, arm.as_c, arm.dc)
        m = abs(mqp[idx]) * un
        ei = els.rigidez_equivalente(ecs, cal.sec.inercia, e2.i, mr, m)
        saida.append(els.TrechoApoio(nomes[no] if no < len(nomes) else f"apoio {no + 1}", m, mr,
                                     e2.i, cal.sec.inercia, ei, comp, cal.arr_t.texto()))
    return saida


def _vibracao(v: SimpleNamespace, cargas: ef.Esforcos | None, c: Calculo, arm: els.Armadura,
              m_freq: float, conc: fx.Concreto, mod: els.Modulo, es: float, psi1: float
              ) -> els.Vibracao:
    """Frequência natural pela deformada da combinação frequente (23.3, D34): a flecha
    imediata dela, com a rigidez equivalente, calibra a rigidez da viga; a forma vem das cargas
    da viga ou, com Mk informado, da carga uniforme no tramo."""
    if v.vibracao not in els.FREQ_CRITICA:
        raise fx.ErroEntrada(f"Caso de vibração desconhecido: {v.vibracao}.")
    beta = None
    if cargas is not None and not cargas.minimo_governa:
        beta = ef.beta_equivalente(cargas, psi1)[0]
    fl = els.flecha(c.sec, c.positivo, arm, m_freq, conc, mod, es, v.tramo, v.vao * 100.0,
                    v.t0, int(v.lim_flecha), beta)
    if cargas is not None:
        m, k = cargas.modelo, cargas.k
    else:
        m, k = ef.modelo_tramo(v.vao, v.tramo, 1.0, 0.0, []), 0
    try:
        f, alternada = ef.frequencia_natural(m, k, psi1, fl.ai / 100.0)
    except ef.ErroCargas as erro:
        raise fx.ErroEntrada(str(erro)) from None
    return els.Vibracao(v.vibracao, els.FREQ_CRITICA[v.vibracao][0], fl, f, alternada)


@dataclass
class ElsTrecho:
    """ELS de uma seção da viga contínua: o vão de cada tramo (fissuração, flecha e vibrações)
    e cada apoio com momento negativo (fissuração na face superior)."""
    rotulo: str                           # "Tramo 2" ou "Apoio P2"
    k: int                                # tramo do cálculo (0 = primeiro)
    secao: str                            # ef.VAO ou ef.APOIO
    no: int | None                        # apoio da seção, na seção do apoio
    vao: float                            # m, vão do tramo do cálculo
    referencia: bool                      # é a seção de referência das outras páginas
    calc: CalculoEls | None = None
    erro: str | None = None

    @property
    def ok(self) -> bool:
        return self.calc is not None and self.calc.ok

    @property
    def armadura(self) -> str:
        return self.calc.flex.arr_t.texto() if self.calc is not None else "—"


def els_tramos(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO) -> list[ElsTrecho]:
    """ELS em todos os tramos e apoios da viga calculada pelas cargas (D40): o vão de cada
    tramo (o apoio, no balanço) e cada apoio com momento negativo, com Mg e Mq elásticos da
    própria seção e as barras dimensionadas para ela, como no detalhamento; na seção de
    referência valem as barras da página Flexão (dimensionadas ou informadas). Com Mk
    informado não há viga inteira a percorrer: devolve lista vazia."""
    if v.origem != "cargas":
        return []
    r0 = esforcos(v)
    m = r0.modelo
    n = m.n
    mx, mn = r0.m_max(), r0.m_min()
    nomes = [nome for nome, _ in apoios(v, n)]
    secoes: list[tuple[str, int, str, int | None]] = []
    raizes = set()
    for k in range(n):
        a, b = r0.dg.faixas[k]
        if m.balanco(k):
            raiz = k + 1 if k == 0 else k
            raizes.add(raiz)
            if min(mn[a:b + 1]) < -1e-9:
                secoes.append((f"Balanço {k + 1}", k, ef.APOIO, None))
        elif max(mx[a:b + 1]) > 1e-9 or ef.momento_engastado(m, k) > 1e-9:
            secoes.append((f"Tramo {k + 1}", k, ef.VAO, None))
    for j in range(n + 1):
        if not m.apoiado(j) or j in raizes:
            continue
        vizinhos = [k for k in (j - 1, j) if 0 <= k < n and not m.balanco(k)]
        if not vizinhos:
            continue
        i_no = [r0.dg.faixas[k][1 if k == j - 1 else 0] for k in vizinhos]
        if min(mn[i] for i in i_no) >= -1e-9:
            continue
        k_ref = min(vizinhos, key=lambda k: m.tramos[k].vao)   # como no detalhamento
        secoes.append((f"Apoio {nomes[j]}", k_ref, ef.APOIO, j))
    secoes.sort(key=lambda s_: s_[3] if s_[3] is not None else s_[1] + 0.5)
    saida = []
    for rotulo, k, secao, no in secoes:
        if secao == ef.VAO:
            ref = r0.secao == ef.VAO and r0.k == k
        else:
            ref = r0.secao == ef.APOIO and (r0.no_sec == no if no is not None else r0.k == k)
        w = v if ref else SimpleNamespace(**{**vars(v), "tramo_mk": k + 1, "secao_mk": secao,
                                              "no_mk": no, "modo": "dimensionar"})
        item = ElsTrecho(rotulo, k, secao, no, m.tramos[k].vao, ref)
        try:
            item.calc = calcular_els(w, crit)
        except (fx.ErroEntrada, dt.ErroDetalhamento) as erro:
            item.erro = str(erro)
        saida.append(item)
    return saida


def els_falhas(trechos: list[ElsTrecho]) -> list[str]:
    """Seções da viga contínua que não atendem ao ELS, com o motivo (fora a de referência)."""
    saida = []
    for t in trechos:
        if t.ok or t.referencia:
            continue
        if t.calc is None:
            saida.append(f"{t.rotulo}: não calculado ({t.erro})")
            continue
        c, motivos = t.calc, []
        if not c.fiss.ok:
            motivos.append(f"wk = {fmt(c.fiss.wk, 2)} mm > {fmt(c.fiss.wk_lim, 1)} mm")
        if c.flecha is not None and not c.flecha.ok:
            motivos.append(f"flecha {fmt(c.flecha.a_verif)} cm > {fmt(c.flecha.lim)} cm")
        if c.vib is not None and not c.vib.ok:
            motivos.append(f"fn = {fmt(c.vib.f, 2)} Hz ≤ {fmt(c.vib.f_min, 2)} Hz")
        saida.append(f"{t.rotulo}: " + "; ".join(motivos))
    return saida


def nota_sem_flecha(c: CalculoEls, trechos: list[ElsTrecho]) -> str | None:
    """Motivo de a seção de referência não ter flecha; com o quadro por tramo, aponta para ele
    em vez de pedir outra seção."""
    if not c.sem_flecha or len(trechos) <= 1:
        return c.sem_flecha
    return (c.sem_flecha.split(":")[0] + ": na seção de referência só a fissuração é "
            "verificada; a flecha de cada tramo está no quadro de todos os tramos e apoios.")


COLUNAS_ELS_TRAMOS = ("Seção", "ℓ (m)", "Armadura", "Mfreq (tf·m)", "wk ≤ wk,lim (mm)",
                      "Flecha ≤ limite (cm)", "fn > 1,2·fcrit (Hz)", "Situação")


def linhas_els_tramos(trechos: list[ElsTrecho], crit: pm.Criterios = pm.PADRAO
                      ) -> list[tuple[str, ...]]:
    """Quadro-resumo do ELS por tramo e por apoio (tela e memorial), nas COLUNAS_ELS_TRAMOS."""
    un = crit.kn_por_tf * 100.0
    linhas = []
    for t in trechos:
        rot = t.rotulo + (" (referência)" if t.referencia else "")
        if t.calc is None:
            linhas.append((rot, fmt(t.vao), "—", "—", "—", "—", "—", "erro: " + (t.erro or "")))
            continue
        c = t.calc
        f, fl = c.fiss, c.flecha
        wk = f"{fmt(f.wk, 2)} {'≤' if f.ok else '>'} {fmt(f.wk_lim, 1)}" if f.fissurada else \
            f"não fissura (≤ {fmt(f.wk_lim, 1)})"
        flecha = (f"{fmt(fl.a_verif)} {'≤' if fl.ok else '>'} {fmt(fl.lim)}" if fl is not None
                  else "—")
        fn = (f"{fmt(c.vib.f, 2)} {'>' if c.vib.ok else '≤'} {fmt(c.vib.f_min, 2)}"
              if c.vib is not None else "—")
        linhas.append((rot, fmt(t.vao), c.flex.arr_t.texto(), fmt(c.m_freq / un), wk, flecha,
                       fn, "atende" if c.ok else "NÃO atende"))
    return linhas


# ---------------------------------------------------------------- detalhamento ao longo do vão


def lista_furos(v: SimpleNamespace) -> list[fu.Furo]:
    """Furos da tela; linhas sem x, z ou dimensão ficam de fora."""
    saida = []
    for f in v.furos or []:
        x, z, d = (_num(f.get(k)) for k in ("x", "z", "diam"))
        if x is None or z is None or not d:
            continue
        saida.append(fu.Furo(x, z, d, _num(f.get("larg")) or 0.0))
    return saida


def verificar_furos(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO) -> list[fu.VerifFuro]:
    """Condições de 13.2.5.1 dos furos (D35). A zona tracionada usa a linha neutra da seção do
    Mk (ELU) e o sinal do momento no furo: pela envoltória, com as cargas; o do Mk, com o Mk
    informado."""
    lista = lista_furos(v)
    if not lista:
        return []
    c = calcular_flexao(com_cargas(v), crit)
    x_ln = c.v.x
    if v.origem == "cargas":
        r = esforcos(v)
        m = r.modelo
        nos, n = m.nos, m.n
        apoiados = [m.apoiado(j) for j in range(n + 1)]
        larguras = [t for _, t in apoios(v, n)]
        emax, emin = r.m_max(), r.m_min()
        escala = max(max(map(abs, emax)), max(map(abs, emin)), 1e-9) * 1e-6

        def sinal(x: float) -> str:
            mx, mn = ef._interp(r.x, emax, x), ef._interp(r.x, emin, x)
            return "+" if mn >= -escala else ("-" if mx <= escala else "±")
    else:
        ext = ef.EXT_ESQUEMA[v.tramo]
        nos = [0.0, float(v.vao)]
        apoiados = [e != ef.LIVRE for e in ext]
        (_, t_e), (_, t_d) = apoios_tramo(v)
        larguras = [t_e, t_d]

        def sinal(x: float) -> str:
            return "+" if v.mk > 0 else "-"

    def zona(f: fu.Furo) -> str:
        s = sinal(f.x)
        if s == "±":
            return fu.ALTERNA
        r_ = f.diam / 2
        dentro = (f.z + r_ <= v.h - x_ln) if s == "+" else (f.z - r_ >= x_ln)
        return fu.TRACIONADA if dentro else fu.COMPRIMIDA

    cob = v.c + v.phit / 10.0 + v.phi / 10.0
    try:
        return fu.verificar(lista, v.h, v.c, nos, apoiados, larguras, zona, cob)
    except fu.ErroFuro as erro:
        raise fx.ErroEntrada(str(erro)) from None


def esforcos_no_furo(v: SimpleNamespace, f: fu.Furo, crit: pm.Criterios = pm.PADRAO
                     ) -> tuple[float, float]:
    """Md (kN·cm, + traciona embaixo) e Vd (kN) de cálculo no trecho do furo: o maior |M| e o
    maior |V| das bordas e do centro (envoltória das cargas, γf); com os esforços informados,
    Mk e Vk da seção de referência (a favor da segurança)."""
    un_m = crit.kn_por_tf * 100.0 * crit.gama_f
    un_v = crit.kn_por_tf * crit.gama_f
    if v.origem != "cargas":
        return float(v.mk) * un_m, abs(float(v.vk)) * un_v
    r = esforcos(v)
    emax, emin, vmax, vmin = r.m_max(), r.m_min(), r.v_max(), r.v_min()
    xs = [f.x - f.lx / 200.0, f.x, f.x + f.lx / 200.0]
    L = r.modelo.nos[-1]
    xs = [min(max(x, 0.0), L) for x in xs]
    mx = max(ef._interp(r.x, emax, x) for x in xs)
    mn = min(ef._interp(r.x, emin, x) for x in xs)
    vv = max(max(abs(ef._interp(r.x, vmax, x)), abs(ef._interp(r.x, vmin, x))) for x in xs)
    md = mx if abs(mx) >= abs(mn) else mn
    return md * un_m, vv * un_v


def dimensionar_furos(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO
                      ) -> list[tuple[fu.VerifFuro, fu.ArmaduraFuro | None]]:
    """13.2.5.1 e, nos furos que não dispensam a verificação, a armadura da região do furo
    pelo modelo de dois banzos (furos.dimensionar, D67)."""
    saida = []
    for f in verificar_furos(v, crit):
        arm = None
        if f.ok_borda and not f.dispensa:
            md, vd = esforcos_no_furo(v, f.furo, crit)
            try:
                arm = fu.dimensionar(f.rotulo, f.furo, float(v.h), float(v.bw), float(v.c),
                                     float(v.fck), float(pm.ACOS[v.aco]), md, vd,
                                     float(v.phit), float(v.phi), f.furo.largura)
            except fu.ErroFuro:
                arm = None
        saida.append((f, arm))
    return saida


def _furos_no_desenho(v: SimpleNamespace, crit: pm.Criterios, a: am.Armacao, x_desenho
                      ) -> None:
    """Põe os furos na elevação do detalhamento: (x no desenho em cm, z, dimensão, rótulo,
    dispensa a verificação); as aberturas retangulares em ``a.aberturas``; e o reforço dos furos
    que não dispensam a verificação (barras junto à abertura, estribos de suspensão de cada
    lado), só com barras horizontais e verticais dentro do gabarito; ``a.reforcos_furos`` guarda
    o reforço de cada furo para o detalhe ampliado da prancha."""
    try:
        lista = dimensionar_furos(v, crit)
    except (fx.ErroEntrada, dt.ErroDetalhamento):
        return
    a.furos = [(x_desenho(f.furo.x), f.furo.z, f.furo.diam, f.rotulo, f.dispensa)
               for f, _ in lista if not f.furo.largura]
    a.aberturas = [(x_desenho(f.furo.x) - f.furo.largura / 2, f.furo.z - f.furo.diam / 2,
                    f.furo.largura, f.furo.diam, f.rotulo) for f, _ in lista if f.furo.largura]
    conc, aco = fx.concreto(v.fck, crit), fx.aco(pm.ACOS[v.aco], crit)
    phit = float(v.phit)
    a.reforcos_furos = []
    for f, arm in lista:
        if arm is None:
            continue
        xc = x_desenho(f.furo.x)
        x0, x1 = xc - arm.a / 2, xc + arm.a / 2
        rf = {"rotulo": f.rotulo, "xc": xc, "z": f.furo.z, "diam": f.furo.diam,
              "largura": f.furo.largura, "a": arm.a, "barras": [], "estribos": [],
              "hs": arm.hs, "hi": arm.hi}
        # só barras horizontais e verticais, sempre dentro do gabarito da viga (pedido de
        # 05/11/2026): barras horizontais junto à abertura, presas entre os cobrimentos
        z_min = v.c + phit / 10.0 + 1.0
        z_max = v.h - v.c - phit / 10.0 - 1.0
        def baixo(phi):            # por dentro do estribo do banzo de baixo, junto à abertura
            return f.furo.z - f.furo.diam / 2 - v.c - phit / 10.0 - phi / 20.0

        def cima(phi):
            return f.furo.z + f.furo.diam / 2 + v.c + phit / 10.0 + phi / 20.0
        for phi, area, lado, desc in (
                (float(v.phi), arm.as_long, "baixo" if arm.tracionado_embaixo else "cima",
                 "junto ao furo (tracionado)"),
                (10.0, 0.0, "cima" if arm.tracionado_embaixo else "baixo",
                 "junto ao furo (construtiva)")):
            z = baixo(phi) if lado == "baixo" else cima(phi)
            z = min(max(z, z_min), z_max)
            n = max(2, math.ceil(area / pm.area_barra(phi) - 1e-9))
            boa = am.boa_aderencia(z, v.h)
            lb = am.lb_basico(phi, am.fbd(conc.fctm, crit.gama_c, els.ETA1[v.aco], boa, phi),
                              aco.fyd)
            xa, xb = max(x0 - lb, v.c), min(x1 + lb, a.comprimento_total - v.c)
            p = am.Posicao(0, am.FURO, n, phi, round(xb - xa, 1), 0.0, 0.0,
                           f"{f.rotulo}: barras {desc}", round(xa, 1))
            p.z = z
            a.posicoes.append(p)
            rf["barras"].append(p)
        # estribos de suspensão (verticais): toda a Vd em cada lado (Asw = Vd/fywd), na faixa
        # junto à borda da abertura
        n_lado = max(2, math.ceil(arm.asw_suspensao / (2 * pm.area_barra(phit)) - 1e-9))
        s = max(round(arm.trecho_suspensao / max(n_lado - 1, 1), 1), 2.0)
        for xa in (max(x0 - arm.trecho_suspensao - 1.0, v.c), x1 + 1.0):
            trecho = min(arm.trecho_suspensao, a.comprimento_total - v.c - xa)
            e = am.Estribo(0, n_lado, phit, 2, s, v.bw - 2.0 * v.c, v.h - 2.0 * v.c,
                           am.gancho_estribo(phit), trecho, round(xa, 1))
            e.suspensao = f.rotulo
            a.estribos.append(e)
            rf["estribos"].append(e)
        # estribos dos banzos (fechados, dentro de cada banzo, ao longo da abertura), pela Asw/s
        # de cada banzo (Modelo I), como no detalhe de furos do TQS
        rf["banzos"] = []
        for nome, hb, z_base, asw in (("sup", arm.hs, f.furo.z + f.furo.diam / 2, arm.asw_sup),
                                      ("inf", arm.hi, 0.0, arm.asw_inf)):
            eh = hb - 2.0 * v.c
            if eh < 4.0:
                a.avisos.append(f"{f.rotulo}: o banzo {'de cima' if nome == 'sup' else 'de baixo'}"
                                f" ({fmt(hb, 1)} cm) não comporta estribo fechado.")
                continue
            d_b = max(hb - v.c - phit / 10.0, 1.0)
            s_max = min(0.6 * d_b, 30.0)
            s_calc = 2 * pm.area_barra(phit) / (asw / 100.0) if asw > 0 else s_max
            trecho = max(arm.a - 4.0, 1.0)
            n = max(3, math.ceil(trecho / min(s_calc, s_max) - 1e-9) + 1)
            e = am.Estribo(0, n, phit, 2, round(trecho / (n - 1), 1), v.bw - 2.0 * v.c, eh,
                           am.gancho_estribo(phit), trecho, round(x0 + 2.0, 1))
            e.suspensao = f.rotulo
            e.banzo = nome
            e.z0 = z_base + v.c                     # face de baixo do estribo do banzo
            a.estribos.append(e)
            rf["banzos"].append(e)
        a.reforcos_furos.append(rf)
    if lista and any(arm for _, arm in lista):
        a.numerar()


def calcular_armacao(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO) -> am.Armacao:
    """Posições das barras, estribos, ancoragens nos apoios e quadro de aço (D26); pelas
    cargas, a viga contínua inteira com as barras cortadas pelo diagrama decalado (D31)."""
    if v.origem == "cargas":
        return armacao_continua(v, crit)
    v = com_cargas(v)
    c = calcular_flexao(v, crit)
    cc = calcular_cortante(v, crit)
    conc, aco = fx.concreto(v.fck, crit), fx.aco(pm.ACOS[v.aco], crit)
    balanco = v.tramo == "balanco"
    (apoio_e, t_e), (apoio_d, t_d) = apoios_tramo(v)
    t_d = 0.0 if balanco else t_d
    if t_e <= v.c or (not balanco and t_d <= v.c):
        raise fx.ErroEntrada("A largura dos apoios deve passar do cobrimento.")
    l0 = am.vao_livre(v.vao * 100.0, t_e, t_d, v.h, balanco)
    if l0 <= 0:
        raise fx.ErroEntrada("O vão efetivo é menor que a soma das penetrações nos apoios: "
                             "aumente o vão ou reduza a largura dos apoios.")
    reto = round(t_e + l0 + t_d - 2.0 * v.c, 2)
    perna_max = v.h - 2.0 * v.c
    eta1 = els.ETA1[v.aco]
    avisos: list[str] = []
    ancoragens: list[am.Ancoragem] = []
    nomes = (apoio_e, "ponta livre" if balanco else apoio_d)

    # tracionadas: ancoragem calculada nos apoios; na ponta do balanço, gancho mínimo
    tr = c.arr_t
    face_t = am.INFERIOR if c.positivo else am.SUPERIOR
    y = tr.prof_cg if c.positivo else v.h - tr.prof_cg
    boa = am.boa_aderencia(y, v.h)
    f_bd = am.fbd(conc.fctm, crit.gama_c, eta1, boa, tr.phi)
    if c.positivo:                                   # 18.3.2.4: Rst = (aℓ/d)·VSd
        cort = cc.cort
        as_calc = cort.a_l / cort.d * cort.vsd / aco.fyd
    else:
        as_calc = c.r.as_adotada if c.r is not None else tr.area
    ganchos = []
    for i, t in enumerate((t_e, t_d)):
        if i == 1 and balanco:
            ganchos.append(am.perna_minima(tr.phi, v.aco))
            continue
        a = am.ancoragem(f"{tr.n} Ø{curto(tr.phi)} ({face_t}) em {nomes[i]}", tr.phi, boa,
                         f_bd, aco.fyd, as_calc, tr.area, t - v.c, perna_max, v.aco)
        ancoragens.append(a)
        ganchos.append(min(a.perna, perna_max))
        if not a.ok:
            avisos.append(f"Ancoragem de {a.rotulo} insuficiente: lb,nec = {fmt(a.lb_nec, 1)} "
                          f"cm com {fmt(a.disponivel, 1)} cm retos no apoio e gancho de até "
                          f"{fmt(perna_max, 0)} cm. Aumente o apoio ou use barras mais finas.")
    tracionada = am.Posicao(0, face_t, tr.n, tr.phi, reto, ganchos[0], ganchos[1],
                            "armadura tracionada")

    # face comprimida: As′ ou porta-estribos, com gancho mínimo
    if c.arr_c is not None and c.arr_c.n:
        n_c, phi_c, desc = c.arr_c.n, c.arr_c.phi, "armadura comprimida (As′)"
    else:
        n_c, phi_c, desc = 2, float(v.phi_porta), "porta-estribos"
    pm_c = am.perna_minima(phi_c, v.aco)
    face_c = am.SUPERIOR if c.positivo else am.INFERIOR
    comprimida = am.Posicao(0, face_c, n_c, phi_c, reto, pm_c, pm_c, desc)

    sup, inf = (comprimida, tracionada) if c.positivo else (tracionada, comprimida)
    sup.n, inf.n = 1, 2
    posicoes = [sup, inf]

    est = cc.est
    trecho = l0 - v.c if balanco else l0
    estribo = _estribo(v, est, trecho, t_e)
    if est.ramos > 2:
        avisos.append(_aviso_ramos(est.ramos))
    if c.pele_arr is not None:
        posicoes.append(am.Posicao(4, am.PELE, 2 * c.pele_arr.n_face, c.pele_arr.phi, reto, 0.0,
                                   0.0, "armadura de pele (as duas faces)"))
    for p in posicoes:
        p.x0 = v.c
    if v.tramo in ("uma_extremidade", "duas_extremidades") and c.positivo:
        avisos.append("A armadura negativa sobre o engaste não entra neste detalhamento: "
                      "calcule a seção do engaste (Mk negativo) e acrescente as barras de "
                      "apoio com o comprimento pelo diagrama decalado.")
    secao = [(x, prof, phi, False) for x, prof, phi, _ in profundidades(c, v.h)]
    if desc == "porta-estribos":
        e = v.c + v.phit / 10.0 + phi_c / 20.0
        prof = e if c.positivo else v.h - e
        secao += [(e, prof, phi_c, False), (v.bw - e, prof, phi_c, False)]
    if c.pele_arr is not None:
        secao += [(b.x, b.prof, b.phi, True) for b in c.pele_arr.barras]
    apoios_ = [am.Apoio(nomes[0], 0.0, t_e)]
    if not balanco:
        apoios_.append(am.Apoio(nomes[1], t_e + l0, t_d))
    a = am.Armacao(str(v.nome or "Viga"), v.bw, v.h, v.c, apoios_, t_e + l0 + t_d, [l0],
                   posicoes, [estribo], ancoragens, avisos,
                   [am.Corte("A", t_e + l0 / 2, secao)], balanco_d=balanco)
    a.dobradas, av_dob = dobradas_no_desenho(v, cc, (t_e, t_e + l0), t_e + l0 + t_d, crit)
    a.avisos += av_dob
    a.numerar()
    a1 = min(t_e / 2.0, 0.3 * v.h)
    a.origens = [(0.0, t_e - a1)]
    _furos_no_desenho(v, crit, a, lambda x: t_e - a1 + x * 100.0)
    return a


def _estribo(v: SimpleNamespace, est: tc.Estribos, trecho: float, x0: float) -> am.Estribo:
    """Estribos fechados distribuídos no trecho (cm), n = ⌈trecho/s⌉ por posição."""
    por_pos = max(1, est.ramos // 2)
    return am.Estribo(0, math.ceil(trecho / est.s - 1e-9) * por_pos, est.phi, est.ramos, est.s,
                      v.bw - 2.0 * v.c, v.h - 2.0 * v.c, am.gancho_estribo(est.phi), trecho,
                      x0)


def _aviso_ramos(ramos: int) -> str:
    return (f"Estribos de {ramos} ramos: o quadro conta {max(1, ramos // 2)} estribos fechados "
            "iguais por posição; ajuste a largura dos internos no desenho final.")


@dataclass
class AncoragemDobradas:
    """Trechos retos das barras dobradas (18.3.3.3.1): ℓb,nec embaixo (boa aderência) e em
    cima (conforme 9.3.1), com As,calc/As,ef = Vsb,útil/Vsb."""
    lb_inf: float            # cm, comprimento básico embaixo
    lb_sup: float            # cm, em cima
    boa_sup: bool
    razao: float             # As,calc/As,ef
    nec_inf: float           # cm, ℓb,nec embaixo
    nec_sup: float           # cm, ℓb,nec em cima
    y_inf: float             # cm, eixo das barras a partir da face inferior
    y_sup: float

    @property
    def projecao(self) -> float:
        """Altura vencida pela dobra (cm), entre os eixos de baixo e de cima."""
        return self.y_sup - self.y_inf


def ancoragem_dobradas(v: SimpleNamespace, dob: ct.BarrasDobradas,
                       crit: pm.Criterios = pm.PADRAO) -> AncoragemDobradas:
    """ℓb,nec = ℓb·As,calc/As,ef ≥ ℓb,mín dos trechos retos das barras dobradas (9.4.2.4,
    9.4.2.5 e 18.3.3.3.1), sem gancho; o eixo das barras junto aos estribos."""
    conc, aco = fx.concreto(v.fck, crit), fx.aco(pm.ACOS[v.aco], crit)
    eta1 = els.ETA1[v.aco]
    e = v.c + v.phit / 10.0 + dob.phi / 20.0
    y_inf, y_sup = e, v.h - e
    p = dob.phi / 10.0
    razao = dob.aproveitamento
    saida = []
    for y in (y_inf, y_sup):
        boa = am.boa_aderencia(y, v.h)
        lb = am.lb_basico(dob.phi, am.fbd(conc.fctm, crit.gama_c, eta1, boa, dob.phi), aco.fyd)
        saida.append((lb, max(lb * razao, 0.3 * lb, 10.0 * p, 10.0), boa))
    (lb_i, nec_i, _), (lb_s, nec_s, boa_s) = saida
    return AncoragemDobradas(lb_i, lb_s, boa_s, razao, nec_i, nec_s, y_inf, y_sup)


def dobradas_no_desenho(v: SimpleNamespace, cc: CalculoCortante, faces: tuple[float, float],
                        total: float, crit: pm.Criterios = pm.PADRAO, k: int | None = None,
                        planos: list[PlanosDobradas] | None = None
                        ) -> tuple[list[am.Dobrada], list[str]]:
    """Os planos de barras dobradas de um tramo no desenho (D47). faces: x (cm) da face do
    apoio esquerdo e do direito do tramo no desenho; total: comprimento da viga. O plano i
    tem o meio do trecho inclinado a (i + 1/2)·s da face; a dobra de cima fica do lado do
    apoio. Na ponta da viga, o trecho reto de cima que não cabe termina em gancho a 90°
    (ℓb,nec com gancho = 0,7·ℓb,nec)."""
    dob = cc.dobradas
    if planos is None:
        planos = planos_dobradas(v, cc, crit, k)
    if dob is None or not planos:
        return [], []
    anc = ancoragem_dobradas(v, dob, crit)
    delta = anc.projecao / math.tan(math.radians(dob.alpha))
    r_inf, r_sup = math.ceil(anc.nec_inf - 1e-6), math.ceil(anc.nec_sup - 1e-6)
    lista, avisos = [], []
    for pl in planos:
        face = faces[0] if pl.lado == 1 else faces[1]
        for i in range(pl.planos):
            xc = face + pl.lado * (i + 0.5) * dob.s
            x_sup, x_inf = xc - pl.lado * delta / 2.0, xc + pl.lado * delta / 2.0
            disp = (x_sup - v.c) if pl.lado == 1 else (total - v.c - x_sup)
            reto_sup, gancho = r_sup, 0.0
            if disp < r_sup - 1e-6:
                # como nas barras longitudinais (D26): a perna a 90° completa o ℓb,nec com
                # gancho (α = 0,7) que o trecho reto até a ponta da viga não alcança
                reto_sup = max(math.floor(disp + 1e-6), 0)
                perna_max = anc.projecao
                nec_g = max(0.7 * anc.nec_sup, 10.0 * dob.phi / 10.0, 10.0)
                gancho = min(max(am.perna_minima(dob.phi, v.aco),
                                 math.ceil(nec_g - reto_sup - 1e-6)), math.floor(perna_max))
                if reto_sup + gancho < nec_g - 1e-6:
                    avisos.append(f"Barras dobradas junto a {pl.apoio}: o plano {i + 1} tem "
                                  f"{fmt(reto_sup, 0)} cm retos até a ponta da viga e gancho de "
                                  f"até {fmt(gancho, 0)} cm, menos que ℓb,nec com gancho = "
                                  f"{fmt(nec_g, 1)} cm (18.3.3.3.1); afaste os planos do apoio "
                                  "ou use barras mais finas.")
            disp_inf = (total - v.c - x_inf) if pl.lado == 1 else (x_inf - v.c)
            reto_inf = min(r_inf, max(math.floor(disp_inf + 1e-6), 0))
            lista.append(am.Dobrada(0, dob.n, dob.phi, round(x_sup, 1), round(x_inf, 1),
                                    anc.y_sup, anc.y_inf, reto_sup, reto_inf, gancho,
                                    pl.apoio))
        if not pl.ok:
            avisos.append(f"Barras dobradas junto a {pl.apoio}: até o meio do vão a cortante "
                          f"passa do que os estribos resistem sozinhos ({fmt(pl.v_fim / crit.kn_por_tf)}"
                          f" > {fmt(pl.v_estribos / crit.kn_por_tf)} tf de cálculo); aumente "
                          "os estribos.")
    return lista, avisos


# ---------------------------------------------------------------- viga contínua inteira


def _secao(v: SimpleNamespace, mk: float, vao: float, esquema: str, crit: pm.Criterios,
           xd: float | None = None, modo: str = "dimensionar") -> Calculo:
    """Flexão de uma seção da viga contínua com o Mk dado (tf·m)."""
    w = SimpleNamespace(**{**vars(v), "origem": "informado", "mk": mk, "vao": vao,
                           "tramo": esquema, "modo": modo})
    return calcular_flexao(w, crit, xd)


def _intervalo(xs: list[float], ms: list[float], centro: int, cond) -> tuple[float, float]:
    """Trecho contínuo em torno do índice centro onde cond(M) vale: (x inicial, x final)."""
    i = j = centro
    while i > 0 and cond(ms[i - 1]):
        i -= 1
    while j < len(xs) - 1 and cond(ms[j + 1]):
        j += 1
    return xs[i], xs[j]


def armacao_continua(v: SimpleNamespace, crit: pm.Criterios = pm.PADRAO) -> am.Armacao:
    """Detalhamento da viga contínua (D31): positivos de cada vão e negativos de cada apoio
    dimensionados pela envoltória, barras cortadas pelo diagrama decalado de aℓ com lb além do
    ponto em que deixam de ser necessárias (18.3.2.3), no mínimo 1/3 (ou 1/4) do positivo até os
    apoios (18.3.2.4), positivos 10Ø além da face dos apoios internos, ganchos calculados nos
    apoios extremos, porta-estribos corridos e estribos de cada tramo pelo seu Vk."""
    r = esforcos(v)
    m = r.modelo
    n = m.n
    conc, aco = fx.concreto(v.fck, crit), fx.aco(pm.ACOS[v.aco], crit)
    eta1 = els.ETA1[v.aco]
    un = crit.kn_por_tf * 100.0 * crit.gama_f          # tf·m característico → kN·cm de cálculo
    sup = apoios(v, n)
    nomes = [nome for nome, _ in sup]
    t = [0.0 if not m.apoiado(j) else float(tt) for j, (_, tt) in enumerate(sup)]
    for j in range(n + 1):
        if m.apoiado(j) and t[j] <= v.c:
            raise fx.ErroEntrada("A largura dos apoios deve passar do cobrimento.")
    a_ = [min(tt / 2.0, 0.3 * v.h) for tt in t]

    # geometria: faces dos apoios e trechos livres, x = 0 na face externa esquerda
    face_e, face_d, g0, l0s = [0.0] * (n + 1), [0.0] * (n + 1), [], []
    x = 0.0
    for j in range(n + 1):
        face_e[j], face_d[j] = x, x + t[j]
        x += t[j]
        if j < n:
            l0 = m.tramos[j].vao * 100.0 - a_[j] - a_[j + 1]
            if l0 <= 0:
                raise fx.ErroEntrada(f"O vão do tramo {j + 1} é menor que a soma das "
                                     "penetrações nos apoios: reduza a largura dos apoios.")
            g0.append(face_d[j] - a_[j])
            l0s.append(l0)
            x += l0
    total = x
    c = v.c

    # envoltórias de cálculo na geometria (kN·cm)
    xs, mx, mn = [], [], []
    emax, emin = r.m_max(), r.m_min()
    for k, (i0, i1) in enumerate(r.dg.faixas):
        for i in range(i0, i1 + 1):
            xs.append(g0[k] + (r.x[i] - m.nos[k]) * 100.0)
            mx.append(emax[i] * un)
            mn.append(emin[i] * un)
    ini = [sum(b - a + 1 for a, b in r.dg.faixas[:k]) for k in range(n)]
    fim = [ini[k] + r.dg.faixas[k][1] - r.dg.faixas[k][0] for k in range(n)]

    posicoes: list[am.Posicao] = []
    estribos: list[am.Estribo] = []
    dobradas: list[am.Dobrada] = []
    ancoragens: list[am.Ancoragem] = []
    avisos: list[str] = []
    comprimentos: list[tuple[str, str, str]] = []
    cortes: list[am.Corte] = []
    phi_p = float(v.phi_porta)

    def fbd_(phi: float, topo: bool) -> tuple[bool, float]:
        y = v.h - c - phi / 20.0 if topo else c + phi / 20.0
        boa = am.boa_aderencia(y, v.h)
        return boa, am.fbd(conc.fctm, crit.gama_c, eta1, boa, phi)

    def barra(face, qtd, phi, xa, xb, ge, gd, desc, mrd_barra=0.0) -> am.Posicao:
        xa, xb = max(xa, c), min(xb, total - c)
        p = am.Posicao(0, face, qtd, phi, round(xb - xa, 1), ge, gd, desc, round(xa, 1))
        p.mrd_barra = mrd_barra          # kN·cm por barra (cobertura do diagrama decalado)
        posicoes.append(p)
        return p

    def ponta(x: float) -> bool:
        return x <= c + 1e-6 or x >= total - c - 1e-6

    # cortante de cada tramo: estribos e aℓ
    cortantes = []
    for k in range(n):
        a0, a1 = ini[k], fim[k]
        vk = max(max(abs(q) for q in r.v_max()[r.dg.faixas[k][0]:r.dg.faixas[k][1] + 1]),
                 max(abs(q) for q in r.v_min()[r.dg.faixas[k][0]:r.dg.faixas[k][1] + 1]))
        mk = max(mx[a0:a1 + 1]) / un
        if m.balanco(k) or mk <= 0:
            mk = min(mn[a0:a1 + 1]) / un
        w = SimpleNamespace(**{**vars(v), "origem": "informado", "vk": vk, "mk": mk,
                               "vao": m.tramos[k].vao, "tramo": m.esquema(k),
                               "modo": "dimensionar", "vk_apoio": vk_junto_aos_apoios(v, k)})
        cc = calcular_cortante(w, crit)
        cortantes.append(cc)
        if m.balanco(k):
            x0 = c if k == 0 else face_d[k]
            trecho = l0s[k] - c
        else:
            x0, trecho = face_d[k], l0s[k]
        estribos.append(_estribo(v, cc.est, trecho, x0))
        if cc.dobradas is not None:
            dobs, av_dob = dobradas_no_desenho(v, cc, (face_d[k], face_e[k + 1]), total, crit,
                                               k)
            dobradas += dobs
            avisos += [f"Tramo {k + 1}: {a}" for a in av_dob]
        if cc.est.ramos > 2 and k == 0:
            avisos.append(_aviso_ramos(cc.est.ramos))
        if not cc.ok:
            avisos.append(f"Tramo {k + 1}: a cortante não passa (Vk = {fmt(vk)} tf); veja a "
                          "página Cortante e torção com este tramo.")

    def al(k: int) -> float:
        return cortantes[k].cort.a_l

    # positivos de cada vão
    for k in range(n):
        a0, a1 = ini[k], fim[k]
        if m.balanco(k):
            xa, xb = (c, face_d[1] + 10 * phi_p / 10) if k == 0 else (face_e[k] - phi_p, total)
            pm_ = am.perna_minima(phi_p, v.aco)
            barra(am.INFERIOR, 2, phi_p, xa, xb, pm_ if k == 0 else 0, 0 if k == 0 else pm_,
                  "porta-estribos do balanço")
            continue
        mpos = max(mx[a0:a1 + 1]) / un
        mpos = max(mpos, momento_engastado_seguro(m, k))
        if mpos <= 1e-9:
            barra(am.INFERIOR, 2, phi_p, face_d[k] - 10 * phi_p / 10,
                  face_e[k + 1] + 10 * phi_p / 10, 0, 0, "porta-estribos (sem positivo)")
            continue
        usar = r.secao == ef.VAO and r.k == k
        cal = _secao(v, mpos, m.tramos[k].vao, m.esquema(k), crit,
                     modo=v.modo if usar else "dimensionar")
        tr = cal.arr_t
        phi = tr.phi
        p = phi / 10.0
        nb = tr.n
        # fração que vai aos apoios (18.3.2.4 a)
        frac = 1 / 3
        for j in (k, k + 1):
            if m.apoiado(j) and abs(min(mn[ini[k] if j == k else fim[k]], 0)) / un > 0.5 * mpos:
                frac = 1 / 4
        n_corr = min(nb, max(2, math.ceil(nb * frac - 1e-9)))
        if r.minimo_governa and r.k == k:
            n_corr = nb
        # pontas das corridas: gancho calculado no apoio extremo, 10Ø além da face no interno
        boa, f_bd = fbd_(phi, False)
        cort = cortantes[k].cort
        as_calc = cort.a_l / cort.d * cort.vsd / aco.fyd
        ganchos, pontas = [], []
        for j, lado in ((k, 0), (k + 1, 1)):
            extremo = j in (0, n)
            if extremo:
                an = am.ancoragem(f"{n_corr} Ø{curto(phi)} (inferior) em {nomes[j]}", phi, boa,
                                  f_bd, aco.fyd, as_calc, n_corr * pm.area_barra(phi),
                                  t[j] - c, v.h - 2 * c, v.aco)
                ancoragens.append(an)
                ganchos.append(min(an.perna, v.h - 2 * c))
                pontas.append(c if lado == 0 else total - c)
                if not an.ok:
                    avisos.append(f"Ancoragem de {an.rotulo} insuficiente: lb,nec = "
                                  f"{fmt(an.lb_nec, 1)} cm. Aumente o apoio ou use barras mais "
                                  "finas.")
            else:
                ganchos.append(0.0)
                pontas.append(face_d[j] - 10 * p if lado == 0 else face_e[j] + 10 * p)
        barra(am.INFERIOR, n_corr, phi, pontas[0], pontas[1], ganchos[0], ganchos[1],
              f"positivo do tramo {k + 1} (até os apoios)", cal.v.mrd / nb)
        if nb > n_corr:
            cap = cal.v.mrd * n_corr / nb
            topo = max(range(a0, a1 + 1), key=mx.__getitem__)
            xa, xb = _intervalo(xs[a0:a1 + 1], mx[a0:a1 + 1], topo - a0, lambda q: q > cap)
            lb = am.lb_basico(phi, f_bd, aco.fyd)
            ext = al(k) + lb
            pa, pb = max(xa - ext, pontas[0]), min(xb + ext, pontas[1])
            barra(am.INFERIOR, nb - n_corr, phi, pa, pb, 0.0, 0.0,
                  f"positivo do tramo {k + 1} (cortado)", cal.v.mrd / nb)
            comprimentos.append((f"{nb - n_corr} Ø{curto(phi)} inferior, tramo {k + 1}",
                                 f"{fmt(pa, 0)} a {fmt(pb, 0)} cm",
                                 f"Md > {fmt(cap, 0)} kN·cm (capacidade das {n_corr} corridas) "
                                 f"de {fmt(xa, 0)} a {fmt(xb, 0)} cm; + aℓ = {fmt(al(k), 1)} + "
                                 f"lb = {fmt(lb, 1)} cm"))
        if cal.arr_c is not None and cal.arr_c.n:
            barra(am.SUPERIOR, cal.arr_c.n, cal.arr_c.phi, face_d[k], face_e[k + 1], 0, 0,
                  f"armadura comprimida (As′) do tramo {k + 1}")
        cortes.append(am.Corte("", xs[topo if nb > n_corr else
                                        max(range(a0, a1 + 1), key=mx.__getitem__)]))
        avisos += [f"Tramo {k + 1}: {a}" for a in cal.avisos if "d′" not in a]

    # negativos de cada apoio
    for j in range(n + 1):
        if not m.apoiado(j):
            continue
        idx = [i for i in ((fim[j - 1],) if j > 0 else ()) + ((ini[j],) if j < n else ())]
        i_no = min(idx, key=mn.__getitem__)
        mneg = mn[i_no] / un
        if mneg >= -1e-9:
            continue
        vizinhos = [k for k in (j - 1, j) if 0 <= k < n]
        k_ref = min(vizinhos, key=lambda k: m.tramos[k].vao) if len(vizinhos) > 1 else \
            vizinhos[0]
        xd = (xd_redistribuicao(r.delta, v.fck)
              if r.delta < 1.0 and m.redistribuivel(j) else None)
        usar = r.secao == ef.APOIO and r.no_sec == j
        cal = _secao(v, mneg, m.tramos[k_ref].vao, m.esquema(k_ref), crit, xd,
                     modo=v.modo if usar else "dimensionar")
        tr = cal.arr_t
        phi, nb = tr.phi, tr.n
        boa, f_bd = fbd_(phi, True)
        lb = am.lb_basico(phi, f_bd, aco.fyd)
        aln = max(al(k) for k in vizinhos)
        grupos = [(nb, 0.0)] if nb <= 2 else [(max(2, math.ceil(nb / 2)), 0.0)]
        if nb > 2:
            n1 = grupos[0][0]
            grupos.append((nb - n1, cal.v.mrd * n1 / nb))
        for qtd, cap in grupos:
            if qtd <= 0:
                continue
            xa, xb = _intervalo(xs, mn, i_no, lambda q, cap=cap: q < -cap - 1e-9)
            ext = aln + lb
            pa, pb = xa - ext, xb + ext
            ganchos = [0.0, 0.0]
            extremo = j in (0, n)
            for lado, xp in ((0, pa), (1, pb)):
                fora = (lado == 0 and j == 0) or (lado == 1 and j == n)
                if extremo and fora:
                    an = am.ancoragem(f"{qtd} Ø{curto(phi)} (superior) em {nomes[j]}", phi,
                                      boa, f_bd, aco.fyd, cal.r.as_adotada if cal.r else
                                      tr.area, tr.area, t[j] - c, v.h - 2 * c, v.aco)
                    if cap == 0.0:
                        ancoragens.append(an)
                        if not an.ok:
                            avisos.append(f"Ancoragem de {an.rotulo} insuficiente: lb,nec = "
                                          f"{fmt(an.lb_nec, 1)} cm.")
                    ganchos[lado] = min(an.perna, v.h - 2 * c)
                    if lado == 0:
                        pa = c
                    else:
                        pb = total - c
                elif ponta(xp) or (lado == 0 and xp < c) or (lado == 1 and xp > total - c):
                    ganchos[lado] = am.perna_minima(phi, v.aco)
            rot = "longo" if cap == 0.0 else "curto"
            barra(am.SUPERIOR, qtd, phi, pa, pb, ganchos[0], ganchos[1],
                  f"negativo de {nomes[j]} ({rot})", cal.v.mrd / nb)
            crit_txt = ("M < 0" if cap == 0.0
                        else f"|Md| > {fmt(cap, 0)} kN·cm (capacidade das barras longas)")
            comprimentos.append((f"{qtd} Ø{curto(phi)} superior, {nomes[j]} ({rot})",
                                 f"{fmt(max(pa, c), 0)} a {fmt(min(pb, total - c), 0)} cm",
                                 f"{crit_txt} de {fmt(xa, 0)} a {fmt(xb, 0)} cm; + aℓ = "
                                 f"{fmt(aln, 1)} + lb = {fmt(lb, 1)} cm"))
        if cal.arr_c is not None and cal.arr_c.n:
            avisos.append(f"{nomes[j]}: o negativo pede armadura dupla (As′ = "
                          f"{fmt(cal.arr_c.area)} cm²); confira se as barras positivas que "
                          "chegam ao apoio cobrem As′.")
        avisos += [f"{nomes[j]}: {a}" for a in cal.avisos if "d′" not in a]
        if any(m.balanco(k) for k in vizinhos):
            k = next(k for k in vizinhos if m.balanco(k))
            cortes.append(am.Corte("", face_e[j] - 20.0 if k < j else face_d[j] + 20.0))
        else:                                      # na face do apoio, onde o negativo é máximo
            cortes.append(am.Corte("", face_d[j] if j == 0 else face_e[j]))

    # porta-estribos em cima só fora dos negativos longos, que fazem o papel deles sobre os
    # apoios, com traspasse lb do porta-estribos em cada ponta (D31)
    pm_p = am.perna_minima(phi_p, v.aco)
    lap = am.lb_basico(phi_p, fbd_(phi_p, True)[1], aco.fyd)
    cobertos = sorted((p.x0, p.x1) for p in posicoes
                      if p.face == am.SUPERIOR and p.descricao.startswith("negativo")
                      and "(longo)" in p.descricao and p.qtd >= 2)
    lacunas, xa = [], c
    for x0, x1 in cobertos:
        if x0 > xa + 1e-6:
            lacunas.append((xa, x0))
        xa = max(xa, x1)
    if xa < total - c - 1e-6:
        lacunas.append((xa, total - c))
    for y0, y1 in lacunas:             # (não reaproveitar g0: é a origem dos tramos, abaixo)
        pa = y0 if y0 <= c + 1e-6 else y0 - lap
        pb = y1 if y1 >= total - c - 1e-6 else y1 + lap
        barra(am.SUPERIOR, 2, phi_p, pa, pb, pm_p if ponta(pa) else 0.0,
              pm_p if ponta(pb) else 0.0,
              "porta-estribos (corridos)" if not cobertos else "porta-estribos")
    if cobertos and lacunas:
        comprimentos.append((f"2 Ø{curto(phi_p)} porta-estribos",
                             "fora dos negativos longos",
                             f"traspasse lb = {fmt(lap, 1)} cm com os negativos"))
    pele = dt.armadura_pele(v.bw, v.h)
    arr = None
    if pele is not None:
        arr = dt.armar_pele(pele, v.phip, v.bw, c, v.phit, c + 2.0, v.h - c - 2.0)
        barra(am.PELE, 2 * arr.n_face, arr.phi, c, total - c, 0.0, 0.0,
              "armadura de pele (as duas faces)")

    posicoes[:] = _juntar_iguais(posicoes)
    cortes.sort(key=lambda q: q.x)
    for i, q in enumerate(cortes):
        q.rotulo = chr(ord("A") + i)
        q.barras = _secao_no_corte(posicoes, q.x, v, arr)
    lista = [am.Apoio(nomes[j], face_e[j], t[j]) for j in range(n + 1) if m.apoiado(j)]
    arm = am.Armacao(str(v.nome or "Viga"), v.bw, v.h, c, lista, total, l0s, posicoes, estribos,
                     ancoragens, avisos, cortes, comprimentos, m.ext[0] == ef.LIVRE,
                     m.ext[1] == ef.LIVRE)
    arm.dobradas = dobradas
    arm.numerar()
    arm.origens = [(m.nos[k], g0[k]) for k in range(n)]
    # diagrama decalado (18.3.2.3.1) e a cobertura pelas barras, para o gráfico do
    # Detalhamento: envoltória de cálculo (kN·cm) na geometria do desenho e aℓ de cada ponto
    al_x = []
    for k in range(n):
        al_x += [al(k)] * (fim[k] - ini[k] + 1)
    arm.diagrama = {"x": xs, "m_max": mx, "m_min": mn, "al": al_x,
                    "al_tramos": [al(k) for k in range(n)]}
    _furos_no_desenho(v, crit, arm,
                      lambda x: g0[m.tramo_de(x)] + (x - m.nos[m.tramo_de(x)]) * 100.0)
    return arm



def _juntar_iguais(posicoes: list[am.Posicao]) -> list[am.Posicao]:
    """Barras da mesma face, bitola e forma no mesmo trecho (os negativos de dois apoios
    próximos, por exemplo) viram uma posição só, com as quantidades somadas."""
    saida: list[am.Posicao] = []
    for p in posicoes:
        chave = (p.face, p.phi, round(p.x0, 1), round(p.reto, 1), p.gancho_e, p.gancho_d)
        igual = next((q for q in saida if (q.face, q.phi, round(q.x0, 1), round(q.reto, 1),
                                           q.gancho_e, q.gancho_d) == chave), None)
        if igual is None or p.face == am.PELE:
            saida.append(p)
        else:
            igual.qtd += p.qtd
            igual.descricao += f" + {p.descricao}"
    return saida


def _secao_no_corte(posicoes: list[am.Posicao], x: float, v: SimpleNamespace,
                    pele: dt.Pele | None) -> list[tuple[float, float, float, bool]]:
    """Barras que o corte em x atravessa, tiradas das posições da elevação: em cada face, as
    mais grossas na primeira camada (nos cantos do estribo) e o que não cabe nas seguintes,
    com os espaçamentos livres mínimos do 18.3.2.2. (x, prof a partir do topo, Ø, pele)."""
    interno = v.c + v.phit / 10.0
    livre = v.bw - 2.0 * interno
    barras: list[tuple[float, float, float, bool]] = []
    for face in (am.SUPERIOR, am.INFERIOR):
        phis = sorted((p.phi for p in posicoes if p.face == face
                       and p.x0 - 1e-6 <= x <= p.x1 + 1e-6 for _ in range(p.qtd)),
                      reverse=True)
        if not phis:
            continue
        ah, av = dt.espacamentos(phis[0], v.brita)
        camadas: list[list[float]] = []
        for phi in phis:
            atual = camadas[-1] if camadas else None
            if atual is not None and sum(atual) / 10.0 + phi / 10.0 + len(atual) * ah \
                    <= livre + 1e-9:
                atual.append(phi)
            else:
                camadas.append([phi])
        if len(camadas) > 1 and len(camadas[-1]) == 1 and len(camadas[-2]) > 2:
            camadas[-1].insert(0, camadas[-2].pop())      # nenhuma camada com uma barra só
        prof = interno
        for i, cam in enumerate(camadas):
            d_max = max(cam) / 10.0
            prof += (d_max / 2.0) if i == 0 else (av + d_max / 2.0)
            # as duas mais grossas nos cantos, as outras entre elas
            ordem = [cam[0], *cam[2:], cam[1]] if len(cam) > 1 else cam
            folga = (livre - sum(ordem) / 10.0) / (len(ordem) - 1) if len(ordem) > 1 else 0.0
            xb = interno
            for phi in ordem:
                y = prof if face == am.SUPERIOR else v.h - prof
                barras.append((xb + phi / 20.0, y, phi, False))
                xb += phi / 10.0 + folga
            prof += d_max / 2.0
    if pele is not None and any(p.face == am.PELE and p.x0 - 1e-6 <= x <= p.x1 + 1e-6
                                for p in posicoes):
        barras += [(b.x, b.prof, b.phi, True) for b in pele.barras]
    return barras

def momento_engastado_seguro(m: ef.Modelo, k: int) -> float:
    """Positivo mínimo do tramo pela 14.6.7.1 a (0 se não se aplica)."""
    try:
        return ef.momento_engastado(m, k)
    except ef.ErroCargas:
        return 0.0
