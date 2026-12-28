"""As ligações daqui que são componentes do Tekla no «Atualizar pelo Tekla» (TK.5c, D-3334). Sem Qt.

O edifício guarda, de cada componente, a ligação que ele é aqui e os parâmetros que ele tinha quando as duas foram igualadas. Parâmetro a parâmetro:
o que mudou só no Tekla vem, o que mudou só aqui fica, e o que mudou nos dois lados é conflito. A ligação é refeita com os valores novos; os parafusos que
o componente tem, movidos lá, vêm assim. O que a ligação daqui não reproduz é listado, e nada entra em dobro.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.tekla.ligacoes import NA_ESPESSURA, mesma_chapa
from estructo.tekla.receber_componentes import Lido, registro
from estructo.tekla.vinculo import chave_da_peca

ESPESSURAS = ("espessura", "t_mesa", "t_alma", "t_enrijecedor", "perna")
TOL_ESPESSURA, TOL_MEDIDA = 0.05, 0.3                              # mm: do que se mede duas vezes na mesma ligação


@dataclass
class Par:
    """Um componente do Tekla e a ligação daqui; `ligacao` None: foi apagada aqui."""
    guid: str
    lido: Lido
    ligacao: lm.LigacaoMetalica | None
    base: dict | None = None                                       # os parâmetros da última vez em que as duas foram igualadas
    nova: lm.LigacaoMetalica | None = None                         # a ligação com o que veio do Tekla
    texto: str = ""
    igualada: bool = False                                         # o registro passa a ter os parâmetros de agora
    criados: list[str] = field(default_factory=list)               # as peças soltas que vieram com ela
    adotadas: dict[str, str] = field(default_factory=dict)         # chave na ligação → a chapa solta daqui que passa a ser dela

    @property
    def ids(self) -> set[str]:
        """As peças lidas que são da ligação; quando ela não reproduz o componente, todas as dele."""
        f = self.lido.feito
        return set(self.lido.ligacao.criadas.values()) if self.lido.ligacao is not None else {x.id for x in (*f.chapas, *f.parafusos, *f.soldas)}

    @property
    def todas(self) -> set[str]:
        f = self.lido.feito
        return self.ids | {x.id for x in (*f.chapas, *f.parafusos, *f.soldas)}


def conhecidos(edificio) -> set[str]:
    """Os componentes que são, ou já foram, ligações do edifício, pelo registro."""
    return set(edificio.ponte_tekla.get("componentes") or ())


def da_ligacao(plano, x) -> list[str]:
    """Os componentes do modelo aberto que o registro diz que são esta ligação."""
    guardados = (plano.e.ponte_tekla.get("componentes") or {}) if plano.conhecidas else {}
    return [g for g, c in guardados.items() if c["ligacao"] == x.id]


def sem_pecas(plano, x) -> bool:
    """O componente da ligação continua no Tekla, mas não faz peça nenhuma."""
    return not plano.tekla.componentes.keys() & (dela := set(da_ligacao(plano, x))) and bool(dela & set(plano.lido.get("componentes") or ()))


def parear(plano) -> list[Par]:
    e = plano.e
    guardados = (e.ponte_tekla.get("componentes") or {}) if plano.conhecidas else {}
    lidos, por_id, pares, tomadas = plano.tekla.componentes, {x.id: x for x in e.ligacoes_metalicas}, [], set()
    for g, c in lidos.items():
        guardado = guardados.get(g)
        if guardado is None:
            continue
        x = por_id.get(guardado["ligacao"])
        if x is not None:
            tomadas.add(x.id)
            pares.append(Par(g, c, x, guardado["parametros"]))
        elif not c.feito.chapas or any(not _aqui(plano, q) for q in c.feito.chapas):       # com todas as chapas aqui, só a ligação se desfez
            pares.append(Par(g, c, None))
    com = {p.guid for p in pares}
    # o componente apagado e posto de novo no Tekla tem outro GUID: a ligação é a que ficou sem o dela
    sem_o_dela = {q["ligacao"]: q["parametros"] for g, q in guardados.items() if g not in lidos and q["ligacao"] in por_id and q["ligacao"] not in tomadas}
    enviadas = {chave_da_peca(d.get("id"))[0] for k in ("pecas", "parafusos", "soldas") for d in plano.tekla.dados.get(k, ())}
    for g, c in lidos.items():
        if g in com:
            continue
        x = _pelas_chapas(plano, c, tomadas) or _pelas_pecas(plano, c, tomadas, sem_o_dela)
        if x is not None and not enviadas & set(x.criadas.values()):
            tomadas.add(x.id)
            pares.append(Par(g, c, x, sem_o_dela.get(x.id)))
    return pares


def _aqui(plano, q) -> list[str]:
    """As chapas daqui que são esta do Tekla: pela peça e, sem ela, pelo lugar."""
    ids = {chave_da_peca(i)[0] for p in plano.tekla.origem.get(q.id, ()) for i in p.dados.get("vinculo") or ()}
    return [c.id for c in plano.e.chapas_metalicas if c.id in ids] or [c.id for c in plano.e.chapas_metalicas if mesma_chapa(q, c, NA_ESPESSURA)]


def soltas(plano, q) -> list[str]:
    """As daqui, fora de ligações, que são esta chapa do Tekla: um enrijecedor que a ligação não reproduz."""
    return [i for i in _aqui(plano, q) if lm.da_peca(plano.e, i) is None]


def _pelas_chapas(plano, c: Lido, tomadas):
    donas = (lm.da_peca(plano.e, i) for q in c.feito.chapas for i in _aqui(plano, q))
    return next((x for x in donas if x is not None and x.id not in tomadas), None)


def _pelas_pecas(plano, c: Lido, tomadas, sem_o_dela):
    """Entre as mesmas peças, a viga soldada, que não tem chapa, e a ligação que perdeu o componente; de várias, a mais parecida."""
    if c.ligacao is None:
        return None
    tipo, pecas = c.ligacao.tipo, {plano.daqui_do_lido(i) for i in c.ligacao.pecas}
    la = lm.conferir(tipo, c.ligacao.parametros)
    candidatas = [x for x in plano.e.ligacoes_metalicas if x.tipo == tipo and set(x.pecas) == pecas and x.id not in tomadas and (
        x.id in sem_o_dela or tipo == lm.VIGA_SOLDADA)]

    def diferencas(x):
        antes = {**lm.padroes(tipo), **(sem_o_dela.get(x.id) or x.parametros)}
        return sum(_difere(p, antes[p.chave], la[p.chave]) for p in lm.PARAMETROS[tipo])
    return min(candidatas, key=diferencas, default=None)


def comparar(plano, par: Par, parado: bool) -> None:
    """Decide o que vem de um componente. `parado`: as peças dele são as da ligação daqui, ou estão no Tekla como quando entraram; é o que se sabe sem
    o registro."""
    meu, x, f = par.ligacao, par.lido.ligacao, par.lido.feito
    if meu is None:
        plano.linhas.append(("Só no Tekla", f"ligação feita com {f.rotulo}: apagada aqui depois de ligada ao Tekla, e continua lá; não volta"))
        return
    if x is None or x.tipo != meu.tipo:
        porque = f"lá ela é {x.tipo.lower()}" if x is not None else par.lido.motivo or "a ligação daqui não faz o que o componente faz"
        plano.linhas.append(("Não veio", f"ligação {meu.nome}: mudou no Tekla ({f.rotulo}), e a daqui fica como estava: {porque}"))
        return
    if {plano.daqui_do_lido(i) for i in x.pecas} != set(meu.pecas):
        plano.linhas.append(("Não veio", f"ligação {meu.nome}: no Tekla ela liga outras peças; mude aqui se for o caso"))
        return
    la, aqui = (lm.conferir(q.tipo, q.parametros) for q in (x, meu))
    if par.base is None and parado:
        par.igualada = True
        return
    ps = [p for p in lm.PARAMETROS[meu.tipo] if p.chave in lm.valendo(meu.tipo, la)]
    if par.base is None:                                           # não se sabe de que lado mudou: o que difere é conflito
        base = la
        ps = [p for p in ps if not _vazio(p, la[p.chave])]
    else:
        base = {**lm.padroes(meu.tipo), **par.base}
        ps = [p for p in ps if _difere(p, base[p.chave], la[p.chave])]
    vem = [p for p in ps if _difere(p, aqui[p.chave], la[p.chave])]
    fica = lm.valendo(meu.tipo, {**aqui, **{p.chave: la[p.chave] for p in vem}})
    # a perna mudada lá não conta na solda que aqui passou a ser de penetração
    if sem_efeito := [p for p in vem if p.chave not in fica]:
        texto = "; ".join(f"{p.rotulo.lower()} {_valor(p, base[p.chave])} → {_valor(p, la[p.chave])}" for p in sem_efeito)
        plano.linhas.append(("Não veio", f"ligação {meu.nome}: mudou no Tekla ({texto}), sem efeito na ligação como está aqui"))
    vem = [p for p in vem if p.chave in fica]
    if not vem:
        par.igualada = True
        return
    # D-4245: na ligação espelhada aqui, o que se mede no Tekla está nos eixos de agora, e o que se conta neles vem junto
    medida = any(getattr(meu, c) for c in lm.DO_ESPELHO) and any(p.chave in lm.NOS_EIXOS for p in vem)
    if medida:
        ps = [p for p in lm.PARAMETROS[meu.tipo] if p.chave in lm.NOS_EIXOS and p.chave in fica and p.chave in lm.valendo(meu.tipo, la)]
        vem += [p for p in ps if p not in vem and _difere(p, aqui[p.chave], la[p.chave])]
    texto = "; ".join(f"{p.rotulo.lower()} {_valor(p, aqui[p.chave])} → {_valor(p, la[p.chave])}" for p in vem)
    valem = lm.valendo(meu.tipo, aqui)                             # a perna guardada de quando a solda era de filete não é mudança daqui
    perdidas = [p for p in lm.PARAMETROS[meu.tipo] if p.chave not in fica]      # mudadas aqui, e sem efeito com o que vem
    if any(p.chave in valem and _difere(p, aqui[p.chave], base[p.chave]) for p in (*vem, *perdidas)):
        plano.conflitos += 1
        plano.linhas.append(("Conflito", f"ligação {meu.nome}: mudou no Tekla ({texto}) e também no Estructo; fica a do Estructo"))
        return
    par.nova, par.texto = copy.deepcopy(meu), texto
    if medida:
        lm.sem_o_espelho(par.nova)
    par.nova.parametros = {**aqui, **{p.chave: la[p.chave] for p in vem}}
    chapas = {c.id: c for c in f.chapas}
    par.adotadas = {k: ids[0] for k, i in x.criadas.items() if k not in meu.criadas and i in chapas and (ids := soltas(plano, chapas[i]))}
    par.nova.criadas = {**par.nova.criadas, **par.adotadas}


def _vazio(p, v) -> bool:
    return p.automatico and v in (None, "", 0)


def _difere(p, a, b) -> bool:
    if _vazio(p, a) or _vazio(p, b):
        return _vazio(p, a) != _vazio(p, b)
    if p.chave == "passos":
        try:
            q, r = (lm.passos(v, 1 if len(str(v).split(";")) == 1 and "*" not in str(v) else _vaos(v)) for v in (a, b))
        except lm.LigacaoInvalida:
            return a != b
        # um valor só vale para todos os vãos
        if len(q) == 1 or len(r) == 1:
            q, r = q * len(r) if len(q) == 1 else q, r * len(q) if len(r) == 1 else r
        return len(q) != len(r) or any(abs(i - j) > TOL_MEDIDA for i, j in zip(q, r))
    if p.grandeza:
        return abs(float(a) - float(b)) > (TOL_ESPESSURA if p.chave in ESPESSURAS else TOL_MEDIDA)
    return a != b


def _vaos(texto) -> int:
    return sum(int(n) if (n := t.strip().lower().replace("x", "*").rpartition("*")[0]).isdigit() else 1 for t in str(texto).split(";"))


def _valor(p, v) -> str:
    if _vazio(p, v):
        return "automático"
    if isinstance(v, bool):
        return "sim" if v else "não"
    return f"{v:g} mm" if p.grandeza else f"{v} mm" if p.chave == "passos" else str(v)


def aplicar(plano, dif: cmd.Diferenca) -> cmd.Diferenca:
    """A alteração com as ligações mudadas refeitas sobre o edifício como ele fica; a que não se faz com os valores novos fica como estava."""
    for par in plano.componentes:
        if par.nova is not None:
            nome = par.ligacao.nome
            try:
                com = _sem_as_soldas(plano, par, dif)
                feito = lm.lancar(lm._depois(plano.e, com), par.nova)  # noqa: SLF001
            except cmd.ComandoRecusado as erro:
                plano.linhas.append(("Não veio", f"ligação {nome}: no Tekla mudou ({par.texto}), e aqui não se faz: {erro}"))
                saem = {c.objeto.nome for c in dif.criados if c.id in par.criados}
                plano.linhas = [q for q in plano.linhas if not (q[0] == "Cria" and q[1].split(" ", 1)[-1] in saem)]
                plano.nascidos = [q for q in plano.nascidos if q[1] not in par.criados]
                dif = cmd.Diferenca(dif.descricao, dif.edificio_id, tuple(c for c in dif.criados if c.id not in par.criados), dif.alterados, dif.apagados)
                par.nova = None
            else:
                dif = cmd.Diferenca(dif.descricao, dif.edificio_id, *lm._somar(plano.e, com, feito.criados, feito.alterados, feito.apagados))  # noqa: SLF001
                par.nova = next((c.depois for c in feito.alterados if c.id == par.nova.id), par.nova)
                par.igualada = True
                plano.linhas.append(("Muda", f"ligação {nome}: {par.texto}"))
        _ligar_as_chapas(plano, par)
    return dif


def _sem_as_soldas(plano, par: Par, dif: cmd.Diferenca) -> cmd.Diferenca:
    """As soldas das chapas soltas que passam a ser da ligação saem: ela faz as dela."""
    chapas, ja = set(par.adotadas.values()), {c.id for c in dif.apagados}
    dela = chapas | set(par.nova.pecas)
    saem = [cmd.Entrada(s.id, "SoldaMetalica", "", k, s) for k, s in enumerate(plano.e.soldas_metalicas)
            if s.id not in ja and chapas & set(s.ids) and set(s.ids) <= dela]
    fora = {c.id for c in saem}
    return cmd.Diferenca(dif.descricao, dif.edificio_id, dif.criados, tuple(c for c in dif.alterados if c.id not in fora), (*dif.apagados, *saem))


def _ligar_as_chapas(plano, par: Par) -> None:
    """As chapas do componente passam a ser, no registro, as da ligação daqui."""
    from estructo.tekla.atualizar import _Item
    if not par.igualada:
        return
    aqui = (par.nova or par.ligacao).criadas
    chapas = {c.id: c for c in par.lido.feito.chapas}
    for chave, i in par.lido.ligacao.criadas.items():
        if i in chapas and chave in aqui:
            plano.juntas.append((_Item("ChapaMetalica", chapas[i], None, (aqui[chave], ""), []),
                                 [_Item("ChapaMetalica", chapas[i], None, None, plano.tekla.origem[i])]))


def registros(plano, saem: set[str]) -> dict:
    """{componente: o que o edifício guarda dele}, depois de aplicada a alteração."""
    saida = dict(plano.e.ponte_tekla.get("componentes") or {}) if plano.conhecidas else {}
    novos = {p.guid: registro(p.ligacao.id, p.lido.ligacao) for p in plano.componentes if p.igualada}
    delas = {c["ligacao"] for c in novos.values()}
    saida = {**{g: c for g, c in saida.items() if c["ligacao"] not in delas}, **novos}
    saida.update((g, registro(i, x)) for g, i, x in plano.ligacoes_novas)
    return {g: c for g, c in saida.items() if c["ligacao"] not in saem}
