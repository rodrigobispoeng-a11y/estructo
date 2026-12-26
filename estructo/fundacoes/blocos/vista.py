"""Q.8a: cena do visualizador do bloco isolado (proposta, seção 7; visual de referência: All-Block, privado/REF-BLOCOS).
Sem Qt e sem VTK: a tela só pinta. kN, m.

A cena junta, para uma combinação:
- sólidos: o bloco (prisma do contorno, 0 a h), os pilares (arranque de `ARRANQUE` acima do bloco) e as estacas
  (cilindros ao longo do eixo, `FUSTE` abaixo da cabeça);
- as barras da treliça (B3) com tipo e força: compressão em vermelho, tração em azul, espessura proporcional a |F|
  (o maior |F| da cena vale 1);
- as setas das cargas dos pilares (N para baixo, cortantes) e das reações das estacas, e os rótulos de força.
Cores e tamanhos em `cor_forca` e `espessura`, usados pela vista 3D e pela planta 2D. Nada aqui calcula: os números
vêm de `bielas.ResultadoBT` e `reacoes.ResultadoReacoes`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.bielas import ResultadoBT
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento
from estructo.fundacoes.blocos.reacoes import ResultadoReacoes

ARRANQUE = 0.6          # m de pilar desenhado acima do bloco
FUSTE = 1.5             # m de estaca desenhada abaixo da cabeça
LADOS_CIRCULO = 32
COMPRESSAO = (0.80, 0.18, 0.15)      # vermelho (bielas e barras comprimidas)
TRACAO = (0.13, 0.40, 0.80)          # azul (tirantes, arranque, suspensão)
NEUTRO = (0.60, 0.60, 0.60)          # barra com força desprezível
# Q.8b3: aproveitamento geotécnico da estaca (R/adm da envoltória). Escala contínua de verde (0) a âmbar (1,0); acima
# de 1,0 (não atende) vermelho. Só cor de leitura: o único limite é o da própria verificação (taxa ≤ 1).
APROV_BAIXO = (0.18, 0.49, 0.20)      # verde
APROV_LIMITE = (0.85, 0.56, 0.02)     # âmbar
APROV_EXCEDE = (0.78, 0.16, 0.16)     # vermelho
APROV_SEM = (0.82, 0.78, 0.71)        # sem admissível informado
ROTULO_TIPO = {"biela": "Biela", "tirante": "Tirante", "superior": "Tirante superior", "nodal": "Região nodal",
               "arranque": "Arranque", "suspensao": "Suspensão"}


@dataclass(frozen=True)
class Prisma:
    id: str
    tipo: str                                    # "bloco" ou "pilar"
    contorno: tuple[tuple[float, float], ...]
    z0: float
    z1: float


@dataclass(frozen=True)
class Cilindro:
    id: str
    a: tuple[float, float, float]                # cabeça
    b: tuple[float, float, float]                # ponta desenhada
    raio: float


@dataclass(frozen=True)
class BarraCena:
    a: tuple[float, float, float]
    b: tuple[float, float, float]
    tipo: str
    forca: float                                 # kN, tração > 0
    nome: str                                    # "biela P1.1–E2"


@dataclass(frozen=True)
class Seta:
    p: tuple[float, float, float]                # ponto de aplicação (a ponta da seta)
    v: tuple[float, float, float]                # força (kN)
    rotulo: str
    tipo: str                                    # "carga" ou "reacao"


@dataclass(frozen=True)
class CenaBloco:
    prismas: tuple[Prisma, ...]
    cilindros: tuple[Cilindro, ...]
    barras: tuple[BarraCena, ...]
    setas: tuple[Seta, ...]
    nos: tuple[tuple[str, tuple[float, float, float]], ...]
    fmax: float                                  # maior |F| das barras (escala das espessuras)
    titulo: str
    avisos: tuple[str, ...] = ()


def _kn(v: float) -> str:
    """Força interna (kN) no rótulo das setas, na unidade da tela (tf no perfil TQS; regra do Eng. Rodrigo: kN só
    interno). Q.8b4: antes ficava em kN fixo."""
    from estructo import unidades as un
    return un.formatar_grandeza(v, "forca", com_unidade=True)


def cor_forca(forca: float, fmax: float) -> tuple[float, float, float]:
    if fmax <= 0 or abs(forca) < 1e-3 * fmax:
        return NEUTRO
    return TRACAO if forca > 0 else COMPRESSAO


def cor_aproveitamento(taxa: float | None) -> tuple[float, float, float]:
    """Cor da estaca na planta pelo aproveitamento R/adm (`envoltoria.EnvoltoriaEstaca.taxa`)."""
    if taxa is None:
        return APROV_SEM
    if taxa > 1.0 + 1e-9:
        return APROV_EXCEDE
    t = min(max(taxa, 0.0), 1.0)
    return tuple(a + (b - a) * t for a, b in zip(APROV_BAIXO, APROV_LIMITE))


def espessura(forca: float, fmax: float, minimo: float = 0.15) -> float:
    """Fração de 0 a 1 da espessura máxima, com um mínimo para a barra continuar visível."""
    if fmax <= 0:
        return minimo
    return max(minimo, abs(forca) / fmax)


def circulo(x: float, y: float, raio: float, n: int = LADOS_CIRCULO) -> tuple[tuple[float, float], ...]:
    return tuple((x + raio * math.cos(2 * math.pi * k / n), y + raio * math.sin(2 * math.pi * k / n)) for k in range(n))


def montar(bloco: Bloco, carga: Carregamento, treli: ResultadoBT | None, reacoes: ResultadoReacoes | None,
           titulo: str = "") -> CenaBloco:
    h = bloco.altura
    prismas = [Prisma(bloco.id, "bloco", tuple(bloco.contorno), 0.0, h)]
    for p in bloco.pilares:
        prismas.append(Prisma(p.id, "pilar", tuple(p.contorno()), h, h + ARRANQUE))
    cil = []
    for e in bloco.estacas:
        u = e.eixo()
        a = (e.x, e.y, bloco.z_cabeca)
        cil.append(Cilindro(e.id, a, tuple(a[k] + FUSTE * u[k] for k in range(3)), e.diametro / 2))
    barras, nos = [], []
    if treli is not None:
        m = treli.modelo
        nos = [(n.id, tuple(n.xyz)) for n in m.nos]
        for r in treli.barras:
            i, j = m.nos[r.barra.i], m.nos[r.barra.j]
            barras.append(BarraCena(tuple(i.xyz), tuple(j.xyz), r.barra.tipo, r.forca,
                                    f"{ROTULO_TIPO.get(r.barra.tipo, r.barra.tipo)} {i.id}–{j.id}"))
    fmax = max((abs(b.forca) for b in barras), default=0.0)
    setas = []
    pilares = {p.id: p for p in bloco.pilares}
    for pid, e in carga.esforcos.items():
        p = pilares[pid]
        topo = (p.x, p.y, h + ARRANQUE)
        setas.append(Seta(topo, (e.Vx, e.Vy, -e.N), f"{pid}: N = {_kn(e.N)}", "carga"))
    if reacoes is not None:
        for e in bloco.estacas:
            r = reacoes.reacao(e.id)
            u = e.eixo()
            setas.append(Seta((e.x, e.y, bloco.z_cabeca), tuple(-r.normal * u[k] for k in range(3)),
                              f"{e.id}: {_kn(r.normal)}" + (" (c/ PP)" if carga.com_peso_proprio else ""),
                              "reacao"))
    avisos = tuple(treli.avisos) if treli is not None else ()
    return CenaBloco(tuple(prismas), tuple(cil), tuple(barras), tuple(setas), tuple(nos), fmax, titulo, avisos)


def resumo_barras(treli: ResultadoBT) -> list[tuple[str, str, float, float]]:
    """(tipo, nome, força kN, As cm²) das barras com força, maiores primeiro dentro de cada tipo, para a tabela."""
    m = treli.modelo
    linhas = []
    for r in treli.barras:
        if abs(r.forca) < 1e-6:
            continue
        nome = f"{m.nos[r.barra.i].id}–{m.nos[r.barra.j].id}"
        linhas.append((ROTULO_TIPO.get(r.barra.tipo, r.barra.tipo), nome, r.forca, r.as_nec * 1e4))
    ordem = list(ROTULO_TIPO.values())
    linhas.sort(key=lambda l: (ordem.index(l[0]) if l[0] in ordem else 99, -abs(l[2])))
    return linhas
