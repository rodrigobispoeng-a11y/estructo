"""Flexão da laje maciça por metro de largura, armaduras mínimas e escolha de bitola e espaçamento (fatia 1 de lajes).
Sem Qt; kN·m/m, m, cm²/m.

- Flexão: motor de vigas (`vigas.flexao.dimensionar_md`, NBR 6118:2023 17.2, com os testes de oráculo dele) numa
  seção retangular bw = 1,00 m × h; Md da envoltória de ELU (`esforcos.momentos`).
- Altura útil por camada: positivo principal embaixo, d = h − c − φ/2; secundário por cima dele,
  d = h − c − φp − φs/2; negativos, d = h − c − φ/2 (c = cobrimento nominal da laje, Tabela 7.2).
- Mínimas, NBR 6118:2023 19.3.3.2 e Tabela 19.1 (ρs = As/(bw·h), ρmín da Tabela 17.3):
  principal de laje em uma direção ρs ≥ ρmín; secundária As/s ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín;
  positivas de laje em duas direções ρs ≥ 0,67·ρmín; negativa de borda sem continuidade ρs ≥ 0,67·ρmín.
- Detalhamento, NBR 6118:2023 20.1 (com a Emenda 1:2026): φ ≤ h/8; principal e negativos com s ≤ mín(2h; 20 cm);
  secundária com s ≤ 33 cm.
- Escolha: a menor bitola da lista dos critérios que dá s ≥ s mínimo (critério), com s = área da barra/As em cm
  inteiros para baixo, limitado ao máximo; nenhuma dá: a maior bitola permitida no s mínimo, com aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.normas import materiais_6118 as pm6118
from estructo.vigas import acao_local as al
from estructo.vigas import flexao as fx
from estructo.vigas.parametros import rho_min_tabela

PRINCIPAL, SECUNDARIA, POSITIVA_2D, NEGATIVA_BORDA = ("positivo principal", "positivo secundário", "positivo",
                                                      "negativo de borda")
NEGATIVA_CONTINUIDADE = "negativo de continuidade"
NEGATIVA_PILAR = "negativo sobre pilar"       # L.7c1 (D-1031): laje lisa maciça, linha dos pilares internos
# FR.5c1 (procedimento França 9501, D-1240): malha de cima corrida de viga a viga na casa de máquinas
MALHA_SUPERIOR = "malha superior"
INFERIOR, SUPERIOR = "inferior", "superior"


@dataclass(frozen=True)
class ParametrosLaje:
    fck: float                       # MPa
    cobrimento: float                # m, da laje
    fyk: float = 500.0
    bitolas: tuple = (5.0, 6.3, 8.0, 10.0, 12.5)     # mm
    espacamento_minimo: float = 0.10                  # m
    negativo_de_borda: bool = True
    # fatia 4 (22/11/2026, Eng. Rodrigo: «as faixas sempre que possível devem ser homogeneizadas»): as demais faixas
    # só ganham armadura própria quando economizam ao menos esta fração do aço da direção e são largas o bastante
    faixas_economia_minima: float = 0.10
    faixas_largura_minima: float = 1.00             # m
    # padrão de armação do escritório (prancha 016, D-960; 28/11/2026): espaçamentos só da série (cm, vazio = qualquer
    # cm inteiro) e a menor bitola do negativo (mm, 0 = a menor da lista)
    espacamentos: tuple = ()
    bitola_minima_negativo: float = 0.0
    # D-1030 (comparação de aço com o TQS, 29/11/2026): menor espaçamento das barras de ø5 (m; 0 = o geral). Nos arranjos
    # permitidos do TQS do edifício de teste (PRJ-0001.INL) o ø5 só entra a c/15 e c/20; abaixo disso vai o ø6,3
    espacamento_minimo_phi5: float = 0.0
    # D-1032 (decisão do Eng. Rodrigo, 29/11/2026): fração de ρmín da mínima do negativo de borda sem continuidade;
    # 1,0 = ρmín como o TQS (critério `lajes_negativo_borda_minima`), 0,67 = o mínimo da Tabela 19.1
    minima_borda: float = 0.67
    # FR.3b2 (procedimento França 9074, D-1163): forças do balancim, gancho e impacto da viga de borda (critérios
    # `vigas_acao_local_*`); a ação vem do apoio (`painel.Apoio.acao_local`)
    acao_local: al.ParametrosAcaoLocal = al.PADRAO
    # FR.5b (procedimento França 9503, D-1169): menor bitola do positivo (mm, 0 = a menor da lista; o processamento põe
    # o critério `lajes_garagem_bitola_minima` nas áreas de circulação de veículos) e espaçamento do positivo restrito a
    # (s_min, s_max) em m (vazio = a regra geral; critério `lajes_positivo_espacamento_franca`)
    bitola_minima_positivo: float = 0.0
    positivo_espacamento: tuple = ()
    # FR.5c1 (procedimento França 9501, D-1240): armadura mínima (cm²/m) de cada face e direção da malha dupla da casa de
    # máquinas (0 = sem malha dupla; o processamento põe o critério `lajes_conferencia_casa_maquinas_as` no pavimento
    # «Casa de Máquinas» com `lajes_casa_maquinas_malha_dupla` ligado)
    malha_dupla: float = 0.0
    # TR.5b (D-1451, critério `lajes_trelicada_tolerancia_ln` = «Tolerância da LN» do TQS, LJT_PERCEMAXLNCIS): fração da
    # altura da seção que o banzo superior da treliça pode ficar abaixo da LN e ainda colaborar no cortante (momento
    # positivo); None = a treliça não colabora (a verificação antiga, só VRd1)
    trelicada_tolerancia_ln: float | None = None
    # VI.11c2v (D-2430, critério `lajes_materiais_kgf_tqs`): o As de flexão com fck e fyk de classe em kgf/cm² como o
    # TQS (C30 = 29,42 MPa, CA-50 = 490,3 MPa; `normas.materiais_6118.fck_kgf_tqs`); ρmín, ancoragem e cortante com os
    # valores da classe
    materiais_kgf_tqs: bool = False

    @property
    def fck_flexao(self) -> float:
        """MPa: o fck do As de flexão (D-2430)."""
        return pm6118.fck_kgf_tqs(self.fck) if self.materiais_kgf_tqs else self.fck

    @property
    def fyk_flexao(self) -> float:
        """MPa: o fyk do As de flexão (D-2430)."""
        return pm6118.fyk_kgf_tqs(self.fyk) if self.materiais_kgf_tqs else self.fyk


def _texto_minima_borda(par) -> str:
    """A origem da mínima do negativo de borda na memória (D-1032)."""
    if par.minima_borda >= 1.0 - 1e-9:
        return "ρs ≥ ρmín (como o TQS; a Tabela 19.1 permite 0,67·ρmín na borda sem continuidade, D-1032)"
    return f"Tabela 19.1: borda sem continuidade, ρs ≥ {par.minima_borda:.2f}·ρmín".replace(".", ",")


# série de espaçamentos do escritório (cm): os da prancha 016 (C/10, C/12, C/15, C/20) e, acima de 20 cm (só a
# secundária de uma direção chega lá, s ≤ 33 cm pela 20.1), os de 5 em 5 cm até o máximo (D-960, hipótese)
SERIE_ESCRITORIO = (10.0, 12.0, 15.0, 20.0, 25.0, 30.0, 33.0)


@dataclass
class Camada:
    papel: str
    direcao: str                 # direção das barras
    face: str
    lado: str = ""               # negativo de borda: o lado
    md: float = 0.0              # kN·m/m
    d: float = 0.0               # m
    as_calc: float = 0.0         # cm²/m
    as_min: float = 0.0          # cm²/m
    regra_min: str = ""
    bitola: float = 0.0          # mm
    espacamento: float = 0.0     # m
    s_max: float = 0.0           # m
    avisos: list = field(default_factory=list)

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def as_efetiva(self) -> float:
        """cm²/m da bitola e do espaçamento adotados."""
        return area_barra(self.bitola) / self.espacamento if self.espacamento > 0 else 0.0

    @property
    def ok(self) -> bool:
        return self.as_efetiva >= self.as_necessaria - 1e-9


@dataclass
class DimensionamentoLaje:
    painel: object
    momentos: object
    parametros: ParametrosLaje
    camadas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    def camada(self, papel: str, lado: str = "") -> Camada | None:
        return next((c for c in self.camadas if c.papel == papel and c.lado == lado), None)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.camadas)


def area_barra(bitola_mm: float) -> float:
    """cm²: π·φ²/4 (φ nominal)."""
    return math.pi * (bitola_mm / 10.0) ** 2 / 4.0


def as_flexao(md: float, h: float, d: float, fck: float, fyk: float) -> float:
    """cm²/m para Md (kN·m/m) numa faixa de 1 m: motor de vigas (17.2). Md nulo: zero."""
    if md <= 1e-9:
        return 0.0
    r = fx.dimensionar_md(1.0, h, h - d, fck, md, fyk)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ValueError(f"Md = {md:.2f} kN·m/m não cabe na laje de h = {h * 100:g} cm com armadura simples")
    return float(r.as_calc)


def escolher(as_nec: float, s_max: float, phi_max: float, par: ParametrosLaje,
             face: str = "") -> tuple[float, float, list]:
    """(bitola mm, espaçamento m, avisos).

    Padrão de armação do escritório (prancha 016, D-960, 28/11/2026):
    - com `par.espacamentos`, o espaçamento é o maior valor da série que não passa do calculado nem do máximo
      (arredondado para baixo: mais aço, a favor da segurança);
    - na face de cima (negativos), só bitolas de `par.bitola_minima_negativo` para cima, se alguma couber em φ ≤ h/8
      (20.1); senão volta à lista inteira; na de baixo (positivos), o mesmo com `par.bitola_minima_positivo` (FR.5b,
      garagem);
    - FR.5b (procedimento França 9503, D-1169): com `par.positivo_espacamento` = (s_min, s_max), o positivo fica entre
      os dois (cm inteiro, sem a série do escritório), na menor bitola em que cabe; se nenhuma couber, volta à regra
      geral com aviso."""
    permitidas = [b for b in sorted(par.bitolas) if b <= phi_max + 1e-9] or [min(par.bitolas)]
    if face == SUPERIOR and par.bitola_minima_negativo > 0:
        permitidas = [b for b in permitidas if b >= par.bitola_minima_negativo - 1e-9] or permitidas
    if face == INFERIOR and par.bitola_minima_positivo > 0:
        permitidas = [b for b in permitidas if b >= par.bitola_minima_positivo - 1e-9] or permitidas
    s_min_cm = round(par.espacamento_minimo * 100)
    franca = []
    if face == INFERIOR and par.positivo_espacamento:
        f_min = max(round(par.positivo_espacamento[0] * 100), s_min_cm)
        f_max = min(round(par.positivo_espacamento[1] * 100), math.floor(s_max * 100 + 1e-9))
        for b in permitidas:
            s_cm = min(math.floor(area_barra(b) / as_nec * 100 + 1e-9), f_max)
            if s_cm >= f_min:
                return b, s_cm / 100.0, []
        franca = [f"As = {as_nec:.2f} cm²/m não cabe com s de {f_min} a {f_max} cm (França 9503): regra geral"]
    for b in permitidas:
        s_cm = min(math.floor(area_barra(b) / as_nec * 100 + 1e-9), math.floor(s_max * 100 + 1e-9))
        if par.espacamentos:
            s_cm = max((v for v in par.espacamentos if v <= s_cm + 1e-9), default=0)
        # D-1030: o ø5 só a partir do espaçamento mínimo dele (como os arranjos do TQS); abaixo, a bitola seguinte
        s_min_b = max(s_min_cm, round(par.espacamento_minimo_phi5 * 100)) if abs(b - 5.0) < 1e-9 and b != permitidas[-1] \
            else s_min_cm
        if s_cm >= s_min_b:
            return b, s_cm / 100.0, franca
    b = permitidas[-1]
    return b, s_min_cm / 100.0, franca + [f"As = {as_nec:.2f} cm²/m não cabe com φ ≤ {phi_max:g} mm e s ≥ {s_min_cm} cm"]


_TEXTO_MALHA = "casa de máquinas: malha dupla, procedimento França 9501 (D-1240)"


def _com_malha(as_min: float, regra: str, par: ParametrosLaje) -> tuple[float, str]:
    """FR.5c1 (D-1240): na casa de máquinas a mínima do positivo sobe para a da malha dupla (`par.malha_dupla`)."""
    if par.malha_dupla > as_min:
        return par.malha_dupla, _TEXTO_MALHA
    return as_min, regra


def _camada(papel, direcao, face, md, h, d, as_min, regra, s_max, phi_max, par, lado="") -> Camada:
    c = Camada(papel, direcao, face, lado, md, d, as_flexao(md, h, d, par.fck_flexao, par.fyk_flexao), as_min, regra, s_max=s_max)
    c.bitola, c.espacamento, c.avisos = escolher(c.as_necessaria, s_max, phi_max, par, face)
    return c


def dimensionar(painel, mom, par: ParametrosLaje) -> DimensionamentoLaje:
    """As camadas da laje: positivo principal e secundário (uma direção) ou os dois positivos (duas direções) e os
    negativos de borda dos quatro lados (todos sem continuidade nesta fatia)."""
    h, c = painel.h, par.cobrimento
    ac = h * 1.0 * 1e4                         # cm² por metro de largura
    rho = rho_min_tabela(par.fck)
    phi_max = h * 1000 / 8                     # mm (20.1)
    s_principal = min(2 * h, 0.20)
    res = DimensionamentoLaje(painel, mom, par)
    dp, ds = painel.direcao_principal, painel.direcao_secundaria
    # 1ª estimativa da altura útil com a menor bitola; refaz com a adotada (uma volta basta: d só cresce/diminui mm)
    phi_p = phi_s = min(par.bitolas)
    for _ in range(2):
        d1 = h - c - phi_p / 2000
        d2 = h - c - phi_p / 1000 - phi_s / 2000
        if painel.uma_direcao:
            p = _camada(PRINCIPAL, dp, INFERIOR, mom.positivo[dp], h, d1, *_com_malha(rho * ac,
                        "Tabela 19.1: ρs ≥ ρmín", par), s_principal, phi_max, par)
            as_sec_min = max(0.2 * p.as_efetiva, 0.9, 0.5 * rho * ac)
            s = _camada(SECUNDARIA, ds, INFERIOR, mom.positivo[ds], h, d2, *_com_malha(as_sec_min,
                        "Tabela 19.1: ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín", par), 0.33, phi_max, par)
        else:
            p = _camada(POSITIVA_2D, dp, INFERIOR, mom.positivo[dp], h, d1, *_com_malha(0.67 * rho * ac,
                        "Tabela 19.1: ρs ≥ 0,67·ρmín", par), s_principal, phi_max, par)
            s = _camada(POSITIVA_2D, ds, INFERIOR, mom.positivo[ds], h, d2, *_com_malha(0.67 * rho * ac,
                        "Tabela 19.1: ρs ≥ 0,67·ρmín", par), s_principal, phi_max, par)
        if (p.bitola, s.bitola) == (phi_p, phi_s):
            break
        phi_p, phi_s = p.bitola, s.bitola
    res.camadas = [p, s]
    if s.bitola > p.bitola:
        # Manual de boas práticas (Nakajima, Martins e Martins, 2025), montagem das lajes: a bitola maior vai na camada
        # de baixo, montada primeiro; aqui a de baixo é a principal (d1)
        res.avisos.append(f"{s.papel} ø{s.bitola:g} maior que a {p.papel} ø{p.bitola:g}, que fica embaixo: conferir a "
                          "ordem das camadas (boas práticas: bitola maior montada primeiro)")
    malhas = {}
    if par.malha_dupla > 0:
        # FR.5c1 (procedimento França 9501, D-1240): malha de cima nas duas direções, corrida de viga a viga, com a
        # mínima da casa de máquinas; d da camada de cima de baixo para cima (a de cima na direção secundária)
        for direcao in (dp, ds):
            phi_m = min(par.bitolas)
            for _ in range(2):
                d_m = h - c - phi_m / 2000 if direcao == ds else h - c - phi_m / 1000 - phi_m / 2000
                m = _camada(MALHA_SUPERIOR, direcao, SUPERIOR, 0.0, h, d_m, par.malha_dupla,
                            _TEXTO_MALHA, s_principal, phi_max, par)
                if m.bitola == phi_m:
                    break
                phi_m = m.bitola
            malhas[direcao] = m
            res.camadas.append(m)
    if par.negativo_de_borda:
        for lado in ("y0", "y1", "x0", "x1"):
            if painel.apoios[lado].vizinha_id:          # com laje vizinha: negativo de continuidade (fatia 3)
                continue
            if painel.apoios[lado].livre:               # L.10n7b (D-507): borda livre, sem negativo de borda (20.2)
                continue
            direcao = "y" if lado.startswith("y") else "x"      # barras perpendiculares à borda
            phi_n = min(par.bitolas)
            md_borda, regra = mom.negativo.get(lado, 0.0), _texto_minima_borda(par)
            acao = painel.apoios[lado].acao_local
            if acao:
                # FR.3b2 (D-1163): balancim, gancho ou impacto na viga da borda; o negativo de borda leva o maior entre
                # o momento da grelha e o da ação local (verificação local, `vigas.acao_local`; na laje o gancho é F/2)
                md_borda = max(md_borda, al.momento(acao, par=par.acao_local, viga=False))
                regra += f"; {acao.lower()} na viga da borda (D-1163)"
                if h < par.acao_local.h_laje_minimo - 1e-9:
                    res.avisos.append(f"{NEGATIVA_BORDA} {lado}: {acao.lower()} com h = {h * 100:.0f} cm, menor que "
                                      f"{par.acao_local.h_laje_minimo * 100:.0f} cm (D-1163)")
            for _ in range(2):
                n = _camada(NEGATIVA_BORDA, direcao, SUPERIOR, md_borda, h, h - c - phi_n / 2000,
                            par.minima_borda * rho * ac, regra, s_principal,
                            phi_max, par, lado=lado)
                if n.bitola == phi_n:
                    break
                phi_n = n.bitola
            m = malhas.get(direcao)
            if m is not None and m.as_efetiva >= n.as_necessaria - 1e-9:
                # FR.5c1 (D-1240): a malha de cima entra na viga com a mesma dobra do negativo de borda e já dá o As
                # dele: o negativo de borda sai (sem aço sobrando, regra 0)
                res.avisos.append((f"{NEGATIVA_BORDA} {lado}: As = {n.as_necessaria:.2f} cm²/m atendido pela "
                                   f"{MALHA_SUPERIOR} ({m.as_efetiva:.2f} cm²/m) da casa de máquinas (D-1240)")
                                  .replace(".", ","))
                continue
            res.camadas.append(n)
    for cam in res.camadas:
        res.avisos += [f"{cam.papel} {cam.lado}".strip() + f": {a}" for a in cam.avisos]
    return res


def dimensionar_continuidade(pa, lado_a: str, ma: float, pb, lado_b: str, mb: float, par: ParametrosLaje) -> Camada:
    """Negativo sobre a viga comum às lajes `pa` (lado `lado_a`) e `pb` (lado `lado_b`), fatia 3 (22/11/2026):
    - Md = o maior dos dois negativos da grelha no apoio (hipótese conservadora da D-443; a NBR 6118:2023 14.7.6.2
      admite compatibilizar os momentos de forma aproximada);
    - d com a menor espessura das duas lajes;
    - mínima da Tabela 19.1 para armadura negativa: ρs ≥ ρmín (ρmín da Tabela 17.3) sobre a MAIOR espessura das duas
      (D-667, decisão do Eng. Rodrigo em 27/11/2026: a barra atravessa as duas lajes; como o IBRACON v. 1, B07 ex. 12);
    - s ≤ mín(2h; 20 cm) e φ ≤ h/8 (20.1)."""
    h = min(pa.h, pb.h)
    c = par.cobrimento
    rho = rho_min_tabela(par.fck)
    ac = max(pa.h, pb.h) * 1.0 * 1e4           # cm² por metro, na laje mais grossa (D-667)
    phi_max = h * 1000 / 8
    s_max = min(2 * h, 0.20)
    direcao = "y" if lado_a.startswith("y") else "x"
    phi = min(par.bitolas)
    for _ in range(2):
        cam = _camada(NEGATIVA_CONTINUIDADE, direcao, SUPERIOR, max(ma, mb), h, h - c - phi / 2000, rho * ac,
                      "Tabela 19.1: armadura negativa, ρs ≥ ρmín na laje mais grossa (D-667)", s_max, phi_max, par, lado=lado_a)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    return cam
