"""SE.10: as sapatas e os radiers do edifício prontos para a bacia de recalques, com as cargas das combinações do pórtico. Sem Qt.

- Sapata: base rígida no solo com o CRV da sondagem (`interacao.bases`). A carga é a do pórtico, a da viga alavanca, o peso da sapata e, com a
  Df informada, o do reaterro. O giro da base pelo momento muda o recalque no eixo de cada pilar dela; o solo só comprime (`sapatas.contato`).
- Sapata corrida: a carga da parede, trecho a trecho; sem pilar, só entra no terreno.
- Radier: o recalque dos nós dele no pórtico (Modelo VI) ou na grelha da planta (Modelo IV), e as peças do efeito mútuo com as outras fundações
  (`radier_vizinhas`, D-2862).

O tubulão entra pelo mesmo `Apoio` (SE.10b, `tubuloes_do_conjunto.na_bacia`), sem `cargas`: a carga e o giro dele são os do modelo conjunto.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.fundacoes.interacao import bases, perfis, radier_vizinhas
from estructo.fundacoes.sapatas import contato

SAPATA, TUBULAO, RADIER = "sapata", "tubulão", "radier"


@dataclass(frozen=True)
class Apoio:
    """Uma base no solo; a corrida em L tem um por trecho, com o mesmo `id`."""
    id: str
    nome: str
    tipo: str
    pavimento_id: str
    base: bases.Base
    solo: bases.SoloDaBase
    cargas: dict[str, tuple[float, float, float]]                   # {combinação: N (kN, compressão), ∫q·x dA e ∫q·y dA (kN·m, eixos da base)}
    contorno: tuple[tuple[float, float], ...]                       # m, no edifício
    pilares: tuple[tuple[str, str, float, float], ...] = ()         # (id, nome, x, y)
    secoes: tuple[tuple[tuple[float, float], ...], ...] = ()
    avisos: tuple[str, ...] = ()

    def giro(self, combinacao: str) -> tuple[float, float]:
        """Inclinação (m/m) da base rígida nos eixos dela, com o CRV do solo."""
        _n, mx, my = self.cargas[combinacao]
        b = self.base
        return 12.0 * mx / (self.solo.kv * b.bx ** 3 * b.by), 12.0 * my / (self.solo.kv * b.bx * b.by ** 3)

    def pelo_giro(self, combinacao: str, u: float, v: float) -> float:
        """Quanto o ponto (m, eixos da base) recalca além de N ÷ (A · CRV). Com a resultante fora da base não há equilíbrio com o solo que só
        comprime: vale a base toda apoiada, e sai aviso."""
        n, mx, my = self.cargas[combinacao]
        if n <= 0.0:
            return 0.0
        try:
            q = contato.resolver(self.base.bx, self.base.by, n, mx / n, my / n)
        except ValueError:
            gx, gy = self.giro(combinacao)
            return gx * u + gy * v
        return (q.a + q.b * u + q.c * v - n / self.base.area) / self.solo.kv


@dataclass(frozen=True)
class CampoRadier:
    id: str
    nome: str
    pavimento_id: str
    cota: float                                                     # m, do fundo
    contornos: tuple                                                # m, no edifício; o primeiro é o de fora
    nos: np.ndarray                                                 # m, [nó, (x, y)]
    recalques: dict[str, np.ndarray]                                # {combinação: m por nó}
    pilares: tuple[tuple[str, str, float, float], ...] = ()
    secoes: tuple[tuple[tuple[float, float], ...], ...] = ()
    fonte: radier_vizinhas.FonteDoRadier | None = None              # o que ele causa nas outras fundações; None: `motivo`
    placa: radier_vizinhas.Placa | None = None                      # None: acompanha o solo, sem rigidez
    estacas: tuple[radier_vizinhas.EstacaDoRadier, ...] = ()
    motivo: str = ""
    avisos: tuple[str, ...] = ()

    def mais_perto(self, ponto) -> int:
        """O nó mais perto."""
        return int(np.argmin(np.hypot(*(self.nos - ponto).T)))


@dataclass
class Rasas:
    apoios: list[Apoio] = field(default_factory=list)
    radiers: list[CampoRadier] = field(default_factory=list)
    fora: list[tuple[str, str, str]] = field(default_factory=list)  # (id, nome, motivo)
    avisos: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.apoios or self.radiers)


def tem(edificio) -> bool:
    from estructo.fundacoes import radier
    return any(getattr(pav, "sapatas", ()) for pav in edificio.pavimentos) or bool(radier.lajes_radier(edificio))


def _pilares(edificio, pavimento_id: str, ids) -> tuple[tuple, tuple]:
    """((id, nome, x, y) de cada um, a seção de cada um)."""
    from estructo.fundacoes.recalques import _centro_pilar
    from estructo.modelo.blocos import secao_do_pilar
    from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
    achados, secoes, por_id = [], [], {p.id: p for p in pilares_da_fundacao(edificio)}
    for p in (por_id[i] for i in ids if i in por_id):
        achados.append((p.id, p.nome, *_centro_pilar(edificio, p, pavimento_id)))
        try:
            secoes.append(tuple(tuple(map(float, q)) for q in secao_do_pilar(edificio, p, pavimento_id)))
        except (ValueError, KeyError, TypeError, IndexError):
            secoes.append(())
    return tuple(achados), tuple(secoes)


def _da_sapata(projeto, edificio, pav, s, combs, acoes, tipos, alavancas, furos, criterio) -> list[Apoio]:
    from estructo.fundacoes.blocos.cargas import CARACTERISTICA
    from estructo.fundacoes.sapatas import cargas as sc
    from estructo.fundacoes.sapatas import processamento as sp
    from estructo.modelo import sapatas as sm
    gc, gr = sp.gamas(projeto, edificio, s)
    peso, reaterro = sm.volume_da_sapata(edificio, pav.id, s) * gc, sm.volume_do_reaterro(edificio, pav.id, s)
    aterro = 0.0 if reaterro is None else reaterro * gr
    cota = sm.cota_do_topo(s, pav.cota) - s.altura
    avisos = () if reaterro is not None else ("sem a cota de apoio Df: o recalque não conta o peso do reaterro",)
    contorno = tuple(tuple(map(float, q)) for q in sm.contorno_na_planta(s))
    if s.tipo == "Corrida" and not s.pilares:
        return _da_corrida(edificio, pav, s, combs, peso + aterro, cota, contorno, furos, criterio, avisos)
    uc, vc, bx, by = sc._centro_da_base(s)
    base = bases.Base(s.nome, *sm.para_planta(s, (uc, vc)), cota, bx, by, math.degrees(s.angulo))
    gu, gv = sm.centroide_da_sapata(edificio, pav.id, s)
    divisas = {va.sapata_divisa for va in getattr(pav, "vigas_alavanca", None) or ()} if any(s.id in a for a in alavancas.values()) else ()
    cargas = {}
    for c in sc.combinacoes_da_analise(combs, acoes, tipos):
        esf = {p: e for p, e in c.esforcos.items() if p in s.pilares}
        f = c.fator_peso_proprio
        r = sc.resultante(sc.acoes_da_sapata(edificio, pav.id, s, esf), peso * f, (gu - uc, gv - vc))
        # na divisa, com a alavanca, a resultante fica no centro da base (Bastos, 1.10)
        cargas[c.nome] = (r.N + aterro * f + alavancas[c.nome].get(s.id, 0.0), *((0.0, 0.0) if s.id in divisas else (r.My, -r.Mx)))
    if not any(p in d for d in acoes.values() for p in s.pilares):
        raise ValueError("nenhum pilar com carga do pórtico")
    solo = bases.solo(base, furos, *perfis.da_fundacao(s, criterio))
    fora = [c.nome for c in combs if c.finalidade == CARACTERISTICA for n, mx, my in [cargas[c.nome]]
            if n <= 0.0 or max(abs(mx) / bx, abs(my) / by) >= n / 2.0]
    if fora:
        avisos += (f"com tração ou a carga fora da base ({', '.join(fora[:3])}{' e outras' if len(fora) > 3 else ''}): o recalque do pilar não vale",)
    return [Apoio(s.id, s.nome, SAPATA, pav.id, base, solo, cargas, contorno, *_pilares(edificio, pav.id, s.pilares), avisos + solo.avisos)]


def _da_corrida(edificio, pav, s, combs, peso: float, cota: float, contorno, furos, criterio, avisos) -> list[Apoio]:
    from estructo.geometria import poligonos as pg
    from estructo.modelo import sapatas as sm
    trechos = sm.trechos_da_corrida(s)
    total = sum(math.dist(*t) for t in trechos)
    largura, saida = abs(pg.area(list(s.contorno))) / total, []
    for a, b in trechos:
        comprimento = math.dist(a, b)
        q = s.carga_linear if s.carga_linear is not None else sm.carga_das_paredes_acima(edificio, pav.id, a, b, s.largura_parede)
        if q is None:
            raise ValueError("sem a carga da parede")
        x, y = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        if len(trechos) == 1:                                      # a parede pode não estar no meio da base
            x, y = pg.centroide(list(contorno))
        base = bases.Base(s.nome, x, y, cota, comprimento, largura,
                          math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        n = q * comprimento + peso * comprimento / total
        solo = bases.solo(base, furos, *perfis.da_fundacao(s, criterio))
        saida.append(Apoio(s.id, s.nome, SAPATA, pav.id, base, solo, {c.nome: (n, 0.0, 0.0) for c in combs}, contorno, avisos=avisos + solo.avisos))
    return saida


def _da_grelha(por_caso: dict, combs) -> dict:
    """Os recalques dos casos da grelha da planta nas combinações do pórtico, para o par radier e sapata estar na mesma combinação (os nomes se
    repetem nas duas e as parcelas não). O caso que a grelha não tem, como o vento, não recalca o radier."""
    saida = {c.nome: sum(f * por_caso[k] for k, f in c.parcelas if k in por_caso) for c in combs if any(k in por_caso for k, _f in c.parcelas)}
    zeros = np.zeros_like(next(iter(por_caso.values())))
    return {c.nome: saida.get(c.nome, zeros) for c in combs}


def _do_radier(projeto, edificio, pav, laje, portico, combs, furos, criterio) -> CampoRadier:
    from estructo.aco import tirantes_na_fundacao as tn
    from estructo.analitico.grelha import MOTIVO_BASE_ELASTICA
    from estructo.fundacoes import radier as ra
    from estructo.geometria import poligonos as pg
    from estructo.modelo import desnivel_do_nivel
    snap, resultados = portico[:2]
    if edificio.modelo_estrutural == "VI":
        resultados, combs, _mapa = tn.no_portico(edificio, snap, resultados, combs)              # MET.39d
    else:
        from estructo.vigas import processamento as vp
        from estructo.analitico import carga_concentrada_piso as ccp
        nas = ccp.nas_da_transicao(edificio, portico)
        proc = vp.resolver_grelha(projeto, edificio, pav.id, portico=portico)
        snap, resultados = proc.snapshot, proc.resultados
        if nas is not None:
            snap, da_forca = ccp.na_grelha(projeto, edificio, pav.id, snap, nas)
            resultados = {**resultados, **da_forca}
    ids = [v.no for v in snap.vinculos if any(o.motivo == MOTIVO_BASE_ELASTICA and o.elemento_id == laje.id for o in v.origem)]
    if not ids or not combs:
        raise ValueError("sem molas do solo no modelo")
    por_caso = {k: np.array([-float(r.deslocamentos[i][2]) for i in ids]) for k, r in resultados.items()}
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    contornos = ra.contornos_livres(laje)
    pilares = [p.id for p in edificio.pilares if (t := ra._primeiro_trecho(edificio, p)) is not None and t.base.pavimento_id == pav.id]
    achados, secoes = _pilares(edificio, pav.id, pilares)
    dentro = [i for i, p in enumerate(achados) if pg.ponto_no_poligono(p[2:], contornos[0]) != pg.FORA]
    z = float(pav.cota) - desnivel_do_nivel(pav, laje.nivel_auxiliar)
    cota, nos = z - float(laje.rebaixo) - float(laje.espessura), np.array([xy[i] for i in ids])
    recalques = _da_grelha(por_caso, combs)
    estacas, na_placa, no_cruzamento, faltas = _estacas_do_radier(projeto, edificio, pav, laje, z, snap, resultados, combs, furos, criterio)
    no_vinculo = {v.no: dict(v.molas).get("UZ", 0.0) for v in snap.vinculos}
    molas = np.array([no_vinculo[i] - no_cruzamento.get(i, 0.0) for i in ids])
    kv, fonte, motivo = ra._kv_do_radier(projeto, edificio, pav, laje), None, ""
    try:
        base = radier_vizinhas.retangulo_equivalente(laje.nome, nos, molas / kv, cota)
        solo = bases.solo(base, furos, criterio, kv=kv, tensao=1.0)      # a tensão admissível não entra na bacia
        fonte = radier_vizinhas.FonteDoRadier(base, solo, nos, molas / kv, {c: molas * w for c, w in recalques.items()}, estacas)
        faltas += solo.avisos
    except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
        motivo = str(erro) if furos else "sem sondagem lançada no edifício"
    return CampoRadier(laje.id, laje.nome, pav.id, cota,
                       tuple(tuple(tuple(map(float, q[:2])) for q in c) for c in contornos), nos, recalques,
                       tuple(achados[i] for i in dentro), tuple(secoes[i] for i in dentro), fonte,
                       radier_vizinhas.placa(snap, laje.id, ids, molas, na_placa), estacas, motivo, tuple(dict.fromkeys(faltas)))


def _estacas_do_radier(projeto, edificio, pav, laje, z: float, snap, resultados, combs, furos, criterio) -> tuple:
    """(as `EstacaDoRadier`; de cada uma, (nó, forças com 1 m de recalque na ponta); {nó: kN/m delas na mola vertical}; avisos)."""
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes import radier_estacas as res
    from estructo.fundacoes.estacas.detalhe import TIPO_DO_NOME
    from estructo.fundacoes.interacao import padrao
    from estructo.fundacoes.interacao.fonte import fonte_no_ponto
    if not laje.estacas:
        return (), (), {}, ()
    tipo, padrao_l = (valor_efetivo(k, projeto.criterios, edificio.norma, edificio=edificio.id, pavimento=pav.id, elemento=laje.id).valor
                      for k in ("estacas_tipo", "estacas_comprimento"))
    no_da = {i: v.no for v in snap.vinculos for i in res.ids_no_vinculo(v, laje.id)}
    estacas, na_placa, no_cruzamento, faltas = [], [], {}, []
    for e, dada in zip(res.do_radier(projeto, edificio, pav, laje, z, res.cargas_usadas(snap)), laje.estacas):
        n = snap.no(no_da[e.id])
        xyz = (n.x, n.y, n.z)
        k = e.rigidez(xyz)
        na_placa.append((n.id, -k[:, 2]))
        no_cruzamento[n.id] = no_cruzamento.get(n.id, 0.0) + k[2, 2]
        cargas = _da_grelha({c: np.array([e.na_cabeca(xyz, r.deslocamentos[n.id])[4]]) for c, r in resultados.items()}, combs)
        cabeca, fonte = z - float(laje.rebaixo) - float(laje.espessura) + dada.embutimento, None
        try:
            regra, furo = perfis.da_fundacao(dada, criterio)
            fonte, avisos = fonte_no_ponto(furos, (e.x, e.y), regra, cabeca, TIPO_DO_NOME[str(tipo)], e.diametro, dada.comprimento or float(padrao_l),
                                       par=padrao.parametros(e.diametro), sondagem=furo)
            faltas += [f"{e.nome}: {a}" for a in avisos]
        except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
            faltas.append(f"a carga da estaca {e.nome} entra na bacia como se fosse no solo debaixo do radier ({erro if furos else 'sem sondagem'})")
        comprimento = dada.comprimento or float(padrao_l) if fonte is None else fonte.comprimento
        estacas.append(radier_vizinhas.EstacaDoRadier(e.x, e.y, e.diametro, round(cabeca - comprimento, 6), {c: float(q[0]) for c, q in cargas.items()}, fonte))
    return tuple(estacas), tuple(na_placa), no_cruzamento, tuple(faltas)


def do_edificio(projeto, edificio, portico, combinacoes) -> Rasas:
    """`portico`: o `PorticoResolvido`; `combinacoes`: as que a bacia usa. A fundação que não fecha sai em `fora`, com o motivo."""
    from estructo.aco import tirantes_na_fundacao as tn
    from estructo.analitico import molas_blocos as mbl
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes import radier, recalques
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    saida = Rasas()
    erros = (ValueError, KeyError, ZeroDivisionError, IndexError)
    combs = list(combinacoes)
    if not combs:
        saida.fora = [(s.id, s.nome, "o edifício não tem combinações") for pav in edificio.pavimentos for s in getattr(pav, "sapatas", ()) or ()]
    furos = perfis.do_edificio(edificio)
    criterio = mbl.SONDAGENS[round(float(valor_efetivo("portico_molas_sondagens", projeto.criterios, edificio.norma, edificio=edificio.id).valor))]
    if combs and any(getattr(pav, "sapatas", ()) for pav in edificio.pavimentos):
        tipos = tipos_dos_casos(portico[0])
        acoes = tn.acoes(edificio, portico[0], portico[1], combs)
        for pav in edificio.pavimentos:
            notas = []
            alavancas = {c.nome: recalques._alavancas(edificio, pav, acoes[c.nome], notas) for c in combs} if getattr(pav, "sapatas", ()) else {}
            saida.avisos += dict.fromkeys(notas)
            for s in getattr(pav, "sapatas", ()) or ():
                try:
                    saida.apoios += _da_sapata(projeto, edificio, pav, s, combs, acoes, tipos, alavancas, furos, criterio)
                except erros as erro:
                    saida.fora.append((s.id, s.nome, str(erro)))
    for pav, laje in radier.lajes_radier(edificio):
        try:
            saida.radiers.append(_do_radier(projeto, edificio, pav, laje, portico, combs, furos, criterio))
        except erros as erro:
            saida.fora.append((laje.id, laje.nome, str(erro)))
    return saida


__all__ = ["RADIER", "SAPATA", "TUBULAO", "Apoio", "CampoRadier", "Rasas", "do_edificio", "tem"]
