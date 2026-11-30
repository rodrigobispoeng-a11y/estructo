"""PS.5f: a memória de cálculo da piscina (`estructo.memoria`) para o memorial do edifício. Sem Qt.

Feita do cálculo (`processamento.CalculoPiscina`) e da armação (`armacao.ArmacaoPiscina`) no detalhamento e gravada
no documento da piscina (`aplicacao["memoria"]`), como a sapata grava os dados dela: o memorial a lê do documento sem
refazer a análise em cascas. As verificações entram com os números do cálculo, solicitante e resistente na mesma
unidade, com o item da norma:

- tensão no solo (σmáx característica ≤ σadm, NBR 6122:2022, 6.2) e ausência de tração na base (mola bilateral);
- flutuação (FS do peso sobre a subpressão ≥ FS mínimo dos critérios);
- flexão por face (As,nec = máx(As,ELU; As,mín; As,retração) ≤ As,ef da barra adotada; NBR 6118:2023, 17.3.5.2.1 e
  17.3.5.2.2);
- abertura de fissuras por face (wk ≤ limite pela altura d'água, EN 1992-3, tab. 7.105);
- cortante sem armadura transversal por superfície (VSd ≤ VRd1, NBR 6118:2023, 19.4.1).

A armadura adotada vem das posições do detalhamento, com a massa nominal da NBR 7480 (`ferros.massa_linear`).
"""
from __future__ import annotations

import math

from estructo import memoria as me
from estructo.desenho.ferros import massa_linear, texto_bitola
from estructo.piscinas import armacao as ar


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _sit(ok: bool) -> str:
    return me.ATENDE if ok else me.NAO_ATENDE


def memoria(calc, arm: ar.ArmacaoPiscina | None = None, elemento_id: str = "", pavimento_id: str = "") -> me.Memoria:
    """A memória da piscina `calc` (`processamento.CalculoPiscina`)."""
    import numpy as np
    arm = arm or ar.armar(calc)
    e, s, f, d = calc.entrada, calc.entrada.solo, calc.flutuacao, calc.dimensionamento
    m = me.Memoria(elemento_id or calc.nome, f"Piscina {calc.nome}", "Piscinas", pavimento_id)
    if e.elevada:
        _secoes_elevada(m, calc, arm)
    else:
        m.secoes.append(me.Secao("Objeto e escopo", [me.Paragrafo(
            f"Piscina {calc.nome} de concreto armado: paredes e laje de fundo analisadas em cascas sobre apoio elástico "
            "(Winkler), com a piscina vazia (empuxo do solo e lençol) e cheia (água interna), dimensionadas à flexo-tração "
            "e à cortante e verificadas à abertura de fissuras para a estanqueidade.")]))
        m.secoes.append(me.Secao("Dados de entrada", [me.ChaveValor([
            ("Concreto", f"fck = {_br(e.fck, 0)} MPa; γ = {_br(e.gama_concreto, 0)} kN/m³"),
            ("Aço", arm.aco),
            ("Cobrimentos (água / solo)", f"{_br(arm.cobrimento * 100, 1)} / {_br(arm.cobrimento_solo * 100, 1)} cm"),
            ("Nível d'água interno", f"{_br(e.nivel_agua)} m"),
            ("Solo", (f"γ = {_br(s.gama, 1)} kN/m³; γsat = {_br(s.gama_sat, 1)} kN/m³; φ' = {_br(math.degrees(s.phi), 1)}°; "
                     f"K0 = {_br(s.k0, 3)} (Jaky)")),
            ("Sobrecarga no terreno", f"{_br(s.sobrecarga, 1)} kPa"),
            ("Lençol freático", "ausente" if s.nivel_agua is None else f"cota {_br(s.nivel_agua)} m"),
            ("Coeficiente de reação vertical kv", f"{_br(s.kv, 0)} kN/m³"),
            ("Tensão admissível do solo", f"{_br(calc.tensao_admissivel, 1)} kPa"),
        ])]))
        m.secoes.append(me.Secao("Modelo e combinações", [
            me.Paragrafo(f"Cascas MITC4 com malha de {_br(100 * e.malha, 0)} cm ({len(calc.resultado.malha.cascas)} "
                         "cascas); empuxo em repouso nas faces com solo; água interna até o extravasor; subpressão do "
                         "lençol na face inferior; enchimentos e escadas como carga no fundo, sem rigidez."),
            me.Tabela(["Combinação", "Tipo", "Fatores"],
                      [[c.nome, c.tipo, "; ".join(f"{k} {_br(v)}" for k, v in c.fatores.items())]
                       for c in calc.resultado.combinacoes])]))
        smax, cmax, smin, cmin = calc.pico_solo()
        blocos = [
            me.Verificacao("Tensão máxima no solo", smax, calc.tensao_admissivel, "kPa",
                           "NBR 6122:2022, 6.2 (ações características)", _sit(smax <= calc.tensao_admissivel + 1e-9),
                           combinacao=cmax),
            me.Verificacao("Base sem tração no solo (σmín ≥ 0)", None, None, "kPa", "Apoio elástico só à compressão",
                           _sit(smin >= -1e-6), combinacao=cmin, observacao=f"σmín = {_br(smin, 1)} kPa"),
        ]
        if np.isfinite(f.fs):
            blocos.append(me.Verificacao("Flutuação (FS mínimo / FS)", f.fs_minimo, f.fs, "", "Equilíbrio à subpressão",
                                         _sit(f.atende), observacao=f"peso {_br(f.peso_estrutura, 1)} kN + solo sobre "
                                         f"as abas {_br(f.peso_solo_abas, 1)} kN; subpressão {_br(f.subpressao, 1)} kN"))
        else:
            blocos.append(me.Verificacao("Flutuação", None, None, "", "Equilíbrio à subpressão", me.ATENDE,
                                         observacao="sem lençol: não há subpressão"))
        m.secoes.append(me.Secao("Verificações globais", blocos))
    flexao, fissuras = [], []
    for a in d.armaduras:
        nome = f"{a.superficie} {a.direcao} {a.rotulo}"
        if a.barra is None:
            flexao.append(me.Verificacao(f"Flexão {nome}", a.as_nec, None, "cm²/m", "NBR 6118:2023, 17.3.5.2",
                                         me.NAO_ATENDE, observacao="nenhuma barra atende: " + "; ".join(a.avisos)))
        else:
            flexao.append(me.Verificacao(
                f"Flexão {nome} ({a.barra})", a.as_nec, a.barra.area, "cm²/m",
                "NBR 6118:2023, 17.3.5.2.1 e 17.3.5.2.2", _sit(a.as_nec <= a.barra.area + 1e-9),
                combinacao=(a.pico_elu or {}).get("combinacao", ""),
                observacao=f"As,ELU {_br(a.as_elu)}; As,mín {_br(a.as_min)}; As,retração {_br(a.as_retracao)}"))
        fissuras.append(me.Verificacao(f"Abertura de fissuras {nome}", a.wk, a.wk_limite, "mm",
                                       "EN 1992-3, tab. 7.105 (estanqueidade pela altura d'água)",
                                       _sit(a.wk <= a.wk_limite + 1e-9),
                                       combinacao=(a.pico_els or {}).get("combinacao", "")))
    m.secoes.append(me.Secao("Flexão por face", flexao))
    m.secoes.append(me.Secao("Abertura de fissuras", fissuras))
    m.secoes.append(me.Secao("Cortante sem armadura transversal", [
        me.Verificacao(f"Cortante {v.superficie} {v.direcao}", v.vsd, v.vrd1, "kN/m", "NBR 6118:2023, 19.4.1",
                       _sit(v.atende), combinacao=(v.pico or {}).get("combinacao", ""))
        for v in d.cortantes]))
    linhas, total = [], 0.0
    for p in arm.posicoes:
        comp = p.quantidade * p.comprimento / 100.0
        massa = comp * massa_linear(p.diametro)
        total += massa
        onde = "fundo" if p.parte == "fundo" else "paredes"
        linhas.append([p.nome, onde, texto_bitola(p.diametro), str(p.quantidade), str(p.comprimento), _br(comp),
                       _br(massa)])
    m.secoes.append(me.Secao("Armadura adotada", [me.Tabela(
        ["Posição", "Onde", "ø (mm)", "Quant.", "Compr. unit. (cm)", "Compr. total (m)", "Massa (kg)"], linhas,
        ["Total", "", "", "", "", "", _br(total)])]))
    if calc.avisos or arm.avisos:
        m.secoes.append(me.Secao("Avisos", [me.Aviso(me.limpar(x)) for x in [*calc.avisos, *arm.avisos]]))
    m.hipoteses += [
        "Paredes ligadas à superfície média da laje de fundo.",
        "Tensões no solo com mola bilateral; tração na base indica descolamento e pede revisão da hipótese.",
        "Enchimentos e escadas como carga no fundo, sem rigidez.",
        "Abertura de fissuras com o limite pela razão altura d'água/espessura (EN 1992-3).",
        ("Forma das barras e ancoragens conservadoras: fundo em U até a outra malha; verticais com perna ℓb na laje "
        "e gancho no topo; horizontais com pontas ℓb no canto."),
    ]
    if e.elevada:
        m.hipoteses[0:0] = [("Piscina elevada (D-834): fundo apoiado (articulado) nos eixos das vigas e nos pilares, "
                             "sem solo; as reações vão ao edifício como cargas.")]
    return m


def _secoes_elevada(m, calc, arm) -> None:
    """Piscina elevada (D-834): os dados sem solo, o modelo sobre vigas e pilares e as reações nos apoios."""
    e = calc.entrada
    m.secoes.append(me.Secao("Objeto e escopo", [me.Paragrafo(
        f"Piscina elevada {calc.nome} de concreto armado: paredes e laje de fundo em cascas apoiadas nas vigas e nos "
        "pilares do pavimento, com a piscina vazia (peso próprio) e cheia (água interna), dimensionadas à flexo-tração "
        "e à cortante e verificadas à abertura de fissuras para a estanqueidade; as reações vão ao edifício.")]))
    m.secoes.append(me.Secao("Dados de entrada", [me.ChaveValor([
        ("Concreto", f"fck = {_br(e.fck, 0)} MPa; γ = {_br(e.gama_concreto, 0)} kN/m³"),
        ("Aço", arm.aco),
        ("Cobrimentos (água / face externa)", f"{_br(arm.cobrimento * 100, 1)} / {_br(arm.cobrimento_solo * 100, 1)} cm"),
        ("Nível d'água interno", f"{_br(e.nivel_agua)} m"),
        ("Apoios", ", ".join(a.nome for a in e.apoios)),
    ])]))
    m.secoes.append(me.Secao("Modelo e combinações", [
        me.Paragrafo(f"Cascas MITC4 com malha de {_br(100 * e.malha, 0)} cm ({len(calc.resultado.malha.cascas)} "
                     "cascas); o fundo articulado nos eixos das vigas e nos centros dos pilares (deslocamentos "
                     "impedidos, rotações livres); água interna até o extravasor."),
        me.Tabela(["Combinação", "Tipo", "Fatores"],
                  [[c.nome, c.tipo, "; ".join(f"{k} {_br(v)}" for k, v in c.fatores.items())]
                   for c in calc.resultado.combinacoes])]))
    linhas = []
    for nome in ("Vazia", "Cheia"):
        r = calc.resultado.reacoes_por_apoio(calc.combinacao(nome))
        for apoio, v in r.items():
            linhas.append([nome, apoio, _br(v, 1)])
    m.secoes.append(me.Secao("Reações nos apoios (características)", [me.Tabela(
        ["Combinação", "Apoio", "Reação (kN)"], linhas)]))
