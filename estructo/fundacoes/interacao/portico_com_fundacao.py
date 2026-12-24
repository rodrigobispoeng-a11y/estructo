"""SE.7c: o pórtico espacial com a fundação junto, para o visualizador de esforços: a estrutura, os blocos (corpos rígidos), as estacas com um nó
por metro e as molas do solo em cada nó. Sem Qt.

Não há outro cálculo: o pórtico já resolvido com a fundação condensada na base (ADR-0021) dá os deslocamentos do nó de cada bloco, e a
`discretizada.Subestrutura` os leva às estacas, caso a caso. É o mesmo resultado do pórtico resolvido com todas as barras e molas (o teste faz a
comparação). O peso do bloco, que não é carga do pórtico, entra só nas estacas, no caso do peso próprio (D-2797), como na janela da interação.
SE.6b2: o tubulão entra como uma estaca só, com o peso ao longo do fuste e a mola de giro na base.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_tubuloes as mtb
from estructo.analitico.solver import nucleo as nu
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo import tubuloes as mt

ESTACA = "estaca"                         # o tipo da barra
MODELOS = {mbl.MINIMO: "molas mínimas", mbl.MAXIMO: "molas máximas"}
POISSON = 0.2                             # NBR 6118, 8.2.9
_V_REF = (0.0, 1.0, 0.0)                  # x local para cima, y local = X e z local = Y
_LOCAIS = (2, 0, 1, 5, 3, 4)              # graus globais na ordem dos locais (ux, uy, uz, rx, ry, rz)


def tem_estacas(edificio) -> bool:
    return mc.tem_fundacao_profunda(edificio)


def elemento_da_estaca(bloco, i: int) -> str:
    return f"{bloco.id}:estaca:{i}"


def nomes(edificio) -> dict[str, str]:
    """{elemento: nome} dos blocos e das estacas do modelo."""
    saida = {}
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", ()) or ():
            saida[b.id] = b.nome
            saida |= {elemento_da_estaca(b, i): f"{b.nome} {e.id or f'E{i + 1}'}" for i, e in enumerate(b.estacas)}
        for t in getattr(pav, "tubuloes", ()) or ():
            saida |= {t.id: t.nome, elemento_da_estaca(t, 0): t.nome}
    return saida


def modelos(projeto, edificio) -> tuple[str, ...]:
    """Os de molas a mostrar: um só quando os fatores dos dois são iguais."""
    if not tem_estacas(edificio):
        return ()
    iguais = mbl.fatores(projeto, edificio, mbl.MINIMO) == mbl.fatores(projeto, edificio, mbl.MAXIMO)
    return (mbl.MINIMO,) if iguais else (mbl.MINIMO, mbl.MAXIMO)


def _origem(elemento: str, motivo: str) -> tuple:
    return (ct.OrigemAnalitica(elemento, 0, "barra", None, 1, 1, motivo),)


def _barra(ident: str, tipo: str, no_i: str, no_j: str, origem, v_ref=(0.0, 0.0, 1.0), secao="", material="", modificadores=()):
    livre = (False,) * 6
    return ct.BarraAnalitica(ident, tipo, no_i, no_j, v_ref, secao, material, "euler_bernoulli", livre, livre, None, None, None, None, modificadores,
                             "Compressão", origem)


class _Fuste:
    """Uma estaca no snapshot: nós, barras, molas, seção e a leitura dos resultados."""

    def __init__(self, bloco, i: int, estaca, no, z: float, d: float, w=None):
        """`d`: diâmetro (m); `w`: recalque (m) de cada nó com o peso próprio, no tubulão."""
        self.i, self.f, self.w = i, estaca.fuste, w
        self.origem = _origem(elemento_da_estaca(bloco, i), "estaca")
        self.chave = f"ES-{bloco.id}-{i}"
        self.zs = np.array([n.z for n in self.f.nos])
        self.nos = [replace(no, id=f"{self.chave}-N{k}", x=estaca.x, y=estaca.y, z=z - float(h), gl_ativos=(True,) * 6, origem=self.origem)
                    for k, h in enumerate(self.zs)]
        area = math.pi * d * d / 4.0
        self.e = self.f.ea / area
        inercia = self.f.ei / self.e
        self.g = self.e / (2.0 * (1.0 + POISSON))
        self.secao = ct.SecaoAnalitica(f"{self.chave}-S", "Circular", area, inercia, inercia, 0.0, 0.0, 2.0 * inercia, False, (("d", d),),
                                       "formula_fechada")
        self.material = f"{self.chave}-M"
        self._k = [nu.rigidez_local(nu.Elemento(0, 1, e=self.e, g=self.g, a=area, iy=inercia, iz=inercia, jt=2.0 * inercia,
                                                v_ref=_V_REF), float(h)) for h in np.diff(self.zs)]

    def barras(self, conjuntos) -> list:
        um = tuple((c, (1.0,) * 4) for c in conjuntos)
        return [_barra(f"{self.chave}-B{k}", ESTACA, abaixo.id, acima.id, self.origem, _V_REF, self.secao.id, self.material, um)
                for k, (acima, abaixo) in enumerate(zip(self.nos, self.nos[1:]))]

    def _molas(self) -> np.ndarray:
        return np.array([[n.kh, n.kh, n.kz, n.kr, n.kr, 0.0] for n in self.f.nos])

    def vinculos(self) -> list:
        return [ct.Vinculo(f"{n.id}-V", n.id, (False,) * 6, tuple((gl, float(v)) for gl, v in zip(ct.GLS, linha) if v > 0.0),
                           "kN/m e kN·m/rad", False, self.origem) for n, linha in zip(self.nos, self._molas()) if linha.any()]

    def resultado(self, d: np.ndarray) -> tuple[dict, dict, dict, dict]:
        """(deslocamentos, reações do solo, esforços e deslocamentos locais das barras) com os deslocamentos globais `d` (nós × 6)."""
        r = -self._molas() * d
        locais = [np.concatenate((d[k + 1, _LOCAIS], d[k, _LOCAIS])) for k in range(len(d) - 1)]
        ids = [f"{self.chave}-B{k}" for k in range(len(locais))]
        return ({n.id: tuple(v) for n, v in zip(self.nos, d.tolist())},
                {n.id: tuple(v) for n, v, m in zip(self.nos, r.tolist(), self._molas()) if m.any()},
                {b: tuple((k @ u).tolist()) for b, k, u in zip(ids, self._k, locais)}, {b: tuple(u.tolist()) for b, u in zip(ids, locais)})


def montar(projeto, edificio, portico, modelo: str = mbl.MINIMO) -> tuple:
    """(snapshot, {caso: resultado}, combinações, avisos) do pórtico com a fundação. `projeto` e `portico`: os da fundação discretizada
    (`modelo_conjunto.com_fundacao_discretizada`)."""
    from estructo.analitico import combinacoes as cm
    snap, resultados, combinacoes, avisos = portico[:4]
    outro, fundacoes = mbl.modelo_com_fatores(projeto, edificio, snap, modelo)
    if outro is not snap:
        resultados = cm.resolver_casos(outro)
    blocos = {b.id: b for pav in edificio.pavimentos for lista in ("blocos", "tubuloes") for b in getattr(pav, lista, ()) or ()}
    tubuloes = {t.id: t for _i, _pav, t in mbl.tubuloes_discretizados(edificio, outro)}
    conjuntos = [c.id for c in outro.conjuntos_rigidez]
    nos, barras, vinculos, partes, soltos = [], [], list(outro.vinculos), [], set()
    for ident, (i, fundacao) in fundacoes.items():
        b, s, v = blocos[ident], fundacao.subestrutura, outro.vinculos[i]
        base = outro.no(v.no)
        if ident in tubuloes:
            geo = mt.geometria(b)
            fustes = [_Fuste(b, 0, s.estacas[0], base, s.z, geo.fuste, mtb.recalque_do_peso(geo, s.estacas[0].fuste))]
        else:
            fustes = [_Fuste(b, n, e, base, s.z, float(b.estacas[n].diametro)) for n, e in enumerate(s.estacas)]
        for f in fustes:
            nos += f.nos
            barras += f.barras(conjuntos)
            barras.append(_barra(f"{f.chave}-R", "elo_rigido", base.id, f.nos[0].id, _origem(b.id, "bloco")))
            vinculos += f.vinculos()
        sobra = dict(v.molas).get("RZ", 0.0) - float(s.k[5, 5])       # o giro que não vem das estacas: o do critério, na estaca única
        so_giro = replace(v, molas=(("RZ", sobra),) if not v.restricoes[5] and sobra > 1e-6 * max(1.0, float(s.k[5, 5])) else (), acopladas=())
        if so_giro.molas or any(so_giro.restricoes):
            vinculos[i] = so_giro
        else:
            soltos.add(i)
        partes.append((v.no, i in soltos, s, fustes, 0.0 if ident in tubuloes else mc._deslocamentos_do_peso(fundacao, mbl.peso_do_bloco(b))))
    novo = ct.com_hash(replace(outro, nos=(*outro.nos, *nos), barras=(*outro.barras, *barras),
                               secoes=(*outro.secoes, *(f.secao for *_x, fs, _p in partes for f in fs)),
                               vinculos=tuple(v for n, v in enumerate(vinculos) if n not in soltos)))
    return novo, {caso: _estendido(novo.hash, caso, r.completo(), partes) for caso, r in resultados.items()}, combinacoes, avisos


def _estendido(hash_: str, caso: str, r, partes):
    desl, reac, esf, loc = (dict(getattr(r, c)) for c in ("deslocamentos", "reacoes", "esforcos", "locais"))
    eixos, modulos = dict(r.eixos), dict(r.modulos)
    do_fuste = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    for no, solto, s, fustes, peso in partes:
        u = np.array(desl[no], dtype=float)
        antes = reac.pop(no, None)
        if not solto and antes is not None:
            reac[no] = (0.0,) * 5 + (float(antes[5] + s.k[5] @ u),)
        if caso == mc.PESO_PROPRIO:
            u = u + peso
        for f, d in zip(fustes, s.deslocamentos_dos_nos(u)):
            if f.w is not None and caso == mc.PESO_PROPRIO:
                d[:, 2] -= f.w
            for juntos, novos in zip((desl, reac, esf, loc), f.resultado(d)):
                juntos.update(novos)
            eixos.update(dict.fromkeys((f"{f.chave}-B{k}" for k in range(len(d) - 1)), do_fuste))
            modulos[f.material] = (f.e, f.g)
    return replace(r, hash_snapshot=hash_, deslocamentos=desl, reacoes=reac, esforcos=esf, locais=loc, eixos=eixos, modulos=modulos)


def resolver(projeto, edificio, modelo: str = mbl.MINIMO, finalidade: str = "visualizador") -> tuple:
    """`montar` com o pórtico do edifício na fundação discretizada (o guardado do mesmo modelo ou um novo). ValueError sem bloco nem tubulão discretizado."""
    from estructo.execucao_global import portico_para_consulta
    projeto = mc.com_fundacao_discretizada(projeto, edificio)
    portico = portico_para_consulta(projeto, edificio, finalidade)
    if not (mbl.apoios_discretizados(edificio, portico[0]) or mbl.tubuloes_discretizados(edificio, portico[0])):
        faltas = [d.mensagem for d in portico[0].diagnosticos if d.codigo == mbl.CODIGO]
        raise ValueError("Nenhum bloco ou tubulão com a fundação discretizada" + (f": {faltas[0]}" if faltas else ": informe a sondagem do solo."))
    return montar(projeto, edificio, portico, modelo)
