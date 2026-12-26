"""Q.3c: R3, grelha sobre molas (proposta, seção 2; ADR-0010, alternativa B.1). Sem Qt; kN, m, kPa.

Modelo:
- Plano da grelha: o das cabeças das estacas (z = embutimento), como o ponto O do R1 e do R2. As linhas da grelha
  passam pelos eixos das estacas e pelos pontos de referência dos pilares, nas duas direções do bloco, subdivididas
  até o passo pedido (padrão provisório: h/2, a aferir pela convergência do Q.3f).
- Barras: kernel de barras do ADR-0009 (`analitico/solver/nucleo.py`), consumido como biblioteca. Cada barra
  representa a faixa do bloco que lhe cabe: a parte do contorno entre as meias distâncias às linhas vizinhas (ou até a
  borda), com largura b = área da faixa / comprimento da barra. Grelha equivalente a laje (Hambly, *Bridge Deck
  Behaviour*, 2.ª ed., 1991, cap. 8): I = b·h³/12 na flexão vertical e constante de torção C = b·h³/6, com
  G = Ecs/(2·(1 + ν)), ν = 0,2 (NBR 6118, 8.2.9). Ecs da NBR 6118, 8.2.8, pelo fck do bloco, se o módulo não for dado.
  O elemento é de Euler-Bernoulli (D-181): a deformação por cortante, relevante em bloco espesso, não entra
  (limitação conhecida; a placa espessa MITC4 do Q.7 e o sólido do Q.3e a cobrem).
- Estacas: mola vertical k (D-207) no nó do eixo. A grelha mede a rigidez relativa entre o bloco e as estacas, então
  a rigidez das estacas tem de ser informada em valor absoluto (kN/m, ou E e comprimento): não se inventa rigidez.
- Pilares: a carga entra no nó do ponto de referência; os nós da grelha dentro da seção do pilar seguem esse nó como
  corpo rígido (ligação mestre–escravo do kernel, em uz, θx e θy). A força horizontal no topo do bloco é levada ao
  plano das cabeças como no R1: momento (h − z)·(−Vy, Vx).
- Peso próprio: o contorno é repartido em células, uma por nó (meias distâncias entre as linhas); cada célula entra no
  seu nó com a força e o momento do braço até o centroide da célula, o que preserva a resultante e a posição exatas.
- Graus de liberdade: só os de fora do plano (uz, θx, θy). A grelha não resiste a força horizontal nem à torção em
  torno de z: essas parcelas saem como "não absorvidas", como no R2 com estacas sem rigidez transversal. Estacas
  alinhadas segundo x ou y: o giro em torno da linha fica preso nos nós das estacas e o momento dessa reação sai como
  não absorvido (travamento, D-210).
- Estaca sem tração (opcional): a mais tracionada perde a mola, uma por passo, e volta se o nó dela descer; repete
  até o conjunto não mudar (conjunto ativo, como no R2).

Fora do domínio (recusado com o motivo): estaca inclinada, cabeça engastada (use o R2), uma estaca, estacas alinhadas
fora das direções x e y.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.analitico.solver import nucleo as nc
from estructo.fundacoes.blocos import geometria as gm
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, area_centroide, fator_do_peso
from estructo.normas.materiais_6118 import modulo_secante

NU = 0.2                       # NBR 6118, 8.2.9
TOL_LINHA = 1e-4               # m: coordenadas mais próximas que isto são a mesma linha da grelha
FORA_PLANO = (False, False, True, True, True, False)


@dataclass(frozen=True)
class Grelha:
    """O modelo montado: nós (x, y), barras (i, j, largura, direção "x"/"y"), nó de cada estaca e de cada pilar."""
    nos: tuple[tuple[float, float], ...]
    barras: tuple[tuple[int, int, float, str], ...]
    no_estaca: dict
    no_pilar: dict
    modulo: float               # kN/m²
    passo: float


@dataclass(frozen=True)
class ResultadoGrelha:
    grelha: Grelha
    reacoes: rc.ResultadoReacoes
    deslocamentos: tuple[tuple[float, float, float], ...]     # por nó: (uz, θx, θy)
    esforcos: tuple[tuple[float, ...], ...]                   # por barra: 12 forças locais do kernel


def _linhas(valores, passo: float) -> list[float]:
    base = []
    for v in sorted(valores):
        if not base or v - base[-1] > TOL_LINHA:
            base.append(v)
    saida = base[:1]
    for a, b in zip(base, base[1:]):
        n = max(1, math.ceil((b - a) / passo - 1e-9))
        saida += [a + (b - a) * k / n for k in range(1, n + 1)]
    return saida


def _faixa(contorno, x0: float, x1: float, y0: float, y1: float):
    """Parte do contorno em x0 ≤ x ≤ x1, y0 ≤ y ≤ y1 (limites infinitos permitidos): (área, cx, cy) ou None."""
    p = list(contorno)
    for nx, ny, c in ((1.0, 0.0, x1), (-1.0, 0.0, -x0), (0.0, 1.0, y1), (0.0, -1.0, -y0)):
        if math.isfinite(c):
            p = gm.recortar(p, nx, ny, c)
            if len(p) < 3:
                return None
    try:
        a, cx, cy = area_centroide(p)
    except ValueError:
        return None
    return (a, cx, cy) if a > 1e-12 else None


def _meios(linhas: list[float]) -> list[tuple[float, float]]:
    """Faixa de cada linha: das meias distâncias às vizinhas, infinita nas pontas."""
    m = [(a + b) / 2 for a, b in zip(linhas, linhas[1:])]
    return [(-math.inf if k == 0 else m[k - 1], math.inf if k == len(linhas) - 1 else m[k]) for k in range(len(linhas))]


def montar(bloco: Bloco, passo: float | None = None, modulo: float | None = None) -> Grelha:
    """A grelha do bloco (sem cargas). `passo` em m (padrão provisório h/2); `modulo` em kN/m² (padrão Ecs do fck)."""
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    est = bloco.estacas
    if len(est) < 2:
        raise rc.ForaDoDominio("grelha sobre molas com uma estaca: o bloco não flete (use o R1 ou o R2)")
    for e in est:
        if e.inclinacao:
            raise rc.ForaDoDominio(f"grelha sobre molas só com estacas verticais ({e.id} inclinada; use o R2)")
        if e.rigidez_rotacao > 0:
            raise rc.ForaDoDominio(f"grelha sobre molas com estacas articuladas ({e.id} engastada; use o R2)")
    passo = bloco.altura / 2 if passo is None else passo
    if passo <= 0:
        raise ValueError("passo da grelha deve ser positivo")
    E = modulo_secante(bloco.fck) * 1000.0 if modulo is None else modulo      # MPa → kN/m²
    if E <= 0:
        raise ValueError("módulo do concreto deve ser positivo")
    pontos = [(e.x, e.y) for e in est] + [(p.x, p.y) for p in bloco.pilares]
    xs = _linhas([p[0] for p in pontos], passo)
    ys = _linhas([p[1] for p in pontos], passo)
    indice, nos = {}, []
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            if ponto_no_poligono((x, y), bloco.contorno) != FORA:
                indice[i, j] = len(nos)
                nos.append((x, y))

    def no_de(x, y, oque):
        i = min(range(len(xs)), key=lambda k: abs(xs[k] - x))
        j = min(range(len(ys)), key=lambda k: abs(ys[k] - y))
        if (i, j) not in indice or abs(xs[i] - x) > TOL_LINHA or abs(ys[j] - y) > TOL_LINHA:
            raise ValueError(f"{bloco.id}: {oque} fora do contorno do bloco")
        return indice[i, j]

    no_estaca = {e.id: no_de(e.x, e.y, f"estaca {e.id}") for e in est}
    no_pilar = {p.id: no_de(p.x, p.y, f"pilar {p.id}") for p in bloco.pilares}
    if len(set(no_estaca.values())) < len(est):
        raise ValueError(f"{bloco.id}: duas estacas no mesmo ponto")
    barras = []
    fx, fy = _meios(xs), _meios(ys)
    for (i, j), a in indice.items():
        if (i + 1, j) in indice:
            f = _faixa(bloco.contorno, xs[i], xs[i + 1], *fy[j])
            if f:
                barras.append((a, indice[i + 1, j], f[0] / (xs[i + 1] - xs[i]), "x"))
        if (i, j + 1) in indice:
            f = _faixa(bloco.contorno, *fx[i], ys[j], ys[j + 1])
            if f:
                barras.append((a, indice[i, j + 1], f[0] / (ys[j + 1] - ys[j]), "y"))
    return Grelha(tuple(nos), tuple(barras), no_estaca, no_pilar, E, passo)


def _celulas(bloco: Bloco, g: Grelha):
    """Peso próprio por nó: lista (nó, área, cx, cy) das células do contorno (ver o cabeçalho)."""
    xs = sorted({x for x, _ in g.nos})
    ys = sorted({y for _, y in g.nos})
    fx, fy = _meios(xs), _meios(ys)
    saida = []
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            f = _faixa(bloco.contorno, *fx[i], *fy[j])
            if f is None:
                continue
            no = min(range(len(g.nos)), key=lambda k: math.hypot(g.nos[k][0] - x, g.nos[k][1] - y))
            saida.append((no, *f))
    return saida


def _alinhamento(bloco: Bloco) -> str | None:
    """"x" se as estacas estão numa linha paralela a x, "y" se paralela a y, None se não alinhadas."""
    xs = [e.x for e in bloco.estacas]
    ys = [e.y for e in bloco.estacas]
    if max(ys) - min(ys) <= TOL_LINHA:
        return "x"
    if max(xs) - min(xs) <= TOL_LINHA:
        return "y"
    p0 = np.array([xs[0], ys[0]])
    d = None
    for x, y in zip(xs[1:], ys[1:]):
        v = np.array([x, y]) - p0
        if np.linalg.norm(v) > TOL_LINHA:
            d = v / np.linalg.norm(v)
            break
    if all(abs(d[0] * (y - p0[1]) - d[1] * (x - p0[0])) <= TOL_LINHA for x, y in zip(xs, ys)):
        raise rc.ForaDoDominio("grelha sobre molas com estacas alinhadas fora das direções x e y do bloco "
                               "(use o R1 ou o R2)")
    return None


def calcular(bloco: Bloco, carga: Carregamento, passo: float | None = None, modulo: float | None = None,
             sem_tracao: frozenset[str] | set[str] = frozenset()) -> ResultadoGrelha:
    """R3 com o modelo e os esforços da grelha (para o bloco flexível, Q.7)."""
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    g = montar(bloco, passo, modulo)
    ks = [e.k_axial() for e in bloco.estacas]
    if any(k is None for k in ks):
        faltam = [e.id for e, k in zip(bloco.estacas, ks) if k is None]
        raise ValueError(f"{bloco.id}: a grelha sobre molas precisa da rigidez axial das estacas em kN/m (ou E e "
                         f"comprimento; D-207); faltam {', '.join(faltam)}")
    if any(k <= 0 for k in ks):
        raise ValueError(f"{bloco.id}: rigidez axial deve ser positiva")
    alinhadas = _alinhamento(bloco)
    G = g.modulo / (2 * (1 + NU))
    h = bloco.altura
    z0 = bloco.z_cabeca
    elementos = []
    for i, j, b, _d in g.barras:
        elementos.append(nc.Elemento(i, j, g.modulo, G, b * h, b * h ** 3 / 12, h * b ** 3 / 12, b * h ** 3 / 6))
    cargas: dict[int, np.ndarray] = {}

    def soma(no, f):
        cargas[no] = cargas.get(no, np.zeros(6)) + f

    pilares = {p.id: p for p in bloco.pilares}
    for pid, e in carga.esforcos.items():
        if pid not in pilares:
            raise ValueError(f"{bloco.id}: esforços para o pilar {pid}, que não está no bloco")
        # transferência ao plano das cabeças: (0, 0, h − z0) × (Vx, Vy, −N)
        soma(g.no_pilar[pid], np.array([0.0, 0.0, -e.N, e.Mx - (h - z0) * e.Vy, e.My + (h - z0) * e.Vx, 0.0]))
    if carga.com_peso_proprio:
        q = bloco.peso_por_volume * h * fator_do_peso(bloco, carga)
        for no, a, cx, cy in _celulas(bloco, g):
            w = q * a
            r = np.array([cx - g.nos[no][0], cy - g.nos[no][1], h / 2 - z0])
            soma(no, np.concatenate([[0.0, 0.0, -w], np.cross(r, [0.0, 0.0, -w])]))
    ligacoes = []
    for p in bloco.pilares:
        m = g.no_pilar[p.id]
        for k, (x, y) in enumerate(g.nos):
            if k != m and ponto_no_poligono((x, y), p.contorno()) != FORA:
                ligacoes.append(nc.Ligacao(m, k, FORA_PLANO))
    escravos = {lg.escravo for lg in ligacoes}
    restricoes = {}
    if alinhadas:
        giro = (False, False, False, True, False, False) if alinhadas == "x" else (False, False, False, False, True, False)
        livres = [g.no_estaca[e.id] for e in bloco.estacas if g.no_estaca[e.id] not in escravos]
        restricoes = {n: giro for n in (livres or [g.no_pilar[bloco.pilares[0].id]])}
    ativos = {k: FORA_PLANO for k in range(len(g.nos))}

    desligadas: set[str] = set()
    vistos: set[frozenset] = set()
    for _ in range(8 * len(bloco.estacas) + 8):
        molas = {g.no_estaca[e.id]: (0.0, 0.0, 0.0 if e.id in desligadas else k, 0.0, 0.0, 0.0)
                 for e, k in zip(bloco.estacas, ks)}
        prob = nc.Problema(list((x, y, z0) for x, y in g.nos), elementos, restricoes,
                           {n: tuple(f) for n, f in cargas.items()}, molas, ativos, ligacoes)
        try:
            res = nc.resolver(prob)
        except nc.Mecanismo as erro:
            if desligadas:
                raise rc.ForaDoDominio(f"{bloco.id}, {carga.nome}: tombamento — sem as estacas tracionadas "
                                       f"({', '.join(sorted(desligadas))}) as comprimidas não equilibram a carga") \
                    from erro
            raise rc.ForaDoDominio(f"{bloco.id}: grelha sem rigidez (nó solto ou contorno que corta as linhas da "
                                   "grelha); use o R2") from erro
        normal = {e.id: res.reacoes[g.no_estaca[e.id]][2] for e in bloco.estacas}
        escala = max(max(abs(v) for v in normal.values()), 1.0)
        trac = [(v, i) for i, v in normal.items() if i in sem_tracao and i not in desligadas and v < -1e-9 * escala]
        volta = [(-res.deslocamentos[g.no_estaca[i]][2], i) for i in desligadas
                 if res.deslocamentos[g.no_estaca[i]][2] < 0]
        if trac:
            desligadas |= {min(trac)[1]}
        elif volta:
            desligadas -= {max(volta)[1]}
        else:
            break
        chave = frozenset(desligadas)
        if chave in vistos:
            raise RuntimeError(f"{bloco.id}, {carga.nome}: iteração sem tração da grelha em ciclo")
        vistos.add(chave)
    else:
        raise RuntimeError(f"{bloco.id}, {carga.nome}: iteração sem tração da grelha não convergiu")

    F, M, O = rc.resultantes(bloco, carga)
    m_nao = np.zeros(3)
    for n, r in enumerate(res.reacoes):
        if n in restricoes:
            m_nao[:2] -= np.array(r[3:5])            # o apoio fictício segura o giro: essa parte vai ao travamento
    m_nao[2] = M[2]
    f_nao = np.array([F[0], F[1], 0.0])
    avisos = [f"grelha com passo {g.passo:.3f} m e Ecs = {g.modulo / 1000:.0f} MPa (passo provisório, a aferir pela "
              "convergência do Q.3f); sem deformação por cortante (D-181)"]
    if desligadas:
        avisos.append(f"estacas sem tração desligadas: {', '.join(sorted(desligadas))}")
    if any(abs(v) > 1e-9 * max(abs(F[2]), 1.0) for v in f_nao):
        avisos.append("força horizontal não absorvida pela grelha (só flexão fora do plano): prever estacas "
                      "inclinadas, rigidez transversal ou travamento")
    if any(abs(v) > 1e-9 * max(abs(F[2]), 1.0) for v in m_nao):
        avisos.append("momento não absorvido pelo estaqueamento (estacas alinhadas ou torção em torno de z): prever "
                      "travamento (D-210)")
    estacas = tuple(rc.ReacaoEstaca(e.id, 0.0 if e.id in desligadas else float(normal[e.id]))
                    for e in bloco.estacas)
    metodo = "R3 grelha sobre molas" + (", sem tração" if desligadas else "")
    resultado = rc.ResultadoReacoes(metodo, carga.nome, O, rc._limpo(F), rc._limpo(M), estacas, rc._limpo(f_nao),
                                    rc._limpo(m_nao), tuple(avisos))
    return ResultadoGrelha(g, resultado, tuple((d[2], d[3], d[4]) for d in res.deslocamentos), tuple(res.esforcos))


def grelha_sobre_molas(bloco: Bloco, carga: Carregamento, sem_tracao: frozenset[str] | set[str] = frozenset()
                       ) -> rc.ResultadoReacoes:
    """R3 na assinatura dos métodos de reações (`f(bloco, carga)`)."""
    return calcular(bloco, carga, sem_tracao=sem_tracao).reacoes
