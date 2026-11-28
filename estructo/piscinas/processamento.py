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

    # --- tensões no solo ---------------------------------------------------------------------------------------------
    def elementos_da_base(self) -> list[int]:
        m = self.resultado.malha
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

    # --- veredito ----------------------------------------------------------------------------------------------------
    def verificacoes(self) -> list[Verificacao]:
        n = lambda v, c=1: f"{v:.{c}f}".replace(".", ",")
        smax, cmax, smin, cmin = self.pico_solo()
        f = self.flutuacao
        d = self.dimensionamento
        sem_barra = [a for a in d.armaduras if a.barra is None]
        wk = max(d.armaduras, key=lambda a: a.wk / a.wk_limite if a.wk_limite else 0.0)
        pior_v = max(d.cortantes, key=lambda c: c.vsd / c.vrd1 if c.vrd1 > 0 else np.inf)
        return [
            Verificacao("Tensão no solo (máxima, característica)", f"{n(smax)} kPa ({cmax})",
                        f"σadm = {n(self.tensao_admissivel)} kPa", smax <= self.tensao_admissivel + 1e-9,
                        "NBR 6122:2022, 6.2: tensão admissível com as ações características"),
            Verificacao("Tensão mínima no solo (sem tração)", f"{n(smin)} kPa ({cmin})", "σ ≥ 0", smin >= -1e-6,
                        "Mola bilateral (D-816): tração indica descolamento da base; rever a hipótese"),
            Verificacao("Flutuação (vazia, NA máximo)",
                        "sem lençol" if not np.isfinite(f.fs) else f"FS = {n(f.fs, 2)}",
                        f"≥ {n(f.fs_minimo, 2)}", f.atende, "Peso da estrutura e do solo sobre as abas / subpressão"),
            Verificacao("Armadura de flexão", f"{len(d.armaduras) - len(sem_barra)} de {len(d.armaduras)} faces",
                        "todas com barra", not sem_barra, "\n".join(x for a in sem_barra for x in a.avisos)),
            Verificacao("Abertura de fissuras (pior face)", f"{n(wk.wk, 3)} mm ({wk.superficie}, {wk.rotulo})",
                        f"{n(wk.wk_limite, 3)} mm", wk.wk <= wk.wk_limite + 1e-9, "D-817 (EN 1992-3, tab. 7.105)"),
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
    d = dp.dimensionar(r, pm.criterios_de_dimensionamento(projeto, edificio, piscina))
    flu = an.flutuacao(ent, r.malha, pm.fs_flutuacao(projeto, edificio, piscina))
    avisos = [a for x in d.armaduras for a in x.avisos]
    if r.tracoes_no_solo():
        avisos.append(f"{piscina.nome}: tração no solo em combinações características (mola bilateral, D-816).")
    return CalculoPiscina(piscina.nome, ent, r, d, flu, float(piscina.tensao_admissivel), avisos)
