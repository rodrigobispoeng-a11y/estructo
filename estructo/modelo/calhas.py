"""Calha do beiral, suportes, pingadeira e condutores (AS.9m, D-3589). Sem Qt.

A forma é a do manual «Desenho de Estruturas Metálicas» (SENAI, 1979), módulo 8: chapa dobrada com a borda virada, por fora da parede, em barra chata presa na terça. O
corte é montado num plano (x para fora e z para cima, a partir do eixo da terça do beiral) e repetido ao longo dela.

AS.9q (D-3901): o suporte pode escorar na longarina do alto da parede. A barra gira no parafuso da terça e só encosta na longarina, por furo oblongo na vertical: o peso
desce todo na terça, rente à alma, e o tombamento vira um par de forças horizontais, uma na terça, para fora, e outra na longarina, para dentro."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.analitico import aguas_pluviais as ap
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _soma

ESPESSURA = 0.00065          # m, da calha e do condutor
MAIOR_ESPESSURA = max(t for _b, t in cj.SUPORTES.values())
FY, GAMA_A1, GAMA_F = 250.0, 1.10, 1.5                       # MPa, ASTM A36; NBR 8800, 5.4.2, e NBR 8681 com a água como ação variável
FOLGA, FOLGA_DO_SUPORTE = 0.010, 0.005                       # m: entre as peças, e da parede à barra do suporte
ENTRA = 0.08                 # m: quanto a telha entra na calha
SOB_A_TELHA, TRANSBORDA = 0.02, 0.02                         # m: o lado da parede abaixo da telha, e o de fora abaixo dele
ABERTURA = 0.5               # do lado inclinado: 1 para fora em 2 de altura
BORDA = 0.015                # m, a dobra no alto do lado de fora
ABA_DO_SUPORTE = 0.06        # m, encostada na alma da terça
DA_MESA = 0.01               # m, folga do suporte até a mesa da terça
PINGO = (0.04, 0.045)        # m: quanto a pingadeira passa da calha para dentro e desce
DO_BOCAL = 0.05              # m, do condutor ao suporte
DO_PISO = 0.10               # m, onde o condutor acaba
JUNTO_DO_PILAR = 1.0         # m, da linha da terça ao pilar do condutor
LADOS = 12
ALCANCE, MENOR_ALTURA = 0.60, 0.15                          # m: da longarina abaixo da calha; do parafuso da terça a ela
MAIOR_CALCO = 0.12           # m, entre a barra e a longarina
ABAIXO_DA_LONGARINA = 0.04   # m, a barra passa do eixo dela
FALTA_NAS_PONTAS = 0.30      # m: a calha pode passar isto da longarina


@dataclass
class Beiral:
    """O que a água dá à calha. As distâncias `x` são para fora, na horizontal, e as cotas, a partir do eixo da terça."""
    origem: tuple                             # o eixo da terça em t = 0
    t: tuple
    fora: tuple
    tangente: float
    afastamento: float                        # m, do eixo à telha, na perpendicular a ela
    alma: float                               # m, do eixo à face da alma em que o suporte encosta, ao longo da telha; negativa na terça aberta para fora
    meia_altura: float                        # m, da terça
    parede: float                             # x da face de fora do que há embaixo: parede, pilar ou a própria terça
    topo: float | None                        # z do alto da parede; None sem ela
    faixas: list                              # [(t0, t1)] da telha
    projecao: float                           # m, a água em planta, sem o que passa da terça do beiral
    subida: float
    pilares: list                             # t dos pilares junto da linha
    piso: float
    longarinas: list = field(default_factory=list)                # AS.9q: [(z do eixo, x da face de fora)] das que correm o beiral todo, da mais alta à mais baixa
    barra: tuple = ()                         # do suporte: (nome, largura, espessura); a calha se afasta da parede para ela caber

    def telha(self, x: float) -> float:
        """z da face de baixo da telha."""
        return self.afastamento * math.hypot(1.0, self.tangente) - self.tangente * x

    def x_da_alma(self, z: float) -> float:
        """A face da alma, que acompanha a telha."""
        return self.alma * math.hypot(1.0, self.tangente) + self.tangente * z

    def na_terca(self, z: float) -> float:
        """m do eixo da terça, na altura da seção dela, ao ponto da alma na cota z."""
        return self.alma * self.tangente + z * math.hypot(1.0, self.tangente)

    @property
    def z_do_suporte(self) -> float:
        """O eixo do braço, por cima da parede."""
        return self.telha(self.dentro) - SOB_A_TELHA - FOLGA

    @property
    def z_do_parafuso(self) -> float:
        """No meio da aba encostada na alma."""
        return self.z_do_suporte - ABA_DO_SUPORTE / 2

    @property
    def dentro(self) -> float:
        return self.parede + FOLGA_DO_SUPORTE + self.barra[2]

    @property
    def fim_da_telha(self) -> float:
        return self.dentro + ENTRA


def secao(v: dict) -> ap.Secao:
    return ap.Secao(v["calha_b"], v["calha_a"], ABERTURA if v["calha"] == cj.INCLINADA else 0.0)


def peso_cheia(s: ap.Secao, desenvolvimento: float) -> float:
    """kN/m, com água até a borda de fora."""
    return 10.0 * s.area_cheia + 7850 * ESPESSURA * desenvolvimento * 9.81e-3


def meio_da_cheia(s: ap.Secao) -> float:
    """m, do lado da parede ao meio da boca, um pouco além do centro de gravidade da água."""
    return s.b / 2 + s.abertura * s.altura / 2


def alturas(v: dict, beiral: Beiral) -> tuple[float, float, float]:
    """z do alto do lado da parede, do alto do lado de fora e do fundo."""
    z_dentro = beiral.telha(beiral.dentro) - SOB_A_TELHA
    z_fora = min(z_dentro - TRANSBORDA, beiral.telha(beiral.fim_da_telha) - FOLGA)
    return z_dentro, z_fora, z_fora - v["calha_a"]


def longarina(v: dict, beiral: Beiral) -> float | None:
    """AS.9q: z da longarina em que o suporte escora, a mais alta ao alcance; None quando ele fica só na terça."""
    if v.get("apoio", cj.SO_NA_TERCA) != cj.NA_TERCA_E_NA_PAREDE:
        return None
    fundo = alturas(v, beiral)[2]
    return next((z for z, x in beiral.longarinas if fundo - ALCANCE <= z <= beiral.z_do_parafuso - MENOR_ALTURA and beiral.dentro - beiral.barra[2] - x <= MAIOR_CALCO), None)


def _longe(v: dict, barra: tuple) -> float:
    """m, do eixo do condutor ao do suporte."""
    return v["condutor_d"] / 2 + barra[1] / 2 + DO_BOCAL


def no_suporte(v: dict, beiral: Beiral, peso: float, barra: tuple, faixa: float) -> float:
    """kN·m de cálculo na barra chata com a calha cheia. Só na terça, em balanço do pé da aba dela, na alma, ao meio da calha. Com a escora (AS.9q), gira no parafuso da terça
    e encosta na longarina: o maior dos momentos na quina de cima, na de baixo e no pé da escora."""
    s = secao(v)
    if (z := longarina(v, beiral)) is not None:
        x, meio = beiral.dentro - barra[2] / 2, beiral.dentro + meio_da_cheia(s)
        alma, fundo = beiral.x_da_alma(beiral.z_do_parafuso), alturas(v, beiral)[2]
        alto = beiral.z_do_suporte - min(z, fundo)
        carga = GAMA_F * (peso * faixa + 77.0 * barra[1] * barra[2] * (alto + 2 * (meio - alma)))
        empuxo = carga * (meio - alma) / (beiral.z_do_parafuso - z)
        na_quina = carga * (x - alma) + empuxo * (beiral.z_do_suporte - beiral.z_do_parafuso)
        no_pe = empuxo * max(0.0, fundo - z)
        return max(na_quina, carga * (meio - x), no_pe, carga * (meio - x) - no_pe)
    braco = beiral.dentro - beiral.x_da_alma(beiral.z_do_suporte - ABA_DO_SUPORTE) + meio_da_cheia(s)
    return GAMA_F * braco * (peso * faixa + 77.0 * barra[1] * barra[2] * braco / 2)


def resistente(barra: tuple) -> float:
    """kN·m no eixo mais fraco: 1,5·W·f_y/γ_a1 (NBR 8800, 5.4.2: Z = 1,5·W na barra chata)."""
    return 1000 * 1.5 * barra[1] * barra[2] ** 2 / 6 * FY / GAMA_A1


def escolher_barra(v: dict, beiral: Beiral) -> None:
    """A mais leve que segura a calha cheia, ou a pedida. O lado da parede entra na conta com a altura do de fora mais o que sobra até a telha."""
    s = secao(v)
    for nome, medidas in cj.SUPORTES.items():
        if v["suporte"] not in (cj.PELA_CONTA, nome):
            continue
        beiral.barra = (nome, *medidas)
        peso = peso_cheia(s, 2 * s.altura * math.hypot(1.0, s.abertura) + s.b + BORDA + beiral.tangente * ENTRA + TRANSBORDA)
        faixa = max(v["suportes"], 2 * _longe(v, beiral.barra) + v["suportes"] / 2)              # o que um suporte ao lado do condutor da ponta pode receber
        if no_suporte(v, beiral, peso, beiral.barra, faixa) <= resistente(beiral.barra):
            return


class Calha:
    def __init__(self, v: dict, beiral: Beiral) -> None:
        self.v, self.beiral, self.secao, self.barra = v, beiral, secao(v), beiral.barra
        if v["condutor_d"] > v["calha_b"] - 0.02:
            raise ConjuntoInvalido("o condutor não cabe no fundo da calha")
        x0, x1 = beiral.dentro, beiral.dentro + v["calha_b"]
        z_dentro, z_fora, fundo = alturas(v, beiral)
        self.z_da_longarina = longarina(v, beiral)
        x2 = x1 + self.secao.abertura * v["calha_a"]
        self.perfil = [(x0, z_dentro), (x0, fundo), (x1, fundo), (x2, z_fora), (x2 - BORDA, z_fora)]
        self.condutores = [_nos_pilares(t0, t1, beiral.pilares, v["condutor_cada"], v["condutor_d"]) for t0, t1 in beiral.faixas]
        self._contas()

    # --- contas ---------------------------------------------------------------------------------------------------------
    def _ate_a_calha(self) -> tuple[float, float]:
        """(m em planta, subida) da água que chega nela."""
        b = self.beiral
        return b.projecao + b.fim_da_telha, b.subida + b.tangente * b.fim_da_telha

    def _contas(self) -> None:
        em_planta, sobe = self._ate_a_calha()
        por_metro = ap.area_de_contribuicao(em_planta, sobe, 1.0)
        trecho = no_condutor = 0.0                           # m de calha até um condutor, e os que um condutor recebe
        for (t0, t1), ts in zip(self.beiral.faixas, self.condutores):
            divisas = [t0, *((a + b) / 2 for a, b in zip(ts, ts[1:])), t1]              # entre dois condutores a água se divide no meio
            trecho = max(trecho, *(max(t - a, b - t) for t, a, b in zip(ts, divisas, divisas[1:])))
            no_condutor = max(no_condutor, *(b - a for a, b in zip(divisas, divisas[1:])))
        chuva, d = self.v["chuva"], self.v["condutor_d"]
        self.vazao, self.no_condutor = (ap.vazao(chuva, por_metro * m) for m in (trecho, no_condutor))
        self.lamina = self.secao.lamina(self.vazao, self.v["calha_i"])
        self.util = self.v["calha_a"] - ap.BORDA_LIVRE
        self.bocal, self.tubo = ap.capacidade_do_bocal(d, self.util), ap.capacidade_do_condutor(d)
        self.area = sum(b - a for a, b in self.beiral.faixas) * em_planta

    @property
    def desenvolvimento(self) -> float:
        return sum(math.dist(a, b) for a, b in zip(self.perfil, self.perfil[1:]))

    @property
    def peso_cheia(self) -> float:
        return peso_cheia(self.secao, self.desenvolvimento)

    @property
    def momento(self) -> float:
        faixa = max((m for _t, m in self.faixas_dos_suportes()), default=0.0)
        return no_suporte(self.v, self.beiral, self.peso_cheia, self.barra, faixa)

    def faixas_dos_suportes(self) -> list[tuple[float, float]]:
        """[(t do suporte, m de calha que ele recebe)]."""
        saida = []
        for t0, t1 in self.beiral.faixas:
            ts = self.posicoes_dos_suportes(t0, t1)
            divisas = [t0, *((a + b) / 2 for a, b in zip(ts, ts[1:])), t1]
            saida += [(t, b - a) for t, a, b in zip(ts, divisas, divisas[1:])]
        return saida

    def forcas_na_terca(self) -> list[tuple[float, float, float]]:
        """AS.9p: [(t do suporte, kN de aço, kN de água)], no x de `x_da_forca`. O condutor se apoia na parede."""
        agua = 10.0 * self.secao.area_cheia
        suporte = 77.0 * self.barra[1] * self.barra[2] * sum(math.dist(a, b) for c in (self.caminho_do_suporte(), self.caminho_da_escora()) for a, b in zip(c, c[1:]))
        return [(t, (self.peso_cheia - agua) * m + suporte, agua * m) for t, m in self.faixas_dos_suportes()]

    @property
    def x_da_forca(self) -> float:
        return self.beiral.dentro + meio_da_cheia(self.secao)

    @property
    def no_parafuso(self) -> tuple[float, float]:
        """AS.9q: (x, z) em que o suporte escorado na parede entrega o peso à terça."""
        z = self.beiral.z_do_parafuso
        return self.beiral.x_da_alma(z), z

    @property
    def empuxo(self) -> float:
        """AS.9q: a força horizontal do par, por kN de peso. Zero só na terça."""
        if self.z_da_longarina is None:
            return 0.0
        x, z = self.no_parafuso
        return (self.x_da_forca - x) / (z - self.z_da_longarina)

    @property
    def resistente(self) -> float:
        return resistente(self.barra)

    def avisos(self) -> list[str]:
        from estructo.unidades import formatar_numero as num
        saida = []
        if self.lamina is None or self.lamina > self.util + 1e-9:
            saida.append(f"Calha pequena: {num(self.vazao, 0)} L/min pedem mais que os {num(100 * self.util, 0)} cm de água que cabem nela. Aumente a seção, o caimento ou os condutores.")
        if self.no_condutor > min(self.bocal, self.tubo):
            saida.append(f"Condutor pequeno: chegam {num(self.no_condutor, 0)} L/min e ele leva {num(min(self.bocal, self.tubo), 0)}. Aumente o diâmetro ou ponha mais condutores.")
        if self.v.get("apoio", cj.SO_NA_TERCA) == cj.NA_TERCA_E_NA_PAREDE and self.z_da_longarina is None:
            saida.append(f"Nenhuma longarina serve de apoio à calha, e o suporte fica preso só na terça. Ela tem de correr o beiral todo, até {num(100 * ALCANCE, 0)} cm abaixo da "
                         f"calha, {num(100 * MENOR_ALTURA, 0)} cm abaixo do parafuso da terça e a {num(100 * MAIOR_CALCO, 0)} cm do suporte. No fechamento, «Longarina no alto do painel» "
                         "põe uma.")
        z = self.perfil[0][1]
        if self.momento > self.resistente:
            saida.append(f"Suporte da calha fraco: com a calha cheia, {num(self.momento, 2)} kN·m contra {num(self.resistente, 2)}. Aproxime os suportes ou use uma barra maior.")
        z -= FOLGA                                           # o braço do suporte
        if max(abs(self.beiral.na_terca(q)) for q in (z + self.barra[2] / 2, z - ABA_DO_SUPORTE)) > self.beiral.meia_altura - DA_MESA:
            saida.append("O suporte da calha não cabe na alma da terça do beiral. Use uma terça mais alta.")
        elif self.beiral.topo is not None and z - self.barra[2] / 2 < self.beiral.topo + FOLGA_DO_SUPORTE:
            saida.append("A parede sobe até o suporte da calha. Baixe a telha dela ou use uma terça mais alta no beiral.")
        return saida

    def nota(self) -> str:
        from estructo.unidades import formatar_numero as num
        agua = f"lâmina de {num(1000 * self.lamina, 0)} mm" if self.lamina is not None else "sem capacidade"
        return (f"Calha com caimento de {num(100 * self.v['calha_i'], 1)} % para os condutores, para chuva de {self.v['chuva']:.0f} mm/h: {num(self.vazao, 0)} L/min no maior trecho, "
                f"{agua}; {num(self.no_condutor, 0)} L/min no condutor, que leva até {num(min(self.bocal, self.tubo), 0)}."
                + (" Suportes com um parafuso na terça e um na longarina, este em furo oblongo na vertical, com calço até a longarina." if self.z_da_longarina is not None else ""))

    # --- peças ----------------------------------------------------------------------------------------------------------
    def _p(self, t: float, x: float, z: float) -> tuple:
        return _soma(self.beiral.origem, (t, self.beiral.t), (x, self.beiral.fora), (z, (0.0, 0.0, 1.0)))

    def _ao_longo(self, caminho, t0: float, t1: float) -> list:
        return [(self._p(t0, *a), self._p(t1, *a), self._p(t1, *b), self._p(t0, *b)) for a, b in zip(caminho, caminho[1:])]

    @property
    def eixo_do_condutor(self) -> float:
        """x dele: rente à parede."""
        return self.perfil[0][0] + min(self.v["condutor_d"] / 2 + 0.02, self.v["calha_b"] / 2)

    def _fundo(self, t0: float, t1: float, ts) -> list:
        """O fundo da calha com um furo quadrado em cada condutor."""
        z = min(q[1] for q in self.perfil)
        x0, x1 = (x for x, q in self.perfil if q == z)
        r, x, saida = self.v["condutor_d"] / 2, self.eixo_do_condutor, []
        cortes = [t0, *(t + s * r for t in ts for s in (-1, 1)), t1]
        for k, (a, b) in enumerate(zip(cortes, cortes[1:])):
            for p, q in ((x0, x - r), (x + r, x1)) if k % 2 else ((x0, x1),):
                saida.append((self._p(a, p, z), self._p(b, p, z), self._p(b, q, z), self._p(a, q, z)))
        return saida

    def posicoes_dos_suportes(self, t0: float, t1: float) -> list[float]:
        """Divididos por igual, fora dos bocais. Junto de um condutor, um de cada lado quando o vão passaria do pedido."""
        cada, longe = self.v["suportes"], _longe(self.v, self.barra)
        n = max(1, math.ceil((t1 - t0) / cada - 1e-6))
        bocais = [t for ts in self.condutores for t in ts if t0 <= t <= t1]
        ts = [t for i in range(n) if all(abs((t := t0 + (i + 0.5) * (t1 - t0) / n) - b) >= longe - 1e-9 for b in bocais)]
        for b in bocais:
            antes, depois = max((t for t in ts if t < b), default=t0 - cada / 2), min((t for t in ts if t > b), default=t1 + cada / 2)
            lados = [t for t in (b - longe, b + longe) if all(abs(t - q) >= longe - 1e-9 for q in bocais) and antes + self.barra[1] < t < depois - self.barra[1] and t0 < t < t1]
            if depois - antes > cada + 1e-6:
                um_so = [t for t in lados if t - antes <= cada + 1e-6 and depois - t <= cada + 1e-6]
                ts += um_so[:1] or lados
        return sorted(ts)

    def caminho_do_suporte(self) -> list[tuple[float, float]]:
        """Da alma da terça, por cima da parede, e por baixo da calha até o lado de fora."""
        b, e = self.beiral, self.barra[2] / 2 + ESPESSURA / 2
        (x0, z0), (_x, fundo), (x1, _z), (x2, z2), _borda = self.perfil
        cos = 1 / math.hypot(1.0, b.tangente)
        sen, z = b.tangente * cos, z0 - FOLGA

        def na_alma(z: float) -> tuple[float, float]:        # a face de fora da terça, que acompanha a telha
            return (b.alma + self.barra[2] / 2 + z * sen) / cos, z
        return [na_alma(z - ABA_DO_SUPORTE), na_alma(z), (x0 - e, z), (x0 - e, fundo - e), (x1 + e, fundo - e), (x2 + e, z2 - 0.01)]

    def caminho_da_escora(self) -> list[tuple[float, float]]:
        """AS.9q: do fundo do suporte, soldada nele, até a longarina. Vazio quando a longarina está atrás da calha."""
        x = self.perfil[0][0] - self.barra[2] / 2 - ESPESSURA / 2
        alto = self.perfil[1][1] - ESPESSURA / 2 - self.barra[2]
        return [] if self.z_da_longarina is None or self.z_da_longarina - ABAIXO_DA_LONGARINA > alto - 0.01 else [(x, alto), (x, self.z_da_longarina - ABAIXO_DA_LONGARINA)]

    def _pingadeiras(self, face: int, pavimento_id: str, t0: float, t1: float) -> list:
        b, x, sob = self.beiral, self.perfil[0][0] + PINGO[0], 0.001
        caminho = [(0.0, b.telha(0.0) - sob), (x, b.telha(x) - sob), (x, b.telha(x) - sob - PINGO[1])]
        return [ar.Arremate(ar.PINGADEIRA, pavimento_id, t1 - t0, sum(math.dist(p, q) for p, q in zip(caminho, caminho[1:])), self._ao_longo(caminho, t0, t1), face)]

    def pecas(self, face: int, pavimento_id: str) -> list:
        saida, b, v = [], self.beiral, self.v
        k_fundo = min(range(len(self.perfil) - 1), key=lambda k: max(self.perfil[k][1], self.perfil[k + 1][1]))
        (x0, fundo), (x1, _z), (x2, z2) = self.perfil[k_fundo:k_fundo + 3]
        for (t0, t1), ts in zip(b.faixas, self.condutores):
            tampas = [tuple(self._p(t, *q) for q in ((x0, z2), (x0, fundo), (x1, fundo), (x2, z2))) for t in (t0, t1)]
            lados = [a for k, a in enumerate(self._ao_longo(self.perfil, t0, t1)) if k != k_fundo]
            saida.append(ar.Arremate(ar.CALHA, pavimento_id, t1 - t0, self.desenvolvimento, [*lados, *self._fundo(t0, t1, ts), *tampas], face, espessura=ESPESSURA))
            if v["pingadeira"]:
                saida += self._pingadeiras(face, pavimento_id, t0, t1)
            for t, tipo, caminho in ((t, *c) for c in ((ar.SUPORTE, self.caminho_do_suporte()), (ar.ESCORA, self.caminho_da_escora())) if c[1] for t in self.posicoes_dos_suportes(t0, t1)):
                saida.append(ar.Arremate(tipo, pavimento_id, sum(math.dist(p, q) for p, q in zip(caminho, caminho[1:])), self.barra[1],
                                         self._ao_longo(caminho, t - self.barra[1] / 2, t + self.barra[1] / 2), face, espessura=self.barra[2],
                                         medida=f" {self.barra[0]}"))
            d = v["condutor_d"]
            raio, pe = math.pi * d / LADOS / (2 * math.sin(math.pi / LADOS)), b.piso + DO_PISO - b.origem[2]                # o polígono com o perímetro do tubo
            x = self.eixo_do_condutor
            for t in ts if fundo - pe > d else ():
                volta = [(t + raio * math.cos(g), x + raio * math.sin(g)) for g in (2 * math.pi * k / LADOS for k in range(LADOS + 1))]
                saida.append(ar.Arremate(ar.CONDUTOR, pavimento_id, fundo - pe, math.pi * d, [(self._p(*p, fundo), self._p(*q, fundo), self._p(*q, pe), self._p(*p, pe))
                                                                                             for p, q in zip(volta, volta[1:])], face, espessura=ESPESSURA, medida=f" Ø{1000 * d:.0f}"))
        return saida


def _nos_pilares(t0: float, t1: float, pilares, cada: float, d: float) -> list[float]:
    """Onde ficam os condutores: nos pilares das pontas e nos mais perto da divisão igual entre eles, até nenhum vão passar de `cada`. Sem pilares, nas
    pontas da calha."""
    borda = d / 2 + 0.05
    ts = sorted({round(min(max(t, t0 + borda), t1 - borda), 4) for t in pilares if t0 - JUNTO_DO_PILAR <= t <= t1 + JUNTO_DO_PILAR})
    if len(ts) < 2:
        a, b = t0 + borda, t1 - borda
        n = max(1, math.ceil((b - a) / cada - 1e-6))
        return [a + (b - a) * i / n for i in range(n + 1)]
    a, b = ts[0], ts[-1]
    for n in range(max(1, math.ceil((b - a) / cada - 1e-6)), len(ts)):
        escolhidos = sorted({min(ts, key=lambda t, alvo=a + (b - a) * i / n: abs(t - alvo)) for i in range(n + 1)})
        if max(q - p for p, q in zip(escolhidos, escolhidos[1:])) <= cada + 1e-6:
            return escolhidos
    return ts
