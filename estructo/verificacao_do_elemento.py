"""R.15 (Eng. Rodrigo, 25/12/2026: «abrir a janela de verificação que abre a calculadora específica do elemento com os
resultados de verificação do elemento»): os resultados do último processamento de um elemento, numa tabela com uma linha
por seção (viga), lance (pilar), armadura (laje) ou combinação (fundação), e a entrada da calculadora de cada linha.
Só lê o que o processamento guardou; nada é dimensionado aqui. Forças e momentos nas unidades da tela (`um`, `uf`)."""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo import unidades as un

CM = 100.0


@dataclass(frozen=True)
class Linha:
    valores: tuple[str, ...]
    ok: bool | None = None              # None: a linha só informa (combinação de esforços)
    dados: object = None                # a entrada da calculadora desta linha


@dataclass(frozen=True)
class Verificacao:
    elemento_id: str
    titulo: str                         # «Viga V5 · Tipo»
    colunas: tuple[str, ...]
    linhas: tuple[Linha, ...]
    ok: bool | None
    motivos: tuple[str, ...] = ()       # por que não atende, quando não é o de uma linha
    governa: int = 0                    # a linha que abre escolhida


def _n(v: float, casas: int = 2) -> str:
    return un.formatar_numero(round(v, casas) + 0.0, casas)            # + 0.0: sem «-0,00»


def _bitolas(phis) -> str:
    """«4 ø16 + 2 ø10», da maior para a menor."""
    return " + ".join(f"{sum(1 for p in phis if p == phi)} ø{phi:g}".replace(".", ",")
                      for phi in sorted(set(phis), reverse=True))


# ------------------------------------------------------------------------------------------------------------ viga
def _trechos_da_secao(r, sf, apoio) -> list:
    """O cortante e a torção que acompanham a seção: o do vão; no apoio, os dos vãos que chegam nele."""
    ent = r.entrada
    if apoio is None:
        vaos = {v.indice for v in ent.vaos if v.s0 - 1e-9 <= sf.s <= v.s1 + 1e-9}
    else:
        vaos = {v.indice for v in ent.vaos if v.apoio_esq is apoio or v.apoio_dir is apoio}
    return [t for t in r.cortante if t.vao in vaos]


def _apoio_da_secao(ent, sf):
    return next((a for a in ent.apoios if sf.rotulo == f"Apoio {a.nome}" and a.s0 - 1e-6 <= sf.s <= a.s1 + 1e-6),
                next((a for a in ent.apoios if sf.rotulo == f"Apoio {a.nome}"), None))


def dados_da_secao_da_viga(vp, sf, caa: str = "II", brita: float = 19.0):
    """`vigas.calculadora.DadosSecao` da seção de cálculo `sf` da viga processada: a seção, os materiais e os critérios do
    dimensionamento, o Md dela, o maior VSd e TSd do vão (no apoio, dos vãos que chegam nele) e o momento frequente da
    abertura de fissuras."""
    from estructo.vigas import calculadora as calc
    from estructo.vigas import fissuracao as fs
    r, par = vp.dimensionamento, vp.dimensionamento.parametros
    apoio = _apoio_da_secao(r.entrada, sf)
    sec = sf.resultado.sec                     # a do dimensionamento, com a mesa que ele usou (cm)
    mesa = sec.bf > sec.bw + 1e-6
    trechos = _trechos_da_secao(r, sf, apoio)
    fiss = next((f for f in getattr(vp.fissuracao, "secoes", ()) if f.rotulo == sf.rotulo), None)
    face = "inferior" if sf.md >= 0 else "superior"
    phis = fs.bitolas_tracionadas(vp.armacao, _face(face), sf.s) if vp.armacao is not None else ()
    phi_t = max((t.estribos.phi for t in trechos), default=par.phi_estribo)
    aco = {500.0: "CA-50", 600.0: "CA-60"}
    return calc.DadosSecao(
        bw=sec.bw / CM, h=sec.h / CM, fck=par.fck, md=sf.md, vd=max((abs(t.vsd) for t in trechos), default=0.0),
        td=max((abs(t.tsd) for t in trechos if t.torcao is not None), default=0.0),
        m_freq=fiss.m_freq if fiss is not None and fiss.m_freq * sf.md > 0 else None,
        bf=sec.bf / CM if mesa else None, hf=sec.hf / CM if mesa else None,
        aco=aco.get(float(par.fyk), "CA-50"), aco_estribo=aco.get(float(par.fywk), "CA-50"),
        cobrimento=par.cobrimento, phi=max(phis) if phis else par.phi_long, phi_estribo=phi_t, brita=brita, caa=caa,
        modelo=par.modelo, theta=par.theta, alpha=par.alpha,
        ramos=max((t.estribos.ramos for t in trechos), default=2), crit=sf.resultado.crit)


def _face(nome: str) -> str:
    from estructo.vigas import armacao as am
    return am.INFERIOR if nome == "inferior" else am.SUPERIOR


def da_viga(vp, local: str = "", um: str = "tf·m", uf: str = "tf", caa: str = "II", brita: float = 19.0) -> Verificacao:
    """As seções de cálculo da `VigaProcessada`, da esquerda para a direita, com o As necessário (o maior entre o
    calculado e o mínimo) e as barras adotadas, o cortante, a flecha e a abertura de fissuras."""
    from estructo.vigas import fissuracao as fs
    from estructo.vigas import parametros as pm
    colunas = ("Seção", f"Md ({um})", "As nec. (cm²)", "As adot. (cm²)", "Barras", f"VSd ({uf})", "Estribos",
               "Flecha / limite (cm)", "Fissura wk / limite (mm)", "Situação")
    titulo = f"Viga {vp.nome}" + (f" · {local}" if local else "")
    if not vp.calculada:
        return Verificacao(vp.viga_id, titulo, colunas, (), False, (vp.erro or vp.erro_calculo or "sem dimensionamento",))
    r = vp.dimensionamento
    flechas = {f.indice: f for f in vp.flechas}
    linhas, folgas = [], []
    for sf in sorted(r.flexao, key=lambda s: s.s):
        rf = sf.resultado
        tr = next((t for t in r.cortante if sf.rotulo == f"Vão {t.vao}"), None)
        phis = fs.bitolas_tracionadas(vp.armacao, _face("inferior" if sf.md >= 0 else "superior"), sf.s) \
            if vp.armacao is not None else ()
        area = sum(pm.area_barra(p) for p in phis)
        fl = flechas.get(tr.vao) if tr is not None else None
        fi = next((f for f in getattr(vp.fissuracao, "secoes", ()) if f.rotulo == sf.rotulo and f.resultado is not None),
                  None)
        ok = (rf.ok and (sf.ligacao is None or sf.ligacao.ok) and sf.rotulo not in vp.sem_barra
              and (tr is None or (tr.cortante.ok and (tr.torcao is None or tr.torcao.ok)))
              and (fl is None or fl.ok) and (fi is None or fi.ok))
        linhas.append(Linha((
            sf.rotulo, _n(un.de_interna(sf.md, "momento", um)), _n(rf.as_adotada), _n(area) if phis else "—",
            _bitolas(phis) or "—", _n(un.de_interna(tr.vsd, "forca", uf)) if tr else "", tr.estribos.texto() if tr else "",
            f"{_n(fl.a_verif * CM)} / {_n(fl.lim * CM)}" if fl else "",
            f"{_n(fi.wk)} / {_n(fi.resultado.wk_lim)}" if fi else "", "Atende" if ok else "Não atende"), ok,
            dados_da_secao_da_viga(vp, sf, caa, brita)))
        folgas.append((ok, -(rf.as_adotada / area if area > 0 else 0.0)))
    motivos = [f"furo {i}: não atende" for i, f in enumerate(r.furos, 1) if not (f.ok_borda and not f.corta_barra and f.resiste)]
    motivos += [f"{s}: sem barra" for s in vp.sem_barra if s not in {x.valores[0] for x in linhas}]
    motivos += [f"armadura de cima no apoio: {x}" for x in vp.falta_no_apoio]
    motivos += list(vp.ligacao)
    governa = min(range(len(linhas)), key=folgas.__getitem__) if linhas else 0
    return Verificacao(vp.viga_id, titulo, colunas, tuple(linhas), all(x.ok for x in linhas) and not motivos,
                       tuple(motivos), governa)


# ----------------------------------------------------------------------------------------------------------- pilar
def do_pilar(pp, um: str = "tf·m", uf: str = "tf") -> Verificacao:
    """Os lances do `PilarProcessado`, de cima para baixo na ordem do processamento; `dados` é o `LanceProcessado`, com o
    `ResultadoPilar` que a calculadora de pilar mostra."""
    from estructo.pilares import processamento as pr
    colunas = ("Lance (topo)", "Seção (cm)", f"Nd máx ({uf})", f"Mxd máx ({um})", f"Myd máx ({um})", "Armadura", "As (cm²)",
               "ρ (%)", "Estribo", "Aproveitamento", "Situação")
    linhas, aprov = [], []
    for la in pp.lances:
        v = pr.linha(pp, la)
        esforcos = [_n(un.de_interna(x, g, u)) if x is not None else ""
                    for x, g, u in zip(v[3:6], ("forca", "momento", "momento"), (uf, um, um))]
        linhas.append(Linha((v[1], v[2], *esforcos, *v[6:11], "Atende" if v[11] == "OK" else v[11]), la.ok, la))
        maior = max((x.aproveitamento for x in la.resultado.escolha.resultado.verificadas), default=0.0) if la.erro is None else 0.0
        aprov.append((la.ok, -round(maior, 2)))
    governa = min(range(len(linhas)), key=aprov.__getitem__) if linhas else 0
    return Verificacao(pp.pilar_id, f"Pilar {pp.nome}", colunas, tuple(linhas), pp.ok, tuple(pp.avisos), governa)


def dados_do_lance(edificio, pilar, la, opcoes=None):
    """`pilares.calculadora.DadosPilar` do `LanceProcessado`: a entrada que o dimensionamento usou, com os esforços de
    topo e base da combinação da seção que governa (nos eixos da seção)."""
    from estructo.pilares.dimensionamento import entrada_do_lance
    ent = entrada_do_lance(edificio, pilar, la.lance_id, la.esforcos, opcoes=opcoes)
    combinacao = ""
    if la.erro is None:
        combinacao = la.resultado.escolha.resultado.governante().secao.combinacao
    if not any(e.combinacao == combinacao for e in ent.esforcos):     # envoltória com sufixo, ou lance sem resultado
        combinacao = max(ent.esforcos, key=lambda e: (len(e.combinacao) if combinacao.startswith(e.combinacao) else 0, e.N)).combinacao
    por = {e.estacao: e for e in ent.esforcos if e.combinacao == combinacao}
    topo, base = por.get("topo"), por.get("base")
    topo, base = topo or base, base or topo
    maior = lambda c: max((getattr(topo, c), getattr(base, c)), key=abs)      # noqa: E731
    dados = ent.dados
    if topo.do_lance:                                                 # PRE.10: a combinação de uma etapa age no lance dela
        dados = replace(dados, **dict(zip(("comprimento", "le_x", "le_y"), topo.do_lance)))
    return replace(dados, n=max(topo.N, base.N), mx_topo=topo.Mx, my_topo=topo.My, mx_base=base.Mx, my_base=base.My,
                   vx=maior("Vx"), vy=maior("Vy"), t=maior("T")), combinacao


# ------------------------------------------------------------------------------------------------------------ laje
def da_laje(lp, local: str = "", um: str = "tf·m") -> Verificacao:
    """As armaduras da `LajeProcessada` (camadas da maciça, vigotas da treliçada, nervuras da nervurada)."""
    from estructo import resumos_lajes_contencoes as rlc
    colunas = ("Armadura", f"Md ({um}, por metro ou por nervura)", "As nec. (cm²)", "As adot. (cm²)", "Adotada",
               "Situação")
    titulo = f"Laje {lp.nome}" + (f" · {local}" if local else "")
    r = rlc.resumo_da_laje(lp)
    if r.erro:
        return Verificacao(lp.laje_id, titulo, colunas, (), False, (r.erro,))
    linhas = tuple(Linha((a.rotulo, _n(un.de_interna(a.md, "momento", um), 3), _n(a.as_nec), _n(a.as_ef), a.armadura,
                          "Atende" if a.ok else "Não atende"), a.ok) for a in r.armaduras)
    return Verificacao(lp.laje_id, titulo, colunas, linhas, all(x.ok for x in linhas), ())


def dados_da_laje(edificio, pavimento, laje, lp):
    """`lajes.calculadora.DadosLajeIsolada` da laje maciça retangular do modelo (vãos entre os eixos das vigas, cargas por
    área, continuidade com as vizinhas), ou None quando a calculadora não representa a laje (nervurada, treliçada,
    recortada, com furos, capitel ou paredes, ou sem viga em algum lado)."""
    from estructo.lajes import calculadora as cl
    pa = lp.painel
    if (pa is None or lp.trelicada is not None or lp.nervurada is not None or lp.partes or lp.contorno_recortado or pa.furos
            or laje.furos or laje.cargas_lineares or laje.capiteis_macica or len(pa.apoios) < 4
            or any(a.livre or not a.viga_id for a in pa.apoios.values())):
        return None
    vigas = {v.id: v for v in pavimento.vigas}
    alturas = [vigas[a.viga_id].h for a in pa.apoios.values() if a.viga_id in vigas]
    if not alturas:
        return None
    soma = lambda tipo: sum(c.valor for c in laje.cargas if c.natureza == tipo)      # noqa: E731
    continuos = tuple(lado for lado, a in pa.apoios.items() if a.vizinha_id)
    d = cl.DadosLajeIsolada(laje.nome, pa.vao_x, pa.vao_y, pa.h, soma("Permanente"), soma("Variável"),
                            max(a.b for a in pa.apoios.values()), min(alturas), continuos=continuos)
    try:
        d.validar()
    except ValueError:
        return None
    return d


@dataclass(frozen=True)
class LajeDoEdificio:
    """A laje do modelo no lugar da `lajes.calculadora.LajeIsoladaResolvida`: as plantas saem na fôrma do pavimento."""
    projeto: object
    edificio: object
    pavimento: object
    laje: object                        # LajeProcessada

    def plantas(self) -> list:
        """As plantas de armação da laje (positiva primeiro) pelo desenho das lajes do pavimento, só com a região dela."""
        import copy

        from estructo import criterios as cr
        from estructo.aplicacoes import laje_desenho as ld
        from estructo.lajes import dimensionamento as dm
        lp, ed, pav = self.laje, self.edificio, copy.copy(self.pavimento)
        if lp is None or not lp.ok:
            return []
        pav.lajes = [x for x in pav.lajes if x.id == lp.laje_id]
        crit = getattr(self.projeto, "criterios", ()) or ()

        def valor(chave):
            return cr.valor_efetivo(chave, crit, ed.norma, edificio=ed.id, pavimento=pav.id).valor
        return [ld.documento(ed, pav, [lp], face, int(str(valor("lajes_escala_planta")).split(":")[1]),
                             bool(valor("lajes_titulos_forma")), ld.janela_das_lajes(pav))
                for face in (dm.INFERIOR, dm.SUPERIOR) if any(p.face == face for p in lp.armacao.posicoes)]


# ------------------------------------------------------------------------------------------------------- fundações
def das_combinacoes(ident: str, titulo: str, combinacoes, nomes: dict, um: str = "tf·m", uf: str = "tf",
                    ok: bool | None = None, motivos=()) -> Verificacao:
    """Os esforços do processamento na sapata ou no bloco: uma linha por combinação e pilar (`cargas.CombinacaoSapata` ou
    `blocos.cargas.Combinacao`)."""
    colunas = ("Combinação", "Pilar", f"N ({uf})", f"Mx ({um})", f"My ({um})", f"Vx ({uf})", f"Vy ({uf})")
    linhas = []
    for c in combinacoes:
        esforcos = c.esforcos if hasattr(c, "esforcos") else c.carregamento.esforcos
        for pid, e in dict(esforcos).items():
            linhas.append(Linha((c.nome, nomes.get(pid, pid),
                                 *(_n(un.de_interna(v, g, u)) for v, g, u in (
                                     (e.N, "forca", uf), (e.Mx, "momento", um), (e.My, "momento", um),
                                     (e.Vx, "forca", uf), (e.Vy, "forca", uf)))), dados=c.nome))
    return Verificacao(ident, titulo, colunas, tuple(linhas), ok, tuple(motivos))


__all__ = ["LajeDoEdificio", "Linha", "Verificacao", "da_laje", "da_viga", "dados_da_laje", "dados_da_secao_da_viga",
           "dados_do_lance", "das_combinacoes", "do_pilar"]
