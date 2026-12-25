"""SE.6a: as bases de sapatas e tubulões no solo: CRV e tensão admissível pela média das sondagens, tensões e recalques, com as vizinhas. Sem Qt.

- Tensões: base rígida sobre o solo que só comprime (`sapatas.contato` na retangular, `tubuloes.contato` na circular).
- Recalque da base sozinha: q ÷ CRV, q a tensão média, o mesmo das molas do modelo.
- Bacia: em cada ponto, a soma do recalque que cada base causa, como na bacia das estacas (D-2799, decisão do Eng. Rodrigo). A forma é a do meio
  elástico em camadas (Steinbrenner, `settlement`), com E por faixa de NSPT (`padrao`), e o tamanho é o que dá, na média da própria base,
  q ÷ CRV: a bacia e as molas contam a mesma história (D-2843). A base circular entra como o quadrado de mesma área, a pressão é a média, e a
  base que levanta não alivia as vizinhas. A base na rocha recalca só debaixo dela.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.fundacoes import kv_nspt, tubuloes
from estructo.fundacoes import molas as fm
from estructo.fundacoes.interacao import capacidade, padrao, perfis, rasas, tabelas
from estructo.fundacoes.sapatas import contato
from estructo.fundacoes.sapatas.sapatacalc import settlement as st
from estructo.geometria import nucleo

DIVISOES = 8                              # pontos por lado, na média do recalque de uma base
FOLGA_DO_CRV = 2.0                        # recalque elástico ÷ q/CRV a partir do qual sai o aviso


@dataclass(frozen=True)
class Base:
    nome: str
    x: float                              # m, no edifício
    y: float
    cota: float                           # m, absoluta, do fundo
    bx: float                             # m, os lados; no círculo, os do quadrado de mesma área
    by: float
    angulo: float = 0.0                   # graus, do lado bx com o eixo x
    diametro: float | None = None         # m, na base circular

    def __post_init__(self):
        if min(self.bx, self.by) <= 0.0:
            raise ValueError("Informe os lados da base, maiores que zero.")

    @classmethod
    def circular(cls, nome: str, x: float, y: float, cota: float, diametro: float) -> Base:
        lado = rasas.lado_equivalente(diametro)
        return cls(nome, x, y, cota, lado, lado, 0.0, diametro)

    @property
    def area(self) -> float:
        return self.bx * self.by

    def locais(self, pontos) -> np.ndarray:
        """Os pontos (n × 2, m, do edifício) nos eixos da base."""
        c, s = math.cos(math.radians(self.angulo)), math.sin(math.radians(self.angulo))
        d = np.atleast_2d(np.asarray(pontos, dtype=float)) - (self.x, self.y)
        return np.column_stack((d[:, 0] * c + d[:, 1] * s, d[:, 1] * c - d[:, 0] * s))

    def malha(self) -> np.ndarray:
        """Pontos (n × 2, m, do edifício) no centro das células da base."""
        c, s = math.cos(math.radians(self.angulo)), math.sin(math.radians(self.angulo))
        t = (np.arange(DIVISOES) + 0.5) / DIVISOES - 0.5
        u, v = (g.ravel() for g in np.meshgrid(t * self.bx, t * self.by))
        return np.column_stack((self.x + u * c - v * s, self.y + u * s + v * c))


@dataclass(frozen=True)
class _Meio:
    """O solo de uma sondagem sob a base."""
    peso: float
    camadas: tuple[st.CamadaSolo, ...]    # vazia: rocha
    prof: float                           # m, do fundo da base
    limite: float                         # m, do indeslocável
    medio: float                          # m, recalque médio da base com 1 kPa


@dataclass(frozen=True)
class SoloDaBase:
    kv: float                             # kN/m³
    tensao: float                         # kPa, admissível, sem o fator do vento
    regra: str
    memoria: tuple[str, ...]
    avisos: tuple[str, ...]
    meios: tuple[_Meio, ...]


def _elastico(perfil, base: Base, prof: float, peso: float, par) -> tuple[_Meio, tuple[str, ...]]:
    camadas, rocha = fm.perfil_elastico(perfil)
    leituras = sorted(perfil.spt)
    camadas = tuple(st.CamadaSolo(c.topo, c.base, e / 1000.0, nu, c.descricao) for c in camadas
                    for e, nu in [par.modulo_do_solo(*tabelas.leitura(perfil.camadas, (c.topo + c.base) / 2.0, next(n for z, n in leituras if z >= c.base - 1e-9),
                                                                      tabelas.TUBULAO if base.diametro else tabelas.SAPATA, tabelas.MODULO))])
    fundo = camadas[-1].base if camadas else 0.0
    if fundo <= prof + 1e-6:
        if rocha:
            return _Meio(peso, (), prof, prof, 0.0), ()
        raise ValueError(f"A base {base.nome} fica abaixo do fim da {perfil.nome}: sem recalque a estimar.")
    regra = prof + st.fator_profundidade_efetivo(rasas.FATOR_PROFUNDIDADE, base.bx, base.by) * min(base.bx, base.by)
    limite = min(fundo, regra)
    cantos = (-base.bx / 2.0, base.bx / 2.0, -base.by / 2.0, base.by / 2.0)
    medio = float(st.recalque_retangulo(base.locais(base.malha()), *cantos, 1.0, camadas, prof, limite).mean())
    avisos = () if rocha or fundo >= regra - 1e-6 else (
        f"a {perfil.nome} termina a {fm._n(fundo, 2)} m e o solo influi até {fm._n(regra, 2)} m: a bacia fica mais estreita que a real",)
    return _Meio(peso, camadas, prof, limite, medio), avisos


def solo(base: Base, furos, criterio: str = perfis.DUAS, sondagem: str = "", *, metodo: str = rasas.BASICA, regra: str | None = None,
         kv: float | None = None, tensao: float | None = None, **opcoes) -> SoloDaBase:
    """O solo da base com a média das sondagens que valem nela. `regra` da tensão admissível: por padrão N/4 na circular e N/5 na retangular. `kv`
    (kN/m³) e `tensao` (kPa) digitados valem no lugar dos calculados; `opcoes`: as de `rasas.calcular`."""
    if kv is not None and kv <= 0.0:
        raise ValueError("O CRV informado deve ser maior que zero.")
    regra = regra or (kv_nspt.N4 if base.diametro else kv_nspt.N5)
    par, crv, adm, memoria, avisos, meios = padrao.parametros(1.0), 0.0, 0.0, [], [], []
    for p, w in perfis.pesos(furos, (base.x, base.y), criterio, sondagem):
        prof = p.profundidade(base.cota)
        if prof < 0.0:
            raise ValueError(f"A base {base.nome} fica acima da boca da {p.nome}.")
        if kv is None:
            c = rasas.calcular(p, base.bx, base.by, prof, metodo, tipo=tabelas.TUBULAO if base.diametro else tabelas.SAPATA, **opcoes)
            crv += w * c.kv
            memoria += [f"{p.nome} ({fm._n(100.0 * w, 0)} %): {m}" for m in c.memoria]
            avisos += c.avisos
        a = capacidade.base(p, base.bx, base.by, prof, regra, tensao)
        adm += w * a.tensao
        if a.memoria:
            memoria.append(f"{p.nome}: σadm = {fm._n(a.tensao, 0)} kPa, {a.memoria}")
        meio, faltas = _elastico(p, base, prof, w, par)
        meios.append(meio)
        avisos += (*a.avisos, *faltas)
    kv_final = kv if kv is not None else crv
    vezes = kv_final * sum(m.peso * m.medio for m in meios)
    if vezes > FOLGA_DO_CRV:
        avisos.append(f"com o módulo de elasticidade do solo pelo NSPT o recalque seria {fm._n(vezes, 1)} vezes o do CRV adotado: confira o CRV")
    return SoloDaBase(kv_final, adm, "digitada" if tensao is not None else regra, tuple(memoria),
                      tuple(dict.fromkeys(avisos)), tuple(meios))


@dataclass(frozen=True)
class Tensoes:
    media: float                          # kPa
    maxima: float                         # kPa, na borda
    minima: float
    comprimida: float                     # fração da área


def tensoes(base: Base, n: float, mx: float, my: float) -> Tensoes:
    """N (kN, compressão, com o peso do elemento), `mx` e `my` (kN·m) no centro do fundo: `mx` = ∫q·x dA e `my` = ∫q·y dA, nos eixos da base. ValueError
    com tração ou com a resultante fora."""
    if base.diametro:
        c = tubuloes.contato(base.diametro, n, math.hypot(mx, my))
    elif n <= 0.0:
        raise ValueError("A base não resiste a tração.")
    else:
        c = contato.resolver(base.bx, base.by, n, mx / n, my / n)
    return Tensoes(n / base.area, c.qmax, c.qmin, c.fracao)


@dataclass(frozen=True)
class Verificacao:
    tensoes: Tensoes | None               # None: tração ou resultante fora da base
    admissivel: float                     # kPa, com o fator do vento
    recalque: float                       # m
    limite: float                         # m

    @property
    def atende(self) -> bool:
        t = self.tensoes
        return (t is not None and t.maxima <= self.admissivel * (1.0 + 1e-9) and self.recalque <= self.limite + 1e-9
                and t.comprimida >= contato.AREA_MINIMA["característica"] - 1e-9)


def verificar(base: Base, s: SoloDaBase, n: float, mx: float, my: float, recalque: float, limite: float, *, vento: bool = False) -> Verificacao:
    """Numa combinação característica. `recalque` (m): o da bacia na base (`recalques`); `vento`: ação variável principal."""
    try:
        t = tensoes(base, n, mx, my)
    except ValueError:
        t = None
    return Verificacao(t, s.tensao * (contato.FATOR_VENTO if vento else 1.0), recalque, limite)


def camadas_abaixo(m: _Meio, abaixo: float) -> tuple[st.CamadaSolo, ...]:
    """As que encolhem de `abaixo` metros sob a base para baixo."""
    return m.camadas if abaixo <= 0.0 else tuple(replace(c, topo=max(c.topo, m.prof + abaixo)) for c in m.camadas if c.base > m.prof + abaixo + 1e-9)


def _forma(base: Base, s: SoloDaBase, pontos, cota: float | None = None) -> np.ndarray:
    """Recalque (m) em cada ponto com 1 kPa na base, na `cota` abaixo dela (padrão, e acima dela: a do fundo): o que encolhe o solo daí para baixo."""
    abaixo = 0.0 if cota is None else max(base.cota - cota, 0.0)
    locais = base.locais(pontos)
    cantos = (-base.bx / 2.0, base.bx / 2.0, -base.by / 2.0, base.by / 2.0)
    dentro = (np.abs(locais) <= np.array([base.bx, base.by]) / 2.0 + 1e-9).all(axis=1)
    w = np.zeros(len(locais))
    for m in s.meios:
        # longe da carga, a solução na camada finita dá levantamento, artefato dela: vale zero, como no recalque das sapatas
        camadas = camadas_abaixo(m, abaixo)
        if camadas:
            w += m.peso * np.maximum(st.recalque_retangulo(locais, *cantos, 1.0, camadas, m.prof, m.limite), 0.0) / m.medio
        elif not m.camadas and abaixo <= 0.0:
            w += m.peso * dentro
    return w / s.kv


def _formas(bases, solos, pontos, cota: float | None = None) -> np.ndarray:
    """`_forma` de cada base, [base, ponto]. SE.10e: no núcleo compilado, igual bit a bit, com as bases repartidas entre os processadores."""
    lacos = nucleo.lacos_log_arctan()
    if lacos is None:
        return np.array([_forma(b, s, pontos, cota) for b, s in zip(bases, solos)])
    dados = []
    for b, s in zip(bases, solos):
        abaixo, a, meios = 0.0 if cota is None else max(b.cota - cota, 0.0), math.radians(b.angulo), []
        for m in s.meios:
            camadas = camadas_abaixo(m, abaixo)
            faixas = [(max(c.topo, m.prof) - m.prof, min(c.base, m.limite) - m.prof, c.es * 1000.0, 1.0 - c.nu ** 2, (1.0 - 2.0 * c.nu) / (1.0 - c.nu))
                      for c in camadas]
            faixas = [f for f in faixas if f[1] > f[0] + 1e-9]
            if faixas or not m.camadas:
                meios.append((float(m.peso), float(m.medio), not m.camadas and abaixo <= 0.0, faixas))
        dados.append((b.x, b.y, math.cos(a), math.sin(a), b.bx, b.by, s.kv, meios))
    pontos = np.atleast_2d(np.asarray(pontos, dtype=float))
    w = np.empty((len(dados), len(pontos)))
    nucleo.modulo().steinbrenner_formas(*lacos, dados, np.ascontiguousarray(pontos[:, 0]), np.ascontiguousarray(pontos[:, 1]), w)
    return w


def bacia(bases, solos, cargas, pontos, cota: float | None = None) -> np.ndarray:
    """Recalque (m), [caso, ponto], com `cargas` [caso, base] em kN no fundo, compressão positiva; na `cota` ou, sem ela, no fundo de cada base."""
    q = np.maximum(np.atleast_2d(np.asarray(cargas, dtype=float)), 0.0) / np.array([b.area for b in bases])
    return q @ _formas(bases, solos, pontos, cota)


def recalques(bases, solos, cargas) -> np.ndarray:
    """Recalque médio (m) de cada base, [caso, base]: o dela mais o que as outras causam, na base circular (tubulão) na cota dela e na
    sapata, rasa, no fundo de cada vizinha (D-2860, D-2864)."""
    saida = np.zeros((len(np.atleast_2d(cargas)), len(bases)))
    for cota in {b.cota if b.diametro else None for b in bases}:
        daqui = [j for j, b in enumerate(bases) if (b.cota if b.diametro else None) == cota]
        pontos = np.vstack([bases[j].malha() for j in daqui])
        saida[:, daqui] = bacia(bases, solos, cargas, pontos, cota).reshape(-1, len(daqui), DIVISOES ** 2).mean(axis=2)
    return saida


__all__ = ["Base", "SoloDaBase", "Tensoes", "Verificacao", "bacia", "camadas_abaixo", "recalques", "solo", "tensoes", "verificar"]
