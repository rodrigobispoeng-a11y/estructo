"""Relatório e avisos da verificação dos perfis de aço (MET.21, D-3075), a partir do `verificacao_edificio.ResultadoMetalicas`. Sem Qt.
Nada se calcula aqui."""
from __future__ import annotations

import math
from collections import defaultdict
from html import escape

from estructo import unidades as un
from estructo.aco.verificacao_edificio import SUPORTE_DA_LONGARINA, LigacaoVerificada, PerfilVerificado, ResultadoMetalicas, SuporteVerificado
from estructo.modelo import flambagem as fl
from estructo.modelo.ligacoes_iguais import texto_sem_calculo

NAO_ATENDE, NAO_VERIFICADO, GERAL = "MET-01", "MET-02", "MET-03"
SOLDA_NAO_ATENDE, SOLDA_SEM_CONTA = "MET-04", "MET-05"
ALMA_NAO_ATENDE, ALMA_SEM_CONTA = "MET-06", "MET-07"          # MET.25f: a alma do pilar no nó
NOTA_DA_ALMA = ("Alma dos pilares nos nós: cisalhamento entre as mesas das vigas engastadas (NBR 8800:2024, 5.7.7) e, sem enrijecedor, a força de cada mesa (5.7.2 a 5.7.6). "
                "Sem a viga soldada direto no pilar, a flexão da mesa dele pela tração (5.7.2) fica com a ligação. Fora da conta: viga na alma do pilar ou por cima dele, "
                "diagonal, barra que atravessa o pilar sem parar nele e nó já dimensionado em «Ligações do projeto».")
PENDENTES = ("Não atende", "Não verificada")                   # as de `soldas_do_modelo`
CHAPA = "MET-08"                                                # MET.22b4: a de nó dos contraventamentos
FIXADOR, FIXADOR_SEM_DADO, TELHA, TELHA_SEM_DADO = "MET-10", "MET-11", "MET-12", "MET-13"      # AS.9t e AS.9v
SEM_LAJE = "MET-09"                                             # AS.9g: a viga com pinos verificada só com o perfil
GRANDEZA = {"kN": "forca", "kN·m": "momento", "kN/m": "forca_por_comprimento"}
PEQUENOS = {"kN·cm": (1000 / 9.80665 / 100, "kgf·m"), "kN·m/m": (1000 / 9.80665, "kgf·m/m")}          # AS.6: com a tela em tf·m, dois zeros não dizem nada


def _n(v: float, casas: int = 2) -> str:
    return "—" if not math.isfinite(v) else f"{v:.{casas}f}".replace(".", ",")


def _pct(v: float) -> str:
    return "não resiste" if not math.isfinite(v) else f"{100 * v:.0f} %"


def _com(v: float) -> str:
    return "sem resistência" if not math.isfinite(v) else f"com {_pct(v)}"


def _valor(v: float, unidade: str) -> str:
    from estructo import relatorios_resultados as rr
    if not math.isfinite(v):
        return "—"
    if unidade in GRANDEZA:
        casas = 4 if 0 < abs(rr.un.em_apresentacao(v, GRANDEZA[unidade])) < 0.1 else 2          # momento de ligação pequena sairia «0,00»
        return f"{rr._g(v, GRANDEZA[unidade], casas)} {rr._u(GRANDEZA[unidade])}"
    if unidade in PEQUENOS and rr._u("momento").startswith("tf"):
        fator, nome = PEQUENOS[unidade]
        return f"{_n(v * fator, 1)} {nome}"
    return f"{_n(v, 1 if unidade == 'mm' else 2)} {unidade}".strip()


def _local(p: PerfilVerificado) -> str:
    return f", {p.local}" if p.local else ""


def _dos_suportes(r: ResultadoMetalicas) -> str:
    da_longarina = {s.tipo == SUPORTE_DA_LONGARINA for s in r.suportes}
    return "suportes das terças" if da_longarina == {False} else "suportes das longarinas" if da_longarina == {True} else "suportes das terças e longarinas"


def mensagem(r: ResultadoMetalicas) -> str:
    """A linha do painel Processamento."""
    n = len(r.perfis)
    texto = f"Perfis de aço: {sum(p.ok for p in r.perfis)} de {n} trechos atendem"
    texto += f"; {len(r.sem_verificacao)} não verificado(s)" if r.sem_verificacao else ""
    if r.ligacoes:
        texto += "; ligações dos vãos da cobertura " + ("atendem" if not r.ligacoes_a_ver else "com pendência")
    if r.suportes:
        texto += f"; {_dos_suportes(r)} " + ("atendem" if not r.suportes_a_ver else "com pendência")
    if r.soldas:
        from estructo.aplicacoes import soldas_do_modelo as sm
        texto += f". Soldas: {sm.resumo(r.soldas)}"
    if r.paineis:
        from estructo.aplicacoes import alma_do_pilar as ap
        texto += f". Alma dos pilares: {ap.resumo(r.paineis)}"
    ruins = sum(not c.ok for c in getattr(r, "chapas", ()))
    return texto + (f". {ruins} chapa(s) de nó não atende(m)" if ruins else "")


def avisos_das_soldas(edificio, soldas) -> list:
    """Um item por solda do modelo que não atende (erro) ou ficou sem conta (aviso), pela pior das peças dela."""
    from estructo import avisos as av
    from estructo.aplicacoes import soldas_do_modelo as sm
    from estructo.modelo import pecas_soldadas as ps
    nomes = {i: o.nome for i, (_t, o) in ps.pecas(edificio).items()}
    das = {s.id: s.nome for s in edificio.soldas_metalicas}
    por: dict[str, list] = defaultdict(list)
    for s in soldas:
        if s.pendente:
            por[s.solda_id].append(s)
    saida = []
    for ident, lista in por.items():
        s = sm.pior(lista)
        onde = f"Solda {das.get(ident, '')}, {nomes.get(s.pecas[1], '')} em {nomes.get(s.pecas[0], '')}"
        mais = f"; e mais {len(lista) - 1} peça(s)" if len(lista) > 1 else ""
        if s.situacao == sm.NAO_ATENDE:
            v = next(c for c in s.conferencias if not c.ok)
            valor = f"{_n(v.sd, 0)} mm, menor que {_n(v.rd, 0)} mm" if v.disposicao else _com(v.aproveitamento)
            saida.append(av.Aviso(SOLDA_NAO_ATENDE, av.ERRO, f"{onde}: {v.titulo.lower()} {valor}{mais}.", s.pecas[0], av.PERFIS_DE_ACO))
        else:
            saida.append(av.Aviso(SOLDA_SEM_CONTA, av.AVISO, f"{onde}, sem verificação: {s.motivo}{mais}.", s.pecas[0], av.PERFIS_DE_ACO))
    return saida


def _nivel(x) -> str:
    return f"{_n(x.nivel)} m"


def _fora_da_conta(x) -> str:
    """«A chapa de reforço não entra na conta: só há de um lado da alma.»"""
    return " ".join(f"{'O' if q.nome.startswith('enrijecedor') else 'A'} {q.nome} não entra na conta: {q.motivo}." for q in x.reforcos if q.motivo)


def _texto_do_reforco(*reforcos) -> str:
    """A coluna «Reforço na conta»: o que cada um leva, ou por que não conta."""
    texto = "; ".join(f"{q.nome}, {_valor(q.vrd, 'kN')}" if not q.motivo else f"{q.nome} fora da conta: {q.motivo}" for q in reforcos if q is not None)
    return texto[:1].upper() + texto[1:] or "—"


def avisos_da_alma(edificio, paineis) -> list:
    """Um item por pilar com nó que não atende (erro) ou ficou sem conta (aviso), pelo pior deles."""
    from estructo import avisos as av
    from estructo.aplicacoes import alma_do_pilar as ap
    por: dict[tuple, list] = defaultdict(list)
    for x in paineis:
        if x.situacao in PENDENTES:
            por[x.pilar, bool(x.conferencias)].append(x)
    saida = []
    for (ident, com_conta), lista in por.items():
        x = max(lista, key=lambda x: x.aproveitamento or 0.0)
        pilar, vigas = ap.nomes(edificio, x)
        onde = f"Alma de {pilar} no nó com {vigas}, nível {_nivel(x)}"
        mais = f"; e mais {len(lista) - 1} nó(s)" if len(lista) > 1 else ""
        if com_conta:
            saida.append(av.Aviso(ALMA_NAO_ATENDE, av.ERRO, f"{onde}: cisalhamento {_com(x.aproveitamento)}{mais}. "
                                  + (_fora_da_conta(x) or "Reforce a alma, ponha enrijecedor diagonal ou use viga ou pilar mais alto."), ident, av.PERFIS_DE_ACO))
        else:
            saida.append(av.Aviso(ALMA_SEM_CONTA, av.AVISO, f"{onde}, sem verificação: {x.motivo}{mais}.", ident, av.PERFIS_DE_ACO))
    return saida


def avisos_das_mesas(edificio, paineis) -> list:
    """A força das mesas das vigas (MET.25h): um item por pilar e situação, pela pior altura."""
    from estructo import avisos as av
    from estructo.aplicacoes import alma_do_pilar as ap
    por: dict[tuple, list] = defaultdict(list)
    for m, pilar in ((m, x.pilar) for x in paineis for m in x.mesas):
        if m.pendente:
            por[pilar, m.conferencia is not None].append(m)
    saida = []
    for (ident, com_conta), lista in por.items():
        m = max(lista, key=lambda m: m.aproveitamento or 0.0)
        pilar, vigas = ap.nomes(edificio, ap.Painel(ident, m.vigas, m.nivel, m.situacao))
        onde = f"{pilar} na mesa {'da mísula ' if m.da_misula else ''}de {vigas}, nível {_nivel(m)}"
        mais = f"; e mais {len(lista) - 1} mesa(s)" if len(lista) > 1 else ""
        if com_conta:
            fora = f" A chapa de reforço não entra na conta: {m.reforco.motivo}." if m.reforco and m.reforco.motivo else ""
            ou = " ou chapas de reforço na alma" if m.conferencia.item == "5.7.6" and not m.reforco else ""
            saida.append(av.Aviso(ALMA_NAO_ATENDE, av.ERRO, f"{onde}: {m.conferencia.titulo.lower()} {_com(m.aproveitamento)}{mais}. Ponha enrijecedores nesta altura{ou}.{fora}",
                                  ident, av.PERFIS_DE_ACO))
        else:
            saida.append(av.Aviso(ALMA_SEM_CONTA, av.AVISO, f"{onde}, sem verificação: {m.motivo}{mais}.", ident, av.PERFIS_DE_ACO))
    return saida


def _quadro_das_mesas(edificio, paineis) -> str:
    """A força de cada mesa das vigas no pilar sem enrijecedor, da pior à melhor; vazio se não há nenhuma."""
    from estructo import relatorios_resultados as rr
    from estructo.aplicacoes import alma_do_pilar as ap
    from estructo.aplicacoes import soldas_do_modelo as sm
    cores, linhas = {sm.ATENDE: "ok", sm.NAO_ATENDE: "erro", sm.SEM_CONTA: "aviso"}, []
    todas = [(m, *ap.nomes(edificio, ap.Painel(x.pilar, m.vigas, m.nivel, m.situacao)), x.pilar) for x in paineis for m in x.mesas]
    for m, pilar, vigas, ident in sorted(todas, key=lambda q: (sm.SITUACOES.index(q[0].situacao), -round(q[0].aproveitamento or 0.0, 3), q[1], q[2], q[0].nivel)):
        c = m.conferencia
        linhas.append([f'<a href="estructo:perfil/{ident}">{escape(pilar)}</a>', escape(vigas) + (" (mísula)" if m.da_misula else ""), _n(m.nivel),
                       *((rr._g(c.sd, "forca"), rr._g(c.rd, "forca")) if c else ("—", "—")),
                       escape(f"{c.titulo} ({c.item})") if c else "—", escape(_texto_do_reforco(m.reforco)), _aproveitamento(c) if c else escape(m.motivo[:1].upper() + m.motivo[1:]),
                       f'<span style="color:{rr.COR[cores[m.situacao]]}; font-weight:600">{escape(m.situacao)}</span>'])
    return "<h2>Força das mesas das vigas nos pilares</h2>" + rr._tabela(
        ["Pilar", "Vigas", "Nível (m)", f"Força ({rr._u('forca')})", f"Resistência ({rr._u('forca')})", "Verificação que governa", "Reforço na conta", "Aproveitamento", "Situação"],
        linhas, ["left", "left", "center", "center", "center", "left", "left", "left", "left"]) if linhas else ""


def _quadro_da_alma(edificio, paineis) -> str:
    """O cisalhamento da alma dos pilares entre as mesas das vigas, do pior nó ao melhor."""
    from estructo import relatorios_resultados as rr
    from estructo.aplicacoes import alma_do_pilar as ap
    from estructo.aplicacoes import soldas_do_modelo as sm
    cores, linhas = {sm.ATENDE: "ok", sm.NAO_ATENDE: "erro", sm.SEM_CONTA: "aviso"}, []
    for x in sorted(paineis, key=lambda x: (sm.SITUACOES.index(x.situacao), -round(x.aproveitamento or 0.0, 3), *ap.nomes(edificio, x), x.nivel)):
        pilar, vigas = ap.nomes(edificio, x)
        c = x.conferencias[0] if x.conferencias else None
        linhas.append([f'<a href="estructo:perfil/{x.pilar}">{escape(pilar)}</a>', escape(vigas), _n(x.nivel), *((rr._g(c.sd, "forca"), rr._g(c.rd, "forca")) if c else ("—", "—")),
                       escape(_texto_do_reforco(*x.reforcos)), _aproveitamento(c) if c else escape(x.motivo[:1].upper() + x.motivo[1:]),
                       f'<span style="color:{rr.COR[cores[x.situacao]]}; font-weight:600">{escape(x.situacao)}</span>'])
    return "<h2>Alma dos pilares nos nós</h2>" + rr._tabela(["Pilar", "Vigas", "Nível (m)", f"Cortante no painel ({rr._u('forca')})", f"Resistência ({rr._u('forca')})", "Reforço na conta",
                                                             "Aproveitamento", "Situação"], linhas, ["left", "left", "center", "center", "center", "left", "left", "left"])


def _quadro_das_soldas(edificio, soldas) -> str:
    """As soldas lançadas no modelo, da pior à melhor."""
    from estructo import relatorios_resultados as rr
    from estructo.aplicacoes import soldas_do_modelo as sm
    from estructo.modelo import pecas_soldadas as ps
    nomes = {i: o.nome for i, (_t, o) in ps.pecas(edificio).items()}
    das = {s.id: s.nome for s in edificio.soldas_metalicas}
    cores = {sm.ATENDE: "ok", sm.NAO_ATENDE: "erro", sm.SEM_CONTA: "aviso"}
    iguais: dict[tuple, list] = defaultdict(list)            # as chapas da mesma solda com a mesma conta saem numa linha
    for s in sorted(soldas, key=lambda s: (sm.SITUACOES.index(s.situacao), -round(s.aproveitamento or 0.0, 3), das.get(s.solda_id, ""))):
        u = s.aproveitamento
        iguais[s.solda_id, s.pecas[0], s.situacao, s.motivo, s.perna, round(s.comprimento), None if u is None else round(u, 2)].append(s)
    linhas = []
    for (ident, principal, *_), lista in iguais.items():
        s = lista[0]
        v = s.conferencias[0] if s.aproveitamento is not None else None
        cor = rr.COR[cores.get(s.situacao, "secundario")]
        linhas.append([escape(das.get(ident, "")), escape(nomes.get(principal, "")), escape(", ".join(nomes.get(x.pecas[1], "") for x in lista)),
                       f"{_n(s.perna, 0)} mm × {_n(s.comprimento, 0)} mm" if s.perna else "—", escape(v.titulo if v else s.motivo[:1].upper() + s.motivo[1:]),
                       _aproveitamento(v), f'<span style="color:{cor}; font-weight:600">{escape(s.situacao)}</span>'])
    return "<h2>Soldas</h2>" + rr._tabela(["Solda", "Peça principal", "Soldada nela", "Filete", "Verificação que governa", "Aproveitamento", "Situação"], linhas,
                                          ["left", "left", "left", "center", "left", "left", "left"])


def avisos_dos_perfis(projeto, edificio, r: ResultadoMetalicas | None) -> list:
    """A lista da Central: um item por elemento que não atende (erro) ou não foi verificado (aviso) e os avisos gerais."""
    from estructo import avisos as av
    if r is None:
        return []
    saida = [av.Aviso(GERAL, av.AVISO, texto, None, av.PERFIS_DE_ACO) for texto in r.avisos if not texto.startswith("S6-")]
    nao_atende, sem_conta = ([s for s in (*r.ligacoes_a_ver, *r.suportes_a_ver) if s.verificado is v] for v in (True, False))
    # os suportes e as ligações à parte, para não se somarem aos trechos do perfil
    for codigo, gravidade, lista in ((NAO_ATENDE, av.ERRO, r.reprovados), (NAO_ATENDE, av.ERRO, nao_atende),
                                     (NAO_VERIFICADO, av.AVISO, r.sem_verificacao), (NAO_VERIFICADO, av.AVISO, sem_conta)):
        por_elemento: dict[str, list[PerfilVerificado]] = defaultdict(list)
        for p in lista:
            por_elemento[p.elemento_id].append(p)
        for ident, ps in por_elemento.items():
            if codigo == NAO_ATENDE:
                pior = max(ps, key=lambda p: p.aproveitamento)
                v = pior.verificacoes[0]
                texto = f"{pior.nome}{_local(pior)} ({pior.perfil}): {v.nome.lower()} {_com(v.aproveitamento)}" + (f", {v.modo.lower()}" if v.modo else "")
            else:
                texto = f"{ps[0].nome}{_local(ps[0])} ({ps[0].perfil}) sem verificação: {ps[0].motivo}"
            o_que = "cantoneira" if isinstance(ps[0], LigacaoVerificada) else "chapa" if lista is nao_atende or lista is sem_conta else "trecho"
            mais = f"; e mais {len(ps) - 1} {o_que}(s)" if len(ps) > 1 else ""
            saida.append(av.Aviso(codigo, gravidade, f"{texto}{mais}.", ident, av.PERFIS_DE_ACO))
    saida += [*_avisos_dos_fixadores(edificio, r), *_avisos_da_flexao(edificio, r)]
    por_motivo: dict[str, list[PerfilVerificado]] = defaultdict(list)
    for p in r.perfis:
        if p.sem_laje:
            por_motivo[p.sem_laje].append(p)
    for porque, ps in por_motivo.items():                                     # AS.9g: um aviso por motivo
        nomes = list(dict.fromkeys(p.nome for p in ps))
        saida.append(av.Aviso(SEM_LAJE, av.AVISO, f"Viga mista não considerada em {', '.join(nomes[:8])}{f' e mais {len(nomes) - 8}' if len(nomes) > 8 else ''}: {porque}. "
                              "A verificação é a do perfil sozinho.", ps[0].elemento_id, av.PERFIS_DE_ACO))
    for c in getattr(r, "chapas", ()):
        if not c.ok:
            v = c.verificacoes[0]
            saida.append(av.Aviso(CHAPA, av.ERRO, f"Chapa de nó de {c.nome} ({c.perfil}): {v.nome[0].lower()}{v.nome[1:]} com {_pct(v.aproveitamento)}.", c.elemento_id,
                                  av.PERFIS_DE_ACO))
    return saida + avisos_das_soldas(edificio, r.soldas) + avisos_da_alma(edificio, r.paineis) + avisos_das_mesas(edificio, r.paineis)


def _avisos_dos_fixadores(edificio, r: ResultadoMetalicas) -> list:
    """AS.9t: um por macro de telhas; sem vento no processamento, nenhum."""
    from estructo import avisos as av
    from estructo.aco import fixadores_telha as ft
    vento, saida = getattr(r, "vento_nas_telhas", None), []
    for t in ft.resultados(edificio, vento) if vento else ():
        if t.situacao == ft.NAO_ATENDE:
            x = t.apoios[0]
            saida.append(av.Aviso(FIXADOR, av.ERRO, f"{t.nome}, {x.face}, em {x.barra}: {x.resistencias[0].nome.lower()} com {_pct(x.aproveitamento)}, por parafuso, "
                                  f"com {t.parafusos} em cada telha. Para atender, {t.conselho()}.", x.barra_id, av.PERFIS_DE_ACO))
        if t.sem_verificar:
            saida.append(av.Aviso(FIXADOR_SEM_DADO, av.AVISO, f"{t.nome}, fixação da telha: {'; '.join(t.sem_verificar)}.", None, av.PERFIS_DE_ACO))
    return saida


def _telhas_a_flexao(edificio, r: ResultadoMetalicas) -> list:
    """AS.9v: as telhas de agora com o vento do último processamento; o gravado antes não tem os fatores."""
    from estructo.aco import flexao_telha as fx
    fatores = getattr(r, "fatores_da_telha", None)
    return fx.resultados(edificio, r.vento_nas_telhas, fatores) if fatores else []


def _avisos_da_flexao(edificio, r: ResultadoMetalicas) -> list:
    from estructo import avisos as av
    from estructo.aco import fixadores_telha as ft
    saida = []
    for t in _telhas_a_flexao(edificio, r):
        if t.situacao == ft.NAO_ATENDE:
            x = t.itens[0]
            saida.append(av.Aviso(TELHA, av.ERRO, f"{t.nome}, {x.face}: {_da_telha(x)} com {_pct(x.aproveitamento)}, {_vao(x)}. Para atender, {t.conselho()}.", None, av.PERFIS_DE_ACO))
        if t.sem_verificar:
            saida.append(av.Aviso(TELHA_SEM_DADO, av.AVISO, f"{t.nome}, telha à flexão: {'; '.join(t.sem_verificar)}.", None, av.PERFIS_DE_ACO))
    return saida


def _da_telha(x) -> str:
    return f"{x.nome[0].lower()}{x.nome[1:]}, {x.sentido.lower()},"


def _vao(x) -> str:
    return f"{'balanço' if x.balanco else 'vão'} de {_n(x.vao)} m"


def nome_do_elemento(ctx, elemento_id: str) -> str:
    e = ctx.edificio
    return next((x.nome for x in (*e.pilares, *(v for p in e.pavimentos for v in p.vigas), *e.barras_metalicas, *e.chapas_metalicas) if x.id == elemento_id),
                elemento_id)


def _situacao(p: PerfilVerificado) -> str:
    from estructo import relatorios_resultados as rr
    cor, texto = ("aviso", "Não verificado") if not p.verificado else ("ok", "Atende") if p.ok else ("erro", "Não atende")
    return f'<span style="color:{rr.COR[cor]}; font-weight:600">{texto}</span>'


def _aproveitamento(v) -> str:
    from estructo import relatorios_resultados as rr
    return rr.barra(min(v.aproveitamento, 9.99), _pct(v.aproveitamento), cor=rr.cor_do_perfil(v.aproveitamento)) if v is not None else "—"


def _ordem(p: PerfilVerificado):
    return p.verificado, -(p.aproveitamento or 0.0), p.nome


def pagina(ctx) -> str:
    """«Perfis de aço»: um quadro por tipo de peça, do pior ao melhor."""
    from estructo import relatorios_resultados as rr
    r = getattr(ctx.resultado, "metalicas", None)
    if r is None:
        return rr._pagina("<h1>Perfis de aço</h1><p>O processamento não verificou os perfis. Marque o grupo Estruturas metálicas no "
                          "Processamento global.</p>")
    por_tipo: dict[str, list] = defaultdict(list)
    for p in r.perfis:
        por_tipo[p.tipo].append(p)
    corpo = ["<h1>Perfis de aço</h1>", "<p class='sub'>NBR 8800:2024 e, nos perfis dobrados, NBR 14762:2010. " + escape(mensagem(r).partition(": ")[2]) + ".</p>"]
    corpo += [f"<p><span style='color:{rr.COR['aviso']}; font-weight:600'>{escape(a)}</span></p>" for a in r.avisos if not a.startswith("S6-")]
    from estructo.aplicacoes.importar_ligacoes import cantos_aceitos
    if sem := texto_sem_calculo(ctx.edificio, cantos_aceitos(ctx.projeto, ctx.edificio)):
        corpo.append(f"<p><span style='color:{rr.COR['aviso']}; font-weight:600'>{escape(sem[0].upper() + sem[1:])}</span></p>")
    ordem = {"Pilar": 0, "Pilar treliçado": 1, "Viga": 1.5}
    for tipo, lista in sorted(por_tipo.items(), key=lambda t: (ordem.get(t[0], 2), t[0])):
        linhas, com_local = [], any(p.local for p in lista)
        for p in sorted(lista, key=_ordem):
            v = p.verificacoes[0] if p.verificacoes else None
            linhas.append([f'<a href="estructo:perfil/{p.elemento_id}">{escape(p.nome)}</a>', *([escape(p.local)] if com_local else []), escape(p.perfil), escape(p.aco), _n(p.comprimento or math.nan),
                           escape(v.nome + (f" ({v.modo.lower()})" if v.modo and not v.nome.startswith(("Flecha", "Movimento da face")) else "")) if v else escape(p.motivo or "Sem esforço"),
                           _aproveitamento(v), _situacao(p)])
        corpo += [f"<h2>{escape(PLURAL.get(tipo, tipo))}</h2>",
                  rr._tabela(["Peça", *(["Pavimento"] if com_local else []), "Perfil", "Aço", "L (m)", "Verificação que governa", "Aproveitamento", "Situação"], linhas,
                             ["left"] * (4 if com_local else 3) + ["center", "left", "left", "left"])]
    if r.ligacoes:
        corpo += ["<h2>Ligações dos vãos da cobertura</h2>", rr._tabela(
            ["Ligações", "Cantoneira", "Aço", "Quantidade", "Verificação que governa", "Aproveitamento", "Situação"],
            [[f'<a href="estructo:perfil/{x.elemento_id}">{escape(x.nome)}</a>', escape(x.perfil.removeprefix("Cantoneira ") if x.verificado else "—"), escape(x.aco), str(x.quantos),
              escape(x.verificacoes[0].nome if x.verificacoes else x.motivo or "Sem esforço"),
              _aproveitamento(x.verificacoes[0] if x.verificacoes else None), _situacao(x)] for x in sorted(r.ligacoes, key=_ordem)],
            ["left", "left", "left", "center", "left", "left", "left"])]
    if r.suportes:
        corpo += [f"<h2>{_dos_suportes(r).capitalize()}</h2>", rr._tabela(
            ["Suportes", "Chapa ou parafusos", "Aço", "Quantidade", "Verificação que governa", "Aproveitamento", "Situação"],
            [[f'<a href="estructo:perfil/{s.elemento_id}">{escape(s.nome)}</a>', escape(s.perfil), escape(s.aco), str(s.quantos),
              escape(s.verificacoes[0].nome if s.verificacoes else s.motivo or "Sem esforço"),
              _aproveitamento(s.verificacoes[0] if s.verificacoes else None), _situacao(s)] for s in sorted(r.suportes, key=_ordem)],
            ["left", "left", "left", "center", "left", "left", "left"])]
    if chapas := getattr(r, "chapas", ()):
        linhas = []
        for c in sorted(chapas, key=_ordem):
            v = c.verificacoes[0] if c.verificacoes else None
            linhas.append([f'<a href="estructo:perfil/{c.elemento_id}">{escape(c.nome)}</a>', escape(c.perfil), escape(c.aco), escape(v.nome if v else "Sem esforço"),
                           _aproveitamento(v), _situacao(c)])
        corpo += ["<h2>Chapas de nó e soldas das treliças e dos contraventamentos</h2>",
                  rr._tabela(["Chapa ou solda", "Medidas (mm)", "Aço", "Verificação que governa", "Aproveitamento", "Situação"], linhas,
                             ["left", "left", "left", "left", "left", "left"])]
    if r.soldas:
        corpo.append(_quadro_das_soldas(ctx.edificio, r.soldas))
    if r.paineis:
        corpo += [_quadro_da_alma(ctx.edificio, r.paineis), _quadro_das_mesas(ctx.edificio, r.paineis)]
    from estructo.analitico import vento, vento_cobertura as vcb, vento_paredes as vpa
    projeto = getattr(ctx, "projeto", None)
    for titulo, ventos in vcb.quadro(ctx.edificio) if projeto is not None and vento.ligado(projeto, ctx.edificio) else ():
        corpo += ["<h2>Vento na cobertura</h2>", f"<p>{escape(titulo)}. cpi de {_n(ctx.edificio.vento.cpi_max)} e {_n(ctx.edificio.vento.cpi_min)}.</p>",
                  rr._tabela(["Vento", "Coeficientes externos Ce (NBR 6123:2023, 6.2)"], [[escape(a), escape(t)] for a, t in ventos], ["center", "left"])]
    for titulo, ventos in vpa.quadro(ctx.edificio) if projeto is not None and vento.ligado(projeto, ctx.edificio) else ():
        corpo += ["<h2>Vento nas paredes</h2>", f"<p>{escape(titulo)}. cpi de {_n(ctx.edificio.vento.cpi_max)} e {_n(ctx.edificio.vento.cpi_min)}.</p>",
                  rr._tabela(["Vento", "Coeficientes externos Ce (NBR 6123:2023, 6.1)"], [[escape(a), escape(t)] for a, t in ventos], ["center", "left"])]
    corpo += _mistas(r) + _adotar(r)
    corpo += _lajes(ctx)
    corpo += _flexao(ctx, r)
    corpo += _fixadores(ctx, r)
    corpo.append(rr._notas(
        "Pilares por lance, vigas por vão, terça com transpasse na linha inteira. Comprimento de flambagem igual à distância entre travamentos (K = 1) e 2,1 vezes na ponta livre.",
        *([f"Comprimentos de flambagem ou de travamento digitados em {', '.join(digitados[:12])}{f' e mais {len(digitados) - 12}' if len(digitados) > 12 else ''}. "
           "O travamento é responsabilidade de quem digitou."] if (digitados := [p.nome for p in r.perfis if getattr(p, "digitados", ())]) else []),
        "Sem travamento lateral no vão, salvo pelos critérios «Metálicas: travamento lateral das barras» e «Metálicas: telha como travamento das terças». O giro da terça com calha tem critério próprio, o da telha como trava ao giro.",
        "«Força de travamento» e «Rigidez do travamento» são o mínimo que a peça precisa ter para segurar as outras de lado (NBR 8800:2024, 4.12); não se somam às outras ações.",
        *(["Soldas do modelo pelo método elástico, sem o ganho da força transversal ao filete."] if r.soldas else []),
        *([NOTA_DA_ALMA] if r.paineis or any(p.tipo == "Pilar" for p in r.perfis) else []),
        "As chapas de nó típicas dos contraventamentos são verificadas; as outras ligações, chapas de base, parafusos, furos e força concentrada na alma fora dos nós com pilar, não, salvo as "
        "das escadas e do guarda-corpo, os parafusos da terça com transpasse" + (", as ligações do contorno dos vãos da cobertura" if r.ligacoes else "") + (
            f" e os {_dos_suportes(r)}." if r.suportes else ". A chapa do suporte das terças e longarinas só entra com os critérios dela e do parafuso ligados.")))
    return rr._pagina("".join(corpo))


def _mistas(r: ResultadoMetalicas) -> list[str]:
    """AS.9g: as vigas com a laje, uma por linha."""
    from estructo import relatorios_resultados as rr
    from estructo.aco import viga_mista as vm
    vigas = [p for p in r.perfis if p.costura]
    if not vigas:
        return []
    colunas = {vm.OBRA: "Concretagem", vm.MOMENTO: "Momento", vm.INTERACAO: "Interação mínima", vm.TENSAO: "Tensão em serviço", vm.FLECHA: "Flecha"}
    linhas, com_contra = [], any(p.contraflecha or p.sugerida for p in vigas)
    for p in sorted(vigas, key=_ordem):
        por = {v.nome: v for v in p.verificacoes}
        linhas.append([f'<a href="estructo:perfil/{p.elemento_id}">{escape(p.nome)}</a>' + escape(_local(p)), escape(p.perfil), *(_aproveitamento(por.get(n)) if n in por else "Escorada" if n == vm.OBRA else "—" for n in colunas),
                       *([_contraflecha(p)] if com_contra else []), f"{_n(p.costura / 100)} cm²/m", _situacao(p)])
    return ["<h2>Vigas mistas</h2>", f"<p>NBR 8800:2024, Anexo L: {_escora(vigas)}, com interação parcial. A costura é a armadura CA-50 que atravessa a viga em cima da fôrma.</p>",
            rr._tabela(["Viga", "Perfil", *colunas.values(), *(["Contraflecha"] if com_contra else []), "Costura", "Situação"], linhas,
                       ["left", "left", *["left"] * len(colunas), *(["center"] if com_contra else []), "center", "left"])]


def _escora(vigas) -> str:
    escoradas = sum(p.escorada for p in vigas)
    return "sem escora" if not escoradas else "escoradas até a cura" if escoradas == len(vigas) else "parte delas escorada até a cura"


def _contraflecha(p: PerfilVerificado) -> str:
    """AS.9l: a que a peça tem ou a sugerida, em mm."""
    return f"{1000 * p.contraflecha:.0f} mm" if p.contraflecha else f"sugerida {1000 * p.sugerida:.0f} mm" if p.sugerida else "—"


def sugestoes_de_contraflecha(r: ResultadoMetalicas) -> dict[str, float]:
    """{id: m} das vigas e barras sem contraflecha a que o programa sugere uma (D-4121); da viga de vários vãos, a maior."""
    saida: dict[str, float] = {}
    for p in r.perfis if r is not None else ():
        if p.sugerida and not p.contraflecha:
            saida[p.elemento_id] = max(saida.get(p.elemento_id, 0.0), p.sugerida)
    return saida


def _adotar(r: ResultadoMetalicas) -> list[str]:
    from estructo import relatorios_resultados as rr
    n = len(sugestoes_de_contraflecha(r))
    return [f"<p><a href='acao:contraflechas/' style='color:{rr.COR['destaque']}'>Adotar as contraflechas sugeridas em {n} "
            f"{'peça' if n == 1 else 'peças'}</a></p>"] if n else []


def _lajes(ctx) -> list[str]:
    """AS.9f: as lajes de steel deck, do modelo de agora."""
    from estructo import relatorios_resultados as rr
    from estructo.aco import laje_mista as lm
    corpo = []
    for r in lm.resultados(getattr(ctx, "projeto", None), ctx.edificio):
        if not corpo:
            corpo = ["<h2>Lajes de steel deck</h2>", "<p>NBR 8800:2024, Anexo N; a fôrma na concretagem pela NBR 14762:2010.</p>"]
        cor = {"Atende": "ok", "Não atende": "erro"}.get(r.situacao, "aviso")
        corpo.append(f"<h3>{escape(r.nome)}: {escape(r.produto)}, {escape(r.espessura)}, laje de {_n(100 * r.altura, 1)} cm, vão de até {_n(r.maior_vao)} m. "
                     f"<span style='color:{rr.COR[cor]}'>{r.situacao}</span></h3>")
        corpo.append(rr._tabela(["Fase", "Verificação", "Solicitante", "Limite", "Aproveitamento", "Item"],
                                [[x.fase, escape(x.nome), escape(f"{_n(x.solicitante)} {x.unidade}"), escape(f"{_n(x.limite)} {x.unidade}"),
                                  rr.barra(min(x.aproveitamento, 9.99), x.quanto, cor=rr.cor_do_perfil(x.aproveitamento)),
                                  escape(x.norma)] for x in r.itens], ["left", "left", "center", "center", "left", "center"]))
        corpo += [f"<p><span style='color:{rr.COR['aviso']}'>Não verificado: {escape(t)}.</span></p>" for t in r.sem_verificar]
        corpo += [f"<p>{escape(t)}</p>" for t in r.notas]
    return corpo


def _flexao(ctx, r: ResultadoMetalicas) -> list[str]:
    """AS.9v: a telha entre os apoios."""
    from estructo import relatorios_resultados as rr
    from estructo.aco import fixadores_telha as ft
    telhas = _telhas_a_flexao(ctx.edificio, r)
    if not telhas:
        return []
    u = "kgf" if rr._u("forca") == "tf" else rr._u("forca")

    def valor(v: float, unidade: str) -> str:
        if not unidade.startswith("kN"):
            return f"{_n(v, 1 if unidade == 'mm' else 2)} {unidade}".strip()
        return f"{un.de_interna(v, 'forca', u):.{0 if u == 'kgf' else 2}f} {u}{unidade[2:]}".replace(".", ",")
    corpo = ["<h2>Telhas entre os apoios</h2>",
             "<p>NBR 14762:2010, aço de 230 MPa, por metro de largura. A telha é contínua nos apoios que alcança, com a maior pressão e a maior sucção de cada face, a local incluída.</p>"]
    for t in telhas:
        cor = {ft.ATENDE: "ok", ft.NAO_ATENDE: "erro"}.get(t.situacao, "aviso")
        corpo.append(f"<h3>{escape(t.nome)}: {escape(t.produto)}. <span style='color:{rr.COR[cor]}'>{t.situacao}</span></h3>")
        if t.conselho():
            corpo.append(f"<p><span style='color:{rr.COR['erro']}; font-weight:600'>Para atender, {escape(t.conselho())}.</span></p>")
        if t.itens:
            corpo.append(rr._tabela(["Verificação", "Sentido", "Ações", "Face", "Vão", "Solicitante", "Limite", "Item", "Aproveitamento"],
                                    [[escape(x.nome), x.sentido, escape(x.caso), escape(x.face), f"{_n(x.vao)} m{' em balanço' if x.balanco else ''}", valor(x.solicitante, x.unidade),
                                      valor(x.limite, x.unidade), escape(x.norma), _aproveitamento(x)] for x in t.itens],
                                    ["left"] * 4 + ["center"] * 4 + ["left"]))
        corpo += [f"<p><span style='color:{rr.COR['aviso']}'>Não verificado: {escape(x)}.</span></p>" for x in t.sem_verificar]
    corpo.append("<p>Flecha até 1/120 do vão na cobertura e 1/180 na parede, como nos catálogos. Pessoa: 1,2 kN sobre uma tábua que atravessa a telha inteira; "
                 "pisar direto na onda não está verificado.</p>")
    return corpo


def _fixadores(ctx, r: ResultadoMetalicas) -> list[str]:
    """AS.9t: os parafusos das telhas de agora com o vento do último processamento."""
    from estructo import relatorios_resultados as rr
    from estructo.aco import fixadores_telha as ft
    vento = getattr(r, "vento_nas_telhas", None)
    telhas = ft.resultados(ctx.edificio, vento) if vento else []
    if not telhas:
        return []
    corpo = ["<h2>Fixação das telhas à sucção do vento</h2>",
             "<p>NBR 14762:2010, 10.5.3, com γ = 2,0. O parafuso mais carregado de cada apoio, sem descontar o peso da telha.</p>"]
    u = "kgf" if rr._u("forca") == "tf" else rr._u("forca")
    def valor(v: float) -> str:
        return f"{un.de_interna(v, 'forca', u):.{0 if u == 'kgf' else 2}f}".replace(".", ",")
    for t in telhas:
        cor = {ft.ATENDE: "ok", ft.NAO_ATENDE: "erro"}.get(t.situacao, "aviso")
        quantos = f", {t.parafusos} parafusos por telha em cada apoio" if t.parafusos else ""
        corpo.append(f"<h3>{escape(t.nome)}: {escape(t.produto)}{quantos}. <span style='color:{rr.COR[cor]}'>{t.situacao}</span></h3>")
        if t.conselho():
            corpo.append(f"<p><span style='color:{rr.COR['erro']}; font-weight:600'>Para atender, {escape(t.conselho())}.</span></p>")
        if t.apoios:
            corpo.append(rr._tabela(["Face", "Apoio", "Vento", f"Sucção ({u}/m²)", "Telha no apoio (m)", "Faixa (cm)", f"Força ({u})", f"Limite ({u})", "O que governa", "Item", "Aproveitamento"],
                                    [[escape(x.face), f'<a href="estructo:perfil/{x.barra_id}">{escape(x.barra)}</a>', escape(x.caso), valor(x.pressao), _n(x.reacao), _n(100 * x.largura, 1),
                                      valor(x.forca), valor(x.resistencias[0].rd), escape(x.resistencias[0].nome), escape(x.resistencias[0].item), _aproveitamento(x)] for x in t.apoios],
                                    ["left", "left", "left", *["center"] * 5, "left", "center", "left"]))
        corpo += [f"<p><span style='color:{rr.COR['aviso']}'>Não verificado: {escape(x)}.</span></p>" for x in t.sem_verificar]
    corpo.append("<p>Sucção: a de cálculo, com a local. Telha no apoio: o comprimento que ele segura, com a continuidade e o balanço. Faixa: a largura de telha de cada parafuso.</p>")
    return corpo


PLURAL = {"Pilar": "Pilares", "Pilar treliçado": "Pilares treliçados", "Viga": "Vigas", "Barra": "Barras",
          "Contraventamento": "Contraventamentos", "Terça": "Terças",
          "Viga de cobertura": "Vigas de cobertura", "Banzo": "Banzos", "Banzo inferior": "Banzos inferiores", "Montante": "Montantes", "Diagonal": "Diagonais", "Tirante": "Tirantes",
          "Corrente": "Correntes", "Longarina": "Longarinas", "Montante de fechamento": "Montantes de fechamento", "Mão-francesa": "Mãos-francesas",
          "Ombreira": "Ombreiras", "Barrote": "Barrotes",
          "Longarina de escada": "Longarinas de escada", "Travessa de escada": "Travessas de escada",
          "Degrau de escada": "Degraus de escada", "Pé e topo de escada": "Pé e topo de escada", "Guarda-corpo": "Guarda-corpos", "Escada marinheiro": "Escadas marinheiro",
          "Escada helicoidal": "Escadas helicoidais", "Peça de piso": "Peças de piso",
          "Requadro de piso": "Requadros de piso", "Ligação do requadro": "Ligações do requadro"}


def _comprimentos(p: PerfilVerificado) -> str:
    kl = [f"{_n(v)} m" for v in p.flambagem]
    if p.banzos:
        return f"KL na largura = {kl[0]}; na outra direção = {kl[1]}"
    digitados = getattr(p, "digitados", ())
    if not digitados:
        return f"KLx = {kl[0]}; KLy = {kl[1]}; distância entre travamentos laterais Lb = {_n(p.destravado)} m"
    # MET.35d: com algum valor digitado, todos à vista, e o automático ao lado do que ele trocou
    nomes = fl.rotulos(p.tipo in fl.EM_PE)
    return "; ".join(f"{nomes[c]} = {_n(v)} m" + (f" (digitado; automático, {_n(p.automatico[c])} m)" if c in digitados else "")
                     for c, v in zip(fl.CAMPOS, (*p.flambagem, p.torcao, *p.mesas)))


def _medidas(p: PerfilVerificado) -> str:
    """O degrau, o pé e o topo da escada entram sem comprimento, e o guarda-corpo, sem flambagem."""
    if not p.comprimento:
        return ""
    return f"L = {_n(p.comprimento)} m{'; ' + _comprimentos(p) if p.destravado or p.banzos else ''}. "


def pagina_do_elemento(ctx, elemento_id: str) -> str:
    """Todas as verificações do elemento, com a conta das resistências."""
    from estructo import relatorios_resultados as rr
    r = getattr(ctx.resultado, "metalicas", None)
    chapas = [c for c in getattr(r, "chapas", ()) if c.elemento_id == elemento_id or nome_do_elemento(ctx, elemento_id) in c.nome.partition(" em ")[0].split("/")]
    lista = [p for p in r.perfis if p.e_de(elemento_id)] if r is not None else []
    nome = escape(nome_do_elemento(ctx, elemento_id))
    if not lista:
        return rr._pagina(f"<h1>{nome}</h1><p>Sem verificação de perfil de aço no último processamento.</p>")
    corpo = [f"<h1>{nome}</h1>"]
    for p in (*sorted(lista, key=lambda p: p.nome), *sorted(chapas, key=lambda p: p.nome), *(x for x in (*r.ligacoes, *r.suportes) if x.e_de(elemento_id))):
        medidas = "" if p in chapas else f"{p.quantos} iguais. " if isinstance(p, SuporteVerificado) else f"{p.quantos} {'iguais' if p.quantos > 1 else 'ligação'}. " if isinstance(p, LigacaoVerificada) else _medidas(p)
        corpo += [f"<h2>{'Chapa de nó de ' if p in chapas else ''}{escape(p.nome)}: {escape(p.perfil)}, {escape(p.aco)}</h2>",
                  f"<p class='sub'>{medidas}{_situacao(p)}</p>"]
        if p.motivo:
            corpo.append(f"<p>{escape(p.motivo[0].upper() + p.motivo[1:])}.</p>")
            continue
        corpo.append(rr._tabela(
            ["Verificação", "Solicitante", "Limite", "Aproveitamento", "Combinação", "x (m)", "Item"],
            [[escape(v.nome) + (f"<br><span style='color:{rr.COR['secundario']}'>{escape(v.modo)}</span>" if v.modo else ""),
              _valor(v.solicitante, v.unidade), _valor(v.resistente, v.unidade), _aproveitamento(v), escape(v.combinacao),
              _n(v.x) if v.x is not None else "—", escape(v.item)] for v in p.verificacoes],
            ["left", "center", "center", "left", "center", "center", "center"]))
        v = p.verificacoes[0] if p.verificacoes else None
        if v is not None and v.passos:
            corpo += [f"<h3>Conta de {escape(v.nome[0].lower() + v.nome[1:])}</h3>",
                      rr._tabela(["Grandeza", "Valor", "Item"], [[escape(q.simbolo), _valor(q.valor, q.unidade), escape(q.item) or "—"]
                                                                   for q in v.passos], ["left", "center", "center"])]
        corpo += [f"<p>{escape(a)}</p>" for a in p.avisos]
    return rr._pagina("".join(corpo))
