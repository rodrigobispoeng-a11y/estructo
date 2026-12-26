"""AS.10c: o perfil que segura a escada marinheiro (D-3810 a D-3812). Sem Qt.

As forças que a escada faz nas fixações, com quem sobe em cada degrau, vão ao pórtico em barras e somam-se à verificação da viga, da longarina ou do
pilar em que ela se prende (`NoPortico`). Junto da fixação conferem-se a alma e a mesa do perfil e a solda da travessa no pilar (`conferencias`).

Eixos como em `aco.marinheiro`: x do perfil para quem sobe, y para o lado, z para cima. Forças em kN e kN·m; medidas de ligação em mm.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import ligacoes_escada as le
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import E, GAMA_A1, Aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import macros_marinheiro as mm
from estructo.modelo import perfis_metalicos as pf

ALINHADO = 0.9998                        # cosseno: a face do perfil está de frente para a escada
FORA_DO_EIXO = 0.005                    # m
EMENDA = 0.02                            # m entre dois trechos do mesmo perfil que se continuam
SEM_FORCA, SEM_MOMENTO = 0.02, 0.01       # kN e kN·m: a peça do pórtico em que a escada faz menos que isto fica sem ela
SOMA = " com quem sobe na escada"        # no nome da combinação


# --- força no pórtico -------------------------------------------------------------------------------------------------
class NoPortico:
    """O efeito das escadas marinheiro nas peças do pórtico: o pórtico resolvido com forças unitárias em cada ponto de fixação e a envoltória dos
    casos de cada escada, com as fixações firmes e girando. Falso sem escada presa em perfil do pórtico."""

    def __init__(self, edificio, snap, gamas: dict):
        from estructo.aco import marinheiro as am            # aqui: ela importa este módulo
        from estructo.modelo import conjuntos_metalicos as cj
        self.resolvidas: dict[str, am.Resolvida] = {}
        self._pontos: list[tuple[str, float]] = []           # (barra, posição)
        self._casos: list[np.ndarray] = []                   # por escada: caso × 6·pontos
        self.elementos: set[str] = set()                     # os que a seguram
        self.somados: set[str] = set()                       # os elementos com a força da escada na verificação deles
        self.torcao = 0.0                                    # kN·m, a maior nessas peças, só da escada
        self.snap = snap
        macros = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.MARINHEIRO and c.base]
        if not macros:
            return
        from estructo.analitico.cargas import _Geometria
        geo, barras = _Geometria(snap), defaultdict(list)
        for b in snap.barras:
            if b.tipo != "elo_rigido" and b.origem:
                barras[b.origem[0].elemento_id].append((b.id, *(np.array(p, float) for p in geo.trecho(b.id)[:2])))
        partes = []
        for c in macros:
            try:
                x = self.resolvidas[c.id] = am.resolvida(edificio, c, gamas)
            except am.SemConta:                              # `marinheiro.verificar` avisa
                continue
            partes.append(self._forcas(x, barras))
            self.elementos |= {f.id for f in x.s.fixacoes if f.id in barras}
        for parte in partes:
            if parte:
                self._casos.append(np.concatenate([parte.get(k, np.zeros((len(next(iter(parte.values()))), 6))) for k in range(len(self._pontos))], axis=1))
        if self._casos:
            self._resolver()

    def __bool__(self) -> bool:
        return bool(self._casos)

    def _forcas(self, x, barras) -> dict[int, np.ndarray]:
        """{ponto: caso × (F, M) globais, no eixo do perfil}."""
        saida: dict[int, np.ndarray] = {}
        giro = np.array([x.s.n, x.s.w, (0.0, 0.0, 1.0)])
        for n, (k, _lado) in x.m.presos.items():
            f = x.s.fixacoes[k]
            if f.id not in barras:
                continue
            p = x.s.ponto(*x.m.nos[n])
            F, M = -x.reacoes[n][:, :3] @ giro, -x.reacoes[n][:, 3:] @ giro
            q = x.apoios[k]                                  # o braço conta do eixo da peça, e não do eixo do pórtico, que pode estar no topo da viga
            s, _u, _v = q.local(p)
            M = M + np.cross(p - (q.origem + s * q.R[:, 0]), F)
            _longe, _o, barra, t = min((*_na_reta(p, a, b), i, _posicao(p, a, b)) for i, a, b in barras[f.id])
            ponto = (barra, round(t, 4))
            if ponto not in self._pontos:
                self._pontos.append(ponto)
            i = self._pontos.index(ponto)
            saida[i] = saida.get(i, 0.0) + np.concatenate([F, M], axis=1)
        return saida

    def _resolver(self) -> None:
        from estructo.analitico import combinacoes as cm
        from estructo.analitico import contrato as ct
        origem = {b.id: b.origem for b in self.snap.barras}
        casos, cargas = [], []
        for i, (barra, t) in enumerate(self._pontos):
            for j in range(6):
                nome = f"Escada marinheiro {6 * i + j}"
                um = tuple(1.0 if j == q else 0.0 for q in range(6))
                casos.append(replace(self.snap.casos[0], id=nome, descricao="força unitária na fixação", tipo="", psi=None, articulado=False))
                cargas.append(ct.CargaConcentrada(ct.id_curto("CEM", nome, barra, t), nome, barra, t, um[:3], um[3:], (replace(origem[barra][0], papel="carga"),)))
        self._local = replace(self.snap, casos=tuple(casos), cargas=(), cargas_concentradas=tuple(cargas), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                              deformacoes_impostas=(), hash="")
        self._resultados = cm.resolver_casos(self._local)

    def estacoes(self, barra: str, ests: list) -> list:
        """As estações da barra com os pontos de fixação, dos dois lados da força."""
        from estructo.analitico.combinacoes import Estacao
        ts = [t for b, t in self._pontos if b == barra and ests[0].x + 1e-4 < t < ests[-1].x - 1e-4]         # na ponta, a força vai direto ao nó
        return sorted([*ests, *(Estacao(barra, t, lado) for t in ts for lado in ("esq", "dir"))], key=lambda e: (e.x, e.lado == "dir")) if ts else ests

    def por_caso(self, grupos) -> list[np.ndarray]:
        """De cada escada: caso × estação × (N, Vy, Vz, T, My, Mz)."""
        from estructo.analitico import combinacoes as cm
        preparo: dict = {}
        unitarios = np.stack([np.asarray(cm.esforcos_em_bloco(self._local, self._resultados[c.id], grupos, preparo)) for c in self._local.casos])
        return [np.tensordot(casos, unitarios, axes=(1, 0)) for casos in self._casos]

    def envoltorias(self, pecas, grupos) -> dict[int, tuple[np.ndarray, np.ndarray]]:
        """{peça: (mínimo, máximo), estação × (N, Vy, Vz, T, My, Mz)}, entre os casos, das que a escada solicita: soma das escadas, uma pessoa em cada uma.
        `grupos`: as estações das barras de todas as peças, em ordem."""
        todas, saida, i, g = self.por_caso(grupos), {}, 0, 0
        menos, mais = (sum(sinal * np.maximum((sinal * q).max(axis=0), 0.0) for q in todas) for sinal in (-1.0, 1.0))
        for k, p in enumerate(pecas):
            n = sum(len(e) for _b, e in grupos[g:g + len(p.barras)])
            a, b = menos[i:i + n], mais[i:i + n]
            maior = np.maximum(-a, b).max(axis=0)
            if p.elemento.id in self.elementos or maior[:3].max() > SEM_FORCA or maior[4:].max() > SEM_MOMENTO:
                saida[k] = a, b
                self.somados.add(p.elemento.id)
                self.torcao = max(self.torcao, float(maior[3]))
            g += len(p.barras)
            i += n
        return saida


def _posicao(p, a, b) -> float:
    L = float(np.linalg.norm(b - a))
    return min(max(float((p - a) @ (b - a)) / L, 0.0), L) if L > 1e-9 else 0.0


def _na_reta(p, a, b) -> tuple[float, tuple]:
    """(distância ao trecho, desempate pela geometria)."""
    L = float(np.linalg.norm(b - a))
    return round(float(np.linalg.norm(p - a - (_posicao(p, a, b) / L if L > 1e-9 else 0.0) * (b - a))), 6), tuple(np.round([*a, *b], 6).tolist())


def somar(esforcos: np.ndarray, menos: np.ndarray, mais: np.ndarray) -> np.ndarray:
    """As combinações duas vezes, com a normal da escada comprimindo e tracionando; os outros esforços crescem no sinal que já têm."""
    maior, saida = np.maximum(-menos, mais), []
    for normal in (menos[:, 0], mais[:, 0]):
        x = esforcos + np.where(esforcos < 0, -maior, maior)
        x[..., 0] = esforcos[..., 0] + normal
        saida.append(x)
    return np.concatenate(saida)


# --- alma e mesa do perfil --------------------------------------------------------------------------------------------
def _largura(meia: float, entre: float, pontas: tuple[float, float]) -> float:
    """mm: `meia` de cada lado da força, até a ponta da peça e o meio caminho da outra força."""
    return sum(min(meia, entre, e) for e in pontas)


def alma_de_frente(f: float, s: SecaoAco, aco: Aco, entre: float, pontas: tuple[float, float]) -> Conferencia:
    """A força perpendicular à alma leva uma faixa dela a vencer de mesa a mesa: F·h/4 ≤ ℓ·tw²/4·fy/γa1, com ℓ espalhada a 45°, como no topo da escada
    reta (D-3639)."""
    h, tw = 1000 * s.h, 1000 * s.tw
    larg = _largura(h / 2, entre, pontas)
    return Conferencia("Flexão da alma do apoio", "5.4.2", f, larg * tw * tw * aco.fy / (h * GAMA_A1) / 1e3, passos=(
        ba.Passo("faixa", larg, "mm"), ba.Passo("h", h, "mm"), ba.Passo("tw", tw, "mm"), ba.Passo("fy", aco.fy, "MPa")))


def mesa_do_u(f: float, s: SecaoAco, aco: Aco, parafuso: float, carregada: float, entre: float, pontas: tuple[float, float]) -> Conferencia:
    """A mesa do U de frente, em balanço da alma até o meio dela, onde a força chega. `parafuso`: do meio da placa a cada um, ou zero no braço soldado, de largura
    `carregada`. Cada força se espalha 1,75 vez o balanço de cada lado, como em 6.3.5.2. A parede mais fina, alma ou mesa, resiste."""
    b, t = 1000 * (s.b / 2 - s.tw), 1000 * min(s.tw, s.tf)
    larg = 2 * min(1.75 * b, parafuso) + _largura(1.75 * b, entre - parafuso, tuple(e - parafuso for e in pontas)) if parafuso else \
        _largura(carregada / 2 + 1.75 * b, entre, pontas)
    return Conferencia("Flexão da mesa do apoio", "5.4.2", f * b / 1e3, larg * t * t / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
        ba.Passo("F", f, "kN"), ba.Passo("balanço", b, "mm"), ba.Passo("faixa", larg, "mm"), ba.Passo("t", t, "mm"), ba.Passo("fy", aco.fy, "MPa")))


def na_mesa_do_i(puxa: float, aperta: float, s: SecaoAco, aco: Aco, ln: float, ponta: float, comprimento: float, flexao: bool = True) -> list[Conferencia]:
    """NBR 8800:2024, 5.7.2 a 5.7.5, com a força na linha da alma. `ln`: comprimento de atuação; `ponta`: da força à ponta da peça; `comprimento`: o destravado, a peça
    inteira. `flexao`: falso quando a mesa se confere pelos parafusos."""
    fy, tw, tf, d, bf = aco.fy, 1000 * s.tw, 1000 * s.tf, 1000 * s.h, 1000 * s.b
    k = tf + 1000 * s.raio
    maior, passos = max(puxa, aperta), (ba.Passo("tw", tw, "mm"), ba.Passo("tf", tf, "mm"), ba.Passo("ℓn", ln, "mm"), ba.Passo("fy", fy, "MPa"))
    saida = [Conferencia("Escoamento local da alma do apoio", "5.7.3", maior, 1.10 * ((5.0 if ponta > d else 2.5) * k + ln) * fy * tw / GAMA_A1 / 1e3, passos=(*passos, ba.Passo("k", k, "mm")))]
    if flexao and puxa > 0.0:
        saida.append(Conferencia("Flexão da mesa do apoio", "5.7.2", puxa, 6.25 * tf * tf * fy / GAMA_A1 * (0.5 if ponta < 10 * tf else 1.0) / 1e3, passos=passos))
    if aperta > 0.0:
        c, esbelta = ln / d, (tw / tf) ** 1.5
        fator = 0.66 * (1 + 3 * c * esbelta) if ponta >= d / 2 else 0.33 * (1 + (3 * c if c <= 0.2 else 4 * c - 0.2) * esbelta)
        saida.append(Conferencia("Enrugamento da alma do apoio", "5.7.4", aperta, fator * tw * tw * math.sqrt(E * fy * tf / tw) / GAMA_A1 / 1e3, passos=passos))
        h = 1000 * ba.altura_plana(s)
        r = (h / tw) / (comprimento / bf)
        # com a mesa livre para girar; Cr = 32E, do momento abaixo do início do escoamento: acima dele a linha da flexão da peça já reprova
        if r <= 1.70:
            saida.append(Conferencia("Flambagem lateral da alma do apoio", "5.7.5", aperta, 32 * E * tw ** 3 * tf / (GAMA_A1 * h * h) * 0.37 * r ** 3 / 1e3, passos=(
                *passos, ba.Passo("h", h, "mm"), ba.Passo("ℓ", comprimento, "mm"))))
    return saida


def ponta_da_mesa(fx: float, fy: float, my: float, s: SecaoAco, aco: Aco, alto: float) -> Conferencia:
    """A travessa soldada nas pontas das mesas do pilar, com a alma dele de frente: meia mesa em balanço da alma, `alto` mm ao longo do pilar. `fx`, a força no rumo da alma;
    `fy`, a de lado, que flete a mesa; `my`, o momento no plano dela."""
    t, b, fyd = 1000 * s.tf, 1000 * (s.b - s.tw) / 2, aco.fy / GAMA_A1
    chi = ba.fator_chi(2.1 * b * math.sqrt(12) / t * math.sqrt(aco.fy / E) / math.pi)
    soma = 1e3 * fx / (chi * t * alto * fyd) + 1e3 * fy * b / (alto * t * t / 4 * fyd) + 1e6 * my / (t * alto * alto / 4 * fyd)
    return Conferencia("Flexão da mesa do apoio", "5.5.1.2", float(soma), 1.0, "", passos=(
        ba.Passo("N", fx, "kN"), ba.Passo("força de lado", fy, "kN"), ba.Passo("M", my, "kN·m"), ba.Passo("balanço", b, "mm"), ba.Passo("tf", t, "mm"), ba.Passo("χ", chi, ""),
        ba.Passo("altura", alto, "mm")))


# --- solda da travessa ------------------------------------------------------------------------------------------------
def grupo_de_filetes(titulo: str, linhas, forca, momento, perna: float, fw: float) -> Conferencia:
    """Filetes num plano, tratados como linhas elásticas: `linhas` = [((y, z), (y, z))] em mm, `forca` = (x, y, z) em kN e `momento` em kN·m no centro delas, x para fora do
    plano. A maior resultante por mm entre as pontas dos filetes."""
    a, b = (np.array([q[k] for q in linhas], float) for k in (0, 1))
    comp = np.linalg.norm(b - a, axis=1)
    L, meio = float(comp.sum()), (a + b) / 2
    c = (comp[:, None] * meio).sum(axis=0) / L
    # ∫ y² ao longo de cada linha: L·(ym² + Δ²/12)
    iz, iy = (comp[:, None] * ((meio - c) ** 2 + (b - a) ** 2 / 12)).sum(axis=0)
    F, M = 1e3 * np.asarray(forca, float), 1e6 * np.asarray(momento, float)
    M = M - np.cross((0.0, *c), F)
    p = np.concatenate([a, b]) - c
    q = np.column_stack([F[0] / L + M[1] * p[:, 1] / iy - M[2] * p[:, 0] / iz, F[1] / L - M[0] * p[:, 1] / (iy + iz), F[2] / L + M[0] * p[:, 0] / (iy + iz)])
    pior = float(np.linalg.norm(q, axis=1).max())
    return le.cordao(titulo, pior, perna, fw, ba.Passo("Fx", abs(F[0]) / 1e3, "kN"), ba.Passo("V", float(np.hypot(F[1], F[2])) / 1e3, "kN"),
                     ba.Passo("M", float(np.linalg.norm(M)) / 1e6, "kN·m"), ba.Passo("comprimento", L, "mm"))


def filetes_da_travessa(nome: str, de_mesa: bool, travessa: str, larga: float, perna: float) -> list | None:
    """As linhas de filete da travessa no pilar `nome`, em mm, a partir do meio dela. `de_mesa`: a mesa, ou a face da largura, está de frente; `larga`: comprimento da
    travessa. Na face plana, em cima e embaixo da travessa; nas pontas das mesas do I, em pé, dos dois lados de
    cada uma; o de fora só conta se couber na travessa com a `perna`. None: sem face para ela, ou ela acaba antes da metade da espessura das mesas."""
    p, u = pf.perfil(nome), pf.perfil(travessa)
    canto = 2 * u.tw if u.familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else 0.0
    if p.forma == "I" and not de_mesa:
        z = u.h / 2 - canto
        if larga < p.h - p.tf:
            return None
        faces = (p.h / 2, p.h / 2 - p.tf) if larga / 2 >= p.h / 2 + perna else (p.h / 2 - p.tf,)
        return [((y, -z), (y, z)) for lado in (1, -1) for y in (lado * f for f in faces)]
    if p.forma == "I":
        plana = p.b
    elif p.forma == "TR":
        plana = (p.b if de_mesa else p.h) - 4 * p.tw
    else:
        return None
    y = min(plana, larga) / 2
    return [((-y, z), (y, z)) for z in (u.h / 2, -u.h / 2)] if y > 0 else None


def perna_na_dobra(perna: float, travessa: str) -> float:
    """mm: na dobra do U, com raio R de 10 mm ou mais, a garganta não passa de 5R/16 (Tabela 7); abaixo disso conta o filete."""
    u = pf.perfil(travessa)
    R = 2 * u.tw if u.familia in (pf.U_DOBRADO, pf.UE_DOBRADO) else 0.0
    return min(perna, 5 * R / 16 * math.sqrt(2)) if R >= 10.0 else perna


# --- em cada fixação --------------------------------------------------------------------------------------------------
def prisma_da_fixacao(s, f, prismas) -> object | None:
    """O trecho do perfil `f.id` que passa pela fixação, com os que o continuam: o pilar vem partido nos pisos."""
    p = s.ponto(f.face, 0.0, f.z)

    def fora(q):
        t, u, v = q.local(p)
        return max(q.s0 - t, t - q.s1, 0.0) + math.hypot(u, v)
    meus = [q for q in prismas if q.id == f.id]
    if not meus:
        return None
    este = min(meus, key=fora)
    s0, s1 = este.s0, este.s1
    trechos = []
    for q in meus:
        a, b = (este.local(q.origem + t * q.R[:, 0]) for t in (q.s0, q.s1))
        if q.nome == este.nome and max(abs(x) for x in (*a[1:], *b[1:])) < 1e-3:
            trechos.append(tuple(sorted((float(a[0]), float(b[0])))))
    for a, b in sorted(trechos):                             # para cima e, na volta, para baixo
        s1 = max(s1, b) if a <= s1 + EMENDA else s1
    for a, b in sorted(trechos, reverse=True):
        s0 = min(s0, a) if b >= s0 - EMENDA else s0
    return replace(este, s0=s0, s1=s1)


def conferencias(x, k: int, aco_do_perfil, falta, solda: tuple[float, float] | None):
    """A função (forças da escada nos dois lados da fixação `k`: {lado: (F, M)}) → (conferências do perfil, conferências da solda da travessa). `solda`: (perna, fw)."""
    s, f, q, v = x.s, x.s.fixacoes[k], x.apoios[k], x.v
    p, aco = secao(q.nome), aco_do_perfil(q.nome)
    _s, para_u, para_v = (float(e @ s.n) for e in q.R.T)
    onde = float(q.local(s.ponto(f.face, 0.0, f.z))[0])
    pontas = (1000 * (onde - q.s0), 1000 * (q.s1 - onde))
    comprimento, sem = 1000 * (q.s1 - q.s0), lambda forcas: ([], [])
    if max(abs(para_u), abs(para_v)) < ALINHADO:
        falta(f"alma e da mesa do {q.nome}, que está girado em relação à escada" + (", e da solda da travessa nele" if f.travessa and not f.parafusos else ""))
        return sem
    de_mesa = abs(para_v) >= ALINHADO                        # a normal da escada segue a altura do perfil
    if not f.travessa:
        return _na_viga(x, f, p, aco, de_mesa, pontas, comprimento, q.nome, falta) or sem
    if abs(float((q.origem - s.O) @ s.w)) > FORA_DO_EIXO:    # os filetes, os parafusos e a mesa contam o pilar no meio da travessa
        falta(f"mesa do pilar ({q.nome}) e da {'ligação parafusada' if f.parafusos else 'solda'} da travessa nele, com a escada fora do eixo do pilar")
        return sem
    trav = secao(v["travessa"])
    alto = 1000 * trav.h
    larga = 2000 * (s.y + mm.sobra_da_travessa(pf.perfil(v["braco"])))
    linhas = filetes_da_travessa(q.nome, de_mesa, v["travessa"], larga, solda[0] if solda else 0.0) if not f.parafusos else None
    if not f.parafusos:
        motivo = "ela não tem onde encostar nele" if linhas is None else "ela passa da ponta do pilar" if min(pontas) < alto / 2 else "ela não está no modelo" if solda is None else ""
        if motivo:
            falta(f"solda da travessa no pilar ({q.nome}): {motivo}")
            linhas = None
    solta = p.forma == "I" and not de_mesa and larga < 1000 * (p.h - p.tf)
    if solta:
        falta(f"mesa do pilar ({q.nome}) junto da travessa: ela é mais curta que o pilar e não encosta nas mesas dele")
    if p.forma != "I":
        falta(f"parede do pilar ({q.nome}) em que a travessa se prende")

    def conferir(forcas):
        F = sum(a for a, _m in forcas.values())
        # no meio da travessa, na face do pilar: os nós ficam a meia largura do U dela
        M = sum(m + np.cross((trav.b / 2, lado * x.parafuso(k), 0.0), a) for lado, (a, m) in forcas.items())
        perfil, da_solda = [], []
        if linhas is not None:
            da_solda.append(grupo_de_filetes("Solda da travessa no pilar", linhas, F, M, perna_na_dobra(solda[0], v["travessa"]), solda[1]))
        if p.forma != "I" or solta:
            return perfil, da_solda
        if f.parafusos:
            from estructo.aco.fabricacao import PARAFUSOS
            d = PARAFUSOS[v["diametro"]][0]
            fts = [x.tracao_da_travessa(a, m) for a, m in forcas.values()]
            b = 1000 * (p.b / 4 - p.tw / 2)
            perfil.append(le.placa_rigida("Flexão da mesa do apoio", 1000 * p.tf, b, _largura(1.75 * b, math.inf, pontas), d, max(fts), aco.fu))
            perfil += na_mesa_do_i(sum(fts), sum(fts), p, aco, 0.0, min(pontas), comprimento, False)
        elif de_mesa:                                        # as duas linhas de filete: o binário do momento e a ponta mais puxada da linha
            pela = abs(F[0]) + 1000 * abs(M[1]) / alto + 6000 * abs(M[2]) / min(1000 * p.b, larga)
            perfil += na_mesa_do_i(pela, pela, p, aco, 0.0, min(pontas), comprimento)
        else:
            entre = p.h - p.tf
            # a força vertical na ponta de cada mesa ainda flete o balanço, no plano dela, até a alma
            de_pe = abs(F[2]) / 2 + abs(M[0]) / entre
            perfil.append(ponta_da_mesa(abs(F[0]) / 2 + abs(M[2]) / entre, abs(F[1]), abs(M[1]) / 2 + de_pe * (p.b - p.tw) / 2, p, aco, alto))
        return perfil, da_solda
    return conferir


def _na_viga(x, f, p: SecaoAco, aco: Aco, de_mesa: bool, pontas, comprimento: float, nome: str, falta):
    braco, entre = secao(x.v["braco"]), 1000 * x.s.y

    def de_cada(um):
        # um braço fica mais perto de uma das pontas da peça do que o meio da escada
        perto = min(pontas) - entre
        return lambda forcas: ([c for a, _m in forcas.values() for c in um(float(a[0]), (perto, max(pontas) - entre))], [])
    if min(pontas) <= entre:
        falta(f"alma e da mesa do {nome}, que acaba junto da escada")
        return None
    if p.forma in ("I", "U", "Ue") and not de_mesa:
        return de_cada(lambda fx, e: [alma_de_frente(abs(fx), p, aco, entre, e)])
    if p.forma in ("U", "Ue"):
        return de_cada(lambda fx, e: [mesa_do_u(abs(fx), p, aco, f.parafusos, 1000 * braco.b, entre, e)])
    if p.forma == "I":
        return de_cada(lambda fx, e: na_mesa_do_i(max(fx, 0.0), max(-fx, 0.0), p, aco, 1000 * braco.b, min(e), comprimento))
    falta(f"parede do {nome} em que o braço se solda")
    return None
