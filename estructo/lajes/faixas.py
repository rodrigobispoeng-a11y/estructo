"""Faixas de laje maciça como no TQS (fatia 4 de lajes, 22/11/2026; escolha do Eng. Rodrigo). Sem Qt; kN·m/m, m.

A grelha põe uma linha de barras de laje em cada alinhamento da malha. Cada alinhamento é uma FAIXA de largura igual
à largura tributária das barras dele (o TQS faz o mesmo: docs.tqs.com.br, Grelha-TQS, «faixas de distribuição de
esforços»). O momento da faixa é o pico, por metro, entre as estações das barras dela e as combinações de ELU, com a
origem guardada (combinação, barra, estação, M da barra e b) para a memória de cálculo.

Agrupamento dos positivos (critérios %M1 e %M2 do TQS, docs.tqs.com.br id 3598, leitura da D-444):
- M̄ = o maior entre %M1 × Mmáx e a média das faixas ponderada pela largura;
- Mlim = M̄ × (1 + %M2);
- zona do máximo: do primeiro ao último alinhamento com m > Mlim (os do meio entram junto), com Md = Mmáx;
- demais faixas: igualadas por M̄, como o TQS (padrão; Eng. Rodrigo, 22/11: igualar pelo maior das demais «não
  como regra geral, pois pode ficar muito oneroso»). O critério `lajes_faixas_demais` troca para o maior momento
  entre elas (≤ Mlim), o lado seguro.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DEMAIS_MEDIA, DEMAIS_MAIOR = "M̄ (como o TQS)", "maior das demais"


@dataclass(frozen=True)
class Faixa:
    """Um alinhamento da malha da laje. `direcao`: direção das barras ("x" ou "y"); `coord`: a outra coordenada (m)."""
    direcao: str
    coord: float
    largura: float               # m, largura tributária das barras do alinhamento
    m: float                     # kN·m/m, pico (positivo: tração embaixo; negativo: módulo)
    combinacao: str = ""
    barra_id: str = ""
    ponto: tuple = (0.0, 0.0)    # onde está o pico
    m_barra: float = 0.0         # kN·m da barra (m·b)


@dataclass
class Agrupamento:
    """Resultado do agrupamento de uma direção de positivos (ou de um lado de negativos, sem agrupar)."""
    faixas: list                         # em ordem de coord
    pm1: float = 0.90
    pm2: float = 0.05
    m_max: float = 0.0
    media: float = 0.0
    m_barra_media: float = 0.0           # M̄
    m_lim: float = 0.0
    zona_max: list = field(default_factory=list)
    demais: list = field(default_factory=list)
    regra_demais: str = DEMAIS_MEDIA

    @property
    def md_zona_max(self) -> float:
        return self.m_max

    @property
    def md_demais(self) -> float:
        """Md das demais faixas: M̄ (TQS) ou o maior entre elas, pela `regra_demais`; nunca acima do Mmáx."""
        if not self.demais:
            return 0.0
        if self.regra_demais == DEMAIS_MAIOR:
            return max(f.m for f in self.demais)
        return min(self.m_barra_media, self.m_max)

    @property
    def pico(self) -> Faixa | None:
        return max(self.faixas, key=lambda f: f.m, default=None)

    def faixa_zona(self) -> tuple[float, float]:
        """(início, fim) da zona do máximo na coordenada transversal, pelas bordas das faixas (m)."""
        if not self.zona_max:
            return (0.0, 0.0)
        a, b = self.zona_max[0], self.zona_max[-1]
        return (a.coord - a.largura / 2, b.coord + b.largura / 2)


def agrupar(faixas: list[Faixa], pm1: float = 0.90, pm2: float = 0.05,
            regra_demais: str = DEMAIS_MEDIA) -> Agrupamento:
    """Agrupamento dos positivos de uma direção (ver o cabeçalho; D-444)."""
    fs = sorted(faixas, key=lambda f: f.coord)
    g = Agrupamento(fs, pm1, pm2, regra_demais=regra_demais)
    if not fs:
        return g
    g.m_max = max(f.m for f in fs)
    soma_b = sum(f.largura for f in fs)
    g.media = sum(f.m * f.largura for f in fs) / soma_b if soma_b > 0 else 0.0
    g.m_barra_media = max(pm1 * g.m_max, g.media)
    g.m_lim = g.m_barra_media * (1 + pm2)
    acima = [i for i, f in enumerate(fs) if f.m > g.m_lim + 1e-12]
    if not acima:                      # todas dentro da faixa de tolerância: uma zona só, com o máximo
        acima = [i for i, f in enumerate(fs) if f.m >= g.m_max - 1e-12]
    i0, i1 = min(acima), max(acima)
    g.zona_max = fs[i0:i1 + 1]
    g.demais = fs[:i0] + fs[i1 + 1:]
    return g


@dataclass(frozen=True)
class FaixaDesenho:
    """Uma faixa de esforços para a planta e para a janela de propriedades, como no editor de lajes do TQS: o rótulo
    «M tf·m/m  A cm²/m  B100  d  ø c/s», o retângulo da faixa e, nos negativos, até onde o momento é negativo de cada
    lado da viga (cotas em cm)."""
    chave: str                  # "x"/"y" (positivos) ou o lado (negativos)
    zona: str                   # "máximo", "demais" ou "negativo"
    retangulo: tuple            # (x0, y0, x1, y1)
    direcao: str                # direção das barras
    md: float                   # kN·m/m
    as_: float                  # cm²/m necessária (cálculo ou mínima)
    b: float                    # m, largura da região (transversal às barras)
    d: float                    # m
    alinhamentos: tuple = ()    # coordenadas transversais das faixas da região
    lajes: tuple = ()           # nomes: a laje; nos negativos de continuidade, (esquerda/baixo, direita/cima)
    h: float = 0.0              # m
    cobrimento: float = 0.0     # m
    as_calc: float = 0.0
    as_min: float = 0.0
    regra_min: str = ""
    bitola: float = 0.0         # mm adotada
    espacamento: float = 0.0    # m adotado
    combinacao: str = ""
    pico: object = None         # Faixa do pico
    cotas: tuple = ()           # ((a, b), cm) ao longo das barras: alcance do negativo de cada lado do eixo
    s_max: float = 0.20

    @property
    def as_efetiva(self) -> float:
        from estructo.lajes.dimensionamento import area_barra
        return area_barra(self.bitola) / self.espacamento if self.espacamento > 0 else 0.0

    @property
    def negativo(self) -> bool:
        return self.zona == "negativo"


def rotulo(r: FaixaDesenho, conv=lambda m: m, unidade: str = "kN·m", casas: int = 2) -> str:
    """O texto do TQS: «0,35tf·m/m A1,50cm²/m B100 d7,7 ø6.3c/20» (momento negativo com sinal)."""
    def n(v, c=casas):
        return f"{v:.{c}f}".replace(".", ",")
    m = conv(r.md) * (-1 if r.negativo else 1)
    s_cm = r.espacamento * 100
    s_txt = f"{s_cm:g}".replace(".", ",") if abs(s_cm - round(s_cm)) > 1e-6 else f"{round(s_cm)}"
    return f"{n(m)}{unidade}/m A{n(r.as_)}cm²/m B100 d{n(r.d * 100, 1)} ø{r.bitola:g}c/{s_txt}"


def esforcos_resistentes(h: float, d: float, fck: float, fyk: float, bitolas, positivo: bool = True,
                         espacamentos=(0.20, 0.175, 0.15, 0.125, 0.10)) -> list[tuple]:
    """(bitola mm, s m, As cm²/m, MRd kN·m/m) de cada bitola × espaçamento, em ordem de As (a lista da janela de
    propriedades do TQS). MRd pelo motor de flexão de vigas (NBR 6118:2023 17.2) numa faixa de 1 m."""
    from estructo.lajes.dimensionamento import area_barra
    from estructo.vigas import flexao as fl
    saida = []
    for b in bitolas:
        for s in espacamentos:
            a = area_barra(b) / s
            r = fl.verificar_m(1.0, h, [(a, d)], fck, fyk, positivo=positivo)
            saida.append((float(b), s, a, float(r.mrd_knm)))
    return sorted(saida, key=lambda t: t[2])


def _ret(d: str, ao_longo: tuple, transversal: tuple) -> tuple:
    (a0, a1), (t0, t1) = ao_longo, transversal
    return (a0, t0, a1, t1) if d == "x" else (t0, a0, t1, a1)


def desenho_da_laje(lp, malha: float = 0.0, vizinhas: dict | None = None) -> list[FaixaDesenho]:
    """As faixas da laje processada (`lajes.processamento.LajeProcessada`): zona do máximo e demais faixas dos
    positivos de cada direção e a faixa dos negativos sobre cada viga. `vizinhas`: laje_id → LajeProcessada, para o
    negativo de continuidade entrar também na laje do outro lado (o TQS desenha a faixa sobre as duas)."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes.painel import oposto
    if lp.dimensionamento is None:
        return []
    pa, mom, dim = lp.painel, lp.momentos, lp.dimensionamento
    par = dim.parametros
    saida = []

    def comum(cam):
        return dict(h=pa.h, cobrimento=par.cobrimento, as_min=cam.as_min, regra_min=cam.regra_min, s_max=cam.s_max)

    for cam in dim.camadas:
        d = cam.direcao
        if cam.face == dm.INFERIOR:
            g = mom.agrupamentos.get(d)
            if g is None or not g.faixas:
                continue
            ao_longo = pa.faces(d)
            z0, z1 = g.faixa_zona()
            saida.append(FaixaDesenho(d, "máximo", _ret(d, ao_longo, (z0, z1)), d, g.md_zona_max, cam.as_necessaria,
                                      z1 - z0, cam.d, tuple(f.coord for f in g.zona_max), (pa.nome,),
                                      as_calc=cam.as_calc, bitola=cam.bitola, espacamento=cam.espacamento,
                                      combinacao=g.pico.combinacao, pico=g.pico,
                                      **{k: v for k, v in comum(cam).items() if k != "as_min"}, as_min=cam.as_min))
            if g.demais:
                as_c = dm.as_flexao(g.md_demais, pa.h, cam.d, par.fck, par.fyk)
                as_d = max(cam.as_min, as_c)
                bit, s, _av = dm.escolher(as_d, cam.s_max, pa.h * 1000 / 8, par)
                for lado in (tuple(f for f in g.demais if f.coord < z0), tuple(f for f in g.demais if f.coord > z1)):
                    if not lado:
                        continue
                    t0, t1 = lado[0].coord - lado[0].largura / 2, lado[-1].coord + lado[-1].largura / 2
                    pk = max(lado, key=lambda f: f.m)
                    saida.append(FaixaDesenho(d, "demais", _ret(d, ao_longo, (t0, t1)), d, g.md_demais, as_d,
                                              t1 - t0, cam.d, tuple(f.coord for f in lado), (pa.nome,),
                                              as_calc=as_c, bitola=bit, espacamento=s, combinacao=pk.combinacao,
                                              pico=pk, **comum(cam)))
        else:
            fs = sorted(mom.faixas.get(cam.lado, []), key=lambda f: f.coord)
            if not fs:
                continue
            ap = pa.apoios[cam.lado]
            eixo = {"x0": pa.x0, "x1": pa.x1, "y0": pa.y0, "y1": pa.y1}[cam.lado]
            para_dentro = 1 if cam.lado.endswith("0") else -1
            minimo = ap.b / 2 + (malha or 0.0)
            dentro = max(mom.alcance_negativo.get(cam.lado, 0.0), minimo)
            fora, lajes = ap.b / 2, (pa.nome,)
            outra = (vizinhas or {}).get(ap.vizinha_id) if cam.papel == dm.NEGATIVA_CONTINUIDADE else None
            if outra is not None and outra.momentos is not None:
                fora = max(outra.momentos.alcance_negativo.get(oposto(cam.lado), 0.0), minimo)
                lajes = (pa.nome, outra.nome) if para_dentro < 0 else (outra.nome, pa.nome)
            a, b = sorted((eixo + para_dentro * dentro, eixo - para_dentro * fora))
            cotas = tuple(sorted((((min(eixo, eixo + para_dentro * dentro), max(eixo, eixo + para_dentro * dentro)),
                                   round(dentro * 100, 1)),
                                  ((min(eixo, eixo - para_dentro * fora), max(eixo, eixo - para_dentro * fora)),
                                   round(fora * 100, 1)))))
            t0, t1 = fs[0].coord - fs[0].largura / 2, fs[-1].coord + fs[-1].largura / 2
            pk = max(fs, key=lambda f: f.m)
            saida.append(FaixaDesenho(cam.lado, "negativo", _ret(d, (a, b), (t0, t1)), d, cam.md, cam.as_necessaria,
                                      t1 - t0, cam.d, tuple(f.coord for f in fs), lajes, as_calc=cam.as_calc,
                                      bitola=cam.bitola, espacamento=cam.espacamento, combinacao=pk.combinacao,
                                      pico=pk, cotas=cotas, **comum(cam)))
    # o negativo de continuidade feito pela vizinha (a de nome menor) aparece também nesta laje
    for lado, ap in pa.apoios.items():
        outra = (vizinhas or {}).get(ap.vizinha_id)
        if not ap.vizinha_id or outra is None or any(r.chave == lado and r.negativo for r in saida):
            continue
        saida += [r for r in desenho_da_laje(outra, malha, {lp.laje_id: lp})
                  if r.negativo and r.chave == oposto(lado)]
    return saida
