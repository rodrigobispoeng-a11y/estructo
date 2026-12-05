"""Q.5h6: conferência do CSFM contra ensaios de blocos sobre estacas. Sem Qt; kN, m, MPa.

Monta cada modelo de ensaio (tabela de geometria, materiais medidos e carga de ruptura) no CSFM 2D (2 estacas) ou 3D
(2 ou 4 estacas) e devolve a carga última prevista ao lado da do ensaio e da do modelo de bielas e tirantes de Blévot.

Hipóteses de comparação (não mudam o projeto):
- materiais com os valores MEDIDOS e sem coeficientes de segurança: γc = γs = 1 e αcc = 1 (comparar previsão com
  ensaio pede a resistência média, como na validação do próprio livro do CSFM, Kaufmann et al. 2020, cap. 5); ηfc
  (eq. 3.1) e kc2 (Fig. 3.1e) continuam, porque fazem parte do modelo;
- fct e Ec medidos quando o ensaio traz; senão 0,3·fc^(2/3) e Ecs da NBR 6118:2023 (8.2.5 e 8.2.8) com fc no lugar
  de fck;
- estaca quadrada: no 2D entra com o lado (largura no plano da seção); no 3D pelo círculo de mesma área
  (D = 2·l/√π, D-251), como no resto do Q.5;
- o tirante é uma camada na cota d' (média das camadas do ensaio), As por direção; a armadura secundária (estribos,
  malha de pele) fica de fora, como na fatia 2D/3D (o lado seguro para a carga do tirante). Exceção (Q.5h6d): nos
  blocos de 4 estacas de Blévot e Frémy (1967) a malha central e as barras nas diagonais fazem parte do sistema de
  tirantes ensaiado e entram numa segunda camada (`as_malha`, `as_diag`, D-714).
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, replace
from pathlib import Path

from estructo.fundacoes.blocos import csfm as cs
from estructo.fundacoes.blocos import csfm_bloco as cb
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
from estructo.normas import materiais_6118 as mt


@dataclass(frozen=True)
class Ensaio:
    """Um modelo de ensaio. Estacas: 2 (no eixo x, a ±e/2), 3 (vértices de um triângulo equilátero de lado e, centrado,
    um vértice em +y; As por lado) ou 4 (nos cantos de um quadrado de lado e)."""
    id: str
    fonte: str                      # autor, ano, página/tabela
    n_estacas: int                  # 2, 3 ou 4
    L: float                        # m, comprimento do bloco em x
    B: float                        # m, largura do bloco em y
    H: float                        # m, altura do bloco
    e: float                        # m, distância entre eixos de estacas
    D: float                        # m, diâmetro da estaca (quadrada: lado; ver `estaca_quadrada`)
    ax: float                       # m, pilar em x
    ay: float                       # m, pilar em y
    As: float                       # m², tirante por direção (2 estacas: o tirante todo; 4: os dois lados da direção)
    d_linha: float                  # m, cota do eixo do tirante a partir do fundo
    fc: float                       # MPa, resistência média medida à compressão
    fy: float                       # MPa, escoamento medido do tirante
    Pu: float                       # kN, carga de ruptura do ensaio
    fu: float | None = None         # MPa, resistência medida do tirante (None: 1,08·fy)
    fct: float | None = None        # MPa, tração medida (None: 0,3·fc^(2/3))
    Ec: float | None = None         # MPa (None: Ecs da NBR 6118 com fc)
    phi: float = cb.PHI_TIRANTE     # m, bitola do tirante
    estaca_quadrada: bool = False
    cobrimento: float = 0.02        # m, cobrimento lateral da barra (só encurta o tirante)
    ruptura: str = ""               # modo de ruptura relatado no ensaio
    borda: float | None = None      # m, 3 estacas: do centro da estaca à face do bloco (lados e cantos cortados)
    as_malha: float = 0.0           # m², 4 estacas: malha central por direção (Blévot e Frémy 1967, «quadrillage»)
    n_malha: int = 0                # barras da malha central por direção
    as_diag: float = 0.0            # m², 4 estacas: barras em cada diagonal (Blévot e Frémy 1967, «diagonales»)
    phi2: float | None = None       # m, bitola da malha ou das diagonais (None: phi)
    d_linha2: float | None = None   # m, cota do eixo da malha ou das diagonais (None: d_linha)


def concreto_medio(en: Ensaio) -> cs.Concreto:
    """Concreto com os valores medidos e sem coeficientes (γc = 1, αcc = 1)."""
    Ec = en.Ec if en.Ec is not None else mt.ecs(en.fc)             # NBR 6118:2023, 8.2.8 (granito, αE = 1,0)
    fct = en.fct if en.fct is not None else 0.3 * en.fc ** (2 / 3)  # NBR 6118:2023, 8.2.5 (fct,m)
    return cs.Concreto(en.fc, gama_c=1.0, alfa_cc=1.0, Ec=Ec, fctm=fct)


def aco_medio(en: Ensaio) -> cs.Aco:
    """Aço com os valores medidos e sem coeficiente (γs = 1)."""
    return cs.Aco(fyk=en.fy, ftk=en.fu if en.fu is not None else 1.08 * en.fy, gama_s=1.0)


def diametro(en: Ensaio) -> float:
    """Diâmetro equivalente: estaca quadrada de lado l → círculo de mesma área, D = 2·l/√π (D-251)."""
    return 2 * en.D / math.sqrt(math.pi) if en.estaca_quadrada else en.D


def contorno_3_estacas(e: float, c: float) -> tuple[tuple[float, float], ...]:
    """Bloco triangular de cantos cortados (Miguel 2000, fig. 4.1 e 4.2): os três lados paralelos aos lados do
    triângulo das estacas e os três cortes normais à direção do centro à estaca, todos a `c` dos centros das estacas.
    Hexágono pela interseção das seis retas n·x = dist, em ordem de ângulo da normal (anti-horário)."""
    r_in, r_out = e / (2 * math.sqrt(3)), e / math.sqrt(3)
    retas = []
    for ang in (30, 90, 150, 210, 270, 330):
        dist = (r_out + c) if ang in (90, 210, 330) else (r_in + c)
        retas.append((math.cos(math.radians(ang)), math.sin(math.radians(ang)), dist))
    pts = []
    for k in range(6):
        a1, b1, d1 = retas[k]
        a2, b2, d2 = retas[(k + 1) % 6]
        det = a1 * b2 - a2 * b1
        pts.append(((d1 * b2 - d2 * b1) / det, (a1 * d2 - a2 * d1) / det))
    return tuple(pts)


def bloco(en: Ensaio, modelo: str = "3D") -> Bloco:
    """No 2D a estaca quadrada entra com o lado (a largura dela no plano da seção é o lado); no 3D, pelo círculo de
    mesma área, que o `csfm_bloco.modelo_3d` volta a transformar no quadrado de mesmo lado."""
    D = en.D if modelo == "2D" else diametro(en)
    if en.n_estacas == 2:
        pos = ((-en.e / 2, 0.0), (en.e / 2, 0.0))
    elif en.n_estacas == 4:
        a = en.e / 2
        pos = ((-a, -a), (a, -a), (a, a), (-a, a))
    elif en.n_estacas == 3:
        r = en.e / math.sqrt(3)
        pos = ((0.0, r), (-en.e / 2, -r / 2), (en.e / 2, -r / 2))
    else:
        raise cb.ForaDoDominioCSFM(f"ensaio com {en.n_estacas} estacas: a conferência cobre 2, 3 e 4")
    if en.n_estacas == 3:
        cont = contorno_3_estacas(en.e, en.borda if en.borda is not None else en.D)
    else:
        cont = ((-en.L / 2, -en.B / 2), (en.L / 2, -en.B / 2), (en.L / 2, en.B / 2), (-en.L / 2, en.B / 2))
    est = tuple(Estaca(f"E{k}", x, y, D) for k, (x, y) in enumerate(pos, 1))
    return Bloco(en.id, cont, en.H, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(en.ax, en.ay)),),
                 fck=en.fc, fyk=en.fy, cobrimento=en.cobrimento)


def pu_blevot_tirante(en: Ensaio) -> float:
    """Carga do pilar (kN) que escoa o tirante no modelo de Blévot e Frémy (1967), com os valores medidos:
    2 estacas: Rs = N·(2e − ap)/(8d); 4 estacas, tirante sobre cada lado: Rs = N·(2e − ap)/(16d) (biela até ap/4 do
    centro do pilar; IBRACON, Concreto: Ciência e Tecnologia, v. 2, cap. 14, e Alonso, Exercícios de fundações).
    ap = lado do pilar quadrado de mesma área. Só a ruína pelo tirante: as bielas não entram. Nas 4 estacas `As` é a da
    direção (os dois lados juntos), então cada lado tem As/2 e N = (As/2)·fy·16d/(2e − ap) = As·fy·8d/(2e − ap).
    Sem o fator 1,15 de Blévot e Frémy das 2 estacas (IBRACON v. 2, eq. 14.67, adotado no projeto no Q.5k8): aqui se
    compara a previsão com a ruptura, e o 1,15 é a calibração de projeto dos mesmos ensaios."""
    if en.n_estacas not in (2, 3, 4):
        raise cb.ForaDoDominioCSFM(f"Blévot da conferência só para 2, 3 e 4 estacas (o ensaio tem {en.n_estacas})")
    d = en.H - en.d_linha
    ap = math.sqrt(en.ax * en.ay)
    if en.n_estacas == 3:
        # 3 estacas, tirante sobre os lados (IBRACON v. 2, 14.4.4): componente radial de cada biela
        # H = (N/3)·(e·√3/3 − 0,3·ap)/d, dois tirantes de lado a 30°: Rs = H/√3 → N = 3·√3·Rs·d/(e·√3/3 − 0,3·ap)
        Rs = en.As * en.fy * 1000.0
        return 3 * math.sqrt(3) * Rs * d / (en.e * math.sqrt(3) / 3 - 0.3 * ap)
    Rs = en.As * en.fy * 1000.0 if en.n_estacas == 2 else en.As / 2 * en.fy * 1000.0
    k = 8.0 if en.n_estacas == 2 else 16.0
    if en.n_estacas == 4 and en.as_diag > 0:
        # Q.5h6d, lados + diagonais (Blévot e Frémy 1967): a componente radial de cada biela, H = N·√2·(2e − ap)/(16d),
        # se reparte entre a diagonal e os dois lados a 45°: H = Rd + √2·Rs, os dois no escoamento; o braço da
        # diagonal é d2 (camada de cima) e o dos lados d: N = 16·(Rs·d + Rd·d2/√2)/(2e − ap)
        Rd = en.as_diag * en.fy * 1000.0
        d2 = en.H - (en.d_linha2 if en.d_linha2 is not None else en.d_linha)
        return 16 * (Rs * d + Rd * d2 / math.sqrt(2)) / (2 * en.e - ap)
    return Rs * k * d / (2 * en.e - ap)


@dataclass(frozen=True)
class Previsao:
    ensaio: Ensaio
    modelo: str                     # "2D" ou "3D"
    h_malha: float
    Pu_csfm: float                  # kN
    Pu_blevot: float                # kN, só o tirante
    motivo: str
    resultado: cs.Resultado

    @property
    def passou_do_pico(self) -> bool:
        """A reação caiu 5 % ou mais depois do pico, ou o cálculo chegou a um critério de parada do livro (3.6.7, D-711):
        a carga última é um colapso, não um fim de convergência."""
        return self.resultado.parou_por_criterio or self.resultado.curva[-1][1] < 0.95 * self.Pu_csfm

    @property
    def razao_csfm(self) -> float:
        """Pu,ensaio / Pu,CSFM (> 1: o CSFM fica do lado seguro)."""
        return self.ensaio.Pu / self.Pu_csfm

    @property
    def razao_blevot(self) -> float:
        return self.ensaio.Pu / self.Pu_blevot


def prever(en: Ensaio, h_malha: float, modelo: str = "2D") -> Previsao:
    c, a, b = concreto_medio(en), aco_medio(en), bloco(en, modelo)
    if modelo == "2D":
        r = cb.carga_ultima(cb.secao(b, en.d_linha), en.As, en.fc, en.fy, h_malha, concreto=c, aco=a, phi=en.phi)
    elif modelo == "3D" and en.n_estacas == 3:
        r = cb.carga_ultima_3d(b, 0.0, 0.0, en.d_linha, h_malha, phi=en.phi, concreto=c, aco=a, as_lado=en.As)
    elif modelo == "3D":
        r = cb.carga_ultima_3d(b, en.As, en.As if en.n_estacas == 4 else 0.0, en.d_linha, h_malha,
                               phi=en.phi, concreto=c, aco=a, as_malha=en.as_malha, n_malha=en.n_malha,
                               as_diag=en.as_diag, phi2=en.phi2, d_linha2=en.d_linha2)
    else:
        raise ValueError(modelo)
    return Previsao(en, modelo, h_malha, r.Pu, pu_blevot_tirante(en), r.resultado.motivo, r.resultado)


# Colunas da tabela (CSV com separador ';'): unidades de laboratório, convertidas aqui
COLUNAS = {
    "id": str, "fonte": str, "n_estacas": int,
    "L_cm": float, "B_cm": float, "H_cm": float, "e_cm": float, "D_cm": float, "ax_cm": float, "ay_cm": float,
    "As_cm2": float, "d_linha_cm": float, "phi_mm": float,
    "fc_MPa": float, "fy_MPa": float, "fu_MPa": float, "fct_MPa": float, "Ec_GPa": float,
    "Pu_kN": float, "estaca_quadrada": int, "ruptura": str, "borda_cm": float,
    "malha_cm2": float, "n_malha": int, "diag_cm2": float, "phi2_mm": float, "d_linha2_cm": float,
}


def _num(v: str, tipo):
    v = (v or "").strip().replace(",", ".")
    if v == "":
        return None
    return tipo(v)


def ler_tabela(caminho: Path) -> list[Ensaio]:
    """Lê a tabela de ensaios (CSV ';', decimal com vírgula ou ponto). Colunas vazias opcionais = None."""
    out = []
    with open(caminho, encoding="utf-8") as f:
        for lin in csv.DictReader((x for x in f if not x.lstrip().startswith("#")), delimiter=";"):
            v = {k: (_num(lin.get(k, ""), t) if t is not str else (lin.get(k) or "").strip())
                 for k, t in COLUNAS.items()}
            en = Ensaio(
                v["id"], v["fonte"], v["n_estacas"], v["L_cm"] / 100, v["B_cm"] / 100, v["H_cm"] / 100,
                v["e_cm"] / 100, v["D_cm"] / 100, v["ax_cm"] / 100, v["ay_cm"] / 100, v["As_cm2"] / 1e4,
                v["d_linha_cm"] / 100, v["fc_MPa"], v["fy_MPa"], v["Pu_kN"], fu=v["fu_MPa"], fct=v["fct_MPa"],
                Ec=v["Ec_GPa"] * 1000 if v["Ec_GPa"] is not None else None,
                estaca_quadrada=bool(v["estaca_quadrada"]), ruptura=v["ruptura"],
                borda=v["borda_cm"] / 100 if v["borda_cm"] is not None else None)
            if v["phi_mm"] is not None:
                en = replace(en, phi=v["phi_mm"] / 1000)
            if v["malha_cm2"] or v["diag_cm2"]:          # Q.5h6d: segunda camada (colunas opcionais)
                en = replace(en, as_malha=(v["malha_cm2"] or 0.0) / 1e4, n_malha=v["n_malha"] or 0,
                             as_diag=(v["diag_cm2"] or 0.0) / 1e4,
                             phi2=v["phi2_mm"] / 1000 if v["phi2_mm"] is not None else None,
                             d_linha2=v["d_linha2_cm"] / 100 if v["d_linha2_cm"] is not None else None)
            out.append(en)
    return out
