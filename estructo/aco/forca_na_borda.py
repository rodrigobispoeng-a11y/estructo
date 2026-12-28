"""AS.9u6: a força horizontal do guarda-corpo e o vento na parede da borda dos vãos, nas peças de aço em que eles se apoiam (D-4044). Sem Qt; kN e m.

A força age acima da peça: flete-a de lado e a torce em torno do centro de torção. As duas vão ao pórtico, resolvido à parte com elas, e daí saem os esforços da peça e das
vizinhas. Somam-se a todas as combinações, nos dois sentidos, com o γ delas e sem ψ0, como as do guarda-corpo da escada (D-3724). O bimomento sai da barra com empenamento
(`torcao_barras`), como o da calha cheia; no tubo, a torção se divide entre os apoios pela estática."""
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_com_quebra as tq
from estructo.aco import torcao_da_calha as tdc
from estructo.aco.barras import NaoPrevisto
from estructo.aco.secoes import SecaoAco, secao
from estructo.cargas import forcas_vento as fv
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import conjuntos_metalicos as cj

CF = 1.5                                 # NBR 6123:2023, Tabela 23: parede sobre uma superfície, com o vento oblíquo, o mais desfavorável
PASSO = 0.10                             # m entre as forças em que a linha se divide
SE_MOVE = ("O corrimão ou o alto da parede na borda do vão se move mais que o limite, quase sempre porque esta peça gira. Um tubo, um travamento que segure o giro ou a laje presa na peça "
           "reduzem o movimento.")
SEM_FORCA, SEM_MOMENTO = 0.02, 0.01      # kN e kN·m: a peça que recebe menos que isto fica sem ela
ABAIXO = 0.05                            # m: o pilar segura o giro da viga quando desce mais que isto do nó
FLECHA_DE_LADO, NO_ALTO = "Flecha de lado", "Movimento no alto da borda"
POUCO = 0.05                             # do limite: a vizinha que não chega a isto não mostra a flecha de lado
LONGE = 10                               # do vão sobre isto em diante, o número só diz que não passa
MOLA_NENHUMA = 1e-9                      # kN·m/m por rad: só para `empenamento` devolver o giro
DA_BORDA = "da força horizontal na borda do vão"
NO_PISO = ("A força no guarda-corpo da borda do vão torce esta peça mais do que ela aguenta. Se a laje estiver presa na peça, marque «O piso segura a peça» na abertura; senão, use um "
           "tubo ou um perfil mais pesado.")
NA_COBERTURA = "A força horizontal na borda do vão torce esta peça mais do que ela aguenta. Use um tubo ou um perfil mais pesado, ou apoie a parede ou o guarda-corpo em estrutura própria."


def excentricidade(comprimento: float, altura: float) -> float:
    """Da borda da parede à resultante do vento, sobre o comprimento dela (Tabela 23): 0,4 na quadrada e 0,3 na de dez alturas."""
    return 0.4 - 0.1 * min(max((comprimento / altura - 1.0) / 9.0, 0.0), 1.0)


@dataclass(frozen=True)
class _Parte:
    """Uma borda numa peça: as forças de cada forma dela, de projeto."""
    f: bv.DeLado
    pontos: np.ndarray                       # ponto × 3, na altura em que a força age
    forcas: np.ndarray                       # forma × ponto, kN
    gama: float                              # o que já está nelas


class NaBorda:
    """`v`: o `Verificador` do edifício. Falso sem força horizontal em peça de aço do pórtico."""

    def __init__(self, v, edificio, com_vento: bool) -> None:
        self._v, self._por_peca, self._feitas, self._flechas, self._giros, self._a_mais, self._inteiros = v, {}, {}, {}, {}, {}, {}
        self.avisos: list[str] = []
        self._partes: list[_Parte] = []
        self._do_elemento = defaultdict(list)
        for k, p in enumerate(v.pecas):
            self._do_elemento[p.elemento.id].append(k)
        fora = defaultdict(list)
        for f in bv.de_lado(edificio):
            gama = v._v("metalicas_gama_variavel" if f.que == cj.GUARDA_CORPO_NA_BORDA else "metalicas_gama_vento")  # noqa: SLF001
            q = self._por_metro(f, edificio, com_vento)
            if q is None:
                self.avisos.append(f"{f.vao}: o vento na parede da borda não foi contado, porque o vento da cobertura não está ligado no edifício.")
            elif f.apoio.id not in self._do_elemento:
                fora[f.vao].append(f.apoio.nome)
            elif q > 0.0:
                self._partes.append(self._dividir(f, gama * q, gama))
        self.avisos += [f"{vao}: a força horizontal na borda do vão não é verificada em {', '.join(dict.fromkeys(nomes))}, que não está entre as peças de aço do pórtico." for vao, nomes in fora.items()]
        self.avisos = list(dict.fromkeys(self.avisos))
        self._das_macros = {i for c in edificio.conjuntos_metalicos if c.tipo in (cj.VAZAR, cj.ABRIR) for i in c.barras.values()}
        if self._partes:
            self._resolver()

    def __bool__(self) -> bool:
        return bool(self._partes)

    def _por_metro(self, f: bv.DeLado, edificio, com_vento: bool) -> float | None:
        """kN/m, em valor característico, na linha da peça; None no vento que não está ligado."""
        if f.que == cj.GUARDA_CORPO_NA_BORDA:
            return f.borda.horizontal * f.fator
        if not com_vento:
            return None
        x = edificio.vento
        base = min((i.cota for i in edificio.instancias()), default=0.0)
        q = fv.q(fv.vk(x.v0, x.s1, fv.s2(f.topo - base, x.categoria, "A"), x.s3))                    # vedação: classe A, como as telhas e as terças
        return CF * q * f.borda.altura * f.fator

    @staticmethod
    def _dividir(f: bv.DeLado, q: float, gama: float) -> _Parte:
        de, ate = np.array(f.de), np.array(f.ate)
        comprimento = float(np.linalg.norm((ate - de)[:2]))
        n = 2 * math.ceil(comprimento / PASSO / 2 - 1e-9)
        s = (np.arange(n) + 0.5) / n
        formas = np.ones((1, n))
        if f.que == cj.PAREDE:                               # a resultante fora do meio, para um lado e para o outro: mais força numa metade
            a_mais = 4 * (0.5 - excentricidade(f.lado, f.borda.altura))
            formas = np.array([np.where(s < 0.5, 1 + a_mais, 1 - a_mais), np.where(s < 0.5, 1 - a_mais, 1 + a_mais)])
        return _Parte(f, de + s[:, None] * (ate - de), formas * q * comprimento / n, gama)

    # --- no pórtico -----------------------------------------------------------------------------------------------------
    def _resolver(self) -> None:
        from estructo.analitico import combinacoes as cm
        from estructo.analitico import contrato as ct
        from estructo.analitico.cargas import _Geometria, _projecao, _transporte
        snap, geo = self._v.snap, _Geometria(self._v.snap)
        casos, cargas, de_quem = [], [], []
        for n, p in enumerate(self._partes):
            barras = [b for k in self._do_elemento[p.f.apoio.id] for b in self._v.pecas[k].barras]
            onde = []
            for ponto in p.pontos:
                pos, p3, _d, bid = min((_projecao(geo, b.id, ponto[:2]) + (b.id,) for b in barras), key=lambda x: (x[2], geo.ordem(x[3])))
                onde.append((pos, p3, bid))
            for i, forcas in enumerate(p.forcas):
                nome = f"Borda {n}.{i}"
                casos.append(replace(snap.casos[0], id=nome, descricao="força horizontal na borda do vão", tipo="", psi=None, articulado=False))
                de_quem.append(n)
                for j, (q, ponto, (pos, p3, bid)) in enumerate(zip(forcas, p.pontos, onde)):
                    forca = tuple(float(q) * c for c in p.f.fora)
                    cargas.append(ct.CargaConcentrada(ct.id_curto("CB", nome, bid, j), nome, bid, ct.arred(pos), forca, _transporte([a - b for a, b in zip(ponto, p3)], forca),
                                                      (replace(geo.barras[bid].origem[0], papel="carga"),)))
        local = replace(snap, casos=tuple(casos), cargas=(), cargas_concentradas=tuple(cargas), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                        deformacoes_impostas=(), hash="")
        resultados = cm.resolver_casos(local)
        self._resolvido = local, resultados, [(c.id, n) for c, n in zip(casos, de_quem)]
        grupos, onde, i = [], [], 0
        for p, (ests, _x, _b) in zip(self._v.pecas, self._v._estacoes):  # noqa: SLF001
            grupos += [(b.id, [e for e in ests if e.barra == b.id]) for b in p.barras]
            onde.append(slice(i, i + len(ests)))
            i += len(ests)
        preparo: dict = {}
        total = np.zeros((i, 6))
        por_caso = [np.abs(np.asarray(cm.esforcos_em_bloco(local, resultados[c.id], grupos, preparo))) for c in casos]
        for n in range(len(self._partes)):
            total += np.max([e for e, q in zip(por_caso, de_quem) if q == n], axis=0)
        self._diagonais_frouxas(total, onde)
        for k, meu in enumerate(onde):
            if total[meu, :3].max() > SEM_FORCA or total[meu, 3:].max() > SEM_MOMENTO:
                self._por_peca[k] = total[meu]

    def _diagonais_frouxas(self, total: np.ndarray, onde: list[slice]) -> None:
        """D-3077: a compressão que a diagonal só à tração não leva passa à outra e às peças da borda do painel."""
        v = self._v
        media = {k: total[onde[k], 0].mean() for k in v._x}  # noqa: SLF001
        for k, outra in v._x.items():  # noqa: SLF001
            total[onde[k], 0] += media[outra]
        for k, paineis in v._borda.items():  # noqa: SLF001
            for dentro, diagonal, razao in paineis:
                total[onde[k], 0] += np.where(dentro, abs(razao) * max(media[diagonal], media[v._x[diagonal]]), 0.0)  # noqa: SLF001

    def somar(self, k: int, esf: np.ndarray) -> np.ndarray:
        """As combinações da peça com a força da borda: cada esforço cresce no sinal que já tem, e a normal, pela maior das duas somas, comprimindo se com ela a peça comprime. A
        diagonal só à tração só traciona."""
        if k not in self._por_peca:
            return esf
        x, mais, n = self._no_sinal(k, esf), self._por_peca[k][..., 0], esf[..., 0]
        x[..., 0] = np.where((n - mais < 0) & (k not in self._v._x), -np.abs(n) - mais, n + mais)  # noqa: SLF001            a compressão é negativa no pórtico
        return x

    def _no_sinal(self, k: int, esf: np.ndarray) -> np.ndarray:
        return esf + np.where(esf < 0, -self._por_peca[k], self._por_peca[k])

    def nas_ligacoes(self, k: int, esf: np.ndarray, nomes: list[str], p=None) -> tuple[np.ndarray, list[str]]:
        """Para as ligações, em que a tração carrega os parafusos que a compressão alivia e a chapa fica de um lado só da alma: cada combinação com a força da borda tracionando e
        comprimindo a peça e, onde ela a torce, com a torção para os dois lados. A torção é a da conta da peça, com os vínculos incertos, quando passa da do pórtico
        (D-4047). `p`: a peça com outro perfil."""
        if k not in self._por_peca or k in self._v._x:  # noqa: SLF001
            return self.somar(k, esf), list(nomes)
        mais, torcao, fletida = self._por_peca[k][..., 0], *self._na_ligacao(k, p)
        giros = ((1.0, ", torção positiva"), (-1.0, ", torção negativa")) if torcao.max() > SEM_MOMENTO else ((1.0, ""),)
        solta = np.abs(esf[..., 4]).max(axis=0) + self._por_peca[k][..., 4] < SEM_MOMENTO                 # a ponta articulada continua sem momento
        saida, como = [], []
        for sinal, lado in ((1.0, "tracionando"), (-1.0, "comprimindo")):
            for giro, para in giros:
                x = self._no_sinal(k, esf)
                x[..., 0], x[..., 3] = esf[..., 0] + sinal * mais, esf[..., 3] + giro * torcao
                x[..., 4] += np.where(solta, 0.0, np.where(esf[..., 4] < 0, -fletida, fletida))
                saida.append(x)
                como.append(f"borda do vão {lado}{para}")
        return np.concatenate(saida), [f"{n}, {c}" for c in como for n in nomes]

    def _na_ligacao(self, k: int, p=None) -> tuple[np.ndarray, np.ndarray]:
        """Por estação, em módulo: a torção que a força da borda põe na seção e o que o Mx passa do que o pórtico deu (só na viga com quebra). Sem a conta da peça, os do pórtico."""
        do_portico = self._por_peca[k]
        p = p or (self._v.pecas[k] if self._partes else None)
        if p is None or not self.na_peca(p.elemento.id):
            return do_portico[:, 3], np.zeros(len(do_portico))
        try:
            self.direta(k, p, self._v._estacoes[k][1])  # noqa: SLF001
        except NaoPrevisto:
            return do_portico[:, 3], np.zeros(len(do_portico))
        inteira, fletida = self._inteiros[k, p.perfil]
        return np.maximum(do_portico[:, 3], inteira), np.maximum(fletida - do_portico[:, 4], 0.0)

    def na_peca(self, ident: str) -> bool:
        return any(q.f.apoio.id == ident for q in self._partes)

    def na_estacao(self, k: int, i: int) -> np.ndarray:
        """(N, Vy, Vz, T, My, Mz) numa estação da peça, em módulo."""
        return self._por_peca[k][i] if k in self._por_peca else np.zeros(6)

    # --- torção ---------------------------------------------------------------------------------------------------------
    def _torques(self, ident: str, s: SecaoAco, comeco, rumo, eixo: tq.Eixo | None = None) -> list[list[tuple[np.ndarray, np.ndarray]]]:
        """Por borda na peça, as formas: (posições no elemento, kN·m em torno do centro de torção)."""
        saida = []
        for p in self._partes:
            if p.f.apoio.id != ident:
                continue
            posicoes = (p.pontos - comeco) @ rumo if eixo is None else np.array([eixo.posicao(q) for q in p.pontos])
            braco = p.pontos[:, 2] - self._eixo(ident, s, p)
            elemento = self._v.pecas[self._do_elemento[ident][0]].elemento
            if isinstance(elemento, bm.BarraMetalica):       # na seção girada o centro de torção também sobe ou desce
                braco = braco + abs(tb.centro_de_torcao(s) * bm.eixos_locais(*bm.eixo_montado(elemento), elemento.angulo)[1][2])
            saida.append([(posicoes, forcas * braco) for forcas in p.forcas])
        return saida

    def _eixo(self, ident: str, s: SecaoAco, p: _Parte) -> np.ndarray:
        """A cota do eixo do perfil em cada ponto: no piso, meia altura abaixo da mesa em que ele assenta; na cobertura, a da barra."""
        if not math.isnan(p.f.face):
            return np.full(len(p.pontos), p.f.face - s.h / 2)
        elemento = self._v.pecas[self._do_elemento[ident][0]].elemento
        a, b = (np.array(q, float) for q in bm.eixo_montado(elemento))
        reta = (b - a)[:2]
        return a[2] + (p.pontos[:, :2] - a[:2]) @ reta / float(reta @ reta) * (b - a)[2]

    def _vinculos(self, ident: str, comeco, rumo, comprimento: float, eixo: tq.Eixo | None = None) -> list[tuple[float, str]]:
        """O que segura o giro: as ligações das pontas da peça do contorno; na terça, como na torção da calha; na viga, o pilar que desce do nó e o apoio, e talvez as outras peças."""
        if ident in self._das_macros:
            return [(0.0, tb.PRESO), (comprimento, tb.PRESO)]
        ks, j = self._do_elemento[ident], self._v._juncoes  # noqa: SLF001
        if self._v.pecas[ks[0]].tipo == "Terça":
            return self._v._calha._vinculos(ident, comeco, rumo)  # noqa: SLF001
        saida, nos = [], {n for k in ks for b in self._v.pecas[k].barras for n in (b.no_i, b.no_j)}
        for n in nos:
            onde = float((np.array(j.xyz[n]) - comeco) @ rumo) if eixo is None else eixo.posicao(j.xyz[n])
            outras = [b for b in j.outras(n, ident) if any(abs(float(np.dot(j.direcao(b), r))) < 0.98 for r in ([rumo] if eixo is None else eixo.rumos_em(onde)))]
            desce = any((b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in j.de_pilar) and min(j.xyz[b.no_i][2], j.xyz[b.no_j][2]) < j.xyz[n][2] - ABAIXO for b in outras)
            if outras or j.raiz(n) in j.apoiados:
                saida.append((onde, tb.PRESO if desce or j.raiz(n) in j.apoiados else tb.TALVEZ))
        if not saida:
            raise NaoPrevisto("nada segura o giro da peça")
        return sorted(saida)

    def direta(self, k: int, p, x: np.ndarray) -> np.ndarray | None:
        """(bimomento, T de Saint-Venant, T do empenamento) × estação da peça `k` com o perfil de `p`, em módulo e de projeto; None sem força na peça."""
        ident = p.elemento.id
        if not self.na_peca(ident):
            return None
        if (k, p.perfil) not in self._feitas:
            s = secao(p.perfil)
            try:
                if not tb.tem_conta(s):
                    raise NaoPrevisto("só verifica I de mesas iguais, U, Ue e tubo")
                comeco, rumo, comprimento, aqui = self._v._calha._linha(k, ident, x)  # noqa: SLF001
                if (eixo := tq.da_viga(self._v, self._do_elemento[ident])) is not None:
                    comprimento, aqui = eixo.comprimento, eixo.posicao(self._v._juncoes.xyz[p.barras[0].no_i]) + x  # noqa: SLF001
                fletida = np.zeros(len(x))
                nos, soma, giro, inteira = self._vinculos(ident, comeco, rumo, comprimento, eixo), np.zeros((3, len(x))), np.zeros(len(x)), np.zeros(len(x))
                gamas = [q.gama for q in self._partes if q.f.apoio.id == ident]
                for formas, gama in zip(self._torques(ident, s, comeco, rumo, eixo), gamas, strict=True):
                    uma = np.max([self._de_uma(s, comprimento, posicoes, torques, nos, aqui, eixo) for posicoes, torques in formas], axis=0)
                    soma, giro, fletida = soma + uma[:3], giro + uma[3] / gama, fletida + (uma[4] if eixo is not None else 0.0)
                    inteira = inteira + uma[-1]
            except NaoPrevisto as motivo:
                raise NaoPrevisto(f"torção {DA_BORDA}: {motivo}") from None
            self._feitas[k, p.perfil], self._giros[k, p.perfil], self._inteiros[k, p.perfil] = soma, giro, (inteira, fletida)
            # na viga com quebra, o Mx que a torção dá e o pórtico, que não conhece os vínculos incertos, não viu
            self._a_mais[k, p.perfil] = max(0.0, float((fletida - (self._por_peca[k][:, 4] if k in self._por_peca else 0.0)).max())) if eixo is not None else 0.0
        return self._feitas[k, p.perfil]

    def momento_da_quebra(self, k: int, p) -> float:
        """kN·m de projeto a somar ao Mx da peça, depois de `direta`: zero na viga reta."""
        return self._a_mais.get((k, p.perfil), 0.0)

    @staticmethod
    def _de_uma(s: SecaoAco, comprimento: float, posicoes, torques, nos, x, eixo: tq.Eixo | None = None) -> np.ndarray:
        """(bimomento, T de Saint-Venant, T do empenamento, giro em rad) × estação; na viga com quebra, também o Mx; e, no fim, a torção inteira."""
        dele = [(min(max(float(q), 0.0), comprimento), float(t)) for q, t in zip(posicoes, torques)]
        if eixo is not None:
            return tq.esforcos(s, comprimento, eixo.quebras, dele, nos, x, True)
        if s.forma in tb.TUBOS:
            t = tdc.envoltoria_no_tubo(dele, nos, x)
            # quase sem empenamento: a distância em que ele se apaga fica em 1/200 da peça
            fino = replace(s, cw=tb.G * s.j / tb.E * (comprimento / 200) ** 2)
            return np.array([np.zeros_like(t), t, np.zeros_like(t), tb.empenamento(fino, comprimento, dele, nos, x, MOLA_NENHUMA)[3], t])
        return np.array(tb.empenamento(s, comprimento, dele, nos, x, MOLA_NENHUMA, True))

    # --- em serviço (D-4045) --------------------------------------------------------------------------------------------
    @staticmethod
    def _vaos(p) -> list[tuple[float, float, str]]:
        """(começo, fim, a ponta solta) de cada vão da peça: a terça com transpasse é uma peça só, com os apoios no meio."""
        if p.continua is None:
            return [(0.0, p.L, p.livre)]
        linha = p.continua.linha()
        return [(a, b, "" if v not in linha.balancos else "i" if v == 0 else "j") for v, (a, b) in enumerate(itertools.pairwise(linha.apoios))]

    def _flecha_de_lado(self, k: int) -> list[np.ndarray]:
        """m por estação da peça `k` do pórtico, um vetor por vão, em módulo e com a força em valor característico: o quanto ela sai de lado da reta entre os apoios."""
        if k not in self._flechas:
            from estructo.analitico import combinacoes as cm
            local, resultados, casos = self._resolvido
            p, (ests, x, _b) = self._v.pecas[k], self._v._estacoes[k]  # noqa: SLF001
            eixo = np.asarray(self._v._juncoes.direcao(p.barras[0]), float)  # noqa: SLF001
            lado = np.array([-eixo[1], eixo[0], 0.0]) / math.hypot(eixo[0], eixo[1])
            vaos = self._vaos(p)
            quebrado = tq.da_viga(self._v, [k])
            _x, unicas, volta = np.unique(np.round(x, 6), return_index=True, return_inverse=True)     # na carga há uma estação de cada lado
            maior = np.zeros((len(self._partes), len(vaos), len(x)))
            for caso, n in casos:
                r = resultados[caso]
                w = np.array([np.asarray(cm.deslocamento_na_estacao(local, r, ests[i], com_momento=True)) @ np.array(r.eixos[ests[i].barra]) for i in unicas])
                w = (w @ lado if quebrado is None else quebrado.de_lado(w, np.array(x)[unicas], p.livre))[volta] / self._partes[n].gama
                for v, (a, b, solta) in enumerate(vaos):
                    pa, pb = np.interp((a, b), x, w)
                    if quebrado is not None:                 # o corpo rígido já saiu
                        pa = pb = 0.0
                    reta = pb if solta == "i" else pa if solta == "j" else pa + (pb - pa) * (x - a) / (b - a)
                    maior[n, v] = np.maximum(maior[n, v], np.where((x >= a - 1e-6) & (x <= b + 1e-6), np.abs(w - reta), 0.0))
            self._flechas[k] = list(maior.sum(axis=0))
        return self._flechas[k]

    def _giro(self, k: int, p, x: np.ndarray) -> np.ndarray:
        """rad por estação, em módulo e com a força em valor característico."""
        self.direta(k, p, x)
        return self._giros[k, p.perfil]

    def _pode_fletir(self, k: int, p, limite: float, girada: bool) -> bool:
        """Se a flecha de lado da peça vizinha pode passar de `POUCO` do limite: ela nunca é maior que M·L²/(8·E·I), com o maior momento."""
        if k not in self._por_peca:
            return False
        if any(solta for _a, _b, solta in self._vaos(p)):                            # no balanço o giro do apoio também conta
            return self._por_peca[k][:, 4 if girada else 5:].max() > SEM_MOMENTO
        s, vao = secao(p.perfil), max(b - a for a, b, _solta in self._vaos(p))
        m, inercia = self._por_peca[k][:, 4 if girada else 5:].max(), min(s.ix, s.iy) if girada else s.iy
        return m * vao ** 2 / (8e3 * tb.E * inercia) > POUCO * vao / limite

    def em_servico(self, k: int, p, limite: float) -> list[tuple]:
        """(nome, deslocamento, limite, "mm", combinação, texto, x, item) da peça `k` com o perfil de `p`: a flecha de lado e, onde a força age, o movimento no alto da borda."""
        dela = [q for q in self._partes if q.f.apoio.id == p.elemento.id]
        eixo, girada = self._v._juncoes.direcao(p.barras[0]), bool(getattr(p.elemento, "angulo", 0.0))  # noqa: SLF001
        if math.hypot(eixo[0], eixo[1]) < 0.17 or not dela and not self._pode_fletir(k, p, limite, girada):
            return []
        x, antes, depois = self._v._estacoes[k][1], secao(self._v.pecas[k].perfil), secao(p.perfil)  # noqa: SLF001
        fator = max(antes.iy / depois.iy, antes.ix / depois.ix if girada else 0.0)
        # do eixo da peça ao corrimão ou ao alto da parede, no mesmo ponto; o vento age no meio dela
        alto = max((float((q.pontos[:, 2] - self._eixo(p.elemento.id, depois, q)).max()) + (q.f.borda.altura / 2 if q.f.que == cj.PAREDE else 0.0) for q in dela), default=0.0)
        giro, saida = alto * self._giro(k, p, x) if dela else None, []
        for (a, b, solta), flecha in zip(self._vaos(p), self._flecha_de_lado(k), strict=True):
            vao, contas = (b - a) * (2.0 if solta else 1.0), [(FLECHA_DE_LADO, flecha * fator, limite, "Tabela B.1")]
            if dela:
                contas.append((NO_ALTO, np.where((x >= a - 1e-6) & (x <= b + 1e-6), flecha * fator + giro, 0.0), self._v._v("metalicas_movimento_na_borda"), "D-4045"))  # noqa: SLF001
            for nome, u, lim, item in contas:
                i = int(u.argmax())
                if u[i] > 1e-7:
                    modo = f"vão/{vao / u[i]:.0f}, limite vão/{lim:.0f}" if u[i] < vao / LONGE else f"grande demais para a conta linear, limite vão/{lim:.0f}"
                    saida.append((nome, u[i] * 1e3, vao / lim * 1e3, "mm", "Força horizontal na borda do vão", modo, float(x[i]), item))
        return saida

    def nas_pontas(self, ident: str, perfil: str) -> tuple[float, float]:
        """kN·m que a peça do contorno entrega a cada ponta dela, na do começo e na do fim da reta da primeira peça: cada torque se divide como a força na viga biapoiada."""
        if ident not in self._das_macros or not self.na_peca(ident):
            return 0.0, 0.0
        k = self._do_elemento[ident][0]
        comeco, rumo, comprimento, _x = self._v._calha._linha(k, ident, np.zeros(1))  # noqa: SLF001
        soma = np.zeros(2)
        for formas in self._torques(ident, secao(perfil), comeco, rumo):
            soma += np.max([[abs(float(t @ (1 - q / comprimento))), abs(float(t @ (q / comprimento)))] for q, t in formas], axis=0)
        return float(soma[0]), float(soma[1])

    def na_ponta(self, ident: str, perfil: str, ponto) -> float:
        """O mesmo na ponta que fica em `ponto`."""
        pontas = self.nas_pontas(ident, perfil)
        if not any(pontas):
            return 0.0
        comeco, rumo, comprimento, _x = self._v._calha._linha(self._do_elemento[ident][0], ident, np.zeros(1))  # noqa: SLF001
        return pontas[int(float((np.asarray(ponto) - comeco) @ rumo) > comprimento / 2)]
