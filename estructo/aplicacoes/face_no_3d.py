"""AS.7e: a face de aço sob o cursor da vista 3D, e o ponto marcado nela. Sem Qt.

No plano, os furos se lançam na vista; no 3D, na face que se aponta. Ela vira uma vista: a normal para quem olha, a horizontal na direção mais deitada da
face, para a direita da tela, e a origem no canto dela. Na chapa vale a face principal, também para quem toca a espessura; no perfil, o lado plano da
mesa ou da alma, e a curva entre os dois passa ao lado mais perto. Depois do primeiro ponto, o plano fica.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aplicacoes.estrutura_3d import Apontado, Camera, Ponto2, Ponto3
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo.vistas_trabalho import VistaTrabalho

LADO_PLANO = 0.010                   # m: abaixo disto, o lado da seção é da curva ou da ponta da mesa
DE_LADO = 0.05                       # seno da visada com a face, abaixo do qual ela está de topo para quem olha
PASSOS = (0.001, 0.005, 0.010, 0.025, 0.050, 0.100, 0.250, 0.500, 1.0)       # m
PASSO_PX = 4.0
CAPTURA_PX = 11.0
EIXO_PX = 7.0


@dataclass(frozen=True)
class Face:
    id: str
    nome: str                                        # da peça
    vista: VistaTrabalho
    contorno: np.ndarray = field(compare=False)      # (n × 2), na vista
    meio: tuple[float, float] = (0.0, 0.0)           # o da chapa ou o do perfil inteiro, na vista
    furos: np.ndarray = field(default_factory=lambda: np.empty((0, 2)), compare=False)        # os centros dos que já existem, na vista

    @property
    def no_espaco(self) -> list[Ponto3]:
        return [self.vista.no_espaco(*q) for q in self.contorno.tolist()]


class Faces:
    """As faces das peças de aço de um edifício que não muda enquanto isto vale. `ids`: só destas peças, as que aparecem."""

    def __init__(self, edificio, ids=None) -> None:
        self.edificio = edificio
        self._prismas: list | None = None
        self._ids, self._feitas = ids, {}

    def _ler(self) -> None:
        e, ids = self.edificio, self._ids
        chapas = {c.id: c for c in e.chapas_metalicas if ids is None or c.id in ids}
        perfis = {x.id for x in (*e.pilares, *(v for p in e.pavimentos for v in p.vigas), *e.barras_metalicas)}
        self._prismas = pa.prismas(e, perfis if ids is None else perfis.intersection(ids), quebradas=True)
        self._da_chapa = [False] * len(self._prismas)        # False no perfil; None na curva da chapa dobrada
        for c in chapas.values():
            partes = pa.trechos_da_chapa(c)
            planas = len(partes)
            if c.dobras:
                from estructo.geometria.chapa_dobrada import aberta
                planas = len(aberta(c).planas)
            self._prismas += partes
            self._da_chapa += [True if k < planas else None for k in range(len(partes))]
        self._lo, self._hi = (np.array([x.caixa[k] for x in self._prismas]).reshape(-1, 3) for k in (0, 1))
        self._nomes = {x.id: x.nome for x in (*e.pilares, *(v for p in e.pavimentos for v in p.vigas), *e.barras_metalicas, *chapas.values())}
        lugares = [(p, g.direcao) for g in e.parafusos_metalicos for p in g.lugares]
        for c in chapas.values():
            if not c.dobras:
                lugares += [(c.ponto(x, y), c.normal) for x, y, *_d in (*c.furos, *c.oblongos)]
        self._furos = np.array([(*p, *w) for p, w in lugares], float).reshape(-1, 6)

    def sob(self, camera: Camera, q: Ponto2) -> Face | None:
        """A face da peça da frente que o cursor toca; None no vazio, na ponta do perfil, na curva da chapa e na face que está de topo."""
        if self._prismas is None:
            self._ler()
        if not self._prismas:
            return None
        o, d = (np.array(x, float) for x in camera.raio(q))
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (self._lo - 1e-6 - o) / d, (self._hi + 1e-6 - o) / d
        paralelo = np.abs(d) < 1e-12                         # fora da faixa: a visada nunca entra nela
        dentro = (self._lo - 1e-6 <= o) & (o <= self._hi + 1e-6)
        entra = np.where(paralelo, np.where(dentro, -np.inf, np.inf), np.minimum(a, b)).max(1)
        sai = np.where(paralelo, np.where(dentro, np.inf, -np.inf), np.maximum(a, b)).min(1)
        tocadas = np.flatnonzero(entra <= sai)
        melhor = None
        for k in tocadas[np.argsort(entra[tocadas])].tolist():
            if melhor is not None and entra[k] > melhor[0]:
                break
            trechos = self._prismas[k].trechos(o + entra[k] * d, d)
            if trechos and (melhor is None or entra[k] + trechos[0][0] < melhor[0] - 1e-7):
                melhor = entra[k] + trechos[0][0], k
        if melhor is None:
            return None
        t, k = melhor
        return self._da_chapa_em(k, camera, d) if self._da_chapa[k] else None if self._da_chapa[k] is None else self._do_perfil_em(k, o + t * d, camera, d)

    def ainda_tem(self, face: Face) -> bool:
        """Se a peça dela continua com esta mesma face: não mudou nem se moveu."""
        if self._prismas is None:
            self._ler()
        alvo = np.array(face.no_espaco)
        return any(len(f) == len(alvo) and np.abs(f - alvo).max() < 1e-5 for x in self._prismas if x.id == face.id for f in x.faces)

    def com_os_cantos(self, camera: Camera, q: Ponto2) -> Face | None:
        """Como `sob`, mas o canto e o meio do lado de uma peça da frente também se alcançam de fora dela, logo ao lado."""
        face = self.sob(camera, q)
        o, d = camera.raio(q)

        def ate(f: Face) -> float:
            n = f.vista.normal
            return sum((a - b) * c for a, b, c in zip(f.vista.origem, o, n)) / sum(a * b for a, b in zip(d, n))
        melhor = face
        for k in range(8):
            r = 0.7 * CAPTURA_PX
            outra = self.sob(camera, (q[0] + r * math.cos(k * math.pi / 4), q[1] + r * math.sin(k * math.pi / 4)))
            if outra is None or melhor is not None and (outra.id == melhor.id or ate(outra) > ate(melhor) - 1e-6):
                continue
            if (a := apontar(outra, camera, q)) is not None and a.tipo in ("Canto", "Meio"):
                melhor = outra
        return melhor

    def _da_chapa_em(self, k: int, camera: Camera, d) -> Face | None:
        x = self._prismas[k]
        frente = float(x.R[:, 0] @ d) < 0                    # a normal da chapa vem para quem olha
        if abs(float(x.R[:, 0] @ d)) < DE_LADO:
            return None
        return self._face((k, frente), x, x.faces[1 if frente else 0], x.R[:, 0] * (1.0 if frente else -1.0), x.R[:, 1], camera)

    def _do_perfil_em(self, k: int, ponto, camera: Camera, d) -> Face | None:
        """O lado da seção que o ponto toca; na curva e na ponta da mesa, o lado plano mais perto que se vê."""
        x = self._prismas[k]
        s, *uv = x.local(ponto)
        for s0, c in ((x.s0, x.n0), (x.s1, x.n1)):           # a ponta do perfil não se fura
            if abs(float(np.array(c or (1.0, 0.0, 0.0)) @ (s - s0, *uv))) < 1e-6:
                return None
        secao = np.array(x.secao, float)
        if x.secao1:
            t = min(1.0, max(0.0, (s - x.s0) / (x.s1 - x.s0)))
            secao = secao * (1.0 - t) + np.array(x.secao1) * t
        lados = np.roll(secao, -1, 0) - secao
        tamanhos = np.maximum(np.linalg.norm(lados, axis=1), 1e-12)
        ao_longo = np.clip(((uv - secao) * lados).sum(1) / tamanhos ** 2, 0.0, 1.0)
        n = len(secao)
        tocado = int(np.linalg.norm(secao + ao_longo[:, None] * lados - uv, axis=1).argmin())
        if tamanhos.max() < LADO_PLANO:                      # o tubo redondo pequeno só tem facetas
            ordem = [tocado]
        else:
            volta = sorted(range(-(n // 2), n // 2 + 1), key=abs)
            ordem = [i for i in dict.fromkeys((tocado + j) % n for j in volta) if tamanhos[i] >= LADO_PLANO]
        for i in ordem:
            q = x.faces[2 + i] if not x.empenada else None
            if q is None:
                return None
            normal = np.cross(q[1] - q[0], q[3] - q[0])
            normal /= np.linalg.norm(normal)
            meio = np.vstack(x.faces[:2]).mean(0)
            if len(secao) == len(x.secao) and not self._para_fora(secao, i, normal, x):
                normal = -normal
            if normal @ d < -DE_LADO:
                eixo = q[3] - q[0]
                return self._face((k, i), x, q, normal, eixo / np.linalg.norm(eixo), camera, meio)
        return None

    @staticmethod
    def _para_fora(secao, i: int, normal, x) -> bool:
        a, b = secao[i], secao[(i + 1) % len(secao)]
        area = float((secao[:, 0] * np.roll(secao[:, 1], -1) - np.roll(secao[:, 0], -1) * secao[:, 1]).sum())
        fora = np.array([b[1] - a[1], a[0] - b[0]]) * math.copysign(1.0, area)
        return float((normal @ x.R)[1:] @ fora) > 0

    def _face(self, chave, x, poligono, n, u, camera: Camera, meio=None) -> Face:
        """A vista da face. `poligono`: os vértices no espaço; `u`: um dos lados dela; `meio`: o do perfil, que serve à origem e aos eixos."""
        u = u - (u @ n) * n
        u /= np.linalg.norm(u)
        outro = np.cross(n, u)
        if abs(outro[2]) < abs(u[2]) - 1e-6:
            u = outro
        direita, cima, _longe = (np.array(c) for c in camera.base())
        lado = float(u @ direita)
        if lado < -1e-9 or abs(lado) <= 1e-9 and u @ cima < 0:
            u = -u
        chave = (*chave, tuple(np.round(u, 6).tolist()))
        if chave in self._feitas:
            return self._feitas[chave]
        v = np.cross(n, u)
        p = np.array(poligono, float)
        # no perfil, a medida é a da altura inteira, e não a do trecho reto da alma
        todos = p if meio is None else np.vstack(x.faces[:2])
        na_vista = todos @ np.column_stack([u, v])
        lo, hi = na_vista.min(0), na_vista.max(0)
        origem = lo[0] * u + lo[1] * v + (p[0] @ n) * n
        vista = VistaTrabalho("", tuple((np.round(origem, 9) + 0.0).tolist()), tuple((np.round(u, 12) + 0.0).tolist()), tuple((np.round(v, 12) + 0.0).tolist()))
        eixos = np.column_stack([u, v])
        contorno = (p - origem) @ eixos
        f, w = self._furos[:, :3] - origem, self._furos[:, 3:]
        perto = (np.abs(np.abs(w @ n) - 1.0) < 1e-3) & (np.abs(f @ n) < pa.ALCANCE)
        furos = f[perto] @ eixos
        furos = furos[((furos >= contorno.min(0) - 1e-6) & (furos <= contorno.max(0) + 1e-6)).all(1)]
        feita = Face(x.id, self._nomes.get(x.id, ""), vista, contorno, tuple(((hi - lo) / 2).tolist()), furos)
        self._feitas[chave] = feita
        return feita


def _passo(camera: Camera) -> float:
    return next((p for p in PASSOS if p * camera.escala >= PASSO_PX), PASSOS[-1])


def apontar(face: Face, camera: Camera, q: Ponto2, anterior: Ponto3 | None = None, em_circulo: bool = False) -> Apontado | None:
    """O ponto do plano da face sob o cursor: um canto, o meio de um lado, o centro ou um furo que já existe; no eixo do meio da face, a outra medida segue
    o cursor; livre, arredonda a partir do canto. `em_circulo`: o ponto se alinha também com o `anterior`, o centro do círculo."""
    vista = face.vista
    o, d = camera.raio(q)
    n = vista.normal
    anda = sum(a * b for a, b in zip(d, n))
    if abs(anda) < DE_LADO:
        return None
    k = sum((a - b) * c for a, b, c in zip(vista.origem, o, n)) / anda
    x, y, _z = vista.no_plano([a + k * b for a, b in zip(o, d)])

    def feito(x: float, y: float, tipo: str = "") -> Apontado:
        return Apontado(tuple(round(c, 7) + 0.0 for c in vista.no_espaco(x, y)), tipo, face.nome)
    c = face.contorno
    marcas = [("Furo", face.furos), ("Centro", np.array([face.meio])), ("Canto", c), ("Meio", (c + np.roll(c, -1, 0)) / 2)]
    direita, cima, _longe = camera.base()
    na_tela = np.array([[sum(a * b for a, b in zip(e, t)) for t in (direita, cima)] for e in (vista.u, vista.v)]) * camera.escala
    achadas = []
    for i, (tipo, pontos) in enumerate(marcas):
        if len(pontos):
            longe = np.linalg.norm((pontos - (x, y)) @ na_tela, axis=1)
            j = int(longe.argmin())
            if longe[j] <= CAPTURA_PX:
                achadas.append((round(float(longe[j]) / 3.0), i, tipo, pontos[j]))
    if achadas:
        _d, _i, tipo, p = min(achadas, key=lambda a: a[:2])
        return feito(float(p[0]), float(p[1]), tipo)
    passo, tipo, saida = _passo(camera), "", []
    centro = vista.no_plano(anterior) if em_circulo and anterior is not None else None
    for i, valor in enumerate((x, y)):
        eixos = [face.meio[i], *([centro[i]] if centro is not None else [])]
        perto = min(eixos, key=lambda e, valor=valor: abs(e - valor))
        if abs(perto - valor) * float(np.linalg.norm(na_tela[i])) <= EIXO_PX:
            saida.append(perto)
            tipo = "Eixo"
        else:
            saida.append(round(valor / passo) * passo)
    return feito(*saida, tipo)
