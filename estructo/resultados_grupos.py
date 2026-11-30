"""Validação dos resultados por grupo de elementos depois do processamento global (frente «Apresentação dos
resultados», R.1). Sem Qt.

Pedido do Eng. Rodrigo (28/11/2026, 11h29 Cuiabá): «depois do processamento global, cada grupo de elementos precisa ser
validado: vigas, pilares, lajes, muro de arrimo, etc.» Decisão no cartão (28/11, 11h33): painel por grupo com o aceite
do engenheiro; a emissão avisa o grupo não conferido (não bloqueia). Modelo de apresentação: os relatórios de grupo do
TQS (uma linha por elemento, faixas com barra, «Não ok» em vermelho, elemento clicável com a página dele e seta de
voltar), capturas em `privado/REF-RESUMO/`.

Este módulo só lê o que cada processamento já validado devolveu (`execucao_global.ResultadoGlobal`), as ocorrências do
global (`relatorio_global.ocorrencias`) e a Central de avisos; não calcula esforço nem armadura. Para cada grupo:

- a situação de cada elemento (`NAO_ATENDE`, `SEM_DIMENSIONAMENTO`, `COM_AVISOS`, `ATENDE`) com os motivos;
- a assinatura do grupo (hash dos resultados mostrados), que guarda o aceite: o aceite vale enquanto a assinatura do
  novo processamento for a mesma; mudou o resultado, o grupo volta a «não conferido» (`estado_conferencia`).

As grandezas derivadas da página dos pilares (σd = Nd/Ac e ν = Nd/(Ac·fcd), NBR 6118:2023, 15.8.2; ρ = As/Ac,
17.3.5.3) são só divisões dos valores que o dimensionamento já usou (Nd da seção verificada, Ac e fcd da seção, As do
arranjo).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

ATENDE, COM_AVISOS, NAO_ATENDE, SEM_DIMENSIONAMENTO = "Atende", "Atende com avisos", "Não atende", "Sem dimensionamento"
ORDEM_SITUACAO = (NAO_ATENDE, SEM_DIMENSIONAMENTO, COM_AVISOS, ATENDE)        # do pior ao melhor

VIGAS, PILARES, LAJES, SAPATAS, BLOCOS, MUROS, CORTINAS = (
    "vigas", "pilares", "lajes", "sapatas", "blocos", "muros", "cortinas")
TITULOS = {VIGAS: "Vigas", PILARES: "Pilares", LAJES: "Lajes", SAPATAS: "Sapatas", BLOCOS: "Blocos sobre estacas",
           MUROS: "Muros de arrimo", CORTINAS: "Cortinas"}
ORDEM_GRUPOS = (VIGAS, PILARES, LAJES, SAPATAS, BLOCOS, MUROS, CORTINAS)

NAO_CONFERIDO, CONFERIDO, RESULTADO_MUDOU = "Não conferido", "Conferido", "Conferido antes; o resultado mudou"


def pior(*situacoes: str) -> str:
    return min(situacoes, key=ORDEM_SITUACAO.index)


@dataclass(frozen=True)
class ElementoConferido:
    grupo: str
    elemento_id: str
    nome: str
    local: str                       # pavimento («» para o pilar, que atravessa o edifício)
    situacao: str
    motivos: tuple[str, ...] = ()
    pavimento_id: str = ""
    valores: tuple = ()              # o que entra na assinatura (os números mostrados)


@dataclass(frozen=True)
class GrupoConferido:
    chave: str
    elementos: tuple[ElementoConferido, ...]
    erros: tuple[str, ...] = ()      # passo do grupo que não rodou (grelha que não resolve, pórtico que não monta)

    @property
    def titulo(self) -> str:
        return TITULOS[self.chave]

    def contagem(self) -> dict[str, int]:
        return {s: sum(1 for e in self.elementos if e.situacao == s) for s in ORDEM_SITUACAO}

    @property
    def situacao(self) -> str:
        if self.erros:
            return NAO_ATENDE
        return pior(*(e.situacao for e in self.elementos)) if self.elementos else ATENDE

    @property
    def assinatura(self) -> str:
        dados = [self.chave, list(self.erros),
                 [[e.elemento_id, e.situacao, list(e.motivos), _normalizar(e.valores)] for e in self.elementos]]
        return hashlib.sha1(json.dumps(dados, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def _normalizar(v):
    """Números com 6 algarismos significativos (o ruído de ponto flutuante não desfaz o aceite)."""
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return float(f"{float(v):.6g}")
    if isinstance(v, (list, tuple)):
        return [_normalizar(x) for x in v]
    return str(v)


# ------------------------------------------------------------------------------------------------ elementos
@dataclass
class _Acumulador:
    grupo: str
    elemento_id: str
    nome: str
    local: str
    situacao: str = ATENDE
    motivos: list = field(default_factory=list)
    pavimento_id: str = ""
    valores: tuple = ()

    def piorar(self, situacao: str, motivo: str | None = None) -> None:
        self.situacao = pior(self.situacao, situacao)
        if motivo and motivo not in self.motivos:
            self.motivos.append(motivo)

    def congelar(self) -> ElementoConferido:
        return ElementoConferido(self.grupo, self.elemento_id, self.nome, self.local, self.situacao,
                                 tuple(self.motivos), self.pavimento_id, self.valores)


def _seguro(funcao, *args) -> tuple:
    try:
        return tuple(funcao(*args))
    except Exception:                      # noqa: BLE001 (a linha é só para a assinatura; o elemento continua)
        return ()


def _vigas(edificio, r, nomes) -> tuple[list, list]:
    saida, erros = [], []
    for pav_id, erro in r.erros_vigas.items():
        erros.append(f"{nomes.get(pav_id, pav_id)}: grelha não resolvida ({erro})")
    for pav_id, proc in r.vigas.items():
        for vp in proc.vigas.values():
            a = _Acumulador(VIGAS, vp.viga_id, vp.nome, nomes.get(pav_id, pav_id), pavimento_id=pav_id)
            if not vp.ok:
                a.piorar(SEM_DIMENSIONAMENTO, f"não dimensionada ({vp.erro})")
            else:
                d = vp.dimensionamento
                if not all(s.resultado.ok for s in d.flexao):
                    a.piorar(NAO_ATENDE, "flexão")
                if not all(t.cortante.ok for t in d.cortante):
                    a.piorar(NAO_ATENDE, "cortante")
                if not all(t.torcao is None or t.torcao.ok for t in d.cortante):
                    a.piorar(NAO_ATENDE, "torção")
                if not all(f.ok_borda and (f.armadura is None or f.armadura.ok) for f in d.furos):
                    a.piorar(NAO_ATENDE, "furos")
                for f in vp.flechas:
                    if not f.ok:
                        a.piorar(NAO_ATENDE, f"flecha do vão {f.indice}")
                a.valores = (tuple((s.rotulo, s.md, s.resultado.as_calc, s.resultado.as_adotada) for s in d.flexao),
                             tuple((t.vao, t.vsd) for t in d.cortante),
                             tuple((f.indice, f.a_verif, f.lim) for f in vp.flechas))
            for aviso in vp.avisos:
                a.piorar(COM_AVISOS, aviso)
            saida.append(a)
    return saida, erros


def _pilares(edificio, r) -> list:
    from estructo.pilares import processamento as pp
    saida = []
    for p in r.pilares.ordenados() if hasattr(r.pilares, "ordenados") else r.pilares.pilares.values():
        a = _Acumulador(PILARES, p.pilar_id, p.nome, "")
        for la in p.lances:
            if la.erro:
                a.piorar(SEM_DIMENSIONAMENTO, f"lance {la.nivel}: {la.erro}")
            elif not la.ok:
                pend = "; ".join(getattr(la.resultado, "pendencias", None) or []) or "dimensionamento não atende"
                a.piorar(NAO_ATENDE, f"lance {la.nivel}: {pend}")
        for aviso in p.avisos:
            a.piorar(COM_AVISOS, aviso)
        a.valores = tuple(_seguro(pp.linha, p, la) for la in p.lances)
        saida.append(a)
    return saida


def _sapatas(edificio, r, nomes) -> list:
    from estructo.fundacoes.sapatas import processamento as ps
    saida = []
    itens = list(r.sapatas.sapatas.values()) + list(getattr(r.sapatas, "corridas", {}).values())
    for s in itens:
        a = _Acumulador(SAPATAS, s.sapata_id, s.nome, nomes.get(s.pavimento_id, ""), pavimento_id=s.pavimento_id)
        res = getattr(s, "resultado", None)
        if res is None or getattr(res, "erro", None):
            a.piorar(SEM_DIMENSIONAMENTO, s.erro or "sem cálculo")
        elif not s.ok:
            falhas = [t for t, v in (("tensão no solo", getattr(res, "solo_atende", None)),
                                     ("flexão", getattr(res, "flexao_atende", None)),
                                     ("cortante", getattr(res, "cortante_atende", None)),
                                     ("punção", getattr(res, "puncao_atende", None))) if v is False]
            a.piorar(NAO_ATENDE, "não atende: " + (", ".join(falhas) if falhas else (s.erro or "verificação")))
        a.valores = _seguro(ps.linha, edificio, s)
        saida.append(a)
    for va in getattr(r.sapatas, "alavancas", {}).values():
        a = _Acumulador(SAPATAS, getattr(va, "alavanca_id", va.nome), va.nome, "")
        if not va.ok:
            a.piorar(SEM_DIMENSIONAMENTO, f"viga alavanca sem dimensionamento ({va.erro})")
        saida.append(a)
    return saida


def _blocos(edificio, r, nomes) -> list:
    from estructo import avisos as av
    from estructo.fundacoes.blocos import processamento as pb
    saida = []
    for b in r.blocos.blocos.values():
        a = _Acumulador(BLOCOS, b.bloco_id, b.nome, nomes.get(b.pavimento_id, ""), pavimento_id=b.pavimento_id)
        if getattr(b, "resultado", None) is None:
            a.piorar(SEM_DIMENSIONAMENTO, b.erro or "sem cálculo")
        elif not b.ok:
            try:
                motivos = [f"{x.codigo} {x.mensagem}" for x in b.avisos_central()
                           if x.gravidade in (av.ERRO, av.ERRO_GRAVE)]
            except Exception:                    # noqa: BLE001
                motivos = []
            a.piorar(NAO_ATENDE, "; ".join(motivos) or b.erro or "o bloco não atende")
        a.valores = _seguro(pb.linha, edificio, b)
        saida.append(a)
    return saida


def _muros(edificio, r) -> list:
    """R.4: a situação de cada muro pelo resumo da estabilidade e do dimensionamento (`resumos_lajes_contencoes`)."""
    from estructo import resumos_lajes_contencoes as rlc
    from estructo.fundacoes.muros.motor import estabilidade as es
    muros = {m.id: (m, p.nome, p.id) for p in edificio.pavimentos for m in getattr(p, "muros", None) or []}
    saida = []
    for muro_id, res in r.muros.items():
        muro, local, pav_id = muros.get(muro_id, (None, "", ""))
        a = _Acumulador(MUROS, muro_id, muro.nome if muro is not None else muro_id, local, pavimento_id=pav_id)
        if res.erro:
            a.piorar(SEM_DIMENSIONAMENTO, res.erro)
        else:
            rm = rlc.resumo_do_muro(muro, res)
            for parte, estado, lista in (("estabilidade", res.estabilidade.estado, rm.estabilidade),
                                         ("dimensionamento", res.dimensionamento.estado, rm.dimensionamento)):
                if estado == es.NAO_ATENDE:
                    falhas = list(dict.fromkeys(v.nome for v in lista if v.estado == es.NAO_ATENDE))
                    a.piorar(NAO_ATENDE, f"{parte}: " + ", ".join(falhas) if falhas else parte)
                elif estado == es.NAO_VERIFICADO:
                    a.piorar(SEM_DIMENSIONAMENTO, f"{parte} não verificada")
            for aviso in rm.avisos:
                a.piorar(COM_AVISOS, aviso)
            a.valores = (res.estabilidade.estado, res.dimensionamento.estado,
                         tuple((v.etapa, v.nome, v.estado, v.eta) for v in rm.estabilidade),
                         tuple((v.parte, v.nome, v.estado, v.eta) for v in rm.dimensionamento),
                         tuple((x.posicao, x.texto) for x in rm.armaduras))
        saida.append(a)
    return saida


def _cortinas(edificio, r) -> list:
    from estructo import resumos_lajes_contencoes as rlc
    from estructo.fundacoes.cortinas.dimensionamento import NAO_ATENDE as C_NAO, NAO_VERIFICADO as C_NV
    cortinas = {c.id: (c, p.nome, p.id) for p in edificio.pavimentos for c in getattr(p, "cortinas", None) or []}
    saida = []
    for cid, res in r.cortinas.items():
        cortina, local, pav_id = cortinas.get(cid, (None, "", ""))
        a = _Acumulador(CORTINAS, cid, cortina.nome if cortina is not None else cid, local, pavimento_id=pav_id)
        if res.erro:
            a.piorar(SEM_DIMENSIONAMENTO, res.erro)
        else:
            rc = rlc.resumo_da_cortina(cortina, res)
            for t in rc.trechos:
                falhas = list(dict.fromkeys(v.nome for v in t.verificacoes if v.estado == C_NAO))
                if t.estado == C_NAO:
                    a.piorar(NAO_ATENDE, f"trecho {t.nome}: " + (", ".join(falhas) or "não atende"))
                elif t.estado == C_NV:
                    a.piorar(SEM_DIMENSIONAMENTO, f"trecho {t.nome} não verificado")
            if not rc.trechos:
                a.piorar(SEM_DIMENSIONAMENTO, "trecho não verificado")
            a.valores = (res.estado, tuple((t.nome, t.n_estacas, t.ficha, t.armadura, t.md, t.vd, t.delta, t.estado)
                                           for t in rc.trechos))
        for aviso in res.avisos:
            a.piorar(COM_AVISOS, aviso)
        saida.append(a)
    return saida


def _lajes(edificio, r) -> list:
    """R.4: com o processamento das lajes guardado pelo detalhamento (`ResultadoGlobal.lajes`), a situação de cada laje
    pelas armaduras (As,nec ≤ As,ef) e os avisos; sem ele (resultado antigo), só a lista das lajes detalhadas."""
    from estructo import resumos_lajes_contencoes as rlc
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    calculadas = getattr(r, "lajes", None) or {}
    if calculadas:
        saida = []
        for pav_id, proc in calculadas.items():
            for lp in proc.lajes.values():
                a = _Acumulador(LAJES, lp.laje_id, lp.nome, nomes.get(pav_id, pav_id), pavimento_id=pav_id)
                rl = rlc.resumo_da_laje(lp, pav_id)
                if rl.erro and "não cabe" in rl.erro:          # Md acima do limite da armadura simples: reprova
                    a.piorar(NAO_ATENDE, rl.erro)
                elif rl.erro:
                    a.piorar(SEM_DIMENSIONAMENTO, rl.erro)
                else:
                    falhas = [x.rotulo for x in rl.armaduras if not x.ok]
                    if falhas:
                        a.piorar(NAO_ATENDE, "armadura insuficiente: " + ", ".join(falhas))
                    a.valores = (rl.tipo, rl.h, tuple((x.rotulo, x.md, x.as_nec, x.as_ef, x.armadura)
                                                      for x in rl.armaduras))
                for aviso in rl.avisos:
                    a.piorar(COM_AVISOS, aviso)
                saida.append(a)
        return saida
    if "lajes" not in (r.tipos_detalhados or ()):
        return []
    saida = []
    for pav in edificio.pavimentos:
        for laje in getattr(pav, "lajes", None) or []:
            saida.append(_Acumulador(LAJES, laje.id, laje.nome, pav.nome, pavimento_id=pav.id))
    return saida


# etapa da ocorrência (título do passo ou rótulo do detalhamento) → grupo
def _grupo_da_etapa(etapa: str) -> str | None:
    e = etapa.lower()
    for chave, prefixo in ((VIGAS, "vigas"), (PILARES, "pilares"), (LAJES, "lajes"), (SAPATAS, "sapatas"),
                           (BLOCOS, "blocos"), (MUROS, "muros"), (CORTINAS, "cortinas"), (VIGAS, "grelhas")):
        if e.startswith(prefixo):
            return chave
    return None


def grupos(edificio, r, central=None) -> list[GrupoConferido]:
    """Os grupos que o processamento `r` trouxe, na ordem do Eng. Rodrigo (vigas, pilares, lajes, fundações, muros),
    cada um com os seus elementos e a situação."""
    from estructo import avisos as av
    from estructo import execucao_global as eg
    from estructo import relatorio_global as rg
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    por_grupo: dict[str, list[_Acumulador]] = {}
    erros: dict[str, list[str]] = {}
    if r.vigas or r.erros_vigas:
        por_grupo[VIGAS], erros[VIGAS] = _vigas(edificio, r, nomes)
    if r.pilares is not None:
        por_grupo[PILARES] = _pilares(edificio, r)
    lajes = _lajes(edificio, r)
    if lajes:
        por_grupo[LAJES] = lajes
    if r.sapatas is not None:
        por_grupo[SAPATAS] = _sapatas(edificio, r, nomes)
    if r.blocos is not None:
        por_grupo[BLOCOS] = _blocos(edificio, r, nomes)
    if r.muros:
        por_grupo[MUROS] = _muros(edificio, r)
    if r.cortinas:
        por_grupo[CORTINAS] = _cortinas(edificio, r)
    for passo, grupo in ((eg.PORTICO, PILARES), (eg.PILARES, PILARES), (eg.SAPATAS, SAPATAS), (eg.BLOCOS, BLOCOS),
                         (eg.VIGAS, VIGAS)):
        if passo in r.erros:
            por_grupo.setdefault(grupo, [])
            erros.setdefault(grupo, []).append(f"{eg.TITULOS[passo]}: {r.erros[passo]}")

    # ocorrências do global (o mesmo texto da janela de ocorrências) e a Central, por elemento
    try:
        ocorrencias = rg.ocorrencias(edificio, r)
    except Exception:                            # noqa: BLE001 (a lista é complemento; os elementos já têm o estado)
        ocorrencias = []
    situacao_da = {rg.ERRO: NAO_ATENDE, rg.SEM_DIMENSIONAMENTO: SEM_DIMENSIONAMENTO, rg.AVISO: COM_AVISOS}
    for o in ocorrencias:
        g = _grupo_da_etapa(o.etapa)
        if g is None or g not in por_grupo or not o.elemento:
            continue
        for a in por_grupo[g]:
            if a.nome == o.elemento and (not a.local or o.local in (a.local, "Edifício") or g == PILARES):
                s = situacao_da[o.gravidade]
                if s == NAO_ATENDE and a.situacao == SEM_DIMENSIONAMENTO:
                    continue                      # o erro do cálculo já está nos motivos
                a.piorar(s, o.mensagem)
    if central is not None:
        for lista in por_grupo.values():
            for a in lista:
                for x in central.avisos(elemento_id=a.elemento_id):
                    s = NAO_ATENDE if x.gravidade in (av.ERRO, av.ERRO_GRAVE) else COM_AVISOS
                    if s == NAO_ATENDE and a.situacao == SEM_DIMENSIONAMENTO:
                        continue
                    a.piorar(s, f"{x.codigo}: {x.mensagem}")
    from estructo.desenho.montagem import chave_natural
    saida = []
    for chave in ORDEM_GRUPOS:
        if chave not in por_grupo:
            continue
        elementos = sorted((a.congelar() for a in por_grupo[chave]),
                           key=lambda e: (e.local, chave_natural(e.nome)))
        saida.append(GrupoConferido(chave, tuple(elementos), tuple(erros.get(chave, ()))))
    return saida


# ------------------------------------------------------------------------------------------------ aceite
def estado_conferencia(registro, grupo: GrupoConferido) -> tuple[str, dict | None]:
    """(estado, registro do aceite) do grupo: conferido só com a mesma assinatura do resultado mostrado."""
    reg = (getattr(registro, "conferencias", None) or {}).get(grupo.chave)
    if not reg:
        return NAO_CONFERIDO, None
    return (CONFERIDO if reg.get("assinatura") == grupo.assinatura else RESULTADO_MUDOU), reg


def marcar_conferido(registro, grupo: GrupoConferido, data: str, responsavel: str = "") -> None:
    registro.conferencias = {**(getattr(registro, "conferencias", None) or {}),
                             grupo.chave: {"assinatura": grupo.assinatura, "data": data, "responsavel": responsavel,
                                           "situacao": grupo.situacao}}


def desmarcar(registro, chave: str) -> None:
    c = dict(getattr(registro, "conferencias", None) or {})
    c.pop(chave, None)
    registro.conferencias = c


def nao_conferidos(registro) -> list[str]:
    """Títulos dos grupos do último processamento sem aceite válido (para o aviso da emissão). Sem o processamento
    guardado só se sabe o que foi aceito: a lista sai dos grupos registrados em `registro.grupos_processados`."""
    feitos = getattr(registro, "grupos_processados", None) or {}
    conf = getattr(registro, "conferencias", None) or {}
    return [TITULOS.get(k, k) for k, assin in feitos.items() if (conf.get(k) or {}).get("assinatura") != assin]


def aviso_de_emissao(registro) -> str:
    """R.1b (decisão do Eng. Rodrigo por cartão, 28/11/2026: a emissão AVISA quando um grupo não foi conferido, sem
    bloquear): o texto do aviso, ou "" quando todos os grupos do último processamento têm aceite válido."""
    faltam = nao_conferidos(registro)
    if not faltam:
        return ""
    lista = faltam[0] if len(faltam) == 1 else ", ".join(faltam[:-1]) + " e " + faltam[-1]
    plural = "Grupos ainda não conferidos" if len(faltam) > 1 else "Grupo ainda não conferido"
    return f"{plural} no último processamento: {lista}. A emissão segue; confira nos Relatórios."


def registrar_grupos(registro, lista: list[GrupoConferido]) -> None:
    """Guarda a assinatura de cada grupo do último processamento (o aceite se compara com ela depois de reabrir)."""
    registro.grupos_processados = {g.chave: g.assinatura for g in lista}


# ------------------------------------------------------------------------------------------------ pilares
@dataclass(frozen=True)
class LancePilar:
    numero: int                  # 1 = o mais baixo (como o TQS)
    nivel: str
    secao: str                   # «20X50»
    area: float | None           # m², Ac
    n_barras: int | None
    bitola: float | None         # mm
    as_: float | None            # m²
    rho: float | None            # As/Ac
    nu: float | None             # Nd/(Ac·fcd)
    sigma: float | None          # kPa, Nd/Ac
    aproveitamento: float | None
    estribo: str
    vsd_vrd2: tuple[float | None, float | None]      # VSd/VRd2 em x e em y
    situacao: str
    motivo: str = ""
    esbeltez: tuple = ()         # (λx, λy) do dimensionamento
    metodo: str = ""             # chave de `pilares.calculadora.METODOS_2A_ORDEM`
    contornos: tuple = ()        # croqui: polígonos da seção (m, sistema da seção)
    barras: tuple = ()           # croqui: (x, y, φ mm) das barras do arranjo
    phi_t: float | None = None   # mm, estribo
    secoes: tuple = ()           # análise local: (combinação, estação, Nd kN, Mxd kN·m, Myd kN·m, aproveitamento)
    passos: tuple = ()           # PassoVerificacao, na ordem do cálculo (o passo a passo da página do lance)
    recusados: tuple = ()        # (arranjo em texto, passo que o recusou) dos arranjos mais leves que o adotado


def _cm(v: float) -> str:
    t = f"{v * 100:.1f}"
    return t[:-2] if t.endswith(".0") else t


def lances_do_pilar(p) -> list[LancePilar]:
    """Os lances do pilar, numerados de baixo para cima (lance 1 = o da fundação, como no relatório do TQS)."""
    saida = []
    ordenados = sorted(p.lances, key=lambda la: la.cota_base)
    for k, la in enumerate(ordenados, 1):
        secao = f"{_cm(la.b)}X{_cm(la.h)}"
        if la.erro is not None:
            saida.append(LancePilar(k, la.nivel, secao, None, None, None, None, None, None, None, None, "",
                                    (None, None), SEM_DIMENSIONAMENTO, la.erro or "",
                                    passos=(PassoVerificacao("Dimensionamento do lance", "", "", "", None, False,
                                                             _virgula(la.erro or "sem cálculo")),)))
            continue
        r = la.resultado
        esc = r.escolha
        area = esc.secao.momentos_de_area()[0]
        fcd = esc.secao.concreto.fcd
        vs = esc.resultado.verificadas
        nd = max(v.secao.n for v in vs)                         # kN, compressão positiva
        arr = esc.arranjo
        t = r.transversal
        estribo = f"ø{t.phi_t:g} c/{t.s / 10:g}".replace(".", ",") if t is not None and t.phi_t is not None else ""
        rel = tuple((c.vsd / c.vrd2 if c is not None and c.vrd2 else None) for c in (r.cortante_x, r.cortante_y))
        situacao = ATENDE if r.ok else NAO_ATENDE
        motivo = "" if r.ok else "; ".join(r.pendencias or ["verificação"])
        contornos = tuple(tuple((float(x), float(y)) for x, y in c) for c in esc.secao.contornos)
        barras = tuple((float(b.x), float(b.y), float(b.bitola_mm)) for b in esc.secao.barras)
        secoes = tuple((v.secao.combinacao, v.secao.estacao, float(v.secao.n), float(v.secao.mx), float(v.secao.my),
                        float(v.aproveitamento)) for v in vs)
        saida.append(LancePilar(k, la.nivel, secao, area, arr.n_barras, arr.bitola_mm, arr.area, r.taxa,
                                nd / (area * fcd), nd / area, max(v.aproveitamento for v in vs), estribo,
                                rel, situacao, motivo, tuple(getattr(r, "esbeltez", ()) or ()),
                                getattr(r, "metodo", "") or "", contornos, barras,
                                t.phi_t if t is not None else None, secoes, passos_do_lance(r),
                                tuple((_texto_arranjo(a), _virgula(m)) for a, m in esc.recusados)))
    return saida


def faixa(valores) -> tuple[float, float] | None:
    vs = [v for v in valores if v is not None]
    return (min(vs), max(vs)) if vs else None


# --------------------------------------------------------------------------------------------- vigas (R.2)
@dataclass(frozen=True)
class SecaoVigaRel:
    """Uma seção de cálculo da flexão (o positivo de cada vão, o negativo de cada apoio), como o dimensionamento a deu."""
    rotulo: str                  # «Vão 1», «Apoio P2»
    md: float                    # kN·m, com sinal (negativo traciona em cima)
    as_calc: float               # cm²
    as_min: float                # cm²
    as_adot: float               # cm², max(As,calc; As,mín)
    as_comp: float               # cm², armadura de compressão (dupla)
    rho: float                   # (As + As′)/Ac (17.3.5.2.4)
    x_d: float
    dominio: str
    ok: bool


@dataclass(frozen=True)
class VaoVigaRel:
    """Um vão: cortante/torção do trecho e a flecha (ELS-DEF)."""
    indice: int
    balanco: bool
    livre: float                 # m, ℓ0 entre faces
    vsd: float | None            # kN
    vrd2: float | None           # kN
    estribo: str                 # «2 ramos Ø5 c/15»
    asw: float | None            # cm²/m, todos os ramos, adotada
    tsd: float | None            # kN·m
    torcao: float | None         # interação das bielas com torção (≤ 1), None sem torção
    cortante_ok: bool
    vao_ef: float | None = None  # m, ℓ da flecha
    flecha: float | None = None  # m, a verificada (at − contraflecha quando compensável)
    flecha_lim: float | None = None
    flecha_den: int | None = None
    flecha_ok: bool | None = None

    @property
    def vsd_vrd2(self) -> float | None:
        return self.vsd / self.vrd2 if self.vsd is not None and self.vrd2 else None

    @property
    def flecha_rel(self) -> float | None:
        return self.flecha / self.flecha_lim if self.flecha is not None and self.flecha_lim else None


@dataclass(frozen=True)
class ResumoViga:
    viga_id: str
    nome: str
    secao: str                   # «20X50» (a predominante; «variável» quando a viga muda de seção)
    comprimento: float           # m, eixo
    secoes: tuple = ()           # SecaoVigaRel
    vaos: tuple = ()             # VaoVigaRel
    erro: str | None = None

    @property
    def rho_max(self) -> float | None:
        return max((s.rho for s in self.secoes), default=None)

    @property
    def vsd_vrd2_max(self) -> float | None:
        return max((v.vsd_vrd2 for v in self.vaos if v.vsd_vrd2 is not None), default=None)

    @property
    def flecha_rel_max(self) -> float | None:
        return max((v.flecha_rel for v in self.vaos if v.flecha_rel is not None), default=None)

    @property
    def torcao_max(self) -> float | None:
        return max((v.torcao for v in self.vaos if v.torcao is not None), default=None)


def resumo_da_viga(vp) -> ResumoViga:
    """O que a página da viga mostra, lido de `vigas.processamento.VigaProcessada` (nada é recalculado: ρ e as razões
    são divisões dos valores do dimensionamento)."""
    en = vp.entrada
    secao = f"{_cm(en.b)}X{_cm(en.h)}" if en is not None else "—"
    if en is not None and len({(b, h) for _s, b, h in (en.secoes or ())}) > 1:
        secao += " (variável)"
    comp = float(en.comprimento) if en is not None else 0.0
    d = vp.dimensionamento
    if not vp.ok or d is None:
        return ResumoViga(vp.viga_id, vp.nome, secao, comp, erro=vp.erro or "sem dimensionamento")
    secoes = []
    for s in d.flexao:
        r = s.resultado
        secoes.append(SecaoVigaRel(s.rotulo, float(s.md), float(r.as_calc), float(r.as_min), float(r.as_adotada),
                                   float(r.as_comp), (r.as_adotada + r.as_comp) / r.sec.area, float(r.x_d),
                                   str(r.dominio), bool(r.ok)))
    flechas = {f.indice: f for f in vp.flechas}
    vaos = []
    for v in en.vaos:
        trechos = [t for t in d.cortante if t.vao == v.indice]
        t = max(trechos, key=lambda t: t.cortante.vsd / t.cortante.vrd2 if t.cortante.vrd2 else 0.0, default=None)
        f = flechas.get(v.indice)
        c = t.cortante if t is not None else None
        vaos.append(VaoVigaRel(
            v.indice, v.balanco, float(v.livre),
            float(c.vsd) if c is not None else None, float(c.vrd2) if c is not None else None,
            t.estribos.texto() if t is not None and t.estribos is not None else "",
            t.estribos.total * 100.0 if t is not None and t.estribos is not None else None,     # cm²/cm → cm²/m
            float(t.tsd) if t is not None and t.torcao is not None else None,
            float(t.torcao.interacao) if t is not None and t.torcao is not None else None,
            all(x.cortante.ok and (x.torcao is None or x.torcao.ok) for x in trechos),
            float(f.vao) if f is not None else None, float(f.a_verif) if f is not None else None,
            float(f.lim) if f is not None else None, int(f.lim_den) if f is not None else None,
            bool(f.ok) if f is not None else None))
    return ResumoViga(vp.viga_id, vp.nome, secao, comp, tuple(secoes), tuple(vaos))


# --------------------------------------------------------------------------------------------- passo a passo (R.2)
@dataclass(frozen=True)
class PassoVerificacao:
    """Um passo da verificação do lance, no modelo das memórias por verificação do CYPE 3D (referência do Eng.
    Rodrigo, 28/11/2026): o que se verifica, o item da norma, o valor, o limite, η e o desenvolvimento em texto."""
    titulo: str
    item: str                    # item da NBR 6118:2023
    valor: str
    limite: str
    eta: float | None            # aproveitamento do passo (≤ 1 atende), quando a verificação é desse tipo
    ok: bool
    detalhe: str                 # o desenvolvimento (fórmula com os números), já com vírgula decimal


_NUMERO_PONTO = re.compile(r"(?<![\d.])(\d+)\.(\d+)(?![.\d])")   # 7.36 → 7,36; 17.3.5.3.1 (item) fica


def _virgula(t: str) -> str:
    """Os textos `porque` dos motores usam ponto decimal em parte dos números; a tela usa vírgula."""
    t = str(t)

    def troca(m):
        antes = t[:m.start()]
        if antes.endswith(("(", "Tabela ", "item ", "itens ")):       # referência à norma: (17.2), Tabela 13.1
            return m.group(0)
        return f"{m.group(1)},{m.group(2)}"
    return _NUMERO_PONTO.sub(troca, t)


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _texto_arranjo(a) -> str:
    n = getattr(a, "n_barras", None)
    phi = getattr(a, "bitola_mm", None)
    canto = getattr(a, "bitola_canto_mm", None)
    if n is None or phi is None:
        return str(a)
    t = f"{n} ø{phi:g}".replace(".", ",")
    return t + (f" (cantos ø{canto:g})".replace(".", ",") if canto else "")


# título, unidade e sentido (mín: valor ≥ limite; máx: valor ≤ limite) dos itens do `pilares.verificacao`
_DETALHAMENTO = {
    "17.3.5.3.1": ("Armadura longitudinal mínima", "cm²", "min"),
    "17.3.5.3.2": ("Armadura longitudinal máxima (2·As na emenda)", "cm²", "max"),
    "18.4.2.1 (φ mín)": ("Bitola mínima", "mm", "min"),
    "18.4.2.1 (φ máx)": ("Bitola máxima", "mm", "max"),
    "18.4.2.2 (livre mín)": ("Espaçamento livre mínimo entre barras", "mm", "min"),
    "18.4.2.2 (eixos máx)": ("Espaçamento máximo entre eixos", "mm", "max"),
    "18.4.2.2 (vértices)": ("Barra em cada vértice", "", "min"),
}


def _passo_detalhamento(v) -> PassoVerificacao:
    titulo, un, sentido = _DETALHAMENTO.get(v.item, (v.item, "", "max"))
    fator = 1e4 if un == "cm²" else 1.0                     # As vem em m², o «Ac» do 17.3.5.3.2 em fração (2·As/Ac)
    if un:
        casas = 2 if un == "cm²" else 1
        valor, limite = f"{_br(v.valor * fator, casas)} {un}", f"{_br(v.limite * fator, casas)} {un}"
    else:
        valor, limite = f"{v.valor:g}", f"{v.limite:g}"
    if v.item == "18.4.2.2 (vértices)":
        eta = None
    elif sentido == "min":
        eta = v.limite / v.valor if v.valor else None
    else:
        eta = v.valor / v.limite if v.limite else None
    item = v.item.split(" ")[0]
    return PassoVerificacao(titulo, item, valor, limite, None if eta is None else float(eta), bool(v.ok),
                            _virgula(v.porque))


def passos_do_lance(r) -> tuple:
    """O passo a passo do lance, na ordem do cálculo, lido do `ResultadoPilar` (nada é recalculado)."""
    passos = []
    dim = getattr(r, "dimensoes", None)
    if dim is not None:
        passos.append(PassoVerificacao("Dimensões mínimas da seção", "13.2.3", f"{_br(dim.b_min * 100, 1)} cm",
                                       "14 cm (γn = 1 a partir de 19 cm)", None, True, _virgula(dim.porque)))
    esc = r.escolha
    passos += [_passo_detalhamento(v) for v in getattr(esc, "detalhamento", ())]
    if getattr(r, "esbeltez", ()):
        lx, ly = r.esbeltez
        from estructo.pilares.calculadora import METODOS_2A_ORDEM
        passos.append(PassoVerificacao(
            "Esbeltez e 2ª ordem local", "15.8.2", f"λx = {_br(lx, 1)}; λy = {_br(ly, 1)}", "—", None, True,
            f"λ = ℓe/i, i = √(I/A) da seção bruta; método: {METODOS_2A_ORDEM.get(r.metodo, r.metodo)}"))
    vs = esc.resultado.verificadas
    if vs:
        g = max(vs, key=lambda v: v.aproveitamento)
        estacao = {"intermediaria": "intermediária", "max_1a_ordem": "máximo de 1ª ordem",
                   "envoltoria_minima": "envoltória mínima"}.get(g.secao.estacao, g.secao.estacao)
        passos.append(PassoVerificacao(
            "Flexo-compressão oblíqua (seção que governa)", "17.2", f"{_br(g.aproveitamento * 100, 1)} %", "100 %",
            float(g.aproveitamento), bool(g.aproveitamento <= 1.0 + 1e-9),
            f"{g.secao.combinacao}, {estacao}: Nd = {_br(g.secao.n)} kN, Mxd = {_br(g.secao.mx)} kN·m, "
            f"Myd = {_br(g.secao.my)} kN·m (com o momento mínimo, 11.3.3.4.3, e a 2ª ordem local); aproveitamento na "
            f"superfície de interação com N constante; {len(vs)} seções verificadas no lance"))
    t = getattr(r, "transversal", None)
    if t is not None:
        m = t.minimo
        if t.phi_t is not None and m is not None:
            passos.append(PassoVerificacao(
                "Estribos: diâmetro e espaçamento", "18.4.3", f"ø{_br(t.phi_t, 1).replace(',0', '')} c/{_br(t.s / 10, 1).replace(',0', '')}",
                f"ø ≥ {m.phi_t_min:g} mm; s ≤ {_br(m.s_max / 10, 1).replace(',0', '')} cm".replace(".", ","),
                t.s / m.s_max if m.s_max else None, bool(t.phi_t >= m.phi_t_min - 1e-9 and t.s <= m.s_max + 1e-9),
                _virgula(m.porque)))
        for eixo, atr in (("x", "cortante_x"), ("y", "cortante_y")):
            cs = [(c.combinacao, getattr(c, atr)) for c in t.combinacoes]
            if not cs:
                continue
            comb, c = max(cs, key=lambda p: abs(p[1].vsd) / p[1].vrd2 if p[1].vrd2 else 0.0)
            eta = abs(c.vsd) / c.vrd2 if c.vrd2 else None
            passos.append(PassoVerificacao(
                f"Cortante em {eixo}: biela comprimida", "17.4.2.2", f"VSd = {_br(abs(c.vsd), 1)} kN",
                f"VRd2 = {_br(c.vrd2, 1)} kN", None if eta is None else float(eta), bool(c.ok_biela), f"{comb}: " + _virgula(c.porque)))
        tors = [c for c in t.combinacoes if c.torcao is not None or c.torcoes]
        if tors:
            c = max(tors, key=lambda c: max(c.interacao_x, c.interacao_y))
            eta = float(max(c.interacao_x, c.interacao_y))
            passos.append(PassoVerificacao("Torção: interação das bielas", "17.7.2.2", f"{_br(eta * 100, 1)} %",
                                           "100 %", eta, bool(c.ok), f"{c.combinacao}: VSd/VRd2 + TSd/TRd2 em x e em y"))
    for p in getattr(r, "pendencias", None) or []:
        passos.append(PassoVerificacao("Pendência do cálculo", "", "", "", None, False, _virgula(p)))
    return tuple(passos)
