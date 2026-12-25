"""SE.5: as estacas do radier estaqueado (`Laje.estacas`), com as molas do solo ao longo do fuste, a rigidez que cada uma dá ao nó da malha e a
carga que ela recebe. Sem Qt; kN, m, rad.

Como no TQS, as molas das estacas somam às da base elástica da laje: duas famílias independentes, sem o recalque que o radier causa na estaca
nem o contrário (D-2819). Molas informadas na estaca valem na cabeça. Sem elas, a estaca é a da interação solo-estrutura
(`interacao.profundas`): perfil médio das sondagens no ponto, atrito primeiro e efeito de grupo com todas as outras do radier, cada uma com a
carga admissível do solo, como nos blocos (D-2795). SE.5d: `com_reacoes` as refaz com a carga que cada estaca recebe no radier (D-2850).

Eixos: a barra da malha fica no meio da espessura, e a cabeça, `espessura`/2 − `embutimento` abaixo dela.
"""
from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.fundacoes.interacao import capacidade as cap
from estructo.fundacoes.interacao import discretizada as dz
from estructo.fundacoes.interacao import padrao, perfis, profundas
from estructo.fundacoes.interacao.fonte import DISTANCIAS, fonte_no_ponto
from estructo.geometria import poligonos as pg

MOTIVO = "estaca_radier"
MOTIVO_LIGACAO = "estaca_radier_malha"       # barra RIGID do nó da estaca ao cruzamento da malha
CARGA = "estaca_radier_carga:"            # parâmetro do snapshot: kN na estaca com que a mola dela foi refeita (SE.5d)
FONTE_DA_CARGA = "carga da estaca no radier (SE.5d)"
INERCIA = "portico_radier_estacas_inercia"
TOLERANCIA = 0.01                         # da carga de cada estaca, entre duas voltas
_MEMORIA: dict = {}                       # as últimas contas: a grelha, o pórtico e o dimensionamento pedem as mesmas estacas
_MAXIMO = 48                              # por radier, as fontes e uma conta por conjunto de cargas
_NA_GRELHA = threading.local()            # `ativo`: a grelha pedida por `cargas_na_grelha`, com a carga admissível
_CARGAS_DAS_GRELHAS: dict = {}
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
    carga_da_mola: float | None = None    # kN: a carga com que a mola pela sondagem foi calculada; None com molas digitadas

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
    carga_vertical: float = 0.0           # kN: a maior característica sem vento nem outra ação horizontal, a que escolhe a mola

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
    def fora_da_mola(self) -> float:
        """Quanto a carga final se afasta da que deu a mola pela sondagem (fração dela); 0 com molas digitadas e na estaca tracionada, que fica de
        propósito com a mola da carga admissível."""
        return self.carga_vertical / self.mola.carga_da_mola - 1.0 if self.mola.carga_da_mola and self.carga_vertical > 0.0 else 0.0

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


def do_radier(projeto, edificio, pav, laje, z: float, cargas: dict[str, float] | None = None) -> tuple[EstacaMola, ...]:
    """As estacas da `laje`, cujo nível em planta é `z` (m). `cargas`: {id: kN na cabeça} para as molas pela sondagem; a estaca fora dele
    fica com a carga admissível do solo. ValueError com o motivo quando falta dado."""
    from estructo.analitico.molas_blocos import SONDAGENS, fatores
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
    dados = repr((laje.estacas, laje.espessura, laje.rebaixo, z, tipo, padrao_l, media, furos))
    lados = [max(c) - min(c) for c in ([e.x for e in laje.estacas], [e.y for e in laje.estacas])]
    fontes = _guardado(dados, lambda: _fontes(laje, z, tipo, padrao_l, media, furos, lados))
    crv, crh = fatores(projeto, edificio)
    usadas = {e.id: cargas[e.id] for e in laje.estacas if e.id in (cargas or {}) and e.id in fontes}
    return _guardado((dados, crv, crh, tuple(usadas.items())), lambda: _molas(laje, tipo, fontes, lados, usadas, crv, crh))


def pela_sondagem(laje) -> bool:
    """Alguma estaca da laje tem a mola pela sondagem, e não digitada."""
    return any(not e.mola_vertical for e in laje.estacas)


def inercias(projeto, edificio, pavimento_id: str, ocorrencia: int) -> dict[str, float]:
    """SE.5f (D-2851): {id da laje: redutor da inércia à flexão no pórtico} dos radiers da planta com estacas pela sondagem. Nesses o TQS usa a
    placa do SISEs, com a inércia bruta; nas outras lajes sobre base elástica, a redução das lajes (`inercia_lajes`)."""
    from estructo.criterios import valor_efetivo
    from estructo.modelo import pavimento_tipo as pt
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    return {laje.id: float(valor_efetivo(INERCIA, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
            for laje in pav.lajes if pela_sondagem(pt.ler(laje, pavimento_id, ocorrencia))}


def _guardado(chave, conta):
    if chave not in _MEMORIA:
        while len(_MEMORIA) >= _MAXIMO:
            _MEMORIA.pop(next(iter(_MEMORIA)))
        _MEMORIA[chave] = conta()
    return _MEMORIA[chave]


def _fontes(laje, z: float, tipo: str, padrao_l: float, media: str, furos, lados) -> dict:
    """{id: (`Fonte` no perfil médio do ponto da estaca, avisos, capacidade)}; fica fora a estaca de molas digitadas que não tem sondagem."""
    fundo = z - float(laje.rebaixo) - float(laje.espessura)
    fontes = {}
    for e in laje.estacas:
        try:
            if not furos:
                raise ValueError("sem sondagem lançada no edifício")
            regra, furo = perfis.da_fundacao(e, media)
            f, avisos = fonte_no_ponto(furos, (e.x, e.y), regra, fundo + e.embutimento, tipo, e.diametro, e.comprimento or padrao_l,
                                       par=padrao.parametros(e.diametro), sondagem=furo)
            if not e.comprimento:
                avisos = (*avisos, f"comprimento das estacas pelo critério ({profundas.fm._n(padrao_l, 1)} m)")
            fontes[e.id] = (f, avisos, _capacidade(f, tipo, e.diametro))
        except ValueError as erro:
            if not e.mola_vertical:
                raise ValueError(f"{e.nome}: {erro}; lance a sondagem ou informe a mola vertical") from erro
    _recalques_das_vizinhas(laje.estacas, fontes, lados)
    return fontes


def _molas(laje, tipo: str, fontes: dict, lados, cargas: dict, crv: float, crh: float) -> tuple[EstacaMola, ...]:
    """As estacas com as molas; `crv` e `crh`: os fatores do pórtico sobre as molas pela sondagem (D-2797)."""
    carga = {i: cargas.get(i, c.solo) for i, (_f, _a, c) in fontes.items()}
    saida = []
    for e in laje.estacas:
        f, avisos, c = fontes.get(e.id, (None, (), None))
        dados = dict(id=e.id, nome=e.nome, x=e.x, y=e.y, diametro=e.diametro, braco=laje.espessura / 2.0 - e.embutimento, engastada=e.engastada,
                     capacidade=c, informada=e.carga_admissivel or None,
                     sondagens="" if f is None else " e ".join(p.nome for p, _w in f.perfis))
        if e.mola_vertical:
            saida.append(EstacaMola(comprimento=e.comprimento, kv=e.mola_vertical, kh=e.mola_horizontal, **dados))
            continue
        vizinhas = [(o.x - e.x, o.y - e.y, carga[o.id], fontes[o.id][0]) for o in laje.estacas if o is not e and o.id in fontes]
        abaixo = _bulbo(f, e, lados) if len(laje.estacas) > 1 else 0.0
        [g] = profundas.estacas_do_grupo(f.perfis, tipo, e.diametro, f.topo, f.comprimento, [(0.0, 0.0)], carga[e.id], vizinhas=vizinhas, par=f.par,
                                         abaixo=abaixo)
        fuste = g.fuste.com_fatores(crv, crh)
        k = dz.Subestrutura([dz.Estaca(e.x, e.y, fuste, e.engastada)], (e.x, e.y, 0.0), 0.0).k
        saida.append(EstacaMola(comprimento=f.comprimento, kv=float(k[2, 2]), kh=float(k[0, 0]), fuste=fuste, carga_da_mola=carga[e.id],
                                avisos=tuple(dict.fromkeys((*avisos, *g.avisos))), **dados))
    return tuple(saida)


def cargas_usadas(snapshot) -> dict[str, float]:
    """{id da estaca: kN com que a mola dela foi refeita em `snapshot`} (`com_reacoes`); vazio com a carga admissível."""
    return {p.chave[len(CARGA):]: float(p.valor) for p in snapshot.parametros if p.chave.startswith(CARGA)}


def com_reacoes(projeto, edificio, snap):
    """SE.5d (D-2850): `snap` (o pórtico do Modelo VI ou, por `cargas_na_grelha`, a grelha da planta no Modelo IV, já carregados) com as molas pela sondagem refeitas com a carga que cada
    estaca recebe nele, permanentes mais variáveis característicos, como na SE.3e. A primeira volta parte das molas com a carga admissível; as
    outras, da volta anterior, até nenhuma carga mudar mais que `TOLERANCIA`. O número delas é o do critério `portico_molas_iteracoes`. A estaca
    que o radier traciona fica com a carga admissível. Sem estaca pela sondagem, o próprio `snap`."""
    from estructo.analitico import contrato as ct
    from estructo.analitico import estabilidade as es
    from estructo.analitico import grelha as gr
    from estructo.analitico.solver import nucleo
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from estructo.criterios import valor_efetivo
    from estructo.modelo import pavimento_tipo as pt
    apoios = {(i, o.elemento_id): o.ocorrencia for i, v in enumerate(snap.vinculos) for o in v.origem if o.motivo.startswith(MOTIVO + ":")}
    if not apoios:
        return snap
    voltas = round(float(valor_efetivo("portico_molas_iteracoes", projeto.criterios, edificio.norma, edificio=edificio.id).valor))
    casos = es.casos_verticais(snap) if voltas else []
    if not casos:
        return snap
    if len({(laje_id, oc) for (_i, laje_id), oc in apoios.items()}) > len({laje_id for _i, laje_id in apoios}):
        raise ValueError("radier estaqueado em pavimento repetido")          # a carga é guardada por estaca, uma só vez
    plantas = {laje.id: (pav, laje) for pav in edificio.pavimentos for laje in getattr(pav, "lajes", None) or ()}
    onde = {}                                        # (índice do vínculo, laje) → (nó, ids das estacas)
    lajes = {}                                       # laje → os argumentos de `do_radier`
    for (i, laje_id), oc in apoios.items():
        n, (pav, laje) = snap.no(snap.vinculos[i].no), plantas[laje_id]
        lajes.setdefault(laje_id, (pav, pt.ler(laje, pav.id, oc), n.z))
        onde[i, laje_id] = (n.x, n.y, n.z), ids_no_vinculo(snap.vinculos[i], laje_id)

    def calcular(cargas):
        return {e.id: e for pav, laje, z in lajes.values() for e in do_radier(projeto, edificio, pav, laje, z, cargas)}

    iniciais = atuais = calcular({})
    if not any(e.fuste is not None for e in iniciais.values()):
        return snap
    cargas, vinculos, mudou = {}, list(snap.vinculos), math.inf
    for volta in range(1, voltas + 1):
        atual, resolver = replace(snap, vinculos=tuple(vinculos)), ResolvedorDeCasos()
        resultados = [resolver(atual, c).deslocamentos for c in casos]
        nucleo.esquecer_fatores()                    # a volta seguinte tem outra rigidez
        novas = {}
        for (i, _laje), (xyz, ids) in onde.items():
            u = sum(np.asarray(d[snap.vinculos[i].no], dtype=float) for d in resultados)
            novas |= {k: float(atuais[k].na_cabeca(xyz, u)[4]) for k in ids if atuais[k].fuste is not None}
        novas = {k: round(q, 6) for k, q in novas.items() if q > 0.0}
        mudou = math.inf if volta == 1 or set(novas) != set(cargas) else max((abs(q / cargas[k] - 1.0) for k, q in novas.items()), default=0.0)
        if mudou <= TOLERANCIA:                      # as molas da volta anterior já são as destas cargas
            break
        cargas, atuais = novas, calcular(novas)
        for (i, _laje), (xyz, ids) in onde.items():
            v = snap.vinculos[i]                     # sempre a partir do modelo montado: o solo e as outras estacas do nó não mudam
            gls = [g for g, _m in v.molas]           # os presos e, na grelha, os do plano ficam fora
            fora = [a for a, g in enumerate(ct.GLS) if g not in gls]
            delta = sum(atuais[e].rigidez(xyz) - iniciais[e].rigidez(xyz) for e in ids)
            delta[fora, :] = delta[:, fora] = 0.0
            molas, acopladas = gr.molas_da_matriz(gr.matriz_das_molas(v.molas, v.acopladas) + delta, gls)
            vinculos[i] = replace(v, molas=molas, acopladas=acopladas)
    parametros = tuple(ct.Parametro(CARGA + k, q, FONTE_DA_CARGA) for k, q in sorted(cargas.items()))
    novo = replace(snap, vinculos=tuple(vinculos), parametros=snap.parametros + parametros)
    return ct.com_hash(novo) if snap.hash else novo


def cargas_na_grelha(projeto, edificio, pavimento_id: str, ocorrencia: int) -> tuple[dict[str, float], str]:
    """Modelo IV: ({id da estaca: kN}, aviso) das estacas pela sondagem na grelha da planta, por `com_reacoes`, com os pilares pela descida das
    grelhas de cima. A normal do pórtico não serve: a base dos pilares dele sai desta grelha. Todos os que montam a grelha (a planta, a mola
    da laje na base do pórtico, a transferência) recebem as mesmas molas. Vazio com molas digitadas ou zero voltas."""
    from estructo.analitico import cargas as cg
    from estructo.analitico import grelha, mola_laje
    from estructo.analitico import pilares_nascendo as pn
    from estructo.criterios import valor_efetivo
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    if getattr(_NA_GRELHA, "ativo", False) or not any(not e.mola_vertical for laje in pav.lajes for e in laje.estacas) \
            or float(valor_efetivo("portico_molas_iteracoes", projeto.criterios, edificio.norma, edificio=edificio.id).valor) < 0.5:
        return {}, ""
    chave = (grelha._hash_sem_ids_dos_criterios(projeto, edificio), pavimento_id, ocorrencia)
    if chave in _CARGAS_DAS_GRELHAS:
        return _CARGAS_DAS_GRELHAS[chave]

    def carregada(pav_id, k):
        s = cg.carregar_grelha(projeto, edificio, grelha.gerar(projeto, edificio, pav_id, k), pav_id, k)
        s = pn.com_pilares_nascendo(projeto, edificio, s, pav_id, k, de_cima)
        if s.erros:
            raise ValueError(f"a grelha não monta ({s.erros[0]})")
        return s

    def de_cima(pav_id, k):
        s = carregada(pav_id, k)
        return s, {c.id: grelha.resolvido(s, c.id) for c in s.casos}
    antes, _NA_GRELHA.ativo = getattr(mola_laje._ESTADO, "ativo", False), True
    mola_laje._ESTADO.ativo = True                   # o pórtico das mesas não pede a mola desta laje
    try:
        saida = cargas_usadas(com_reacoes(projeto, edificio, carregada(pavimento_id, ocorrencia))), ""
    except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
        saida = {}, f"molas das estacas pela carga admissível, sem a carga de cada uma no radier ({str(erro)[:120]})"
    finally:
        _NA_GRELHA.ativo, mola_laje._ESTADO.ativo = False, antes
    while len(_CARGAS_DAS_GRELHAS) >= _MAXIMO:
        _CARGAS_DAS_GRELHAS.pop(next(iter(_CARGAS_DAS_GRELHAS)))
    _CARGAS_DAS_GRELHAS[chave] = saida
    return saida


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
        cargas, horizontais, recalques, elu, piores, sem_vento = {}, {}, {}, [], [], []
        for c in proc.combinacoes:
            if c.finalidade not in (cb.CARACTERISTICA, cb.ELU):
                continue
            fx, mx, fy, my, comp = sum(f * por_caso[caso] for caso, f in c.parcelas)
            if c.finalidade == cb.ELU:
                elu.append((c.nome, float(comp), float(mx), float(my)))
                continue
            cargas[c.nome], horizontais[c.nome] = float(comp), math.hypot(fx, fy)
            recalques[c.nome] = float(sum(f * w[caso] for caso, f in c.parcelas))
            if not any(f and tipos.get(caso) in cb.HORIZONTAIS for caso, f in c.parcelas):
                sem_vento.append(float(comp))
            taxa = _taxa(e, float(comp), any(f and tipos.get(caso) == cb.VENTO for caso, f in c.parcelas))
            if taxa is not None:
                piores.append((taxa, c.nome))
        if not cargas:
            raise ValueError("Sem combinação característica para verificar as estacas.")
        taxa, comb = max(piores) if len(piores) == len(cargas) else (None, "")
        saida.append(EstacaResultado(e, xyz, cargas, horizontais, recalques, elu, taxa, comb, carga_vertical=max(sem_vento, default=0.0)))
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


__all__ = ["MOTIVO", "MOTIVO_LIGACAO", "EstacaMola", "EstacaResultado", "cargas_na_grelha", "cargas_usadas", "com_reacoes", "cruzamentos_da_estaca", "do_radier", "ids_no_vinculo", "lado_equivalente", "ler", "motivo", "parcela_das_estacas", "tem_estaca"]
