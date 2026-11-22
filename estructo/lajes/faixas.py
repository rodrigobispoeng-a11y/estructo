"""Faixas de laje maciça como no TQS (fatia 4 de lajes, 22/11/2026; escolha do Eng. Rodrigo). Sem Qt; kN·m/m, m.

A grelha põe uma linha de barras de laje em cada alinhamento da malha. Cada alinhamento é uma FAIXA de largura igual
à largura tributária das barras dele (o TQS faz o mesmo: docs.tqs.com.br, Grelha-TQS, «faixas de distribuição de
esforços»). O momento da faixa é o pico, por metro, entre as estações das barras dela e as combinações de ELU, com a
origem guardada (combinação, barra, estação, M da barra e b) para a memória de cálculo.

Agrupamento dos positivos (critérios %M1 e %M2 do TQS, docs.tqs.com.br id 3598, leitura da D-444):
- M̄ = o maior entre %M1 × Mmáx e a média das faixas ponderada pela largura;
- Mlim = M̄ × (1 + %M2);
- zona do máximo: do primeiro ao último alinhamento com m > Mlim (os do meio entram junto), com Md = Mmáx;
- demais faixas: igualadas pelo maior momento entre elas (≤ Mlim). O TQS iguala por M̄; aqui fica o maior, que é
  a hipótese conservadora (D-444).
"""
from __future__ import annotations

from dataclasses import dataclass, field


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

    @property
    def md_zona_max(self) -> float:
        return self.m_max

    @property
    def md_demais(self) -> float:
        return max((f.m for f in self.demais), default=0.0)

    @property
    def pico(self) -> Faixa | None:
        return max(self.faixas, key=lambda f: f.m, default=None)

    def faixa_zona(self) -> tuple[float, float]:
        """(início, fim) da zona do máximo na coordenada transversal, pelas bordas das faixas (m)."""
        if not self.zona_max:
            return (0.0, 0.0)
        a, b = self.zona_max[0], self.zona_max[-1]
        return (a.coord - a.largura / 2, b.coord + b.largura / 2)


def agrupar(faixas: list[Faixa], pm1: float = 0.90, pm2: float = 0.05) -> Agrupamento:
    """Agrupamento dos positivos de uma direção (ver o cabeçalho; D-444)."""
    fs = sorted(faixas, key=lambda f: f.coord)
    g = Agrupamento(fs, pm1, pm2)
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
    """Uma região de faixas para desenhar em planta (m), com o que o TQS escreve nela: M, As, b e d."""
    chave: str                  # "x"/"y" (positivos) ou o lado (negativos)
    zona: str                   # "máximo", "demais" ou "negativo"
    retangulo: tuple            # (x0, y0, x1, y1)
    direcao: str                # direção das barras
    md: float                   # kN·m/m
    as_: float                  # cm²/m necessária (cálculo ou mínima)
    b: float                    # m, largura da região (transversal às barras)
    d: float                    # m
    alinhamentos: tuple = ()    # coordenadas transversais das faixas da região


def _ret(d: str, ao_longo: tuple, transversal: tuple) -> tuple:
    (a0, a1), (t0, t1) = ao_longo, transversal
    return (a0, t0, a1, t1) if d == "x" else (t0, a0, t1, a1)


def desenho_da_laje(lp, malha: float = 0.0) -> list[FaixaDesenho]:
    """As regiões de faixas da laje processada (`lajes.processamento.LajeProcessada`): zona do máximo e demais
    faixas dos positivos de cada direção, e a faixa dos negativos junto de cada viga."""
    from estructo.lajes import dimensionamento as dm
    if lp.dimensionamento is None:
        return []
    pa, mom, dim = lp.painel, lp.momentos, lp.dimensionamento
    par = dim.parametros
    saida = []
    for cam in dim.camadas:
        d = cam.direcao
        if cam.face == dm.INFERIOR:
            g = mom.agrupamentos.get(d)
            if g is None or not g.faixas:
                continue
            ao_longo = pa.faces(d)
            z0, z1 = g.faixa_zona()
            saida.append(FaixaDesenho(d, "máximo", _ret(d, ao_longo, (z0, z1)), d, g.md_zona_max,
                                      max(cam.as_min, dm.as_flexao(g.md_zona_max, pa.h, cam.d, par.fck, par.fyk)),
                                      z1 - z0, cam.d, tuple(f.coord for f in g.zona_max)))
            if g.demais:
                as_d = max(cam.as_min, dm.as_flexao(g.md_demais, pa.h, cam.d, par.fck, par.fyk))
                for lado in (tuple(f for f in g.demais if f.coord < z0), tuple(f for f in g.demais if f.coord > z1)):
                    if not lado:
                        continue
                    t0, t1 = lado[0].coord - lado[0].largura / 2, lado[-1].coord + lado[-1].largura / 2
                    saida.append(FaixaDesenho(d, "demais", _ret(d, ao_longo, (t0, t1)), d, g.md_demais, as_d,
                                              t1 - t0, cam.d, tuple(f.coord for f in lado)))
        else:
            fs = sorted(mom.faixas.get(cam.lado, []), key=lambda f: f.coord)
            if not fs:
                continue
            ap = pa.apoios[cam.lado]
            eixo = {"x0": pa.x0, "x1": pa.x1, "y0": pa.y0, "y1": pa.y1}[cam.lado]
            sinal = 1 if cam.lado.endswith("0") else -1
            alcance = ap.b / 2 + (malha or 0.0)
            ao_longo = tuple(sorted((eixo, eixo + sinal * max(alcance, ap.b / 2 + 0.25))))
            t0, t1 = fs[0].coord - fs[0].largura / 2, fs[-1].coord + fs[-1].largura / 2
            saida.append(FaixaDesenho(cam.lado, "negativo", _ret(d, ao_longo, (t0, t1)), d, cam.md, cam.as_necessaria,
                                      t1 - t0, cam.d, tuple(f.coord for f in fs)))
    return saida
