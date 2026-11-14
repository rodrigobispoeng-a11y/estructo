"""P.6i3d2: esforços dos pilares por combinação levados ao centro da base da sapata, com o peso próprio e o reaterro,
e as verificações do solo por combinação. Sem Qt; kN, m, kPa.

Convenções (as do contrato dos blocos, `fundacoes.blocos.contrato.Esforcos`, e as do SapataCalc, mesmo autor):
- os esforços chegam no pé de cada pilar (topo da sapata, ação do pilar na fundação), nos eixos globais da planta;
  N > 0 é compressão, My > 0 comprime o lado +x e Mx > 0 comprime o lado −y;
- `para_local` gira os vetores (Vx, Vy) e (Mx, My) para o sistema local da sapata (x ao longo de B), ângulo θ da
  sapata: v_local = R(−θ)·v_global;
- transporte ao centro do fundo da base (estática; SapataCalc, `auditoria.resultante`): com (x, y) o eixo do pilar em
  relação ao centro da base e z a altura do pé do pilar acima do fundo (h1),
      My = Σ(My + N·x + Vx·z),   Mx = Σ(Mx − N·y − Vy·z),   ex = My/N,   ey = −Mx/N;
- o peso próprio (volume · γc · fator da combinação) atua no centroide do volume (a plataforma fora do centro desloca
  a resultante: SapataCalc, `analysis.resultant`);
- o reaterro (volume de solo sobre a sapata · γ · fator do peso próprio) entra só na pressão bruta no solo, admitido
  centrado (como no SapataCalc); a área comprimida mínima usa o contato sem o reaterro (a favor da segurança).

Verificações (`contato`): área comprimida mínima nas combinações de cálculo (ELU) e características (NBR 6122:2022,
7.6.2) e pressão de borda × σadm nas características (7.6.2; × 1,15 com o vento como ação variável principal, 6.3.2).
As combinações frequentes e quase permanentes não são verificadas aqui (ficam para o recalque).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import contato as ct

NATUREZA = {cb.ELU: "cálculo", cb.CARACTERISTICA: "característica"}   # as demais finalidades não se verificam aqui


@dataclass(frozen=True)
class AcaoPilar:
    pilar: str
    esforcos: Esforcos        # no sistema local da sapata
    x: float                  # m, eixo do pilar em relação ao centro da base
    y: float
    z: float                  # m, pé do pilar acima do fundo da base


@dataclass(frozen=True)
class Resultante:
    """No centro do fundo da base, sistema local. `peso_proprio` e `reaterro` já com o fator da combinação; reaterro
    None = desconhecido (sem Df)."""
    N: float
    Hx: float
    Hy: float
    Mx: float
    My: float
    peso_proprio: float = 0.0
    reaterro: float | None = None

    @property
    def ex(self) -> float | None:
        return self.My / self.N if self.N > 0 else None          # sem compressão não há excentricidade

    @property
    def ey(self) -> float | None:
        return -self.Mx / self.N if self.N > 0 else None


def para_local(e: Esforcos, angulo: float) -> Esforcos:
    c, s = math.cos(angulo), math.sin(angulo)
    return Esforcos(e.N, c * e.Vx + s * e.Vy, -s * e.Vx + c * e.Vy, c * e.Mx + s * e.My, -s * e.Mx + c * e.My, e.T)


def resultante(acoes, peso_proprio: float = 0.0, centroide: tuple[float, float] = (0.0, 0.0),
               reaterro: float | None = None) -> Resultante:
    """Soma das ações (já no sistema local) e do peso próprio no centroide (x, y) em relação ao centro da base."""
    N = Hx = Hy = Mx = My = 0.0
    for a in acoes:
        e = a.esforcos
        N += e.N
        Hx += e.Vx
        Hy += e.Vy
        My += e.My + e.N * a.x + e.Vx * a.z
        Mx += e.Mx - e.N * a.y - e.Vy * a.z
    # o peso (compressão P no ponto (xc, yc)) como um pilar sem momento: My += P·xc, Mx −= P·yc
    N += peso_proprio
    My += peso_proprio * centroide[0]
    Mx -= peso_proprio * centroide[1]
    return Resultante(N, Hx, Hy, Mx, My, peso_proprio, reaterro)


# --- a sapata do modelo ---------------------------------------------------------------------------------------------
def _centro_da_base(sapata) -> tuple[float, float, float, float]:
    from estructo.modelo import sapatas as sm
    if not sm.retangular(sapata):
        raise ValueError(f"a base da sapata {sapata.nome} não é um retângulo nos eixos locais")
    u0, u1, v0, v1 = sm._caixa(sapata.contorno)
    return (u0 + u1) / 2, (v0 + v1) / 2, u1 - u0, v1 - v0


def acoes_da_sapata(edificio, pavimento_id: str, sapata, esforcos: dict) -> list[AcaoPilar]:
    """`AcaoPilar` de cada pilar da sapata com os esforços globais `esforcos` {id do pilar: Esforcos}: o eixo é o
    centroide da seção no sistema local, z = h1 (o pilar nasce no topo da plataforma). Pilar sem esforço: nenhuma ação;
    esforço de pilar que não nasce na sapata: ValueError."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import sapatas as sm
    estranhos = sorted(set(esforcos) - set(sapata.pilares))
    if estranhos:
        raise ValueError(f"{sapata.nome}: esforços de pilar que não nasce na sapata ({', '.join(estranhos)})")
    uc, vc, _B, _L = _centro_da_base(sapata)
    por_id = {p.id: p for p in edificio.pilares}
    saida = []
    for pid in sapata.pilares:
        if pid not in esforcos or pid not in por_id:
            continue
        secao = [sm.para_local(sapata, q) for q in sm.secao_do_pilar(edificio, por_id[pid], pavimento_id)]
        cx, cy = pg.centroide(secao)
        saida.append(AcaoPilar(pid, para_local(esforcos[pid], float(sapata.angulo)), cx - uc, cy - vc,
                               float(sapata.altura)))
    return saida


@dataclass(frozen=True)
class CombinacaoSapata:
    nome: str
    finalidade: str                       # ELU | característica | frequente | quase permanente (cargas dos blocos)
    esforcos: dict                        # id do pilar -> Esforcos (globais, já combinados)
    fator_peso_proprio: float = 1.0       # γ das permanentes na combinação
    vento_principal: bool = False


def combinacoes_dos_casos(combs, casos) -> list[CombinacaoSapata]:
    """P.6i3d5b: `CombinacaoSapata` das combinações geradas pelos casos característicos (`blocos.cargas.gerar`, com o
    peso próprio): os esforços combinados por pilar, o γ do peso próprio da combinação e o vento como ação principal
    na característica (parcela de vento com fator 1). Só ELU e característica (as demais não se verificam aqui)."""
    tipos = {c.nome: c.tipo for c in casos}
    saida = []
    for c in combs:
        if c.finalidade not in NATUREZA:
            continue
        vento = (c.finalidade == cb.CARACTERISTICA
                 and any(tipos.get(p.caso) == cb.VENTO and abs(p.fator - 1.0) < 1e-9 for p in c.parcelas))
        car = c.carregamento
        saida.append(CombinacaoSapata(c.nome, c.finalidade, dict(car.esforcos),
                                      float(car.fator_peso_proprio) if car.com_peso_proprio else 1.0, vento))
    return saida


def combinacoes_da_analise(combs, acoes: dict, tipos: dict) -> list[CombinacaoSapata]:
    """`CombinacaoSapata` das combinações da análise (`analitico.combinacoes.CombinacaoAnalise`) com as ações na
    fundação (`acoes_na_fundacao`: combinação -> {pilar: Esforcos}). O fator do peso próprio é o γ das parcelas
    permanentes (1,4 desfavorável, 1,0 favorável; 1,0 sem permanente); o vento é a ação principal na característica
    quando entra com fator 1 (o secundário entra com ψ0 < 1)."""
    saida = []
    for c in combs:
        perm = [f for n, f in c.parcelas if tipos.get(n) in (cb.PERMANENTE, cb.MISTO)]
        vento = (c.finalidade == cb.CARACTERISTICA
                 and any(tipos.get(n) == cb.VENTO and abs(f - 1.0) < 1e-9 for n, f in c.parcelas))
        saida.append(CombinacaoSapata(c.nome, c.finalidade, dict(acoes.get(c.nome, {})),
                                      max(perm) if perm else 1.0, vento))
    return saida


@dataclass(frozen=True)
class ResultadoSolo:
    combinacao: CombinacaoSapata
    natureza: str | None                  # "cálculo", "característica" ou None (não verificada aqui)
    resultante: Resultante
    contato: ct.Contato | None            # sem o reaterro (área comprimida, armaduras); None se não houver contato
    contato_solo: ct.Contato | None       # com o reaterro (pressão bruta no solo)
    verificacoes: tuple = ()
    motivo: str = ""


def verificar_sapata(edificio, pavimento_id: str, sapata, combinacoes, gama_c: float,
                     gama_reaterro: float) -> list[ResultadoSolo]:
    """Resultante, contato rígido e verificações do solo da sapata retangular em cada combinação. `gama_c` e
    `gama_reaterro` (kN/m³) vêm dos critérios (`peso_especifico_concreto_armado`, `sapatas_gama_reaterro`)."""
    from estructo.modelo import sapatas as sm
    uc, vc, B, L = _centro_da_base(sapata)
    volume = sm.volume_da_sapata(edificio, pavimento_id, sapata)
    gu, gv = sm.centroide_da_sapata(edificio, pavimento_id, sapata)
    v_solo = sm.volume_do_reaterro(edificio, pavimento_id, sapata)
    sigma = getattr(sapata, "tensao_admissivel", None)
    saida = []
    for comb in combinacoes:
        f = float(comb.fator_peso_proprio)
        acoes = acoes_da_sapata(edificio, pavimento_id, sapata, comb.esforcos)
        r = resultante(acoes, volume * gama_c * f, (gu - uc, gv - vc),
                       None if v_solo is None else v_solo * gama_reaterro * f)
        natureza = NATUREZA.get(comb.finalidade)
        contato = contato_solo = None
        motivo = ""
        try:
            contato = ct.resolver(B, L, r.N, r.My / r.N if r.N > 0 else 0.0, -r.Mx / r.N if r.N > 0 else 0.0)
        except ValueError as erro:
            motivo = str(erro)
        if contato is not None and r.reaterro is not None:
            n = r.N + r.reaterro
            contato_solo = ct.resolver(B, L, n, r.My / n, -r.Mx / n)
        verificacoes: tuple = ()
        if natureza is not None:
            fonte = "NBR 6122:2022, 7.6.2"
            if contato is None:
                area = ct.Verificacao("Área comprimida mínima", False, 0.0, ct.AREA_MINIMA[natureza], fonte)
                pressao = ct.Verificacao("Pressão de borda × σadm", None, None, None, fonte)
            else:
                area = ct.verificar_area(contato, natureza)
                if natureza == "característica" and sigma is not None and contato_solo is None:
                    pressao = ct.Verificacao("Pressão de borda × σadm", None, None, None, fonte)
                    motivo = "informe a cota de apoio Df da sapata para o peso do reaterro (pressão bruta no solo)"
                else:
                    pressao = ct.verificar_pressao(contato_solo or contato, sigma, comb.vento_principal, natureza)
            verificacoes = (area, pressao)
        saida.append(ResultadoSolo(comb, natureza, r, contato, contato_solo, verificacoes, motivo))
    return saida
