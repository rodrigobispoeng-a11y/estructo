"""SE.6c: o detalhe da armadura do fuste dos tubulões, para a prancha de fundações. Sem Qt.

Tubulões de mesmo fuste, base, nível do topo e armação num detalhe só, com os nomes no título e a quantidade; comprimentos diferentes, o nível do fundo «VAR.». O
desenho é o das estacas (`fundacalc.dxf_armadura`), com a base alargada, sem arranque: o pilar nasce no fuste e a gaiola começa no cobrimento do topo.
A base sai sem armadura, porque tem β ≥ 60° (NBR 6122:2022, 8.2.3.6.1).

A armadura é a dos esforços da interação solo-estrutura (`interacao.modelo_conjunto`), quando a fundação está agregada ao pórtico. Senão, a da
compressão centrada com a carga admissível da base, com aviso: sem os momentos do pilar (D-2845).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from estructo.desenho.montagem import chave_natural
from estructo.fundacoes import tubuloes as tb
from estructo.fundacoes.estacas import detalhe as de
from estructo.fundacoes.estacas.fundacalc import armadura as ar

ESCALA = 50                              # o fuste de 90 cm fica no papel do tamanho da estaca de 45 cm em 1:25
MARCA = "tubulao"                       # `aplicacao["tipo"]`
NOMES_POR_EXTENSO = 4                    # no título; com mais, em faixas: «T1 A T6»


@dataclass
class _Armacao:
    """Os tubulões de um detalhe. `ra` None: nenhum arranjo de barras atende."""
    res: object                          # do mais comprido
    ra: object
    par: object
    membros: list                        # tubulões do modelo
    comprimentos: set[float]


def _valor(chave: str, projeto, edificio, elemento: str):
    from estructo import criterios as cr
    return cr.valor_efetivo(chave, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id, elemento=elemento).valor


def nomes_no_titulo(nomes) -> str:
    """«T1=T3» ou, com mais de `NOMES_POR_EXTENSO`, «T1 A T6, T9»."""
    nomes = sorted(nomes, key=chave_natural)
    if len(nomes) <= NOMES_POR_EXTENSO:
        return "=".join(nomes)
    faixas: list[list[str]] = []
    anterior = None
    for nome in nomes:
        m = re.fullmatch(r"(.*?)(\d+)", nome)
        atual = (m[1], int(m[2])) if m else None
        if atual and anterior and atual == (anterior[0], anterior[1] + 1):
            faixas[-1].append(nome)
        else:
            faixas.append([nome])
        anterior = atual
    return ", ".join(f[0] if len(f) == 1 else f"{f[0]} A {f[-1]}" if len(f) > 2 else ", ".join(f) for f in faixas)


def carga_admissivel(projeto, edificio, pavimento, tubulao) -> float | None:
    """kN: a tensão admissível do solo na área da base; None sem tensão informada nem sondagem que a dê."""
    from estructo.analitico import molas_tubuloes as mtb
    from estructo.modelo import tubuloes as mt
    tensao = tubulao.tensao_admissivel
    if tensao is None:
        try:
            tensao = mtb.dados_do_tubulao(projeto, edificio, pavimento, tubulao).solo.tensao
        except ValueError:
            return None
    return float(tensao) * mt.geometria(tubulao).area


def _pela_carga(projeto, edificio, pavimento, tubulao, bitolas):
    """(res, ra, par, qual carga) da compressão centrada. ValueError sem arranjo que atenda ou com concreto abaixo de C25."""
    from estructo.modelo import tubuloes as mt
    par, fck = tb.parametros_do_fuste(), float(tubulao.fck if tubulao.fck is not None else edificio.fck_fundacoes)
    carga = carga_admissivel(projeto, edificio, pavimento, tubulao)
    t = mt.geometria(tubulao)
    if carga is None:
        carga, qual = tb.fuste_para_armar(t, par, 0.0, fck=fck).padm_final, "a carga admissível do concreto do fuste (falta a tensão admissível do solo)"
    else:
        qual = "a carga admissível da base"
    res = tb.fuste_para_armar(t, par, carga, fck=fck)
    barras = round(float(_valor("estacas_armadura_barras_min", projeto, edificio, tubulao.id)))
    base = ar.Armadura(barras_min=barras, n_barras=max(barras, 6), **({"cobrimento_cm": 100.0 * tubulao.cobrimento} if tubulao.cobrimento else {}))
    cargas = ar.Cargas(fz=carga)
    a = ar.armadura_minima(res, base, par, cargas, bitolas=bitolas)
    if a is None:
        raise ValueError(f"nenhum arranjo de barras atende com {qual}")
    return res, ar.verificar(res, a, par, cargas), par, qual


def documentos(projeto, edificio, conjunto=None, escala: int = ESCALA) -> tuple[list, list[str]]:
    """(documentos, avisos): um por armação e pavimento. `conjunto`: o `ModeloConjunto` com a fundação agregada ao pórtico."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.desenho import ferros
    from estructo.modelo import tubuloes as mt
    bitolas = ferros.filtrar(ar.BITOLAS_LONGITUDINAIS, ferros.bitolas_disponiveis(projeto, edificio.norma))
    dentro = {e.id: e for e in conjunto.tubuloes} if conjunto is not None else {}
    docs, avisos, pela_carga = [], [], {}
    for pav in edificio.pavimentos:
        grupos: dict[tuple, _Armacao] = {}
        for t in sorted(getattr(pav, "tubuloes", None) or [], key=lambda t: chave_natural(t.nome)):
            try:
                if t.id in dentro:
                    if dentro[t.id].sem_armadura:
                        raise ValueError(dentro[t.id].sem_armadura)
                    res, par = conjunto.estaca_calculada(t.id)
                    a = conjunto.armadura(t.id, 0)
                    if a.adotada is None:
                        raise ValueError("nenhum arranjo de barras atende aos esforços da interação solo-estrutura")
                    ra = a.resultado
                else:
                    res, ra, par, qual = _pela_carga(projeto, edificio, pav, t, bitolas)
                    pela_carga.setdefault(qual, []).append(t.nome)
            except (ValueError, KeyError, ZeroDivisionError) as erro:
                avisos.append(f"{t.nome}: impossível dimensionar o fuste: {erro}")
                docs.append(imp.de_tubulao(t, str(erro), pav.id))
                continue
            g = res.tubulao
            medidas = tuple(round(v, 4) for v in (g.fuste, g.base, g.altura_base, g.rodape))
            chave = (*medidas, round(mt.cota_do_topo(t, pav.cota), 3), res.estaca.fck, tuple(de.pecas(res, ra, 1)))
            grupo = grupos.setdefault(chave, _Armacao(res, ra, par, [], set()))
            if g.comprimento > grupo.res.tubulao.comprimento:
                grupo.res, grupo.ra, grupo.par = res, ra, par
            grupo.membros.append(t)
            grupo.comprimentos.add(round(g.comprimento, 3))
        docs += [_documento(g, pav, escala) for g in grupos.values()]
    motivo = "fora da interação solo-estrutura" if conjunto is not None else "agregue a fundação ao pórtico para usá-los"
    avisos += [f"{nomes_no_titulo(nomes).replace(' A ', ' a ')}: fuste armado com {qual}, sem os momentos do pilar; {motivo}" for qual, nomes in pela_carga.items()]
    return docs, avisos


def _documento(g: _Armacao, pavimento, escala: int):
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.fundacoes.estacas.broca import ORDEM_NA_FOLHA, texto_cm
    from estructo.modelo import tubuloes as mt
    nomes, t = [m.nome for m in g.membros], g.res.tubulao
    doc = de.documento_de_resultado(g.res, g.ra, g.par, len(nomes), "=".join(nomes), escala, cota_topo=mt.cota_do_topo(g.membros[0], pavimento.cota), titulos=False,
                                    ponta="VAR." if len(g.comprimentos) > 1 else None)
    k = escala / 1000.0
    caixa, f = fl.caixa_ocupada(doc), sd._Folha(escala)
    base = f" BASE ø{texto_cm(t.base)}" if t.alargado else ""
    cd._titulo(f, caixa[0], caixa[3] + cd.ACIMA_TITULO_MM * k, f"{nomes_no_titulo(nomes)} TUBULÃO ø{texto_cm(t.fuste)}{base}", f"{len(nomes)}X",
               f"(ESCALA 1:{escala})")
    numeros = {n.numero for n in doc.niveis}
    doc.niveis += [dd.NivelDesenho(n, nome) for n, nome in sd.NIVEIS if n in (sd.N_TITULO, sd.N_COTA) and n not in numeros]
    doc.objetos = [*doc.objetos, *f.objetos]
    doc.aplicacao = {**doc.aplicacao, "tipo": MARCA, "elementos": [m.id for m in g.membros], ORDEM_NA_FOLHA: 100}
    doc.pavimento_id = pavimento.id
    return doc
