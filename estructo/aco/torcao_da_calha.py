"""Torção que a calha cheia dá à terça do beiral, entre os apoios dela (AS.9p, D-3900). Sem Qt; kN e m.

Cada suporte da calha entrega à terça a força dele, fora do centro de torção. Na terça aberta (I, U, Ue) o bimomento sai da barra resolvida com os vínculos dela
(`torcao_barras.empenamento`); no tubo, a torção se divide entre os apoios pela estática. Segura o giro só o suporte da terça no apoio: a corrente e a mão-francesa entram
nos dois extremos, segurando ou não. A telha só conta pelo critério do edifício (AS.9r, D-3903), como mola ao longo da terça aberta. As tensões somam-se às da flexão pela NBR 8800:2024, 5.5.2.2 e 5.5.2.3."""
from __future__ import annotations

import itertools
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import telha_no_giro as tg
from estructo.aco import torcao_barras as tb
from estructo.aco.materiais import Aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_da_calha

NOME = "Torção com flexão"
DA_CALHA = "da calha"
CASOS = ("Permanente", "Variável")
RESOLVE = ("A calha cheia torce esta terça mais do que ela aguenta. Troque o perfil dela por um tubo ou um I, ou, no beiral, prenda o suporte da calha também na parede, com uma "
           "linha de corrente nas terças.")


@dataclass(frozen=True)
class ComTelha:
    """A torção da terça com a telha segurando o giro, em módulo e sem majorar."""
    direta: np.ndarray                       # como a de `DaCalha.direta`
    momento: np.ndarray                      # caso × estação: o que a telha segura, kN·m/m
    na_terca: tg.NaTerca
    giro: float                              # rad, o maior, com a calha cheia


class DaCalha:
    """Os torques da calha nas peças do pórtico. Falso sem calha."""

    def __init__(self, edificio, juncoes, pecas):
        self._juncoes, self._pecas, self._feitas, self._com_telha = juncoes, pecas, {}, {}
        self._macros = {c.id: c.parametros for c in edificio.conjuntos_metalicos}
        self._vaos = ac.do_edificio(edificio)                # AS.9d
        self._cargas = defaultdict(list)
        for c in cargas_da_calha.do_edificio(edificio)[0] if edificio.conjuntos_metalicos else ():
            self._cargas[c.barra.id].append(c)
        self._do_elemento = defaultdict(list)
        for k, p in enumerate(pecas):
            self._do_elemento[p.elemento.id].append(k)

    def __bool__(self) -> bool:
        return bool(self._cargas)

    def _torques(self, ident: str, s: SecaoAco, comeco, rumo, na_mesa: bool = False) -> list[tuple[float, tuple[float, float]]]:
        """[(posição no elemento, kN·m característicos de cada caso)], em torno do centro de torção ou, `na_mesa`, do ponto da mesa de cima no prumo dele."""
        cargas = self._cargas[ident]
        barra = cargas[0].barra
        _x, largura, altura = bm.eixos_locais(*bm.eixo_montado(barra), barra.angulo)
        saida = []
        for c in cargas:
            braco = c.braco - tb.centro_de_torcao(s) * float(np.dot(largura, c.fora))
            if na_mesa:                                      # na terça inclinada o ponto da mesa também anda na horizontal
                braco -= s.h / 2 * float(np.dot(altura, c.fora))
            if c.empuxo:                                     # AS.9q: o do suporte escorado na parede, para fora, na altura do parafuso
                braco += c.empuxo * (c.altura - tb.centro_de_torcao(s) * float(largura[2]) - (s.h / 2 * float(altura[2]) if na_mesa else 0.0))
            saida.append((float(np.subtract(c.ponto, comeco) @ rumo), (c.permanente * braco, c.variavel * braco)))
        return saida

    def _vinculos(self, ident: str, comeco, rumo) -> list[tuple[float, str]]:
        j, nos, saida = self._juncoes, {}, []
        for k in self._do_elemento[ident]:
            for b in self._pecas[k].barras:
                nos |= {n: float(np.subtract(j.xyz[n], comeco) @ rumo) for n in (b.no_i, b.no_j)}
        pontas = min(nos.values()), max(nos.values())

        def firme(n, com_barra: bool) -> bool:
            chegam = [b for b in j.outras(n, ident) if com_barra or j.funcao(b) != "Barra"]
            return j.raiz(n) in j.apoiados or j._apoio_da_terca(n, ident, atravessada=rumo, entre=chegam)  # noqa: SLF001
        # a peça com a função «Barra», a de partida, pode ser só um travamento: só é apoio certo nas pontas da terça que não tem outro no meio, e por isso não está em balanço
        so_nas_pontas = not any(firme(n, False) for n, x in nos.items() if x not in pontas)
        for n, x in nos.items():
            if firme(n, so_nas_pontas and x in pontas):
                saida.append((x, tb.PRESO))
            elif x in pontas and any(abs(float(np.dot(j.direcao(b), rumo))) > 0.98 for b in j.outras(n, ident)):
                raise ba.NaoPrevisto("a terça está emendada fora do apoio; lance uma barra só")
            elif any(abs(float(np.dot(j.direcao(b), rumo))) < 0.87 for b in j.outras(n, ident)):
                saida.append((x, tb.TALVEZ))
        if not any(q == tb.PRESO for _x, q in saida):
            raise ba.NaoPrevisto("nada segura o giro da terça. A viga que a apoia precisa da função «Viga de cobertura»")
        return sorted(saida)

    def _da_terca(self, ident: str, comeco, rumo) -> list[tuple[float, str]]:
        try:
            return self._vinculos(ident, comeco, rumo)
        except ba.NaoPrevisto as motivo:
            raise ba.NaoPrevisto(f"torção da calha: {motivo}") from None

    def direta(self, k: int, peca, x: np.ndarray) -> np.ndarray | None:
        """Caso × (bimomento, T de Saint-Venant, T do empenamento) × estação da peça `k`, em módulo e sem majorar; None sem calha nela. No tubo, só o T de Saint-Venant.
        `peca`: com o perfil que se verifica."""
        ident = peca.elemento.id
        if ident not in self._cargas:
            return None
        if (k, peca.perfil) not in self._feitas:
            s = secao(peca.perfil)
            if not tb.tem_conta(s):
                raise ba.NaoPrevisto("torção da calha do beiral: só verifica I de mesas iguais, U, Ue e tubo")
            comeco, rumo, comprimento, aqui = self._linha(k, ident, x)
            torques, nos = self._torques(ident, s, comeco, rumo), self._da_terca(ident, comeco, rumo)
            saida = []
            for caso in range(len(CASOS)):
                dele = [(min(max(p, 0.0), comprimento), t[caso]) for p, t in torques]
                if s.forma in tb.TUBOS:
                    t = envoltoria_no_tubo(dele, nos, aqui)
                    saida.append((np.zeros_like(t), t, np.zeros_like(t)))
                else:
                    saida.append(tb.empenamento(s, comprimento, dele, nos, aqui))
            self._feitas[k, peca.perfil] = np.array(saida)
        return self._feitas[k, peca.perfil]

    def pecas_da(self, ident: str) -> list[int]:
        return self._do_elemento[ident]

    def _linha(self, k: int, ident: str, x: np.ndarray):
        """(começo, direção, comprimento do elemento, as estações da peça `k` nele)."""
        j = self._juncoes
        pontos = [j.xyz[n] for q in self._do_elemento[ident] for b in self._pecas[q].barras for n in (b.no_i, b.no_j)]
        rumo = np.asarray(j.direcao(self._pecas[k].barras[0]), float)                  # todas as peças do elemento estão na mesma reta
        comeco = np.array(min(pontos, key=lambda p: float(np.dot(p, rumo))), float)
        return comeco, rumo, max(float((np.array(p) - comeco) @ rumo) for p in pontos), float(np.subtract(j.xyz[self._pecas[k].barras[0].no_i], comeco) @ rumo) + x

    @staticmethod
    def _junto_do_vao(barra, vao) -> bool:
        """Se a terça é uma das duas entre as quais está o vão, ou passa por ele: ali a telha está cortada."""
        (t0, s, h), (t1, *_r) = (vao.local(p) for p in (barra.inicio, barra.fim))
        return abs(h) <= 0.05 and vao.abaixo["s"] - 0.05 <= s <= vao.acima["s"] + 0.05 and min(max(t0, t1), vao.t1) - max(min(t0, t1), vao.t0) > 0.0

    def com_telha(self, k: int, peca, x: np.ndarray, aco: Aco) -> tuple[ComTelha | None, str]:
        """D-3903: a mesma torção com a telha como mola ao giro, ou por que ela não conta. O quanto a telha segura a mesa de lado não se sabe: entram os dois extremos, a terça
        girando em torno do centro de torção e em torno da mesa de cima, e vale o maior."""
        ident, s = peca.elemento.id, secao(peca.perfil)
        if ident not in self._cargas or s.forma not in tb.ABERTAS:
            return None, ""
        if (k, peca.perfil, aco.nome) not in self._com_telha:
            self._com_telha[k, peca.perfil, aco.nome] = self._resolver_com_telha(k, ident, s, x, aco)
        return self._com_telha[k, peca.perfil, aco.nome]

    def _resolver_com_telha(self, k: int, ident: str, s: SecaoAco, x: np.ndarray, aco: Aco) -> tuple[ComTelha | None, str]:
        telha, porque = tg.da_macro(self._macros[self._cargas[ident][0].conjunto])
        if telha is None:
            return None, porque
        if any(self._junto_do_vao(self._cargas[ident][0].barra, x) for x in self._vaos):
            return None, "há um vão aberto na telha junto desta terça"
        if (na_terca := tg.na_terca(telha, s, aco)) is None:
            return None, "a mesa da terça fica fora dos limites da norma para o parafuso da telha"
        comeco, rumo, comprimento, aqui = self._linha(k, ident, x)
        nos, livre = self._da_terca(ident, comeco, rumo), tb.na_aberta(s)
        direta, momento, gira = np.zeros((len(CASOS), 3, len(x))), np.zeros((len(CASOS), len(x))), np.zeros((len(CASOS), len(x)))
        for polo in (0.0, s.h / 2):
            torques, presa = self._torques(ident, s, comeco, rumo, polo > 0.0), tb.na_aberta(s, polo)
            # em bimomento e torção da seção livre que dão a mesma tensão
            na_livre = np.array([presa.por_bimomento / livre.por_bimomento, 1.0, presa.empenada / livre.empenada])
            for caso in range(len(CASOS)):
                dele = [(min(max(p, 0.0), comprimento), t[caso]) for p, t in torques]
                *esforcos, giro = tb.empenamento(replace(s, cw=s.cw + polo ** 2 * s.iy), comprimento, dele, nos, aqui, na_terca.mola)
                direta[caso] = np.maximum(direta[caso], na_livre[:, None] * np.array(esforcos))
                gira[caso] = np.maximum(gira[caso], giro)
                # nunca menos que o torque todo repartido na terça
                momento[caso] = np.maximum(momento[caso], np.maximum(na_terca.mola * giro, sum(abs(t) for _p, t in dele) / comprimento))
        return ComTelha(direta, momento, na_terca, float(gira.sum(axis=0).max())), ""


def envoltoria_no_tubo(torques, nos, x) -> np.ndarray:
    """O maior |T| com cada peça que talvez segure o giro segurando ou não: em cada seção só importam as duas mais perto que seguram."""
    firmes, incertos = ([p for p, q in nos if q == qual] for qual in (tb.PRESO, tb.TALVEZ))
    return np.max([no_tubo(torques, {*firmes, *par}, x) for par in ((), *itertools.combinations_with_replacement(incertos, 2))], axis=0)


def no_tubo(torques, presos, x) -> np.ndarray:
    """|T| em cada `x`: o torque entre dois apoios se divide como a força na viga biapoiada; o do balanço vai todo ao apoio dele. No próprio torque, o maior dos dois lados."""
    x, presos = np.asarray(x, float), sorted(presos)
    maior = np.zeros_like(x)
    for lado in (-1e-6, 1e-6):
        y, soma = x + lado, np.zeros_like(x)
        for p, t in torques:
            antes, depois = max((q for q in presos if q <= p), default=None), min((q for q in presos if q >= p), default=None)
            if antes is None or depois is None or depois - antes < 1e-9:
                a, b, f = (p, depois, 0.0) if antes is None else (antes, p, 1.0)
            else:
                a, b, f = antes, depois, (depois - p) / (depois - antes)
            soma += np.where((y > a) & (y < b), np.where(y < p, f, f - 1.0) * t, 0.0)
        maior = np.maximum(maior, np.abs(soma))
    return maior


def verificar(s: SecaoAco, aco: Aco, comprimento: float, direta: np.ndarray, razoes, momentos, resistencias, de: str = DA_CALHA) -> tuple[np.ndarray, Callable]:
    """(aproveitamento por combinação × estação, passos de um deles). `direta`: (bimomento, T livre, T do empenamento) × combinação × estação, majorados.
    `razoes`: (axial, Mx, My) sobre as resistências; `momentos`: (Mx, My); `resistencias`: (MRd,y, cortantes somados sobre as deles). `de`: de onde vem a torção."""
    axial, razao_x, razao_y = razoes
    my_rd, corte = resistencias
    fletida = tb.flexoes(s, aco, razao_x, momentos[0], razao_y, momentos[1])
    bim, livre, empenada = direta
    *por_t, da_conta = tb.razoes(s, aco, comprimento, my_rd)
    if s.forma in tb.TUBOS:
        soma = tb.com_flexao(s, livre, por_t, axial, fletida, corte)
    else:
        da_secao = tb.na_aberta(s)
        dela = da_secao.por_bimomento * bim * por_t[0] / da_secao.normal, (da_secao.livre * livre + da_secao.empenada * empenada) * por_t[1] / da_secao.corte
        soma = tb.com_flexao(s, np.zeros_like(bim), por_t, axial, fletida, corte, dela)

    def passos(c: int, k: int) -> tuple[ba.Passo, ...]:
        torcao = (ba.Passo("TSd", float(livre[c, k]), "kN·m", "D-3900"),) if s.forma in tb.TUBOS else (
            ba.Passo(f"bimomento {de}", float(bim[c, k]), "kN·m²", ", ".join(d for d, x in (("D-3900", DA_CALHA), ("D-4041", "peças do vão"), ("D-4044", "borda do vão"), ("D-4046", "quebra em planta"), ("D-3810", "da escada marinheiro"), ("D-3724", "do guarda-corpo")) if x in de)), ba.Passo("T de Saint-Venant", float(livre[c, k]), "kN·m"),
            ba.Passo("T do empenamento", float(empenada[c, k]), "kN·m"))
        return (*torcao, *(p for p in da_conta if p.simbolo != "a"), ba.Passo("Nsd/Nrd", float(axial[c, k])), ba.Passo("ΣMsd/Mrd", float(fletida[c, k])), ba.Passo("ΣVsd/Vrd", float(corte[c, k])))
    return soma, passos
