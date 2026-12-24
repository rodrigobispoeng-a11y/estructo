"""SE.5: as estacas do radier estaqueado (`Laje.estacas`), com as molas do solo ao longo do fuste, a rigidez que cada uma dá ao nó da malha e a
carga que ela recebe. Sem Qt; kN, m, rad.

Como no TQS, as molas das estacas somam às da base elástica da laje: duas famílias independentes, sem o recalque que o radier causa na estaca
nem o contrário (D-2819). Molas informadas na estaca valem na cabeça. Sem elas, a estaca é a da interação solo-estrutura
(`interacao.profundas`): perfil médio das sondagens no ponto, atrito primeiro e efeito de grupo com todas as outras do radier, cada uma com a
carga admissível do solo, como nos blocos (D-2795).

Eixos: a barra da malha fica no meio da espessura, e a cabeça, `espessura`/2 − `embutimento` abaixo dela.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.fundacoes.interacao import capacidade as cap
from estructo.fundacoes.interacao import discretizada as dz
from estructo.fundacoes.interacao import padrao, perfis, profundas
from estructo.fundacoes.interacao.fonte import DISTANCIAS, fonte_no_ponto
from estructo.geometria import poligonos as pg

MOTIVO = "estaca_radier"
MOTIVO_LIGACAO = "estaca_radier_malha"       # barra RIGID do nó da estaca ao cruzamento da malha
_MEMORIA: dict = {}                       # as últimas contas: a grelha, o pórtico e o dimensionamento pedem as mesmas estacas
_MAXIMO = 16
NO_CRUZAMENTO = 0.02       # m: até aqui a estaca fica no próprio cruzamento, com a excentricidade; barra RIGID de milímetros parece mecanismo ao solver


@dataclass(frozen=True)
class EstacaMola:
    id: str
    nome: str
    x: float                              # m, no edifício
    y: float
    diametro: float
    comprimento: float                    # m; 0 = não informado, com as molas digitadas
    braco: float                          # m, do eixo da laje para baixo até a cabeça
    engastada: bool
    kv: float                             # kN/m, na cabeça
    kh: float                             # kN/m, na cabeça
    fuste: object = field(default=None, repr=False)               # `profundas.Fuste`; None: só as molas na cabeça
    capacidade: cap.CapacidadeEstaca | None = field(default=None, repr=False)
    informada: float | None = None        # kN, a carga admissível digitada
    sondagens: str = ""
    avisos: tuple[str, ...] = ()

    @property
    def admissivel(self) -> float | None:
        return self.informada if self.informada else None if self.capacidade is None else self.capacidade.admissivel

    def _sub(self, no):
        return dz.Subestrutura([dz.Estaca(self.x, self.y, self.fuste, self.engastada)], no, no[2] - self.braco)

    def _molas_na_cabeca(self, no) -> tuple[np.ndarray, np.ndarray]:
        t = dz._cinematica(dz.Estaca(self.x, self.y, None), no, no[2] - self.braco)
        return t, np.diag([self.kh, 0.0, self.kh, 0.0, self.kv])

    def rigidez(self, no) -> np.ndarray:
        """6 × 6 no nó `no` (x, y, z) da malha, ligado à cabeça por um braço rígido."""
        if self.fuste is not None:
            return self._sub(no).k
        t, k = self._molas_na_cabeca(no)
        return t.T @ k @ t

    def na_cabeca(self, no, deslocamentos) -> np.ndarray:
        """[Fx, momento no plano xz, Fy, momento no plano yz, compressão] na cabeça (kN, kN·m), com os deslocamentos do nó `no`."""
        if self.fuste is not None:
            return self._sub(no).reacoes(deslocamentos)[0]
        t, k = self._molas_na_cabeca(no)
        return k @ t @ np.asarray(deslocamentos, dtype=float)

    def esforcos(self, no, deslocamentos):
        """`discretizada.EsforcosFuste` ao longo da estaca; None com molas informadas."""
        return None if self.fuste is None else self._sub(no).esforcos(deslocamentos)[0]


@dataclass
class EstacaResultado:
    """A estaca no radier calculado. `cargas`, `horizontais`: combinação característica → kN na cabeça (compressão +); `elu`: [(combinação,
    compressão, momentos na cabeça nos planos xz e yz)]."""
    mola: EstacaMola
    no: tuple[float, float, float]
    cargas: dict[str, float]
    horizontais: dict[str, float]
    recalques: dict[str, float]           # m, da cabeça, para baixo
    elu: list[tuple[str, float, float, float]]
    taxa: float | None = None             # a pior carga ÷ admissível; None: sem admissível
    comb_taxa: str = ""
    puncao: object = None                 # `puncao.do_modelo.PuncaoPilar`

    @property
    def nome(self) -> str:
        return self.mola.nome

    @property
    def carga_maxima(self) -> float:
        return max(self.cargas.values())

    @property
    def carga_minima(self) -> float:
        return min(self.cargas.values())

    @property
    def ok(self) -> bool:
        return self.taxa is not None and self.taxa <= 1.0 + 1e-9


def motivo(estaca_id: str) -> str:
    """O motivo da origem analítica do vínculo que leva a estaca."""
    return f"{MOTIVO}:{estaca_id}"


def tem_estaca(v) -> bool:
    return any(o.motivo.startswith(MOTIVO + ":") for o in v.origem)


def cruzamentos_da_estaca(x: float, y: float, nos: list, espacamento: float) -> list[str]:
    """D-2819: os cruzamentos [(id, (x, y, z))] a que a estaca em (x, y) se liga: os quatro mais perto, como o TQS (FOR0002M.GRE do EST-RADIER-EST),
    até 2 espaçamentos da malha (o mais perto, sempre). Estaca no próprio cruzamento: só ele."""
    perto = sorted((round(math.dist(p[:2], (x, y)), 6), p, n) for n, p in nos)[:4]
    if perto[0][0] <= NO_CRUZAMENTO:
        return [perto[0][2]]
    return [n for k, (d, _p, n) in enumerate(perto) if not k or d <= 2.0 * espacamento]


def ids_no_vinculo(v, laje_id: str) -> list[str]:
    return [o.motivo.split(":", 1)[1] for o in v.origem if o.elemento_id == laje_id and o.motivo.startswith(MOTIVO + ":")]


def do_radier(projeto, edificio, pav, laje, z: float) -> tuple[EstacaMola, ...]:
    """As estacas da `laje`, cujo nível em planta é `z` (m). ValueError com o motivo quando falta dado."""
    from estructo.analitico.molas_blocos import SONDAGENS
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.estacas import detalhe as de
    if not laje.estacas:
        return ()
    for e in laje.estacas:
        for a in (a for a in pav.aberturas if a.laje_id == laje.id and len(a.contorno) > 2):
            c = [tuple(q) for q in a.contorno]
            if pg.ponto_no_poligono((e.x, e.y), c) != pg.FORA or min(
                    pg.distancia_ponto_segmento((e.x, e.y), p, q) for p, q in zip(c, c[1:] + c[:1])) < e.diametro / 2.0 - pg.TOL:
                raise ValueError(f"{e.nome}: a estaca cai na abertura {a.nome}")

    def criterio(chave):
        return valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id, pavimento=pav.id, elemento=laje.id).valor
    tipo = de.TIPO_DO_NOME[str(criterio("estacas_tipo"))]
    padrao_l = float(criterio("estacas_comprimento"))
    media = SONDAGENS[round(float(criterio("portico_molas_sondagens")))]
    furos = perfis.do_edificio(edificio)
    chave = repr((laje.estacas, laje.espessura, laje.rebaixo, z, tipo, padrao_l, media, furos))
    if chave not in _MEMORIA:
        while len(_MEMORIA) >= _MAXIMO:
            _MEMORIA.pop(next(iter(_MEMORIA)))
        _MEMORIA[chave] = _calcular(laje, z, tipo, padrao_l, media, furos)
    return _MEMORIA[chave]


def _calcular(laje, z: float, tipo: str, padrao_l: float, media: str, furos) -> tuple[EstacaMola, ...]:
    fundo = z - float(laje.rebaixo) - float(laje.espessura)
    fontes, motivos = {}, {}                          # a estaca no perfil médio do ponto dela
    for e in laje.estacas:
        try:
            if not furos:
                raise ValueError("sem sondagem lançada no edifício")
            f, avisos = fonte_no_ponto(furos, (e.x, e.y), media, fundo + e.embutimento, tipo, e.diametro, e.comprimento or padrao_l,
                                       par=padrao.parametros(e.diametro))
            if not e.comprimento:
                avisos = (*avisos, f"comprimento das estacas pelo critério ({profundas.fm._n(padrao_l, 1)} m)")
            fontes[e.id] = (f, avisos, _capacidade(f, tipo, e.diametro))
        except ValueError as erro:
            motivos[e.id] = str(erro)
            if not e.mola_vertical:
                raise ValueError(f"{e.nome}: {erro}; lance a sondagem ou informe a mola vertical") from erro
    lados = [max(c) - min(c) for c in ([e.x for e in laje.estacas], [e.y for e in laje.estacas])]
    _recalques_das_vizinhas(laje.estacas, fontes, lados)
    saida = []
    for e in laje.estacas:
        f, avisos, c = fontes.get(e.id, (None, (), None))
        dados = dict(id=e.id, nome=e.nome, x=e.x, y=e.y, diametro=e.diametro, braco=laje.espessura / 2.0 - e.embutimento, engastada=e.engastada,
                     capacidade=c, informada=e.carga_admissivel or None,
                     sondagens="" if f is None else " e ".join(p.nome for p, _w in f.perfis))
        if e.mola_vertical:
            saida.append(EstacaMola(comprimento=e.comprimento, kv=e.mola_vertical, kh=e.mola_horizontal, **dados))
            continue
        vizinhas = [(o.x - e.x, o.y - e.y, fontes[o.id][2].solo, fontes[o.id][0]) for o in laje.estacas if o is not e and o.id in fontes]
        abaixo = _bulbo(f, e, lados) if len(laje.estacas) > 1 else 0.0
        [g] = profundas.estacas_do_grupo(f.perfis, tipo, e.diametro, f.topo, f.comprimento, [(0.0, 0.0)], c.solo, vizinhas=vizinhas, par=f.par,
                                         abaixo=abaixo)
        k = dz.Subestrutura([dz.Estaca(e.x, e.y, g.fuste, e.engastada)], (e.x, e.y, 0.0), 0.0).k
        saida.append(EstacaMola(comprimento=f.comprimento, kv=float(k[2, 2]), kh=float(k[0, 0]), fuste=g.fuste,
                                avisos=tuple(dict.fromkeys((*avisos, *g.avisos))), **dados))
    return tuple(saida)


def _bulbo(f, e, lados) -> float:
    """m abaixo da ponta até o indeslocável: o bulbo do grupo é o do radier, não o de uma estaca só."""
    return f.par.indeslocavel_grupo * (min(lados) + e.diametro)


def _recalques_das_vizinhas(estacas, fontes: dict, lados) -> None:
    """Calcula de uma vez, em cada `Fonte`, o recalque nas distâncias das outras estacas; sem isto cada estaca montaria a curva inteira do
    recalque ao longe, várias vezes mais pontos do que os do radier."""
    por_nivel: dict = {}
    for e in estacas:
        if e.id in fontes and not e.mola_vertical:
            f = fontes[e.id][0]
            por_nivel.setdefault((f.cota_boca - f.ponta, max(f.ponta + _bulbo(f, e, lados), f.indeslocavel) - f.cota_boca), []).append(e)
    for o in estacas:
        for (cota, fundo), alvos in por_nivel.items() if o.id in fontes else ():
            f = fontes[o.id][0]
            distancias = {round(math.hypot(o.x - e.x, o.y - e.y), 6) for e in alvos if e is not o}
            if len(distancias) < len(DISTANCIAS):
                f.recalques(sorted(distancias), cota, fundo + f.cota_boca)


def _capacidade(f, tipo: str, diametro: float) -> cap.CapacidadeEstaca:
    """A média ponderada das capacidades nos furos da estaca."""
    partes = [(cap.estaca(p, tipo, diametro, f.topo, f.comprimento, par=f.par), w) for p, w in f.perfis]

    def media(campo):
        return sum(getattr(c, campo) * w for c, w in partes)
    return cap.CapacidadeEstaca(media("ponta"), media("atrito"), media("solo"), media("concreto"), None, media("tracao"), partes[0][0].metodo,
                                tuple(dict.fromkeys(a for c, _w in partes for a in c.avisos)))


def ler(proc, laje, estacas) -> list[EstacaResultado]:
    """A carga de cada estaca em `proc` (snapshot, resultados e combinações), pelos deslocamentos do nó da malha em que ela está."""
    from estructo.fundacoes.blocos import cargas as cb
    snap = proc.snapshot
    no_da = {i: v.no for v in snap.vinculos for i in ids_no_vinculo(v, laje.id)}
    faltam = [e.nome for e in estacas if e.id not in no_da]
    if faltam:
        raise ValueError(f"{laje.nome}: estacas fora do modelo: {', '.join(faltam)}.")
    tipos = {c.id: c.tipo for c in snap.casos}
    saida = []
    for e in estacas:
        n = snap.no(no_da[e.id])
        xyz = (n.x, n.y, n.z)
        por_caso = {caso: e.na_cabeca(xyz, r.deslocamentos[n.id]) for caso, r in proc.resultados.items()}
        w = {caso: -(float(r.deslocamentos[n.id][2]) + float(r.deslocamentos[n.id][3]) * (e.y - n.y) - float(r.deslocamentos[n.id][4]) * (e.x - n.x))
             for caso, r in proc.resultados.items()}
        cargas, horizontais, recalques, elu, piores = {}, {}, {}, [], []
        for c in proc.combinacoes:
            if c.finalidade not in (cb.CARACTERISTICA, cb.ELU):
                continue
            fx, mx, fy, my, comp = sum(f * por_caso[caso] for caso, f in c.parcelas)
            if c.finalidade == cb.ELU:
                elu.append((c.nome, float(comp), float(mx), float(my)))
                continue
            cargas[c.nome], horizontais[c.nome] = float(comp), math.hypot(fx, fy)
            recalques[c.nome] = float(sum(f * w[caso] for caso, f in c.parcelas))
            taxa = _taxa(e, float(comp), any(f and tipos.get(caso) == cb.VENTO for caso, f in c.parcelas))
            if taxa is not None:
                piores.append((taxa, c.nome))
        if not cargas:
            raise ValueError("Sem combinação característica para verificar as estacas.")
        taxa, comb = max(piores) if len(piores) == len(cargas) else (None, "")
        saida.append(EstacaResultado(e, xyz, cargas, horizontais, recalques, elu, taxa, comb))
    return saida


def _taxa(e: EstacaMola, carga: float, vento: bool) -> float | None:
    """Carga ÷ admissível (NBR 6122:2022): a informada vale na compressão; na tração, só a da sondagem. None sem o que comparar."""
    if e.informada and carga >= 0.0:
        return carga / e.informada
    if e.capacidade is None:
        return None if carga < -1e-6 or not e.informada else 0.0
    return cap.verificar_estaca(e.capacidade, carga, vento=vento).carga


def parcela_das_estacas(estacas: list[EstacaResultado], solo) -> dict[str, float]:
    """Combinação característica → a fração da carga vertical que as estacas levam; o resto vai ao solo sob o radier (`radier.Solo`)."""
    saida = {}
    for c, media in solo.media.items():
        nas_estacas = float(sum(e.cargas[c] for e in estacas))
        total = nas_estacas + media * solo.area
        saida[c] = float(nas_estacas / total) if abs(total) > 1e-9 else 0.0
    return saida


def lado_equivalente(diametro: float) -> float:
    """m: o quadrado de mesmo perímetro da estaca circular. Na punção, qualquer contorno em volta dele a uma distância r tem o perímetro do
    círculo, π(D + 2r)."""
    return math.pi * diametro / 4.0


__all__ = ["MOTIVO", "MOTIVO_LIGACAO", "EstacaMola", "EstacaResultado", "cruzamentos_da_estaca", "do_radier", "ids_no_vinculo", "lado_equivalente", "ler", "motivo", "parcela_das_estacas", "tem_estaca"]
