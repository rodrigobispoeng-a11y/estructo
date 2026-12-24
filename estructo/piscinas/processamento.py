"""PS.4: o cálculo da piscina lançada no modelo, do jeito que a tela e a memória mostram. Sem Qt.

`calcular(projeto, edificio, pavimento, piscina)` junta o tradutor (`piscinas.modelo`), a análise (`analise`), o
dimensionamento (`dimensionamento`) e a flutuação com os critérios da Central, e dá:

- o mapa das tensões no solo na base (grelha sobre laje elástica, pedido do Eng. Rodrigo em 28/11/2026): σ = kv·w no
  centro de cada casca das lajes apoiadas, por combinação, com o polígono da casca em planta;
- a conferência da tensão máxima com a σadm nas combinações características (NBR 6122:2022, 6.2: a tensão
  admissível compara com as ações características) e a tração no solo (mola bilateral, D-816);
- as verificações em linhas (item, valor, limite, situação) para a faixa de veredito da tela.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp
from estructo.piscinas import modelo as pm


@dataclass
class Verificacao:
    item: str
    valor: str
    limite: str
    atende: bool
    dica: str = ""


@dataclass
class CalculoPiscina:
    nome: str
    entrada: an.EntradaPiscina
    resultado: an.ResultadoPiscina
    dimensionamento: dp.DimensionamentoPiscina
    flutuacao: an.Flutuacao
    tensao_admissivel: float                  # kPa
    avisos: list[str] = field(default_factory=list)
    criterios: dp.CriteriosDimensionamento | None = None   # PS.5: cobrimentos e aço do detalhamento
    cortes: list = field(default_factory=list)   # (nome, eixo, plano) dos cortes escolhidos em planta (28/11 17h17)

    # --- tensões no solo ---------------------------------------------------------------------------------------------
    def elementos_da_base(self) -> list[int]:
        m = self.resultado.malha
        if self.entrada.elevada:                      # sem solo embaixo (D-834)
            return []
        apoiadas = {k for k, lj in enumerate(self.entrada.lajes) if lj.apoiada_no_solo}
        return [k for k in range(len(m.cascas)) if m.superficies[m.superficie[k]].tipo == "laje"
                and m.superficie[k] in apoiadas]

    def poligono(self, k: int) -> tuple[tuple[float, float], ...]:
        m = self.resultado.malha
        return tuple((m.nos[i][0], m.nos[i][1]) for i in m.cascas[k])

    def area(self, k: int) -> float:
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = self.poligono(k)
        return 0.5 * abs((x2 - x0) * (y3 - y1) - (y2 - y0) * (x3 - x1))

    def combinacao(self, nome: str, tipo: str = "ELS-CAR") -> an.Combinacao:
        return next(c for c in self.resultado.combinacoes if c.nome == nome and c.tipo == tipo)

    def mapa_solo(self, comb: an.Combinacao) -> list[tuple[tuple, float]]:
        """(polígono em planta, σ em kPa, compressão > 0) de cada casca da base na combinação."""
        so = self.resultado.combinar(comb).solo
        return [(self.poligono(k), float(so[k])) for k in self.elementos_da_base()]

    def pico_solo(self, tipo: str = "ELS-CAR") -> tuple[float, str, float, str]:
        """(σ máxima, combinação, σ mínima, combinação) nas combinações do tipo."""
        smax, cmax, smin, cmin = -np.inf, "", np.inf, ""
        base = self.elementos_da_base()
        for c in self.resultado.combinacoes:
            if c.tipo != tipo:
                continue
            so = self.resultado.combinar(c).solo[base]
            if so.max() > smax:
                smax, cmax = float(so.max()), c.nome
            if so.min() < smin:
                smin, cmin = float(so.min()), c.nome
        return smax, cmax, smin, cmin

    # --- esforços por superfície (PS.4b) -----------------------------------------------------------------------------
    def mapa_esforcos(self, superficie: int, comb: an.Combinacao, grandeza: str) -> list[tuple[tuple, float]]:
        """(polígono no plano da superfície, valor) de cada casca: u ao longo de a, v ao longo de b, a partir do canto
        de menor (u, v). Grandezas de `analise.GRANDEZAS`: m em kN·m/m (> 0 traciona a face «+», `Superficie.
        face_mais`), n em kN/m (> 0 tração), q em kN/m."""
        m = self.resultado.malha
        sup = m.superficies[superficie]
        j = an.GRANDEZAS.index(grandeza)
        el = self.resultado.combinar(comb).elementos
        a, b = np.array(sup.direcao_a), np.array(sup.direcao_b)
        nos = np.array(m.nos)
        ks = [k for k in range(len(m.cascas)) if m.superficie[k] == superficie]
        uv = {i: (float(nos[i] @ a), float(nos[i] @ b)) for k in ks for i in m.cascas[k]}
        u0, v0 = min(x for x, _y in uv.values()), min(y for _x, y in uv.values())
        return [(tuple((uv[i][0] - u0, uv[i][1] - v0) for i in m.cascas[k]), float(el[k, j])) for k in ks]

    # --- veredito ----------------------------------------------------------------------------------------------------
    def verificacoes(self) -> list[Verificacao]:
        n = lambda v, c=1: f"{v:.{c}f}".replace(".", ",")
        smax, cmax, smin, cmin = self.pico_solo() if self.elementos_da_base() else (0.0, "", 0.0, "")
        f = self.flutuacao
        d = self.dimensionamento
        sem_barra = [a for a in d.armaduras if a.barra is None]
        wk = max(d.armaduras, key=lambda a: a.wk / a.wk_limite if a.wk_limite else 0.0)
        pior_v = max(d.cortantes, key=lambda c: c.vsd / c.vrd1 if c.vrd1 > 0 else np.inf)
        if self.entrada.elevada:
            # piscina elevada (D-834): sem solo nem flutuação; as reações características da piscina cheia vão ao
            # edifício como cargas nas vigas e nos pilares
            r = self.resultado.reacoes_por_apoio(self.combinacao("Cheia"))
            total = sum(r.values())
            maior = max(r, key=r.get)
            soma = self.resultado.combinar(self.combinacao("Cheia")).resultante[2]
            topo = [Verificacao("Reações nos apoios (cheia, característica)",
                                f"{n(total)} kN; maior {maior} {n(r[maior])} kN", f"carga {n(-soma)} kN",
                                abs(total + soma) <= 1e-3 * max(1.0, abs(soma)),
                                "Equilíbrio: a soma das reações dos apoios é a carga total (D-834)")]
        else:
            topo = [
                Verificacao("Tensão no solo (máxima, característica)", f"{n(smax)} kPa ({cmax})",
                            f"σadm = {n(self.tensao_admissivel)} kPa", smax <= self.tensao_admissivel + 1e-9,
                            "NBR 6122:2022, 6.2: tensão admissível com as ações características"),
                Verificacao("Tensão mínima no solo (sem tração)", f"{n(smin)} kPa ({cmin})", "σ ≥ 0", smin >= -1e-6,
                            "Mola bilateral (D-816): tração indica descolamento da base; rever a hipótese"),
                Verificacao("Flutuação (vazia, NA máximo)",
                            "sem lençol" if not np.isfinite(f.fs) else f"FS = {n(f.fs, 2)}",
                            f"≥ {n(f.fs_minimo, 2)}", f.atende,
                            "Peso da estrutura e do solo sobre as abas / subpressão"),
            ]
        # RS.1: as barras escolhidas pelo usuário que não bastam e as paredes no próprio plano
        curtas = [a for a in d.armaduras if a.barra is not None and not a.atende]
        extra = [Verificacao("Barras adotadas", f"{len(curtas)} abaixo do necessário", "As e wk atendidos", False,
                             "\n".join(f"{a.superficie} {a.direcao} {a.rotulo}: {a.barra}" for a in curtas))] if curtas else []
        if d.vigas_parede:
            pior = max(d.vigas_parede, key=lambda q: (not q.atende, max(q.as_base, q.as_topo, q.as_min)))
            extra.append(Verificacao("Viga-parede (pior parede)",
                                     f"As = {n(max(pior.as_base, pior.as_topo, pior.as_min), 2)} cm² ({pior.superficie})",
                                     f"{pior.texto(max(pior.camadas_base, pior.camadas_topo))} = "
                                     f"{n(max(pior.camadas_base, pior.camadas_topo) * pior.area_da_camada, 2)} cm²",
                                     all(q.atende for q in d.vigas_parede), "NBR 6118:2023, 22.4 (D-2685)"))
        return topo + extra + [
            Verificacao("Armadura de flexão", f"{len(d.armaduras) - len(sem_barra)} de {len(d.armaduras)} faces",
                        "todas com barra", not sem_barra, "\n".join(x for a in sem_barra for x in a.avisos)),
            Verificacao("Abertura de fissuras (pior face)", f"{n(wk.wk, 3)} mm ({wk.superficie}, {wk.rotulo})",
                        f"{n(wk.wk_limite, 3)} mm", wk.wk <= wk.wk_limite + 1e-9,
                        "Limite dos critérios (D-2684)" if self.entrada.reservatorio else "D-817 (EN 1992-3, tab. 7.105)"),
            Verificacao("Cortante sem armadura (pior superfície)",
                        f"{n(pior_v.vsd)} kN/m ({pior_v.superficie} {pior_v.direcao})", f"VRd1 = {n(pior_v.vrd1)} kN/m",
                        pior_v.atende, "NBR 6118:2023, 19.4.1"),
        ]

    @property
    def atende(self) -> bool:
        return all(v.atende for v in self.verificacoes())


def calcular(projeto, edificio, pavimento, piscina) -> CalculoPiscina:
    """Calcula a piscina do modelo com os critérios da Central. `analise.PiscinaInvalida` com o motivo."""
    ent = pm.entrada_da_piscina(edificio, pavimento, piscina, projeto=projeto)
    r = an.analisar(ent)
    crit = pm.criterios_de_dimensionamento(projeto, edificio, piscina)
    adotadas = {k: dp.Barra(float(v[0]), float(v[1])) for k, v in (getattr(piscina, "barras_adotadas", None) or {}).items()}
    d = dp.dimensionar(r, crit, adotadas)
    if ent.reservatorio and ent.elevada and all(a.tipo == "canto" for a in ent.apoios):
        apoio_nos_cantos = (f"Sem viga ou pilar sob o fundo; apoiado nos {len(ent.apoios)} encontros das "
                            "paredes (D-2683).")
    else:
        apoio_nos_cantos = ""
    flu = an.flutuacao(ent, r.malha, pm.fs_flutuacao(projeto, edificio, piscina))
    avisos = [a for x in d.armaduras for a in x.avisos]
    if apoio_nos_cantos:
        avisos.append(apoio_nos_cantos)
    avisos += [f"{v.superficie}: viga-parede sem barras que caibam em {v.camadas_base} camadas (aumentar a parede)."
               for v in d.vigas_parede if not v.atende]
    if r.tracoes_no_solo():
        avisos.append(f"{piscina.nome}: tração no solo em combinações características (mola bilateral, D-816).")
    from estructo.modelo.piscinas import eixo_do_corte
    cortes = [(str(c["nome"]).strip(), *e) for c in getattr(piscina, "cortes", []) or []
              if isinstance(c, dict) and (e := eixo_do_corte(c)) is not None and str(c.get("nome", "")).strip()]
    return CalculoPiscina(piscina.nome, ent, r, d, flu, float(piscina.tensao_admissivel), avisos, crit, cortes)


def memoria(c: CalculoPiscina) -> list[str]:
    """Memória de cálculo resumida (texto, uma linha por item), na ordem: dados, hipóteses, ações e combinações,
    resultados. A memória em PDF da família usa estas linhas (PS.5)."""
    n = lambda v, k=2: f"{v:.{k}f}".replace(".", ",")
    e, s, f = c.entrada, c.entrada.solo, c.flutuacao
    linhas = [f"{'RESERVATÓRIO' if e.reservatorio else 'PISCINA'} {c.nome}", "", "1. DADOS",
              f"Concreto: fck = {n(e.fck, 0)} MPa, γc = {n(e.gama_concreto, 0)} kN/m³; aço CA-50.",
              f"Nível d'água interno: {n(e.nivel_agua)} m (topo da parede do contorno menos a folga do extravasor).",
              f"Solo: γ = {n(s.gama, 1)} kN/m³, γsat = {n(s.gama_sat, 1)} kN/m³, φ' = {n(np.degrees(s.phi), 1)}°, "
              f"K0 = 1 − sen φ' = {n(s.k0, 3)} (Jaky), q = {n(s.sobrecarga, 1)} kPa, terreno na cota "
              f"{n(s.cota_terreno)} m, lençol " + ("ausente" if s.nivel_agua is None else f"na cota {n(s.nivel_agua)} m")
              + ".",
              (f"Base: apoio elástico de Winkler, kv = {n(s.kv, 0)} kN/m³ (Bowles, 1996, 9-6, quando não informado); "
               f"σadm = {n(c.tensao_admissivel, 1)} kPa."),
              "", "2. MODELO E HIPÓTESES",
              (f"Paredes e lajes em cascas MITC4 (ADR-0012), malha de {n(100 * e.malha, 0)} cm "
               f"({len(c.resultado.malha.cascas)} cascas); paredes ligadas à superfície média da laje de fundo "
               "(D-810)."),
              ("Empuxo em repouso nas faces com solo; água interna até o extravasor (γf = 1,2, NBR 6118, 11.4.1.3); "
               "subpressão do lençol na face inferior (D-812, D-813)."),
              "Enchimentos e escadas como carga na laje de fundo, sem rigidez (D-819).",
              ("Abertura de fissuras pela razão altura d'água/espessura (EN 1992-3, tab. 7.105; D-817); armadura de "
               "deformação imposta pela NBR 6118, 17.3.5.2.2 (D-818)."),
              "", "3. COMBINAÇÕES (fatores por caso)"]
    if e.reservatorio:                       # RS.1: as hipóteses do reservatório (D-2680 a D-2685)
        i, j = linhas.index("2. MODELO E HIPÓTESES") + 2, linhas.index("3. COMBINAÇÕES (fatores por caso)") - 1
        linhas[i:j] = [
            (f"Empuxo em repouso nas faces com solo; água até {n(e.nivel_agua)} m em cada célula, cheias ou vazias em "
             "todas as combinações; subpressão do lençol na face inferior (D-2681)." if not e.elevada else
             "Fundo com apoio só vertical; água em cada célula, cheias ou vazias em todas as combinações (D-2681, D-2683)."),
            "Mísulas e aberturas fora da rigidez, só no detalhamento (D-2680).",
            "Cada parede no próprio plano é uma viga-parede: o momento vai para a base e o topo (D-2685).",
            "Abertura de fissuras e armadura mínima pelos critérios do reservatório (D-2684)."]
    for comb in c.resultado.combinacoes:
        fat = ", ".join(f"{k} {n(v, 2)}" for k, v in comb.fatores.items())
        linhas.append(f"{comb.tipo} {comb.nome}: {fat}")
    linhas += ["", "4. VERIFICAÇÕES"]
    linhas += [f"{v.item}: {v.valor}; limite {v.limite}: {'atende' if v.atende else 'NÃO ATENDE'}."
               for v in c.verificacoes()]
    linhas.append(f"Flutuação: peso {n(f.peso_estrutura, 1)} kN + solo sobre as abas {n(f.peso_solo_abas, 1)} kN; "
                  f"subpressão {n(f.subpressao, 1)} kN.")
    linhas += ["", "5. ARMADURAS (cm²/m por face)"]
    for a in c.dimensionamento.armaduras:
        pico = a.pico_elu.get("combinacao", "—") if a.pico_elu else "—"
        linhas.append(f"{a.superficie} {a.direcao} {a.rotulo}: As ELU {n(a.as_elu)} ({pico}), mín {n(a.as_min)}, "
                      f"retração {n(a.as_retracao)} → {a.barra or '—'}"
                      + (f" ({n(a.barra.area)})" if a.barra else "") + f"; wk {n(a.wk, 3)} ≤ {n(a.wk_limite, 3)} mm.")
    for v in c.dimensionamento.cortantes:
        linhas.append(f"Cortante {v.superficie} {v.direcao}: VSd {n(v.vsd, 1)} ≤ VRd1 {n(v.vrd1, 1)} kN/m: "
                      f"{'atende' if v.atende else 'NÃO ATENDE'}.")
    if c.avisos:
        linhas += ["", "AVISOS", *c.avisos]
    return linhas
