"""Armadura da viga pré-moldada por peça (PRE.16c, D-2821): cálculo do modelo. Sem Qt.

Cada peça é um vão entre dois apoios. A viga com alguma peça que este cálculo não cobre fica inteira no detalhe por viga, com o
aviso. O cálculo é o de `vigas.peca_unica`; a prancha, a de `viga_pre_moldada_desenho`. A viga com capa e engaste na ligação leva também a
armadura negativa da capa (`viga_capa_armadura`, PRE.11b), que é da obra e sai em desenho próprio.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo.aplicacoes import alca_da_peca as al
from estructo.aplicacoes import viga_capa_armadura as vc
from estructo.geometria import secoes_pecas as sp
from estructo.geometria import vista_3d_peca as v3
from estructo.geometria.secao_composta import faixas_da_capa
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.vigas import els
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_flecha as pf
from estructo.vigas import peca_unica as pv
from estructo.vigas.armacao import perna_minima
from estructo.vigas.esforcos import ELS_FREQ, ELU


@dataclass
class PecaArmada:
    peca: object
    armada: pv.VigaArmada
    capa: vc.CapaArmada | None = None    # PRE.11b: a mesma em todas as peças da viga


MOMENTO_NA_LIGACAO = 0.05           # do maior positivo da peça biapoiada: acima disso, a ligação leva momento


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
    armadas, avisos, tratadas, continuas, feitas = [], [], {}, [], []
    for viga_id, pecas in por_viga.items():
        viga = vigas[viga_id]
        proc, vp = processadas.get(viga_id, (None, None))
        if getattr(viga, "armadura_tqs", None) or vp is None:
            continue
        try:
            da_viga = _da_viga(projeto, edificio, viga, pecas, proc, vp, criterios)
        except pv.PecaNaoAtende as erro:
            tratadas[viga_id] = str(erro)
            continue
        except (ValueError, KeyError) as erro:
            avisos.append(f"{pecas[0].nome.partition('-')[0]}: sem a armadura por peça ({erro}); sai o detalhe por viga")
            continue
        tratadas[viga_id] = ""
        feitas.append((pecas, vp, len(da_viga)))
        armadas += da_viga
        if da_viga[0].capa is None:
            continuas += [x.peca.nome for x in da_viga if _momento_na_ligacao(x.peca, vp.esforco) > MOMENTO_NA_LIGACAO * x.armada.msd]
    from estructo.aplicacoes import viga_pre_moldada_grupos as vg
    armadas = vg.igualar(edificio, armadas, criterios)                  # PRE.15a
    inicio = 0
    for pecas, vp, quantas in feitas:
        da_viga = armadas[inicio:inicio + quantas]
        inicio += quantas
        _guardar_flechas(vp, da_viga)
        avisos += [f"{x.peca.nome}: {a}" for x in da_viga for a in x.armada.avisos]
        if da_viga[0].capa is not None:
            avisos += [f"{pecas[0].nome.partition('-')[0]}, capa: {a}" for a in da_viga[0].capa.avisos]
    if continuas:
        avisos.append("armadas como biapoiadas, mas o pórtico tem momento nas ligações delas (articule as vigas nos pilares, para os "
                      f"pilares e a estabilidade não contarem com essa ligação): {', '.join(continuas)}")
    return armadas, avisos, tratadas


def bainhas_da_capa(projeto, edificio, processadas: dict) -> list:
    """As `BainhaDaCapa` de todas as vigas com armadura negativa na capa, para a fôrma dos pilares; a viga que não arma não tem."""
    from estructo.modelo.pre_moldado import e_pre_moldado
    criterios = getattr(projeto, "criterios", ()) or ()
    if not e_pre_moldado(edificio):
        return []
    por_viga: dict[str, list] = {}
    for p in pc.pecas(edificio, criterios):
        if p.elemento == pc.VIGA and p.com_capa and p.elemento_id in processadas:
            por_viga.setdefault(p.elemento_id, []).append(p)
    vigas, saida = {v.id: v for pav in edificio.pavimentos for v in pav.vigas}, []
    chave = hash(repr((edificio, criterios))) if por_viga else 0
    for viga_id, pecas in por_viga.items():
        proc, vp = processadas[viga_id]
        if getattr(vigas[viga_id], "armadura_tqs", None):
            continue
        # a prancha do pilar e a fôrma pedem as mesmas: a conta fica na viga processada enquanto o modelo é o mesmo
        if vp.bainhas_da_capa is None or vp.bainhas_da_capa[0] != chave:
            try:
                capa = _da_viga(projeto, edificio, vigas[viga_id], pecas, proc, vp, criterios)[0].capa
            except (ValueError, KeyError):                  # o detalhe da viga dá o motivo
                capa = None
            vp.bainhas_da_capa = (chave, tuple(capa.bainhas) if capa is not None else ())
        saida += vp.bainhas_da_capa[1]
    return saida


def _da_viga(projeto, edificio, viga, pecas, proc, vp, criterios) -> list[PecaArmada]:
    for p in pecas:
        _conferir_cobertura(viga, p, vp)
    if not any(_engastada(p, vp.esforco) for p in pecas):
        return [_armar(projeto, edificio, viga, p, proc, vp, criterios) for p in pecas]
    # PRE.11b (D-2928): o estribo da peça, que sobe até a capa, recua as barras dela; se ele engrossa, a conta é refeita
    phi_t = pv.BITOLAS_ESTRIBO[0]
    while True:
        capa = vc.armar(projeto, edificio, viga, pecas, vp, phi_t)
        armadas = [_armar(projeto, edificio, viga, p, proc, vp, criterios, capa) for p in pecas]
        maior = max(x.armada.recuo_mm for x in armadas)
        if maior <= phi_t + 1e-9:
            return armadas
        phi_t = maior


def _conferir_cobertura(viga, peca, vp) -> None:
    if getattr(vp, "protensao", None) is not None:
        raise pv.PecaNaoCoberta("viga protendida")
    if vp.esforco is None or not vp.esforco.do_tipo(ELU):
        raise pv.PecaNaoCoberta("sem esforços: processe o edifício")
    for tem, motivo in ((viga.excecoes, "repetição com medidas próprias"), (peca.dobras, "peça que não é reta"), (peca.furos, "peça com furos"),
                        (peca.no_eixo is None, "peça que passa sobre o apoio ou tem ponta livre"),
                        (getattr(vp.entrada, "inclinacao", 0.0), "viga inclinada")):
        if tem:
            raise pv.PecaNaoCoberta(motivo)


def _engastada(peca, esforco) -> bool:
    """A peça com capa em que a ligação leva momento do pórtico."""
    if not peca.com_capa:
        return False
    maior = max((max(m) for _x, m, _v in pv.biapoiados(esforco.do_tipo(ELU), *peca.no_eixo)), default=0.0)
    return _momento_na_ligacao(peca, esforco) > MOMENTO_NA_LIGACAO * maior


def _armar(projeto, edificio, viga, peca, proc, vp, criterios, capa=None) -> PecaArmada:
    from estructo.vigas import processamento as pr
    dados = dados_da_peca(projeto, edificio, viga, peca, vp.esforco, pr.esforco_de_servico(proc, viga.id, vp, 1, projeto, edificio), criterios,
                          pr.esforco_do_peso_proprio(proc, viga.id, vp, 1), capa)
    dados = replace(dados, flecha=_da_flecha(projeto, edificio, viga, peca, proc, vp, dados, criterios))
    if peca.com_capa and not dados.montagem:
        raise pv.PecaNaoCoberta("sem o caso do peso próprio, a peça sozinha na montagem não se verifica")
    armada = pv.armar(dados)
    conferir_dobra(peca, armada)
    return com_as_alcas(edificio, peca, armada, criterios, capa)


def conferir_dobra(peca, armada: pv.VigaArmada) -> None:
    livre = min(d[1] if d else armada.dados.secao.h for d in peca.dentes) - 2 * armada.dados.cobrimento
    if perna_minima(armada.cima.phi) > livre * 100.0:
        raise pv.PecaNaoAtende("a dobra das barras de cima não cabe na altura da ponta")


def com_as_alcas(edificio, peca, armada: pv.VigaArmada, criterios, capa=None) -> PecaArmada:
    """PRE.23g: a peça armada com a alça de içamento que cabe entre as barras dela."""
    alca, sem_alca = al.da_viga(peca, armada, pc._criterio("pre_moldados_angulo_do_cabo", edificio, criterios))
    armada.icamento = replace(armada.icamento, dispositivo=alca, sem_dispositivo=sem_alca)
    armada.avisos += al.aviso(sem_alca)
    return PecaArmada(peca, armada, capa)


def _guardar_flechas(vp, da_viga) -> None:
    """PRE.11c: as flechas por fase e o içamento vão para a memória da viga, e a final toma o lugar da flecha da grelha nos vãos dela, para a Central e os
    relatórios: a da grelha conta a capa desde o peso próprio."""
    vp.flechas_da_peca = tuple((x.peca.nome, x.armada.flecha) for x in da_viga if x.armada.flecha is not None)
    vp.icamentos_da_peca = tuple((x.peca.nome, x.armada.icamento) for x in da_viga)       # PRE.11d
    trocadas = []
    for f in vp.flechas or ():
        for x in da_viga:
            _x0, sa, sb = x.peca.no_eixo
            r = x.armada.flecha
            if r is not None and not f.balanco and sa - pc.TOL <= (f.s_ini + f.s_fim) / 2.0 <= sb + pc.TOL:
                imediata, final = r.montagem + r.permanentes + r.variaveis, r.fases[-1]
                f = replace(f, vao=r.vao, ai_absoluta=imediata, ai_relativa=imediata, s_max=(sa + sb) / 2.0, t0=None, xi_t0=0.0, rho_c=0.0,
                            alpha_f=final.flecha / imediata - 1.0, lim_den=final.den, lim=final.limite, avisos=())
                break
        trocadas.append(f)
    vp.flechas = tuple(trocadas)


def _da_flecha(projeto, edificio, viga, peca, proc, vp, dados, criterios) -> pf.DadosFlecha | None:
    """PRE.11c (D-2929): a montagem na peça biapoiada; o resto como no uso final, biapoiado ou com os momentos da ligação."""
    from estructo.analitico import secao_peca
    from estructo.lajes import flecha_diferida as fd
    from estructo.lajes.hiperestatico import fator_modulo_servico
    from estructo.modelo.ligacoes_pre_moldadas import solidarizada
    from estructo.vigas import processamento as pr
    depois = pr.esforcos_da_flecha_da_peca(proc, projeto, edificio, viga.id, vp, 1)
    if not dados.montagem or not depois:
        return None
    k, dif = fator_modulo_servico(projeto, edificio), fd.diferida_pelos_criterios(projeto, edificio)
    ler = pv.biapoiados if dados.negativas is None else pv.do_portico

    def diagrama(esforco):
        return ler(esforco.do_tipo(ELU), *peca.no_eixo)[0]
    (xs, ms, vs), n = dados.montagem[0], None
    if dados.capa is not None and solidarizada(viga):
        pav = next(p for p in edificio.pavimentos if any(x.id == viga.id for x in p.vigas))
        n = secao_peca.razao_dos_modulos(edificio, pav, viga, criterios)
    if dif.metodo == fd.ALFA_TQS:
        alfas = dif.alfa_peso_proprio, dif.alfa_permanentes, 0.0
    else:                                                   # sem a taxa comprimida, a favor da segurança
        alfas = (fd.alfa_f(0.0, dif.t0_meses),) * 3
    return pf.DadosFlecha((xs, [k * m for m in ms], [k * v for v in vs]), tuple((diagrama(p), diagrama(t)) for p, t in depois), n, *alfas, fator=k,
                          etapas=_flechas_das_etapas(edificio, peca, vp, criterios, k))


def _flechas_das_etapas(edificio, peca, vp, criterios, k: float) -> tuple:
    """PRE.10b (D-3616): os diagramas de ELU de cada etapa de montagem ÷ o γf dela, que é o mesmo em todas as ações, biapoiados e vezes `k`."""
    from estructo.aplicacoes.etapas_no_calculo import CRITERIO_GAMA
    das_etapas = [d for d in vp.esforco.do_tipo(ELU) if d.etapa]
    f = k / pc._criterio(CRITERIO_GAMA, edificio, criterios)
    return tuple((d.etapa, d.sem_a_capa, (xs, [f * m for m in ms], [f * v for v in vs]))
                 for d, (xs, ms, vs) in zip(das_etapas, pv.biapoiados(das_etapas, *peca.no_eixo)))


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


def dados_da_peca(projeto, edificio, viga, peca, esforco, servico, criterios=(), montagem=None, negativa=None) -> pv.DadosViga:
    """Com a armadura negativa da capa (`negativa`), a peça trabalha no uso final com os momentos do pórtico; sem ela, biapoiada."""
    from estructo.vigas import processamento as pr
    x0, sa, sb = peca.no_eixo
    diagramas = pv.biapoiados if negativa is None else pv.do_portico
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
    alca, origem = pc.alca_da_viga(edificio, peca, criterios)

    def c(chave):
        return pc._criterio("pre_moldados_" + chave, edificio, criterios)
    torcao = max((abs(d.valor("t", x, lado)) for d in esforco.do_tipo(ELU) for x in d.x if sa <= x <= sb
                  for lado in ("esq", "dir")), default=0.0)
    caa = edificio.caa_projeto if edificio.caa_projeto in els.CAA else "II"
    na_montagem = pv.biapoiados(montagem.do_tipo(ELU), x0, sa, sb) if montagem is not None else []
    if na_montagem:                      # PRE.10: a peça sem a capa solidarizada, com as cargas de cada etapa, que já vêm com o γf delas
        gama = c("gama_f_montagem")
        na_montagem = [*na_montagem, *((xs, [m / gama for m in ms], [v / gama for v in vs])
                                       for xs, ms, vs in pv.biapoiados([d for d in esforco.do_tipo(ELU) if d.sem_a_capa], x0, sa, sb))]
    return pv.DadosViga(
        secao, peca.comprimento, peca.dentes, tuple(larguras), tuple(engrossadas), diagramas(esforco.do_tipo(ELU), x0, sa, sb),
        diagramas(servico.do_tipo(ELS_FREQ), x0, sa, sb), sb - sa, peca.peso / peca.comprimento,
        alca, concreto.fck, pm.fck_da_fase(edificio, "viga", pm.SAQUE, criterios),
        pm.cobrimento_da_peca(edificio, "viga") / 1000.0, c("dinamico"), c("gama_f"), c("ponta_gama_n"),
        c("hd_apoio"), c("estribo_dente"), els.CAA[caa], brita=pr.parametros_armacao(projeto, edificio, viga).brita,
        torcao=torcao, pontas_pela_norma=bool(c("ponta_pela_norma")),
        fck_levantamento=pm.fck_da_fase(edificio, "viga", pm.LEVANTAMENTO, criterios),
        montagem=na_montagem,
        gama_montagem=c("gama_f_montagem"), capa=_capa(edificio, viga, meio),
        negativas=negativa.na_peca(peca) if negativa is not None else None,
        fora_do_centro=v3.fora_do_centro(peca, alca), origem_da_alca=origem)


def _capa(edificio, viga, trecho) -> pe.Capa | None:
    """A capa sobre o corpo da peça, nas coordenadas da seção dela, com o concreto do pavimento."""
    faixas = faixas_da_capa(viga, trecho.poligono)
    if not faixas:
        return None
    u, v = (min(p[k] for p in trecho.poligono) for k in (0, 1))
    pav = next(p for p in edificio.pavimentos if any(x.id == viga.id for x in p.vigas))
    return pe.Capa(tuple((a - u, b - u, c - v, d - v) for a, b, c, d in faixas), float(edificio.fck_do_pavimento(pav)))


def assinatura(p: PecaArmada) -> tuple:
    """O que precisa coincidir para duas peças saírem no mesmo desenho."""
    a, c = p.armada, p.armada.dados
    forma, contraria = pc.de_fabrica(p.peca)              # PRE.15d: a peça girada 180° lida da outra ponta
    lida = (lambda xs: tuple(reversed(xs))) if contraria else tuple

    i = a.icamento
    da_alca = i and (i.dispositivo and i.dispositivo.medidas, i.sem_dispositivo, i.dispensa)

    def laco(x):
        return None if x is None else (x.camadas, x.phi, x.perna_cm, x.largura_cm)

    def verticais(x):
        return None if x is None else (x.quantidade, x.phi, round(x.s0, 3), round(x.s1, 3))
    return (forma, _capa_lida(c, contraria), c.fck, c.fck_saque, c.fck_levantamento, c.cobrimento, da_alca, a.baixo.n, a.baixo.phi, a.cima.n, a.cima.phi, a.estribo_mm,
            tuple((f.quantidade, f.espacamento_cm, round(f.largura, 3)) for f in lida(a.faixas)),
            tuple((m.onde, m.phi, m.espacamento_cm) for m in a.mesas),
            tuple((laco(x.tirante), laco(x.costura), laco(x.adicionais), verticais(x.suspensao), verticais(x.estribos))
                  for x in lida(a.pontas)))


def _capa_lida(c, contraria: bool) -> tuple | None:
    """As faixas da capa na seção, com os lados trocados na peça lida da outra ponta."""
    if c.capa is None:
        return None
    larga = max(u for u, _v in c.secao.contorno)
    return c.capa.fck, tuple(sorted(tuple(round(x, 4) for x in ((larga - b, larga - a, v0, v1) if contraria else (a, b, v0, v1)))
                                    for a, b, v0, v1 in c.capa.faixas))
