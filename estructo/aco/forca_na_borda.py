"""AS.9u6: a força horizontal do guarda-corpo e o vento na parede da borda dos vãos, nas peças de aço em que eles se apoiam (D-4044). Sem Qt; kN e m.

A força age acima da peça: flete-a de lado e a torce em torno do centro de torção. As duas vão ao pórtico, resolvido à parte com elas, e daí saem os esforços da peça e das
vizinhas. Somam-se a todas as combinações, nos dois sentidos, com o γ delas e sem ψ0, como as do guarda-corpo da escada (D-3724). O bimomento sai da barra com empenamento
(`torcao_barras`), como o da calha cheia; no tubo, a torção se divide entre os apoios pela estática."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_da_calha as tdc
from estructo.aco.barras import NaoPrevisto
from estructo.aco.secoes import SecaoAco, secao
from estructo.cargas import forcas_vento as fv
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import conjuntos_metalicos as cj
from estructo.unidades import formatar_grandeza

CF = 1.5                                 # NBR 6123:2023, Tabela 23: parede sobre uma superfície, com o vento oblíquo, o mais desfavorável
PASSO = 0.10                             # m entre as forças em que a linha se divide
SEM_FORCA, SEM_MOMENTO = 0.02, 0.01      # kN e kN·m: a peça que recebe menos que isto fica sem ela
ABAIXO = 0.05                            # m: o pilar segura o giro da viga quando desce mais que isto do nó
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


class NaBorda:
    """`v`: o `Verificador` do edifício. Falso sem força horizontal em peça de aço do pórtico."""

    def __init__(self, v, edificio, com_vento: bool) -> None:
        self._v, self._por_peca, self._feitas = v, {}, {}
        self.avisos: list[str] = []
        self._partes: list[_Parte] = []
        self._do_elemento = defaultdict(list)
        for k, p in enumerate(v.pecas):
            self._do_elemento[p.elemento.id].append(k)
        fora = defaultdict(list)
        for f in bv.de_lado(edificio):
            q = self._por_metro(f, edificio, com_vento)
            if q is None:
                self.avisos.append(f"{f.vao}: o vento na parede da borda não foi contado, porque o vento da cobertura não está ligado no edifício.")
            elif f.apoio.id not in self._do_elemento:
                fora[f.vao].append(f.apoio.nome)
            elif q > 0.0:
                self._partes.append(self._dividir(f, q))
        self.avisos += [f"{vao}: a força horizontal na borda do vão não é verificada em {', '.join(dict.fromkeys(nomes))}, que não está entre as peças de aço do pórtico." for vao, nomes in fora.items()]
        self.avisos = list(dict.fromkeys(self.avisos))
        self._das_macros = {i for c in edificio.conjuntos_metalicos if c.tipo in (cj.VAZAR, cj.ABRIR) for i in c.barras.values()}
        if self._partes:
            self._resolver()

    def __bool__(self) -> bool:
        return bool(self._partes)

    def _por_metro(self, f: bv.DeLado, edificio, com_vento: bool) -> float | None:
        """kN/m de projeto na linha da peça; None no vento que não está ligado."""
        if f.que == cj.GUARDA_CORPO_NA_BORDA:
            return self._v._v("metalicas_gama_variavel") * f.borda.horizontal * f.fator  # noqa: SLF001
        if not com_vento:
            return None
        x = edificio.vento
        base = min((i.cota for i in edificio.instancias()), default=0.0)
        q = fv.q(fv.vk(x.v0, x.s1, fv.s2(f.topo - base, x.categoria, "A"), x.s3))                    # vedação: classe A, como as telhas e as terças
        return self._v._v("metalicas_gama_vento") * CF * q * f.borda.altura * f.fator  # noqa: SLF001

    @staticmethod
    def _dividir(f: bv.DeLado, q: float) -> _Parte:
        de, ate = np.array(f.de), np.array(f.ate)
        comprimento = float(np.linalg.norm((ate - de)[:2]))
        n = 2 * math.ceil(comprimento / PASSO / 2 - 1e-9)
        s = (np.arange(n) + 0.5) / n
        formas = np.ones((1, n))
        if f.que == cj.PAREDE:                               # a resultante fora do meio, para um lado e para o outro: mais força numa metade
            a_mais = 4 * (0.5 - excentricidade(f.lado, f.borda.altura))
            formas = np.array([np.where(s < 0.5, 1 + a_mais, 1 - a_mais), np.where(s < 0.5, 1 - a_mais, 1 + a_mais)])
        return _Parte(f, de + s[:, None] * (ate - de), formas * q * comprimento / n)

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

    def nas_ligacoes(self, k: int, esf: np.ndarray, nomes: list[str]) -> tuple[np.ndarray, list[str]]:
        """Para as ligações, em que a tração carrega os parafusos que a compressão alivia: cada combinação duas vezes, com a força da borda tracionando e comprimindo a peça."""
        if k not in self._por_peca or k in self._v._x:  # noqa: SLF001
            return self.somar(k, esf), list(nomes)
        mais, saida = self._por_peca[k][..., 0], []
        for sinal in (1.0, -1.0):
            x = self._no_sinal(k, esf)
            x[..., 0] = esf[..., 0] + sinal * mais
            saida.append(x)
        return np.concatenate(saida), [f"{n}, {como}" for como in ("borda do vão tracionando", "borda do vão comprimindo") for n in nomes]

    def na_peca(self, ident: str) -> bool:
        return any(q.f.apoio.id == ident for q in self._partes)

    def na_estacao(self, k: int, i: int) -> np.ndarray:
        """(N, Vy, Vz, T, My, Mz) numa estação da peça, em módulo."""
        return self._por_peca[k][i] if k in self._por_peca else np.zeros(6)

    # --- torção ---------------------------------------------------------------------------------------------------------
    def _torques(self, ident: str, s: SecaoAco, comeco, rumo) -> list[list[tuple[np.ndarray, np.ndarray]]]:
        """Por borda na peça, as formas: (posições no elemento, kN·m em torno do centro de torção)."""
        saida = []
        for p in self._partes:
            if p.f.apoio.id != ident:
                continue
            posicoes = (p.pontos - comeco) @ rumo
            braco = p.pontos[:, 2] - self._eixo(ident, s, p, posicoes)
            elemento = self._v.pecas[self._do_elemento[ident][0]].elemento
            if isinstance(elemento, bm.BarraMetalica):       # na seção girada o centro de torção também sobe ou desce
                braco = braco + abs(tb.centro_de_torcao(s) * bm.eixos_locais(*bm.eixo_montado(elemento), elemento.angulo)[1][2])
            saida.append([(posicoes, forcas * braco) for forcas in p.forcas])
        return saida

    def _eixo(self, ident: str, s: SecaoAco, p: _Parte, posicoes) -> np.ndarray:
        """A cota do eixo do perfil em cada ponto: no piso, meia altura abaixo da mesa em que ele assenta; na cobertura, a da barra."""
        if not math.isnan(p.f.face):
            return np.full(len(posicoes), p.f.face - s.h / 2)
        elemento = self._v.pecas[self._do_elemento[ident][0]].elemento
        a, b = (np.array(q, float) for q in bm.eixo_montado(elemento))
        reta = (b - a)[:2]
        return a[2] + (p.pontos[:, :2] - a[:2]) @ reta / float(reta @ reta) * (b - a)[2]

    def _vinculos(self, ident: str, comeco, rumo, comprimento: float) -> list[tuple[float, str]]:
        """O que segura o giro: as ligações das pontas da peça do contorno; na terça, como na torção da calha; na viga, o pilar que desce do nó e o apoio, e talvez as outras peças."""
        if ident in self._das_macros:
            return [(0.0, tb.PRESO), (comprimento, tb.PRESO)]
        ks, j = self._do_elemento[ident], self._v._juncoes  # noqa: SLF001
        if self._v.pecas[ks[0]].tipo == "Terça":
            return self._v._calha._vinculos(ident, comeco, rumo)  # noqa: SLF001
        saida, nos = [], {n for k in ks for b in self._v.pecas[k].barras for n in (b.no_i, b.no_j)}
        for n in nos:
            outras = [b for b in j.outras(n, ident) if abs(float(np.dot(j.direcao(b), rumo))) < 0.98]
            desce = any((b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in j.de_pilar) and min(j.xyz[b.no_i][2], j.xyz[b.no_j][2]) < j.xyz[n][2] - ABAIXO for b in outras)
            if outras or j.raiz(n) in j.apoiados:
                saida.append((float((np.array(j.xyz[n]) - comeco) @ rumo), tb.PRESO if desce or j.raiz(n) in j.apoiados else tb.TALVEZ))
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
                j = self._v._juncoes  # noqa: SLF001
                if any(abs(float(np.cross(np.array(j.xyz[n]) - comeco, rumo)[2])) > ABAIXO for q in self._do_elemento[ident] for b in self._v.pecas[q].barras for n in (b.no_i, b.no_j)):
                    raise NaoPrevisto("a viga não é reta")
                nos, soma = self._vinculos(ident, comeco, rumo, comprimento), np.zeros((3, len(x)))
                for formas in self._torques(ident, s, comeco, rumo):
                    soma += np.max([self._de_uma(s, comprimento, posicoes, torques, nos, aqui) for posicoes, torques in formas], axis=0)
            except NaoPrevisto as motivo:
                raise NaoPrevisto(f"torção {DA_BORDA}: {motivo}") from None
            self._feitas[k, p.perfil] = soma
        return self._feitas[k, p.perfil]

    @staticmethod
    def _de_uma(s: SecaoAco, comprimento: float, posicoes, torques, nos, x) -> np.ndarray:
        dele = [(min(max(float(q), 0.0), comprimento), float(t)) for q, t in zip(posicoes, torques)]
        if s.forma in tb.TUBOS:
            t = tdc.envoltoria_no_tubo(dele, nos, x)
            return np.array([np.zeros_like(t), t, np.zeros_like(t)])
        return np.array(tb.empenamento(s, comprimento, dele, nos, x))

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

    def notas(self, p) -> list[str]:
        """No piso, o que as ligações das pontas têm de segurar: na cobertura a cantoneira já é verificada com isso."""
        if p.tipo == bm.BARROTE or p.tipo == "Terça" or not any(pontas := self.nas_pontas(p.elemento.id, p.perfil)):
            return []
        return [f"As ligações das pontas têm de segurar o giro desta peça: torção de até {formatar_grandeza(max(pontas), 'momento', 2, com_unidade=True)} de projeto pela força no guarda-corpo. Confira-as com ela."]
