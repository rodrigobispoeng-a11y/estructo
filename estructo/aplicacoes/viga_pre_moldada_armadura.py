"""Armadura da viga pré-moldada por peça (PRE.16c, D-2821): cálculo do modelo. Sem Qt.

Cada peça é um vão entre dois apoios. A viga com alguma peça que este cálculo não cobre fica inteira no detalhe por viga, com o
aviso. O cálculo é o de `vigas.peca_unica`; a prancha, a de `viga_pre_moldada_desenho`.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.geometria import secoes_pecas as sp
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.normas import pre_moldados_9062 as nb
from estructo.vigas import els
from estructo.vigas import peca_unica as pv
from estructo.vigas.armacao import perna_minima
from estructo.vigas.esforcos import ELS_FREQ, ELU


@dataclass
class PecaArmada:
    peca: object
    armada: pv.VigaArmada


def armar_vigas(projeto, edificio, processadas: dict) -> tuple[list[PecaArmada], list[str], dict[str, str]]:
    """(peças armadas na ordem do modelo, avisos, {id da viga que saiu do detalhe por viga: motivo da recusa, "" na armada}).
    `processadas`: {id da viga: (processamento do
    pavimento, viga processada)}."""
    criterios = getattr(projeto, "criterios", ()) or ()
    por_viga: dict[str, list] = {}
    for p in pc.pecas(edificio, criterios):
        if p.elemento == pc.VIGA:
            por_viga.setdefault(p.elemento_id, []).append(p)
    vigas = {v.id: v for pav in edificio.pavimentos for v in pav.vigas}
    armadas, avisos, tratadas, continuas = [], [], {}, []
    for viga_id, pecas in por_viga.items():
        viga = vigas[viga_id]
        proc, vp = processadas.get(viga_id, (None, None))
        if getattr(viga, "armadura_tqs", None) or vp is None:
            continue
        try:
            da_viga = [_armar(projeto, edificio, viga, p, proc, vp, criterios) for p in pecas]
        except pv.PecaNaoAtende as erro:
            tratadas[viga_id] = str(erro)
            continue
        except (ValueError, KeyError) as erro:
            avisos.append(f"{pecas[0].nome.partition('-')[0]}: sem a armadura por peça ({erro}); sai o detalhe por viga")
            continue
        tratadas[viga_id] = ""
        armadas += da_viga
        avisos += [f"{x.peca.nome}: {a}" for x in da_viga for a in x.armada.avisos]
        continuas += [x.peca.nome for x in da_viga if _momento_na_ligacao(x.peca, vp.esforco) > 0.05 * x.armada.msd]
    if continuas:
        avisos.append("armadas como biapoiadas, mas o pórtico tem momento nas ligações delas (articule as vigas nos pilares, para os "
                      f"pilares e a estabilidade não contarem com essa ligação): {', '.join(continuas)}")
    return armadas, avisos, tratadas


def _armar(projeto, edificio, viga, peca, proc, vp, criterios) -> PecaArmada:
    from estructo.vigas import processamento as pr
    if getattr(vp, "protensao", None) is not None:
        raise pv.PecaNaoCoberta("viga protendida")
    if vp.esforco is None or not vp.esforco.do_tipo(ELU):
        raise pv.PecaNaoCoberta("sem esforços: processe o edifício")
    for tem, motivo in ((viga.excecoes, "repetição com medidas próprias"), (peca.com_capa, "peça com capa: o peso dela ainda não "
                        "entra nos esforços"), (peca.dobras, "peça que não é reta"), (peca.furos, "peça com furos"),
                        (peca.no_eixo is None, "peça que passa sobre o apoio ou tem ponta livre"),
                        (getattr(vp.entrada, "inclinacao", 0.0), "viga inclinada")):
        if tem:
            raise pv.PecaNaoCoberta(motivo)
    armada = pv.armar(dados_da_peca(projeto, edificio, viga, peca, vp.esforco,
                                    pr.esforco_de_servico(proc, viga.id, vp, 1), criterios))
    livre = min(d[1] if d else armada.dados.secao.h for d in peca.dentes) - 2 * armada.dados.cobrimento
    if perna_minima(armada.cima.phi) > livre * 100.0:
        raise pv.PecaNaoAtende("a dobra das barras de cima não cabe na altura da ponta")
    return PecaArmada(peca, armada)


def _momento_na_ligacao(peca, esforco) -> float:
    _x0, sa, sb = peca.no_eixo
    return max(abs(d.valor("m", x, lado)) for d in esforco.do_tipo(ELU) for x, lado in ((sa, "dir"), (sb, "esq")))


def corpo(peca):
    """O trecho corrente da peça; as pontas só podem ter o dente ou a alma engrossada."""
    fim = peca.comprimento
    c0, c1 = (d[0] if d else 0.0 for d in peca.dentes)
    sem_dente = [t for t in peca.trechos if t.s0 >= c0 - pc.TOL and t.s1 <= fim - c1 + pc.TOL]
    maior = max(sem_dente, key=lambda t: t.s1 - t.s0)
    for t in sem_dente:
        na_ponta = t.s0 <= c0 + pc.TOL or t.s1 >= fim - c1 - pc.TOL
        if t is not maior and not (na_ponta and t.secao == maior.secao == sp.I and t.area >= maior.area
                                   and abs(t.h - maior.h) < pc.TOL):
            raise pv.PecaNaoCoberta("a seção muda ao longo da peça")
    return maior


def dados_da_peca(projeto, edificio, viga, peca, esforco, servico, criterios=()) -> pv.DadosViga:
    from estructo.vigas import processamento as pr
    x0, sa, sb = peca.no_eixo
    meio = corpo(peca)
    secao = pv.secao_da_peca(meio.poligono, meio.secao)
    larguras, engrossadas = [], []
    for k, dente in enumerate(peca.dentes):
        trechos = peca.trechos if k == 0 else peca.trechos[::-1]
        na_ponta = pv.secao_da_peca(trechos[0].poligono, meio.secao).bw
        # a alma engrossada só vale para a suspensão se passar do dente mais um quarto da altura
        junto = trechos[1] if dente else trechos[0]
        engrossada = junto is not meio and junto.s1 - junto.s0 >= meio.h / 4.0
        larguras.append((na_ponta, pv.secao_da_peca(junto.poligono, meio.secao).bw if engrossada else secao.bw))
        mais_longe = junto if engrossada else trechos[0]
        engrossadas.append((mais_longe.s1 if k == 0 else peca.comprimento - mais_longe.s0) if na_ponta > secao.bw + 1e-6 else 0.0)
    concreto = edificio.pre_moldado.viga

    def c(chave):
        return pc._criterio("pre_moldados_" + chave, edificio, criterios)
    torcao = max((abs(d.valor("t", x, lado)) for d in esforco.do_tipo(ELU) for x in d.x if sa <= x <= sb
                  for lado in ("esq", "dir")), default=0.0)
    caa = edificio.caa_projeto if edificio.caa_projeto in els.CAA else "II"
    return pv.DadosViga(
        secao, peca.comprimento, peca.dentes, tuple(larguras), tuple(engrossadas), pv.biapoiados(esforco.do_tipo(ELU), x0, sa, sb),
        pv.biapoiados(servico.do_tipo(ELS_FREQ), x0, sa, sb), sb - sa, peca.peso / peca.comprimento,
        c("alca_viga") * peca.comprimento, concreto.fck, pm.fck_da_fase(edificio, "viga", pm.SAQUE, criterios),
        pm.cobrimento_da_peca(edificio, "viga") / 1000.0, c("dinamico"), c("gama_f"), nb.gama_n(concreto.fabricacao),
        c("hd_apoio"), c("estribo_dente"), els.CAA[caa], brita=pr.parametros_armacao(projeto, edificio, viga).brita,
        torcao=torcao)


def assinatura(p: PecaArmada) -> tuple:
    """O que precisa coincidir para duas peças saírem no mesmo desenho."""
    a, c = p.armada, p.armada.dados

    def laco(x):
        return None if x is None else (x.camadas, x.phi, x.perna_cm, x.largura_cm)

    def verticais(x):
        return None if x is None else (x.quantidade, x.phi, round(x.s0, 3), round(x.s1, 3))
    return (p.peca.forma, c.fck, c.fck_saque, c.cobrimento, a.baixo.n, a.baixo.phi, a.cima.n, a.cima.phi, a.estribo_mm,
            tuple((f.quantidade, f.espacamento_cm, round(f.largura, 3)) for f in a.faixas),
            tuple((m.onde, m.phi, m.espacamento_cm) for m in a.mesas),
            tuple((laco(x.tirante), laco(x.costura), laco(x.adicionais), verticais(x.suspensao), verticais(x.estribos))
                  for x in a.pontas))
