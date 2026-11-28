"""Q.6e (S1 da proposta): abertura de fissuras nos tirantes inferiores do bloco, com as forças das combinações
frequentes. Sem Qt; kN, m na entrada; φ e wk em mm, tensões em kN/cm² nas fórmulas (como `vigas.els.aberturas`).

Força de serviço: a treliça (B3) da combinação frequente (NBR 6118:2023, 11.8.3.1, ψ1), montada e resolvida como a
do ELU (`bielas.montar` + `resolver`, mesmos critérios, só as cargas dos pilares, D-206); em cada linha de tirantes
(`armacao.linhas_tirantes`: paralelos a x por y, paralelos a y por x, diagonais juntas) vale a maior tração.

Tensão no aço: o tirante é uma barra tracionada, σs = T/As,ef (sem estádio II: a força já é a do aço).

Abertura (17.3.3.2), por barra da faixa:
- wk1 = φ/(12,5·η1)·σs/Es·(4/ρri + 45), wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm, wk = mín(wk1; wk2);
- ρri = Aφ/Acri; Acri = largura × altura da região de envolvimento da barra (7,5φ para cada lado do centro, figura
  17.3), largura = mín(s; 15φ) entre barras vizinhas, altura = c + φ/2 + 7,5φ (do fundo à barra, mais 7,5φ acima).
  Hipótese: a barra da ponta da faixa sobre a estaca tem concreto dos dois lados (a faixa fica dentro do bloco), então a
  largura é a das barras internas;
- η1 da tabela 8.2 pelo aço (2,25 no CA-50), Es = 210 GPa (8.3.5), fctm de 8.2.5;
- limite da Tabela 13.4 pela classe de agressividade: padrão 0,3 mm (CAA II e III; bloco em contato com o solo),
  hipótese até o critério do edifício chegar aqui.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.concreto import ancoragem as anc

ES_KN_CM2 = 21000.0           # kN/cm², Es = 210 GPa (8.3.5)
WK_LIM_PADRAO = 0.3           # mm, Tabela 13.4, CAA II e III (hipótese do cabeçalho)


@dataclass(frozen=True)
class FissuracaoTirante:
    linha: tuple                  # chave de `armacao.linhas_tirantes`
    combinacao: str
    t: float                      # kN, tração de serviço
    n: int
    phi: float                    # mm
    s: float                      # cm, entre eixos
    sigma_s: float                # kN/cm²
    acri: float                   # cm², por barra
    rho_r: float
    wk1: float                    # mm
    wk2: float
    wk_lim: float

    @property
    def wk(self) -> float:
        return min(self.wk1, self.wk2)

    @property
    def ok(self) -> bool:
        return self.wk <= self.wk_lim + 1e-9


def _area(phi: float) -> float:
    return math.pi * (phi / 10.0) ** 2 / 4.0        # cm²


def abertura(t: float, n: int, phi: float, s: float, cobrimento: float, fck: float, fyk: float = 500.0,
             wk_lim: float = WK_LIM_PADRAO, linha: tuple = (), combinacao: str = "") -> FissuracaoTirante:
    """Abertura das fissuras de um tirante de `n` barras de φ (mm) a `s` (cm) com tração de serviço `t` (kN);
    `cobrimento` em cm (até a face da barra)."""
    if n < 1 or phi <= 0:
        raise ValueError("fissuração do tirante: diga as barras (n ≥ 1 e φ > 0)")
    eta1 = anc.eta1(fyk)
    if eta1 is None:
        raise ValueError(f"fissuração do tirante: aço de fyk {fyk:g} MPa sem η1 na tabela 8.2")
    sigma = max(t, 0.0) / (n * _area(phi))
    acri, rho, wk1, wk2 = _wk(sigma, phi, s if n > 1 else math.inf, cobrimento, fck, eta1)
    return FissuracaoTirante(linha, combinacao, t, n, phi, s, sigma, acri, rho, wk1, wk2, wk_lim)


def _wk(sigma: float, phi: float, s: float, cobrimento: float, fck: float, eta1: float
        ) -> tuple[float, float, float, float]:
    """(Acri cm², ρri, wk1 mm, wk2 mm) de 17.3.3.2 para a barra de φ (mm) a s (cm) com σs (kN/cm²): Acri = mín(s; 15φ)
    × (c + φ/2 + 7,5φ), ρri = Aφ/Acri."""
    f = phi / 10.0
    acri = min(s, 15.0 * f) * (cobrimento + f / 2.0 + 7.5 * f)
    rho = _area(phi) / acri
    base = phi / (12.5 * eta1) * sigma / ES_KN_CM2
    return acri, rho, base * (4.0 / rho + 45.0), base * 3.0 * sigma / (anc.fctm(fck) / 10.0)


def sigma_estadio2(m: float, b: float, d: float, as_t: float, alfa_e: float) -> tuple[float, float, float]:
    """(x cm, I cm⁴, σs kN/cm²) da seção retangular fissurada (estádio II, concreto à tração desprezado, aço
    homogeneizado por αe = Es/Ecs, D-291): b·x²/2 = αe·As·(d − x); I = b·x³/3 + αe·As·(d − x)²; σs = αe·M·(d − x)/I.
    M em kN·m, b e d em cm, As em cm²."""
    if as_t <= 0 or b <= 0 or d <= 0:
        raise ValueError("estádio II: diga b, d e As positivos")
    k = alfa_e * as_t / b
    x = k * (-1.0 + math.sqrt(1.0 + 2.0 * d / k))
    i = b * x ** 3 / 3.0 + alfa_e * as_t * (d - x) ** 2
    return x, i, alfa_e * 100.0 * max(m, 0.0) * (d - x) / i


def tracoes_frequentes(bloco, combinacoes, criterios=None) -> dict[tuple, tuple[float, str]]:
    """{linha: (T máxima de serviço em kN, combinação)} das combinações frequentes, pela treliça do ELU."""
    from estructo.fundacoes.blocos import bielas as bt
    from estructo.fundacoes.blocos.cargas import FREQUENTE
    from estructo.fundacoes.blocos.criterios import parametros
    crit = parametros() if criterios is None else criterios
    saida: dict[tuple, tuple[float, str]] = {}
    for c in combinacoes:
        if c.finalidade != FREQUENTE:
            continue
        so_pilares = replace(c.carregamento, com_peso_proprio=False)
        reac = crit.reacoes()(bloco, so_pilares)
        res = bt.resolver(bt.montar(bloco, so_pilares, reac, **crit.trelica(bloco)), bloco, crit.solucao_trelica)
        nos = res.modelo.nos
        for b in res.barras:
            if b.barra.tipo != "tirante" or b.forca <= 1e-9:
                continue
            (xi, yi, _), (xj, yj, _) = nos[b.barra.i].xyz, nos[b.barra.j].xyz
            if abs(yi - yj) < 1e-6:
                chave = ("x", round(yi, 6))
            elif abs(xi - xj) < 1e-6:
                chave = ("y", round(xi, 6))
            else:
                chave = ("diagonal", 0.0)
            if b.forca > saida.get(chave, (0.0, ""))[0]:
                saida[chave] = (b.forca, c.nome)
    return saida


# Tabela 13.4 (CA, ELS-W, combinação frequente): wk,lim pela classe de agressividade (a mesma de `vigas.els.CAA`)
WK_LIM_CAA = {"I": 0.4, "II": 0.3, "III": 0.3, "IV": 0.2}


def wk_limite(caa: str | None) -> float:
    """wk,lim (mm) da Tabela 13.4 pela CAA do edifício; CAA desconhecida: o menor limite (0,2 mm), hipótese
    conservadora."""
    return WK_LIM_CAA.get(str(caa or "").strip().upper(), min(WK_LIM_CAA.values()))


@dataclass(frozen=True)
class ConferenciaFissuracao:
    """Abertura das fissuras de cada linha de tirantes com a armação adotada (Q.6e na Central, BLO-21)."""
    tirantes: tuple[FissuracaoTirante, ...] = ()
    avisos: tuple[str, ...] = ()

    @property
    def excedidas(self) -> tuple[FissuracaoTirante, ...]:
        return tuple(t for t in self.tirantes if not t.ok)


def rotulo_linha(linha: tuple) -> str:
    d, pos = linha
    if d.startswith("malha"):
        return f"malha uniforme paralela a {d[-1]}"
    if d == "diagonal":
        return "tirantes diagonais"
    outro = "y" if d == "x" else "x"
    return f"tirante paralelo a {d} em {outro} = {pos:+.2f} m".replace(".", ",")


def verificar_armacao(bloco, armacao, combinacoes, criterios=None, wk_lim: float = WK_LIM_PADRAO
                      ) -> ConferenciaFissuracao:
    """Abertura das fissuras dos tirantes inferiores com as barras adotadas (`armacao.ArmacaoBloco`) e a maior tração
    de serviço de cada linha nas combinações frequentes (`tracoes_frequentes`).

    Barras de cada linha:
    - faixa sobre as estacas (peças «faixa x»/«faixa y» com a posição do tirante): todas as barras da faixa (uma ou
      duas camadas) levam a tração; espaçamento entre eixos = 1,2·D da estaca (largura da faixa, 22.7.4.1.1) dividido
      pelos vãos da camada de baixo. Hipótese conservadora: a largura do desenho (D-480, 0,8·D) dá barras mais juntas
      e Acri menor, então a da norma (mais larga) dá ρri menor e wk1 maior;
    - malha uniforme no lugar dos tirantes (peças «malha x»/«malha y», D-437): a soma das trações das linhas da
      direção na malha inteira, com o espaçamento da malha;
    - linha sem barra própria (tirante diagonal, bloco sem faixa): não verificada, com aviso.
    Altura até a barra = max(cobrimento, embutimento), a posição do tirante (D-202)."""
    from estructo.fundacoes.blocos.cargas import FREQUENTE
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    if not any(c.finalidade == FREQUENTE for c in combinacoes):
        return ConferenciaFissuracao((), ("abertura de fissuras não verificada: sem combinação frequente",))
    avisos: list[str] = []
    try:
        t_linhas = tracoes_frequentes(bloco, combinacoes, criterios)
    except (ForaDoDominio, ValueError, RuntimeError) as erro:    # treliça de serviço sem solução: aviso
        return ConferenciaFissuracao((), (f"abertura de fissuras não verificada: a treliça da combinação frequente "
                                          f"não fecha ({erro})",))
    c_cm = 100.0 * max(float(bloco.cobrimento), float(bloco.embutimento))
    fyk = float(getattr(bloco, "fyk", 500.0))
    d_est = 100.0 * max((e.diametro for e in bloco.estacas), default=0.0)
    faixas: dict = {}
    for p in armacao.pecas:
        if p.familia.startswith("faixa ") and p.posicao is not None:
            faixas.setdefault((p.familia.split()[-1], round(p.posicao, 6)), []).append(p)
    malhas = {p.familia.split()[-1]: p for p in armacao.pecas if p.familia.startswith("malha ")}
    saida = []
    por_malha: dict = {}
    for linha, (t, comb) in sorted(t_linhas.items()):
        d, pos = linha
        ps = next((v for (dd, pp), v in faixas.items() if dd == d and abs(pp - pos) < 1e-3), None)
        if ps:
            n = sum(p.quantidade * p.grupos for p in ps)
            n1 = sum(p.quantidade for p in ps if p.camada == 1)
            phi = max(p.bitola for p in ps)
            s = 1.2 * d_est / (n1 - 1) if n1 > 1 else 15.0 * phi / 10.0
            saida.append(abertura(t, n, phi, s, c_cm, bloco.fck, fyk, wk_lim, linha, comb))
        elif d in malhas:
            t0, c0 = por_malha.get(d, (0.0, comb))
            por_malha[d] = (t0 + t, c0 if t0 >= t else comb)
        else:
            avisos.append(f"abertura de fissuras não verificada no {rotulo_linha(linha)}: sem barras próprias no detalhe")
    for d, (t, comb) in sorted(por_malha.items()):
        m = malhas[d]
        saida.append(abertura(t, m.quantidade * m.grupos, m.bitola, float(m.espacamento_cm or 15.0 * m.bitola / 10),
                              c_cm, bloco.fck, fyk, wk_lim, (f"malha {d}", 0.0), comb))
    return ConferenciaFissuracao(tuple(saida), tuple(avisos))


def alfa_e(fck: float, agregado: str = "granito") -> float:
    """αe = Es/Ecs (D-291), Es = 210 GPa (8.3.5) e Ecs de 8.2.8 pelo agregado."""
    from estructo.vigas.els import modulo
    return ES_KN_CM2 * 10.0 / modulo(fck, agregado).ecs


def verificar_flexivel(bloco, armacao, combinacoes, criterios=None, wk_lim: float = WK_LIM_PADRAO,
                       d_linha: float | None = None, agregado: str = "granito") -> ConferenciaFissuracao:
    """Q.6e3: abertura das fissuras do bloco FLEXÍVEL (Q.7, D-650) pelo modelo sólido, nas combinações frequentes.

    No flexível a armadura do fundo é a malha uniforme (peças «malha x»/«malha y», D-437) e o esforço é de placa: em
    cada direção, das seções de flexão do `flexivel` (S1 do CEB-70 em cada lado de cada pilar e a varredura fora do
    miolo dos pilares), a de maior momento positivo de serviço (tração no fundo) em cada combinação frequente, com a
    largura b do bloco no corte. Na seção:
    - As = Aφ·b/s da malha (só a malha, sem o U de baixo da gaiola do B10: hipótese conservadora, σs maior);
    - d = h − c − φ/2, c = máx(cobrimento; embutimento), como no tirante (D-202);
    - σs no estádio II (`sigma_estadio2`), αe = Es/Ecs (D-291);
    - wk de 17.3.3.2 com Acri = mín(s; 15φ) × (c + φ/2 + 7,5φ) (`_wk`).
    Fica a pior seção de cada direção. As cargas frequentes vão ao sólido como as do ELU (mesmos pilares e peso
    próprio do carregamento)."""
    from estructo.fundacoes.blocos import flexivel as fl
    from estructo.fundacoes.blocos.cargas import FREQUENTE
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    freq = [c for c in combinacoes if c.finalidade == FREQUENTE]
    if not freq:
        return ConferenciaFissuracao((), ("abertura de fissuras não verificada: sem combinação frequente",))
    malhas = {p.familia.split()[-1]: p for p in armacao.pecas if p.familia.startswith("malha ")}
    avisos = [f"abertura de fissuras do bloco flexível não verificada em {d}: sem a malha uniforme no detalhe"
              for d in ("x", "y") if d not in malhas]
    if not malhas:
        return ConferenciaFissuracao((), tuple(avisos))
    try:
        env = fl.calcular_varios(bloco, [c.carregamento for c in freq], d_linha=d_linha)
    except (ForaDoDominio, ValueError, RuntimeError) as erro:
        return ConferenciaFissuracao((), (f"abertura de fissuras do bloco flexível não verificada: o modelo sólido da "
                                          f"combinação frequente não roda ({erro})",))
    eta1 = anc.eta1(float(getattr(bloco, "fyk", 500.0)))
    ae = alfa_e(bloco.fck, agregado)
    c_cm = 100.0 * max(float(bloco.cobrimento), float(bloco.embutimento))
    pior: dict = {}
    for r in env.resultados:
        for sec in r.secoes:
            m = malhas.get(sec.eixo)
            if m is None or sec.M <= 0:
                continue
            phi, s = m.bitola, float(m.espacamento_cm or 15.0 * m.bitola / 10.0)
            b = 100.0 * sec.b
            as_t = _area(phi) * b / s
            d = 100.0 * bloco.altura - c_cm - phi / 20.0
            _x, _i, sigma = sigma_estadio2(sec.M, b, d, as_t, ae)
            acri, rho, wk1, wk2 = _wk(sigma, phi, s, c_cm, bloco.fck, eta1)
            ft = FissuracaoTirante((f"malha {sec.eixo}", round(sec.posicao, 6)), r.carga, sigma * as_t,
                                   max(1, round(b / s)), phi, s, sigma, acri, rho, wk1, wk2, wk_lim)
            if sec.eixo not in pior or ft.wk > pior[sec.eixo].wk:
                pior[sec.eixo] = ft
    return ConferenciaFissuracao(tuple(pior[d] for d in sorted(pior)), tuple(avisos))
