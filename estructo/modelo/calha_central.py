"""Calha entre duas águas, com uma terça de cada lado (AS.9o, D-3902). Sem Qt.

A telha das duas águas acaba dentro dela. O suporte é uma barra chata que abraça a calha por baixo e se prende na alma das duas terças, com um parafuso em cada ponta, um
deles em furo oblongo na horizontal: é uma viga biapoiada, sem empuxo, e o peso se divide entre as terças rente à alma delas. O corte é montado num plano com x na
horizontal, de uma terça para a outra, e z para cima, a partir da linha em que os planos das terças se encontram."""
from __future__ import annotations

import math

from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import calhas
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.calhas import ABA_DO_SUPORTE, DA_MESA, ENTRA, ESPESSURA, FOLGA, GAMA_F, SOB_A_TELHA, Beiral, Calha
from estructo.modelo.conjuntos_metalicos import _soma

DO_PILAR = 0.03              # m, do condutor à face do pilar
DA_BORDA = 0.02              # m, do condutor ao lado da calha


def fim_da_telha(v: dict, distancia: float) -> float:
    """m na horizontal, do eixo da terça à ponta da telha dentro da calha."""
    return distancia - v["rincao_b"] / 2 + ENTRA


def momento_no_suporte(carga: float, xa: float, xb: float, b: float) -> tuple[float, float]:
    """(kN·m, a parcela na terça A) da barra biapoiada em `xa` < 0 < `xb`, com a carga por igual na largura `b` em volta de zero."""
    na_a = xb / (xb - xa)
    cortante_zero = -b / 2 + na_a * b
    return carga * (na_a * (cortante_zero - xa) - (cortante_zero + b / 2) ** 2 / (2 * b)), na_a


def _nomes(nomes) -> str:
    unicos = list(dict.fromkeys(nomes))
    return ", ".join(unicos[:3]) + (f" e mais {len(unicos) - 3}" if len(unicos) > 3 else "")


class CalhaCentral(Calha):
    """`a` e `b`: o que há em cada terça, com `fora` para o lado da calha; `distancias`, dos eixos delas ao meio da calha, em planta; `cotas`, dos eixos à linha do encontro."""

    def __init__(self, v: dict, a: Beiral, b: Beiral, distancias: tuple[float, float], cotas: tuple[float, float], larguras: tuple[float, float], pilares) -> None:
        self.lados, self.distancias, self.cotas, self.larguras = (a, b), distancias, cotas, larguras
        self.pilares = pilares                               # [(t do eixo, meia medida ao longo da calha)]
        self.vizinhas: list = []                             # [(nome, x do meio, meia largura, z de baixo, z de cima)] do que corre ao longo dela
        v = {**v, "calha": cj.RETANGULAR, "calha_b": v["rincao_b"], "calha_a": v["rincao_a"], "apoio": cj.SO_NA_TERCA}
        if v["condutor_d"] > v["calha_b"] - 2 * DA_BORDA:
            raise cj.ConjuntoInvalido("o condutor não cabe no fundo da calha entre as águas")
        origem = _soma(a.origem, (distancias[0], a.fora), (-cotas[0], (0.0, 0.0, 1.0)))
        faixas = [(max(p, r), min(q, s)) for p, q in a.faixas for r, s in b.faixas if min(q, s) - max(p, r) > 2 * v["condutor_d"]]
        central = Beiral(origem, a.t, a.fora, 0.0, 0.0, 0.0, min(a.meia_altura, b.meia_altura), 0.0, None, faixas,
                         a.projecao + b.projecao + sum(distancias), a.subida + b.subida + sum(d * x.tangente for d, x in zip(distancias, (a, b))),
                         [t for t, _meia in pilares], a.piso)
        x = v["calha_b"] / 2
        self.no_lado = min(self.da_telha(k, x) for k in (0, 1)) - SOB_A_TELHA               # z do alto dos dois lados
        self.z_do_parafuso = self.no_lado - FOLGA - ABA_DO_SUPORTE / 2
        fundo = self.no_lado - v["calha_a"]
        dobra = x - min(calhas.BORDA, v["calha_b"] / 8)
        self.v, self.beiral, self.secao, self.z_da_longarina = v, central, calhas.secao(v), None
        self.perfil = [(-dobra, self.no_lado), (-x, self.no_lado), (-x, fundo), (x, fundo), (x, self.no_lado), (dobra, self.no_lado)]
        self.condutores = [self._nos_pilares(*f) for f in faixas]
        self._escolher_barra()
        self._contas()

    # --- geometria ------------------------------------------------------------------------------------------------------
    def da_telha(self, k: int, x: float) -> float:
        """z da face de baixo da telha do lado k a `x` do meio."""
        return self.cotas[k] + self.lados[k].telha(self.distancias[k] - x)

    def da_alma(self, k: int, z: float) -> float:
        """m do meio da calha à face da alma da terça k na cota z."""
        return self.distancias[k] - self.lados[k].x_da_alma(z - self.cotas[k])

    def ate_a_terca(self, k: int) -> float:
        """m do meio da calha à quina de cima da terça k, que o prumo da telha deita para a calha."""
        b = self.lados[k]
        cos = 1 / math.hypot(1.0, b.tangente)
        return self.distancias[k] - cos * (self.larguras[k] / 2 + b.meia_altura * b.tangente)

    def sob_a_terca(self, k: int, x: float) -> float:
        """z do plano de baixo da terça k, em que ela se apoia, a `x` do meio."""
        b = self.lados[k]
        return self.cotas[k] - b.meia_altura * math.hypot(1.0, b.tangente) - b.tangente * (self.distancias[k] - x)

    @property
    def eixo_do_condutor(self) -> float:
        """x dele: rente a um lado, para não descer na linha da escora e das vigas dos pilares."""
        return self.v["calha_b"] / 2 - DA_BORDA - self.v["condutor_d"] / 2

    def _nos_pilares(self, t0: float, t1: float) -> list[float]:
        """Ao lado de cada pilar escolhido, para dentro da calha: embaixo dela há o pilar."""
        r = self.v["condutor_d"] / 2
        meio, saida = (t0 + t1) / 2, []
        for t in calhas._nos_pilares(t0, t1, self.beiral.pilares, self.v["condutor_cada"], self.v["condutor_d"]):  # noqa: SLF001
            p = min(self.pilares, key=lambda p, t=t: abs(p[0] - t), default=None)
            if p is not None and abs(p[0] - t) < p[1] + r + DO_PILAR:
                t = p[0] + math.copysign(p[1] + r + DO_PILAR, meio - p[0] if abs(meio - p[0]) > 1e-6 else 1.0)
            saida.append(min(max(t, t0 + r + 0.05), t1 - r - 0.05))
        return sorted(set(saida))

    def _ate_a_calha(self) -> tuple[float, float]:
        return self.beiral.projecao, self.beiral.subida

    # --- suporte --------------------------------------------------------------------------------------------------------
    def _no_suporte(self, barra: tuple, faixa: float) -> float:
        """kN·m de cálculo na barra chata com a calha cheia."""
        xa, xb = (self.da_alma(k, self.z_do_parafuso) for k in (0, 1))
        carga = GAMA_F * (self.peso_cheia * faixa + 77.0 * barra[1] * barra[2] * (xa + xb + 2 * self.v["calha_a"]))
        return momento_no_suporte(carga, -xa, xb, self.v["calha_b"])[0]

    def _escolher_barra(self) -> None:
        for nome, medidas in cj.SUPORTES.items():
            if self.v["suporte"] in (cj.PELA_CONTA, nome):
                self.barra = (nome, *medidas)
                if self.momento <= self.resistente:
                    return

    @property
    def momento(self) -> float:
        return self._no_suporte(self.barra, max((m for _t, m in self.faixas_dos_suportes()), default=0.0))

    def caminho_do_suporte(self) -> list[tuple[float, float]]:
        """Da alma de uma terça à da outra, rente à calha por fora e por baixo."""
        e, z = self.barra[2] / 2 + ESPESSURA / 2, self.no_lado - FOLGA
        x, fundo, meia = self.v["calha_b"] / 2 + e, self.perfil[2][1] - e, self.barra[2] / 2
        almas = [[(s * (self.da_alma(k, q) - meia), q) for q in (z - ABA_DO_SUPORTE, z)] for k, s in ((0, -1.0), (1, 1.0))]
        return [*almas[0], (-x, z), (-x, fundo), (x, fundo), (x, z), *almas[1][::-1]]

    def nas_tercas(self) -> list[tuple[int, float, float, float]]:
        """[(lado, t do suporte, kN de aço, kN de água)] que cada parafuso entrega."""
        xa, xb = (self.da_alma(k, self.z_do_parafuso) for k in (0, 1))
        na_a = momento_no_suporte(1.0, -xa, xb, self.v["calha_b"])[1]
        return [(k, t, parte * aco, parte * agua) for t, aco, agua in self.forcas_na_terca() for k, parte in ((0, na_a), (1, 1.0 - na_a))]

    def no_parafuso_de(self, k: int) -> tuple[float, float]:
        """(x a partir do eixo da terça k, para a calha; z a partir dele) do parafuso."""
        return self.distancias[k] - self.da_alma(k, self.z_do_parafuso), self.z_do_parafuso - self.cotas[k]

    # --- o que se diz dela ----------------------------------------------------------------------------------------------
    def avisos(self) -> list[str]:
        from estructo.unidades import formatar_numero as num
        saida, x = [], self.v["calha_b"] / 2
        if self.lamina is None or self.lamina > self.util + 1e-9:
            saida.append(f"Calha entre águas pequena: {num(self.vazao, 0)} L/min pedem mais que os {num(100 * self.util, 0)} cm de água que cabem nela. Aumente a seção, o caimento ou os condutores.")
        if self.no_condutor > min(self.bocal, self.tubo):
            saida.append(f"Condutor da calha entre águas pequeno: chegam {num(self.no_condutor, 0)} L/min e ele leva {num(min(self.bocal, self.tubo), 0)}. Aumente o diâmetro ou ponha mais condutores.")
        if self.momento > self.resistente:
            saida.append(f"Suporte da calha entre águas fraco: com a calha cheia, {num(self.momento, 2)} kN·m contra {num(self.resistente, 2)}. Aproxime os suportes ou use uma barra maior.")
        falta = x + self.barra[2] + ESPESSURA + calhas.FOLGA_DO_SUPORTE - min(self.ate_a_terca(k) for k in (0, 1))
        if falta > 1e-6:
            saida.append(f"A calha entre águas não cabe entre as terças: afaste-as mais {num(100 * falta, 1)} cm de cada lado ou estreite a calha.")
        sobe = max(self.sob_a_terca(k, x + self.barra[2]) for k in (0, 1)) - (self.perfil[2][1] - ESPESSURA - self.barra[2])
        if sobe > 1e-6:
            saida.append(f"A calha entre águas passa {num(100 * sobe, 1)} cm da face de baixo das terças e bate na viga em que elas se apoiam. Diminua a altura da calha ou use terças mais altas.")
        z = self.no_lado - FOLGA
        if max(abs(b.na_terca(q - c)) for b, c in zip(self.lados, self.cotas) for q in (z + self.barra[2] / 2, z - ABA_DO_SUPORTE)) > self.beiral.meia_altura - DA_MESA:
            saida.append("O suporte da calha entre águas não cabe na alma das terças. Use terças mais altas.")
        embaixo = self.perfil[2][1] - ESPESSURA - self.barra[2]
        dentro = [n for n, m, meia, z0, z1 in self.vizinhas if abs(m) < x + meia and z0 < self.no_lado and z1 > embaixo + 1e-6]
        if dentro:
            saida.append(f"{_nomes(dentro)} no lugar da calha entre águas. Baixe a peça ou tire-a da linha da calha.")
        c, r = self.eixo_do_condutor, self.v["condutor_d"] / 2
        nele = [n for n, m, meia, z0, _z1 in self.vizinhas if n not in dentro and abs(m - c) < meia + r and z0 < embaixo]
        if nele and any(self.condutores):
            saida.append(f"O condutor da calha entre águas bate em {_nomes(nele)}. Alargue a calha ou use um condutor menor.")
        return saida

    def nota(self) -> str:
        from estructo.unidades import formatar_numero as num
        return (super().nota().replace("Calha com", "Calha entre águas com", 1)
                + " Suportes com um parafuso em cada terça, o de um lado em furo oblongo na horizontal."
                + " A água que transborda desta calha cai dentro do prédio: usar a chuva de 25 anos de retorno e prever ladrão nas duas pontas.")

    # --- peças ----------------------------------------------------------------------------------------------------------
    def _pingadeiras(self, face: int, pavimento_id: str, t0: float, t1: float) -> list:
        saida, sob = [], 0.001
        for k, s in ((0, -1.0), (1, 1.0)):
            x = self.v["calha_b"] / 2 - calhas.PINGO[0]
            caminho = [(s * self.distancias[k], self.da_telha(k, self.distancias[k]) - sob), (s * x, self.da_telha(k, x) - sob), (s * x, self.da_telha(k, x) - sob - calhas.PINGO[1])]
            saida.append(ar.Arremate(ar.PINGADEIRA, pavimento_id, t1 - t0, sum(math.dist(p, q) for p, q in zip(caminho, caminho[1:])), self._ao_longo(caminho, t0, t1), face))
        return saida
