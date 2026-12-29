"""O tubo parafusado na chapa de nó (MET.38f, pedido do Eng. Rodrigo de 27/12/2026), como nas «Gusset plate» para tubos do Advance Steel e do Tekla: uma chapa
entra no rasgo da ponta do tubo, soldada nele na fábrica, e se parafusa na chapa de nó, encostada numa face dela ou no mesmo plano, com uma chapa de cada lado.
Sem Qt.

Quem faz a chapa de nó é `ligacoes_metalicas`; aqui entra o que vai da borda dela ao tubo. As medidas são de partida, e quem as confere é
`aplicacoes.ponta_rasgada` (D-4354).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

DENTRO_MINIMO, DENTRO = 60.0, 1.5        # mm e larguras do tubo: o rasgo automático, o mesmo do tubo soldado direto na chapa de nó
MAIS_FINA = 6.3                          # mm, das chapas de fora
DE_PARTIDA = "As medidas são de partida: a ligação do tubo se confere na aba «Soldas», com o edifício processado."


@dataclass(frozen=True)
class Tubo:
    """O que `ligacoes_metalicas` guarda da ponta de um tubo parafusado até a chapa de nó ficar pronta."""
    paredes: tuple[float, float]         # mm, na direção W: onde ficam os rasgos
    largura: float
    lingua: float                        # mm, a espessura da chapa que entra nele
    face: int                            # o lado da chapa de nó em que ela encosta; 0 no plano dela

    @classmethod
    def da_ponta(cls, v: dict, ws, face: int) -> Tubo:
        sanduiche = v["tubo"] == lm.SANDUICHE
        return cls((min(ws), max(ws)), max(ws) - min(ws), v["espessura"] if sanduiche else v["t_tubo"] or v["espessura"], 0 if sanduiche else face)

    def bordas(self, v: dict) -> tuple[float, float]:
        """mm: as da chapa, que passa de cada lado do tubo o que o filete pede."""
        passa = lg.borda_do_tubo(v["perna"] or 0.0)
        return self.paredes[0] - passa, self.paredes[1] + passa

    def desvio(self, v: dict, da_chapa: float) -> float:
        """mm, na normal: do eixo lançado do nó ao meio da chapa do tubo."""
        return da_chapa + self.face * (v["espessura"] + self.lingua) / 2


def completar(obra, v: dict, f, s: str, j: int, b, n: int, filas, borda: float, cobre: float, casco, quadro, desvio: float) -> None:
    """A chapa no rasgo, as de fora, os rasgos e o corte do tubo `b`. `casco`: a chapa de nó pronta, no plano dela; `quadro`: (O, X, Y, N);
    `desvio`: mm, do nó ao plano do meio dela."""
    from shapely.geometry import Polygon
    O, X, Y, N = quadro
    tubo, t, folga = b.tubo, v["espessura"], v["folga_tubo"]
    D3, W3 = b.D[0] * X + b.D[1] * Y, b.W[0] * X + b.W[1] * Y
    plano = tubo.desvio(v, desvio)
    w0, w1 = b.ws

    def p(x: float, w: float, z: float) -> np.ndarray:       # mm: ao longo da barra a partir do nó, na largura e na normal
        q = b.E + x * b.D + w * b.W
        return O + (q[0] * X + q[1] * Y + z * N) / 1000.0
    na_frente = casco.intersection(Polygon([tuple(b.E + x * b.D + w * b.W) for x, w in ((b.t, w0), (1e4, w0), (1e4, w1), (b.t, w1))]))
    ate = max(b.t + cobre, max((float((np.array(q) - b.E) @ b.D) for q in na_frente.exterior.coords), default=0.0) if na_frente.geom_type == "Polygon" else 0.0)
    f.auto["entra"] = max(f.auto.get("entra", 0.0), gl._acima(max(DENTRO_MINIMO, DENTRO * tubo.largura)))  # noqa: SLF001
    entra = v["entra"] or gl._acima(max(DENTRO_MINIMO, DENTRO * tubo.largura))  # noqa: SLF001
    lingua, passos = f"CR{j}{s}", [k * v["passo"] for k in range(n)]
    if tubo.face:
        f.auto["t_tubo"] = t
        comeca = b.t
        no_tubo = gl._acima(ate + folga)  # noqa: SLF001
    else:
        from estructo.geometria.ligacoes_reforcos import _comercial
        f.auto["t_sanduiche"] = _comercial(max(MAIS_FINA, 0.6 * t))
        fora = v["t_sanduiche"] or f.auto["t_sanduiche"]
        comeca = gl._acima(ate + folga)  # noqa: SLF001
        fim = comeca + cobre
        no_tubo = fim + folga
        furos = [(x, w) for x in (*(b.t + borda + q for q in passos), *(comeca + borda + q for q in passos)) for w in filas]
        f.parafusar(f"PF{j}{s}", [p(x, w, desvio + t / 2) for x, w in furos], -N, v)
        for letra, lado in (("A", 1), ("B", -1)):
            f.chapa(f"CS{j}{letra}{s}", p(b.t, 0.0, desvio + lado * (t + fora) / 2), D3, W3, gl._retangulo(0.0, fim - b.t, w0, w1), fora, v["aco"])  # noqa: SLF001
    acaba = no_tubo + entra
    if 1000 * (b.q.s1 - b.q.s0) < acaba + 20.0:
        raise LigacaoInvalida(f"{obra.nome(b.ident)} é curta demais para esta ligação")
    contorno = gl._retangulo(0.0, acaba - comeca, w0, w1)  # noqa: SLF001
    gl._conferir_furos(f, contorno, [(borda + x, w, gl._d(v)[1]) for x in passos for w in filas], gl._d(v)[0])  # noqa: SLF001
    f.chapa(lingua, p(comeca, 0.0, plano), D3, W3, contorno, tubo.lingua, v["aco"])
    f.soldar(f"SR{j}{s}", b.ident, [lingua], {**v, "solda": ps.FILETE}, lados=ps.DOIS_LADOS)
    for w in tubo.paredes:
        f.rasgar(b.ident, p(no_tubo, w, plano), p(acaba, w, plano), N, tubo.lingua)
    ponta = b.q.origem + (b.q.s1 if b.ponta else b.q.s0) * b.q.R[:, 0]
    f.cortar(b.ident, ponta + no_tubo / 1000 * D3, ponta - gl.PARA_FORA * D3, -D3)
    f.avisar(DE_PARTIDA)
