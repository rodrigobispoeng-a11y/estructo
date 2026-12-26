"""Diagrama de tensões na base das sapatas (pedido do Eng. Rodrigo, 28/11/2026, thread «TQS vs ESTRUCTO»: «Quero ver
agora os diagramas de tensão na base de sapatas»). Sem Qt; kN, m, kPa.

A pressão é a do cálculo das sapatas (`cargas.verificar_sapata`, contato rígido unilateral do SapataCalc,
`contato.resolver`): q(u, v) = max(0, a + b·u + c·v) no sistema local da base (origem no centro, u ao longo de B),
nas combinações características e de cálculo que o cálculo usa. Pressão mostrada: a bruta no solo (com o reaterro,
`contato_solo`) quando a Df está informada; sem ela, a da resultante sem o reaterro (`contato`), avisada. A envoltória
das características é o máximo ponto a ponto (é a que se compara com a σadm, NBR 6122:2022, 7.6.2).

Fora daqui: as sapatas da viga alavanca (a pressão sai do equilíbrio da alavanca, no cálculo dela) e as corridas (por
metro); ficam nos avisos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

ENVOLTORIA = "envoltória das características"
TOL = 1e-9


@dataclass(frozen=True)
class CombinacaoBase:
    nome: str
    natureza: str                      # "característica" | "cálculo"
    contato: object | None             # `contato.Contato` mostrado (bruto no solo quando há Df); None = sem contato
    bruta: bool = False                # True: com o reaterro (pressão bruta no solo)
    motivo: str = ""


@dataclass
class TensaoSapata:
    sapata_id: str
    nome: str
    pavimento_id: str
    origem: tuple[float, float]        # m, planta (a origem do sistema local da sapata)
    angulo: float                      # rad
    uc: float                          # m, centro da base no sistema local
    vc: float
    B: float                           # m, ao longo do u local
    L: float
    z: float                           # m, cota do fundo da base
    sigma_adm: float | None            # kPa
    combinacoes: list[CombinacaoBase] = field(default_factory=list)

    def nomes(self) -> list[str]:
        return [ENVOLTORIA] + [c.nome for c in self.combinacoes]

    def _escolhidas(self, chave: str) -> list[CombinacaoBase]:
        if chave == ENVOLTORIA:
            return [c for c in self.combinacoes if c.natureza == "característica" and c.contato is not None]
        return [c for c in self.combinacoes if c.nome == chave and c.contato is not None]

    def pressao(self, chave: str, u, v) -> np.ndarray:
        """kPa nos pontos (u, v) relativos ao centro da base; envoltória = o máximo ponto a ponto."""
        u, v = np.asarray(u, dtype=float), np.asarray(v, dtype=float)
        q = np.zeros(np.broadcast(u, v).shape)
        for c in self._escolhidas(chave):
            q = np.maximum(q, c.contato.pressao(u, v))
        return q

    def para_planta(self, u: float, v: float) -> tuple[float, float]:
        """Ponto relativo ao centro da base → planta (m)."""
        ul, vl = self.uc + u, self.vc + v
        cs, sn = math.cos(self.angulo), math.sin(self.angulo)
        return self.origem[0] + ul * cs - vl * sn, self.origem[1] + ul * sn + vl * cs

    def maximo(self, chave: str) -> tuple[float, tuple[float, float]]:
        """(q máx em kPa, ponto relativo ao centro): a pressão é afim por combinação, o máximo fica num canto."""
        cantos = [(sx * self.B / 2, sy * self.L / 2) for sx in (-1, 1) for sy in (-1, 1)]
        qs = [float(self.pressao(chave, u, v)) for u, v in cantos]
        k = int(np.argmax(qs))
        return qs[k], cantos[k]

    def fracao_comprimida(self, chave: str) -> float | None:
        """Área comprimida / área da base (a menor entre as combinações escolhidas); None sem contato."""
        cs = self._escolhidas(chave)
        return min(c.contato.fracao for c in cs) if cs else None

    def atende(self, chave: str) -> bool | None:
        """Pressão máxima × σadm (só nas características; +15 % quando o vento é a principal fica no cálculo das
        sapatas, aqui a comparação é direta, a favor da segurança). None: sem σadm ou combinação de cálculo."""
        if self.sigma_adm is None:
            return None
        cs = self._escolhidas(chave)
        if not cs or any(c.natureza != "característica" for c in cs):
            return None
        return self.maximo(chave)[0] <= self.sigma_adm + TOL


def malha(ts: TensaoSapata, chave: str, n: int = 24) -> tuple[list[tuple[float, float, float]], list[tuple]]:
    """Pontos (x, y da planta, q kPa) numa grade n × n da base e os triângulos, para a cor e as isolinhas."""
    us = np.linspace(-ts.B / 2, ts.B / 2, n + 1)
    vs = np.linspace(-ts.L / 2, ts.L / 2, n + 1)
    U, V = np.meshgrid(us, vs, indexing="ij")
    Q = ts.pressao(chave, U, V)
    pontos = [(*ts.para_planta(float(U[i, j]), float(V[i, j])), float(Q[i, j]))
              for i in range(n + 1) for j in range(n + 1)]
    tri = []
    for i in range(n):
        for j in range(n):
            a, b, c, d = i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1
            tri += [(a, b, c), (a, c, d)]
    return pontos, tri


def tensoes_das_sapatas(projeto, edificio, portico=None) -> tuple[list[TensaoSapata], list[str]]:
    """As sapatas do edifício com a pressão por combinação. `portico`: (snapshot, resultados, combinações, avisos) já
    resolvido (o do visualizador); sem ele, o pórtico se resolve aqui."""
    from estructo.fundacoes.sapatas import cargas as sc
    from estructo.fundacoes.sapatas import processamento as sp
    if portico is None:
        from estructo.aplicacoes import pilares_do_modelo as pm
        portico = pm.portico_resolvido(projeto, edificio, "sapatas")
    snap, resultados, combs, _av = portico
    por_sapata = sp.combinacoes_das_sapatas(edificio, snap, resultados, combs,
                                            vtn=getattr(portico, "vtn", None),     # S.11e3g2 (D-1054)
                                            enrijecido=getattr(portico, "enrijecido", None), projeto=projeto)  # D-2022
    saida, avisos = [], []
    for pav in edificio.pavimentos:
        em_alavanca = {i for va in getattr(pav, "vigas_alavanca", []) or [] for i in (va.sapata_divisa, va.equilibrio)}
        for s in getattr(pav, "sapatas", []) or []:
            if s.id in em_alavanca:
                avisos.append(f"{s.nome}: sapata de viga alavanca (a pressão sai do cálculo da alavanca)")
                continue
            if s.tipo == "Corrida":
                avisos.append(f"{s.nome}: sapata corrida (pressão por metro, no cálculo da corrida)")
                continue
            combinacoes = por_sapata.get(s.id, [])
            if not combinacoes:
                avisos.append(f"{s.nome}: nenhum pilar com base nesta sapata no pórtico")
                continue
            try:
                uc, vc, B, L = sc._centro_da_base(s)
                gc, gr = sp.gamas(projeto, edificio, s)
                solo = sc.verificar_sapata(edificio, pav.id, s, combinacoes, gc, gr)
            except ValueError as erro:
                avisos.append(f"{s.nome}: {erro}")
                continue
            itens = []
            sem_df = False
            for r in solo:
                if r.natureza is None:
                    continue
                bruta = r.contato_solo is not None
                sem_df |= r.contato is not None and not bruta
                itens.append(CombinacaoBase(r.combinacao.nome, r.natureza, r.contato_solo or r.contato, bruta,
                                            r.motivo))
            if sem_df:
                avisos.append(f"{s.nome}: sem a Df, pressão sem o peso do reaterro")
            z = pav.cota - s.desnivel_topo - s.altura
            saida.append(TensaoSapata(s.id, s.nome, pav.id, tuple(s.origem), s.angulo, uc, vc, B, L, z,
                                      s.tensao_admissivel, itens))
    return saida, avisos
