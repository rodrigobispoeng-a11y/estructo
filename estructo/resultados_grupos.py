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
    from estructo.fundacoes.muros.motor import estabilidade as es
    muros = {m.id: (m.nome, p.nome, p.id) for p in edificio.pavimentos for m in getattr(p, "muros", None) or []}
    saida = []
    for muro_id, res in r.muros.items():
        nome, local, pav_id = muros.get(muro_id, (muro_id, "", ""))
        a = _Acumulador(MUROS, muro_id, nome, local, pavimento_id=pav_id)
        if res.erro:
            a.piorar(SEM_DIMENSIONAMENTO, res.erro)
        else:
            for parte, estado in (("estabilidade", res.estabilidade.estado), ("dimensionamento",
                                                                              res.dimensionamento.estado)):
                if estado == es.NAO_ATENDE:
                    a.piorar(NAO_ATENDE, parte)
                elif estado == es.NAO_VERIFICADO:
                    a.piorar(SEM_DIMENSIONAMENTO, f"{parte} não verificada")
            a.valores = (res.estabilidade.estado, res.dimensionamento.estado)
        saida.append(a)
    return saida


def _cortinas(edificio, r) -> list:
    from estructo.fundacoes.cortinas.dimensionamento import NAO_ATENDE as C_NAO, NAO_VERIFICADO as C_NV
    cortinas = {c.id: (c.nome, p.nome, p.id) for p in edificio.pavimentos for c in getattr(p, "cortinas", None) or []}
    saida = []
    for cid, res in r.cortinas.items():
        nome, local, pav_id = cortinas.get(cid, (cid, "", ""))
        a = _Acumulador(CORTINAS, cid, nome, local, pavimento_id=pav_id)
        if res.erro:
            a.piorar(SEM_DIMENSIONAMENTO, res.erro)
        elif res.estado == C_NAO:
            a.piorar(NAO_ATENDE, "trecho que não atende")
        elif res.estado == C_NV:
            a.piorar(SEM_DIMENSIONAMENTO, "trecho não verificado")
        for aviso in res.avisos:
            a.piorar(COM_AVISOS, aviso)
        a.valores = (res.estado, len(res.trechos))
        saida.append(a)
    return saida


def _lajes(edificio, r) -> list:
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
                                    (None, None), SEM_DIMENSIONAMENTO, la.erro or ""))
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
                                t.phi_t if t is not None else None, secoes))
    return saida


def faixa(valores) -> tuple[float, float] | None:
    vs = [v for v in valores if v is not None]
    return (min(vs), max(vs)) if vs else None
