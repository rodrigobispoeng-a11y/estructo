"""MET.9m: os suportes das terças que o cálculo verificou no 3D da estrutura («Importar ligações»). Sem Qt.

Cada nó em que a terça se apoia vira uma macro «Suporte de terça» com a chapa, os parafusos e a solda do cálculo (`aco.suportes_do_edificio`); a que
já existe no mesmo lugar se refaz com eles. A terça de perfil I, sem chapa, vira «Viga sobre o apoio» (MET.9y). O suporte que não atende, ou que sairia no 3D diferente do calculado, fica de fora com o motivo.
"""
from __future__ import annotations

from estructo.aplicacoes.importar_ligacoes import Importacao, NaoVaiAo3D, _diametro
from estructo.modelo import ligacoes_modelo as lgm

CALCO_ATE = 0.05                 # da altura da terça: mais que isto o calço aumenta o tombamento que se calculou sem ele
DIFERENCA = 0.0025               # m: a chapa mais alta que isto não é a calculada


def tem_o_que_verificar(edificio) -> bool:
    """Se há terça ou longarina de perfil dobrado U ou Ue ou de tubo retangular no edifício, ou terça de perfil I."""
    from estructo.modelo import perfis_metalicos as pf
    cat = pf.catalogo()
    return any(b.funcao in ("Terça", "Longarina") and b.perfil in cat and
               (cat[b.perfil].familia in pf.NA_CHAPA_DO_SUPORTE or b.funcao == "Terça" and cat[b.perfil].forma == "I") for b in edificio.barras_metalicas)


def parametros(detalhe) -> dict:
    """Os parâmetros da macro para o suporte calculado (`verificacao_edificio.DetalheDoSuporte`); `NaoVaiAo3D` com o motivo."""
    d = detalhe.parafusos
    if d.classe not in lgm.CLASSES:
        raise NaoVaiAo3D(f"o parafuso {d.classe} não está entre os do 3D")
    if detalhe.tipo == lgm.SOBRE:
        from estructo.aco import terca_sobre_viga as tv
        from estructo.aco.tercas_sobre_vigas import ACO
        return {**lgm.padroes(lgm.SOBRE), "aco": ACO, "diametro": _diametro(1000 * d.diametro), "classe": d.classe, "enrijecer_viga": detalhe.enrijecida != tv.SEM,
                "enrijecer": detalhe.enrijecida == tv.NAS_DUAS}
    c = detalhe.chapa
    n = c.nervura
    nervura = {} if n is None else {"nervura": lgm.NERVURA_CENTRAL if detalhe.central else lgm.COM_NERVURA, "t_nervura": round(1000 * n.espessura, 3), "c_nervura": round(1000 * n.comprimento, 3),
                                    "chanfro_x": round(1000 * n.chanfro[0], 3), "canto": round(1000 * n.canto, 3),
                                    "chanfro_y": None if n.chanfro[0] == n.chanfro[1] else round(1000 * n.chanfro[1], 3)}
    v = {**lgm.padroes(lgm.SUPORTE), **nervura, "espessura": round(1000 * c.espessura, 3), "largura": round(1000 * c.largura, 3), "folga": round(1000 * detalhe.folga, 3),
            "aco": c.aco.nome, "quantidade": d.no_suporte, "borda": round(1000 * d.borda, 3), "no_transpasse": d.na_ponta,
            "diametro": _diametro(1000 * d.diametro), "classe": d.classe, "perna": round(1000 * c.perna, 3)}
    if detalhe.central and all(abs(q - lgm.CHANFRO_DA_CENTRAL * n.comprimento) < 1e-6 for q in n.chanfro):
        v["chanfro_x"] = v["chanfro_y"] = None                                               # o automático segue a nervura que se escolher depois
    return {k: x for k, x in v.items() if k in lgm.padroes(detalhe.tipo)}


def _iguais(a: dict, b: dict) -> bool:
    """Se as duas macros dão o mesmo suporte: o chanfro conta pela medida, e só com nervura."""
    if "nervura" not in a:                                                                   # a da terça de perfil I
        return a == b
    fora = {"chanfro_x", "chanfro_y"}
    return {k: x for k, x in a.items() if k not in fora} == {k: x for k, x in b.items() if k not in fora} and (
        a["nervura"] not in lgm.NERVURAS or lgm.chanfros_da_nervura(a) == lgm.chanfros_da_nervura(b))


def importar(edificio, resultado) -> Importacao:
    """`resultado`: o `ResultadoMetalicas` do modelo de agora."""
    from estructo.aco.suportes_do_edificio import ALEM_DA_PONTA_NO_TUBO
    from estructo.geometria.ligacoes_metalicas import ALEM_DA_PONTA, apoio_da_chapa, gerar, muitas, suporte_no_lugar
    from estructo.modelo import comandos as cm
    r, novas, alturas, nomes = Importacao(), [], {}, []
    lugares = sum(len(s.detalhe.lugares) for s in resultado.suportes if s.detalhe is not None)
    with muitas(edificio, lugares):
        for s in resultado.suportes:
            if not s.ok or s.detalhe is None:
                r.fora.append((s.nome, s.motivo or f"{'a chapa' if s.detalhe.tipo != lgm.SOBRE else 'o apoio'} não atende: veja o relatório dos perfis de aço"))
                continue
            try:
                v = parametros(s.detalhe)
            except NaoVaiAo3D as erro:
                r.fora.append((s.nome, str(erro)))
                continue
            for apoio, tercas in s.detalhe.lugares:
                m = suporte_no_lugar(edificio, apoio, tercas)
                pecas = [apoio_da_chapa(edificio, apoio, tercas), *tercas] if s.detalhe.tipo != lgm.SOBRE else [tercas[0], apoio, *tercas[1:]]
                if m is not None and _iguais({**lgm.padroes(m.tipo), **m.parametros}, v) and m.tipo == s.detalhe.tipo and m.pecas == pecas and not m.problema:
                    continue
                if m is None:
                    nomes.append(lgm.proximo_nome(edificio, s.detalhe.tipo, nomes))
                x = lgm.LigacaoMetalica(m.nome if m is not None else nomes[-1], s.detalhe.tipo, pecas, dict(v))
                if m is not None:
                    x.id, x.revisao, x.criadas = m.id, m.revisao, dict(m.criadas)
                novas.append(x)
                alturas[x.id] = (s.nome, s.detalhe.chapa.altura if s.detalhe.tipo != lgm.SOBRE else CALCO_ATE * s.detalhe.montada.parametros.viga.secao.h)
            r.em_dia.append(s.nome)
        if not novas:
            return r
        puladas: list[lgm.Pulada] = []
        dif = _lancar(edificio, novas, puladas)
        chapas = {e.id: e.objeto or e.depois for e in (*dif.criados, *dif.alterados) if e.tipo == "ChapaMetalica"}
        macros = [e.objeto or e.depois for e in (*dif.criados, *dif.alterados) if e.tipo == "LigacaoMetalica"]
        fora = {}

        def diz(x, terca, longarina):
            return longarina if x.tipo == lgm.SUPORTE_DA_LONGARINA else terca
        for x in macros:
            if x.id not in alturas:
                continue
            if x.tipo == lgm.SOBRE:
                if (c := chapas.get(x.criadas.get("CH", ""))) is not None and c.espessura / 1000 > alturas[x.id][1]:
                    fora[x.id] = f"outra viga da mesma terça é mais alta, e o calço de {c.espessura:.0f} mm aumentaria o tombamento calculado"
                continue
            suas = [_altura(c) for k in ("CH", "CH-2") if (c := chapas.get(x.criadas.get(k, ""))) is not None]
            if max(suas, default=0.0) > alturas[x.id][1] + DIFERENCA:
                fora[x.id] = diz(x, "a viga é mais baixa que as outras da mesma terça, e a chapa sairia mais alta que a calculada",
                                 "o pilar fica mais longe da longarina do que no cálculo, e a chapa sairia mais comprida")
            elif "CH-2" in x.criadas and any(ALEM_DA_PONTA in a for a in gerar(edificio, x).avisos):
                fora[x.id] = diz(x, ALEM_DA_PONTA_NO_TUBO, "uma das chapas do tubo cairia além da ponta do pilar: prolongue-o")
            elif any(ALEM_DA_PONTA in a for a in gerar(edificio, x).avisos):
                fora[x.id] = diz(x, "a chapa cairia além da ponta da viga ou do banzo: prolongue-o ou vire a alma da terça para o outro lado",
                                 "a chapa cairia além da ponta do pilar: prolongue-o ou vire a alma da longarina para o outro lado")
        if fora:
            novas = [x for x in novas if x.id not in fora]
            dif = _lancar(edificio, novas, puladas := []) if novas else cm.Diferenca("", edificio.id)
    for motivo in dict.fromkeys(fora.values()):
        r.fora.append((_contar(sum(1 for m in fora.values() if m == motivo)), motivo))
    for motivo in dict.fromkeys(str(q) for q in puladas):
        r.fora.append((_contar(sum(1 for q in puladas if str(q) == motivo)), motivo))
    feitas = {x.id for x in novas} - {q.id for q in puladas}
    r.lugares = len(feitas)
    r.ligacoes = list(dict.fromkeys(alturas[x.id][0] for x in novas if x.id in feitas))
    r.em_dia = [n for n in r.em_dia if n not in {nome for nome, _h in alturas.values()}]
    if not dif.vazia:
        r.de_que = _de_que(novas)
        r.diferenca = cm.Diferenca(f"Importar {_contar(r.lugares)}{r.de_que}", edificio.id, dif.criados, dif.alterados, dif.apagados)
    return r


def _de_que(macros) -> str:
    tipos = {x.tipo for x in macros}
    return " de terça" if tipos <= {lgm.SUPORTE, lgm.SOBRE} else " de longarina" if tipos == {lgm.SUPORTE_DA_LONGARINA} else " de terça e longarina"


def _contar(n: int) -> str:
    return f"{n} suporte{'s' if n > 1 else ''}"


def _lancar(edificio, novas, puladas):
    from estructo.modelo import comandos as cm
    try:
        return lgm.lancar(edificio, novas, puladas=puladas)
    except cm.ComandoRecusado:                           # nenhuma coube
        return cm.Diferenca("", edificio.id)


def _altura(chapa) -> float:
    """Fora do pilar: a que entra entre as mesas dele tem o ombro logo abaixo da ponta."""
    ys = sorted({round(y, 6) for _x, y in chapa.contorno})
    return ys[-1] - ys[-2]
