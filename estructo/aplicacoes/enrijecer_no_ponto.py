"""O enrijecedor posto no ponto clicado do perfil (MET.36b, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

O cursor prende na altura de cada mesa das peças que chegam pela mesa do perfil, de esquadro ou inclinadas, na alma das que chegam de topo ou por cima e no
meio da peça; fora disso anda na medida redonda que o zoom permite distinguir. A alça da posição prende nos mesmos lugares (MET.36d), e a peça pode ter altura
variável (D-3845). A geometria do enrijecedor é a da macro (`geometria.ligacoes_metalicas`).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.ligacoes_metalicas import gerar
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo.perfis_metalicos import perfil

CHEGA = 0.05                     # m, da ponta da outra peça à superfície desta
DE_ESQUADRO = 0.02               # cosseno
AO_LONGO = 0.5                   # seno: a menos de 30° desta, a outra corre junto dela
EM_PE = 0.7                      # seno: mais em pé que isto, as mesas não são a de cima e a de baixo


@dataclass(frozen=True)
class Marca:
    s: float                     # m, do começo da peça
    nome: str


@dataclass(frozen=True)
class Reta:
    """Os trechos alinhados de uma peça; a viga que se repete nos pavimentos tem uma por repetição."""
    inicio: tuple
    eixo: tuple
    comprimento: float
    marcas: tuple[Marca, ...]


@dataclass(frozen=True)
class Lugar:
    posicao: float               # mm, do começo da peça
    comprimento: float           # mm, da peça
    onde: str = ""               # em que prendeu
    ponto: tuple = ()            # m


def retas(edificio, ident: str, x: lm.LigacaoMetalica | None = None) -> list[Reta]:
    """`LigacaoInvalida` na peça que não recebe enrijecedor. Com `x`, começam na ponta de que ela conta a posição (D-4245)."""
    nova = lm.LigacaoMetalica(tipo=lm.ENRIJECEDORES, pecas=[ident])
    if x is not None:
        lm.com_o_espelho_de(nova, x)
    obra = gl._Obra(edificio, nova)  # noqa: SLF001
    saida = []
    for trechos, inicio, eixo in gl._linhas(obra, ident):  # noqa: SLF001
        fim = max(float((q.origem + q.s1 * eixo - inicio) @ eixo) for q in trechos)
        meio = gl._posicao(obra, ident, {"posicao": None}, gl.Feito(), trechos, inicio, eixo)  # noqa: SLF001
        lo, hi = (f(q.caixa[k] for q in trechos) for k, f in ((0, _menor), (1, _maior)))
        marcas = [m for q in pa.prismas(edificio, perto=(lo - CHEGA, hi + CHEGA), inteiras=True) if q.id != ident and q.nome
                  for m in _de_quem_chega(edificio, obra.nome(q.id), q, trechos, inicio, eixo) if 0.0 < m.s < fim]
        saida.append(Reta(_t(inicio), _t(eixo), fim, tuple(dict.fromkeys((Marca(meio, "no meio"), *marcas)))))
    return saida


def _menor(xs) -> np.ndarray:
    return np.min(list(xs), axis=0)


def _maior(xs) -> np.ndarray:
    return np.max(list(xs), axis=0)


def _de_quem_chega(edificio, nome: str, q, trechos, inicio, eixo) -> list[Marca]:
    """As mesas ou a alma da peça no ponto em que ela chega a esta ou passa por ela. Na inclinada, a mesa conta onde encontra a face desta, como na macro do
    joelho: mais para dentro ela já está noutra altura."""
    w = q.R[:, 0]
    if perfil(q.nome).forma not in ("I", "U"):
        return []
    n = w - float(w @ eixo) * eixo
    if (seno := float(np.linalg.norm(n))) < AO_LONGO:                # corre junto desta: a mesa não chega a ponto nenhum
        return []
    n = n / seno
    # onde a reta dela passa mais perto do eixo desta, e se ela existe ali
    t = min(max(float((inicio - q.origem) @ n) / seno, q.s0), q.s1)
    ponto = q.origem + t * w
    s = float((ponto - inicio) @ eixo)
    raio = max(float(np.linalg.norm(np.array([*x.secao, *x.secao1]), axis=1).max()) for x in trechos)
    fora = float(np.linalg.norm(ponto - inicio - s * eixo))
    alto = float(np.linalg.norm(np.array([*q.secao, *q.secao1]), axis=1).max())
    if fora > raio + alto + CHEGA:
        return []
    inclinada = abs(float(w @ eixo)) > DE_ESQUADRO or bool(q.secao1)     # na altura variável a mesa se inclina com o eixo de esquadro
    varia = inclinada and any(x.secao1 for x in trechos)
    face = _face(edificio, q, trechos, inicio, eixo, n, s) if inclinada else 0.0

    def em(v0: float, v1: float) -> float:
        """Onde a reta que corre na altura `v0` no começo dela e `v1` no fim cruza a face."""
        a, b = (q.origem + k * w + v * q.R[:, 2] - inicio for k, v in ((q.s0, v0), (q.s1, v1)))
        d, f, onde = b - a, face, s
        for _k in range(6 if varia else 1):                          # a face da peça de altura variável depende de onde se cruza com ela
            if varia and _k:
                f = _face(edificio, q, trechos, inicio, eixo, n, onde)
            onde = float((a + (f - float(a @ n)) / float(d @ n) * d) @ eixo)
        return onde
    if abs(float(q.R[:, 1] @ eixo)) < DE_ESQUADRO:                   # a altura dela corre no plano das duas: a viga no pilar
        tf, saida = perfil(q.nome).tf / 1000.0, []
        for ponta, sinal in ((max, -1.0), (min, 1.0)):
            v0, v1 = (ponta(c[1] for c in secao) for secao in (q.secao, q.secao1 or q.secao))
            meia = sinal * tf / 2 * float(np.hypot(1.0, (v1 - v0) / (q.s1 - q.s0)))
            de_pe = abs(float(w[2])) > EM_PE
            onde = "na mesa" if de_pe else f"na mesa de {'cima' if (ponta is max) == (q.R[2, 2] > 0) else 'baixo'}"
            saida.append(Marca(round(em(v0 + meia, v1 + meia), 6), f"{onde} de {nome}"))
        return saida
    if abs(float(q.R[:, 2] @ eixo)) < DE_ESQUADRO:                   # a viga na viga, ou o pilar que nasce nela
        return [Marca(round(em(0.0, 0.0), 6), f"na alma de {nome}")]
    return []


def _meio(q) -> np.ndarray:
    return q.origem + (q.s0 + q.s1) / 2 * q.R[:, 0]


def _face(edificio, q, trechos, inicio, eixo, n, s: float) -> float:
    """m ao longo de `n`: a face desta em que a outra encosta, ou a ponta dela quando há chapa entre as duas. Zero na que atravessa."""
    cortada = min(pa.prismas(edificio, ids={q.id}), key=lambda c: float(np.linalg.norm(_meio(c) - _meio(q))))      # a viga se repete nos pavimentos
    pontas = sorted(float((cortada.origem + k * cortada.R[:, 0] - inicio) @ n) for k in (cortada.s0, cortada.s1))
    x = min(trechos, key=lambda x: max(float((x.origem + x.s0 * eixo - inicio) @ eixo) - s, s - float((x.origem + x.s1 * eixo - inicio) @ eixo)))
    if abs(float(x.R[:, 2] @ n)) > 0.5:                              # pela mesa
        ali = min(max(float((inicio + s * eixo - x.origem) @ eixo), x.s0), x.s1)
        lados = [float((x.origem + v * x.R[:, 2] - inicio) @ n) for v in gl._faces_em(x, ali)]  # noqa: SLF001
    else:                                                            # pela alma
        lados = [float((x.origem + u / 1000 * x.R[:, 1] - inicio) @ n) for u in gl._alma(x)]  # noqa: SLF001
    antes, depois = min(lados), max(lados)
    if pontas[0] < antes - CHEGA and pontas[1] > depois + CHEGA:
        return 0.0
    if sum(pontas) > antes + depois:
        return pontas[0] if depois < pontas[0] < depois + CHEGA else depois
    return pontas[1] if antes - CHEGA < pontas[1] < antes else antes


def lugar(rs: list[Reta], na_reta, passo: float, folga: float) -> Lugar | None:
    """`na_reta`: (início, eixo, comprimento) → (m ao longo dela, distância do cursor a ela em px), ou None na reta vista de topo. `passo` e `folga` em m."""
    achados = [(a[1], k, a[0]) for k, r in enumerate(rs) if (a := na_reta(r.inicio, r.eixo, r.comprimento)) is not None]
    if not achados:
        return None
    _d, k, s = min(achados)
    r = rs[k]
    marca = min(r.marcas, key=lambda m: abs(m.s - s), default=None)
    if marca is not None and abs(marca.s - s) <= folga:
        s, onde = marca.s, marca.nome
    else:
        s, onde = min(max(round(s / passo) * passo, 0.0), r.comprimento), ""
    return Lugar(round(1000 * s, 1), 1000 * r.comprimento, onde, tuple(o + s * e for o, e in zip(r.inicio, r.eixo)))


@dataclass(frozen=True)
class Prende:
    """Onde a alça da posição prende (MET.36d). `falta`: mm, do enrijecedor de que se mede a posição ao que está na mão, nos repetidos."""
    reta: Reta
    falta: float

    def em(self, valor: float, folga: float) -> tuple[float, Marca] | None:
        """(a posição, a marca em que prendeu) quando o enrijecedor na mão está a até `folga` de uma marca; tudo em mm."""
        d, m = min(((abs(1000 * m.s - valor - self.falta), m) for m in self.reta.marcas), key=lambda t: t[0])
        posicao = round(1000 * m.s - self.falta, 1)
        return (posicao, m) if d <= folga and posicao >= 0 else None

    def marcas(self) -> list[tuple[tuple, Marca]]:
        """[(ponto no eixo da peça, marca)], para o desenho."""
        return [(tuple(o + m.s * e for o, e in zip(self.reta.inicio, self.reta.eixo)), m) for m in self.reta.marcas]


def prende_a_alca(edificio, x: lm.LigacaoMetalica, ponto, valor: float) -> Prende | None:
    """`ponto` e `valor` são os da alça da posição quando foi pega; None na ligação que não é de enrijecedores."""
    if x.tipo != lm.ENRIJECEDORES:
        return None
    p = np.array(ponto, float)

    def ao_eixo(r: Reta) -> float:
        return float(np.linalg.norm(np.cross(p - r.inicio, r.eixo)))
    r, v = min(retas(edificio, x.pecas[0], x), key=ao_eixo), lm.completos(x)
    if v["quantidade"] == 1:
        return Prende(r, 0.0)
    # o que está na mão, contado do primeiro
    return Prende(r, v["passo"] * round((1000 * float((p - r.inicio) @ np.array(r.eixo)) - valor) / v["passo"]))


def _t(p) -> tuple:
    return tuple(float(c) for c in p)


def enrijecedor(edificio, ident: str, posicao: float, parametros: dict | None = None) -> lm.LigacaoMetalica:
    """A ligação nova, ainda fora do edifício."""
    return no_ponto(edificio, lm.ENRIJECEDORES, ident, posicao, parametros)


def no_ponto(edificio, tipo: str, ident: str, posicao: float, parametros: dict | None = None) -> lm.LigacaoMetalica:
    """O enrijecedor ou a abertura na alma (MET.42d) a `posicao` mm do começo da peça."""
    do_comeco = {"de": lm.NO_INICIO} if tipo == lm.ABERTURA else {}
    [x] = gl.candidatas(edificio, tipo, [ident], {**(parametros or {}), "posicao": posicao, **do_comeco})
    return x


__all__ = ["Lugar", "Marca", "Prende", "Reta", "enrijecedor", "gerar", "lugar", "no_ponto", "prende_a_alca", "retas"]
