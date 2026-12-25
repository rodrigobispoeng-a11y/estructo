"""No «Enviar ao Tekla», a ligação daqui que é um componente do Tekla muda o componente lá (TK.5d, D-3335). Sem Qt.

As peças dela nunca vão soltas, para os parafusos não dobrarem. O que mudou só aqui, desde que as duas foram igualadas, vai como atributos do componente;
o Tekla o refaz, e a leitura seguinte diz se ele ficou como a ligação daqui. Se não ficou, os atributos voltam ao que eram. O que não tem atributo
conhecido é dito na lista, com o valor, para se mudar lá.
"""
from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, field

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf
from estructo.tekla import perfis as tp
from estructo.tekla.atualizar_componentes import _difere, _valor
from estructo.tekla.ligacoes import mesma_chapa, mesmos_furos, mesmos_parafusos, norma_no_tekla
from estructo.tekla.marca import iguais, marca
from estructo.tekla.receber_componentes import _dados
from estructo.tekla.vinculo import chave_da_peca

LISTAS = ("pecas", "parafusos", "soldas")
DE_CIMA, DO_MEIO = 1, 2                                      # `lbtyp` e `lwtyp`: de onde o componente mede o grupo de parafusos


# --- os atributos dos componentes ---------------------------------------------------------------------------------------
@dataclass
class _Contexto:
    edificio: object
    ligacao: lm.LigacaoMetalica
    catalogo: dict | None

    def encontro(self):
        obra = gl._Obra(self.edificio, self.ligacao)  # noqa: SLF001
        todos = gl._encontros(obra, *self.ligacao.pecas[:2])  # noqa: SLF001
        if len(todos) != 1:
            raise lm.LigacaoInvalida("a viga chega ao apoio em mais de um lugar")
        return todos[0]


def _vaos(v: dict) -> list[float]:
    return lm.passos(v["passos"], v["linhas"] - 1) if v["linhas"] > 1 else []


def _texto(vaos) -> str:
    return " ".join(f"{x:g}" for x in vaos)


def _espessura(v, _c) -> dict:
    return {"tpl1": float(v["espessura"])}


def _aco(v, c) -> dict:
    return {"mat": tp.aco_no_tekla(v["aco"], c.catalogo)}


def _parafuso(v, c) -> dict:
    """O componente só aceita um diâmetro do catálogo, com as casas que ele tem lá."""
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[v["diametro"]][0]
    norma = norma_no_tekla(v["classe"], d, c.catalogo)
    tem = [float(q["diametro"]) for q in (c.catalogo or {}).get("parafusos") or () if q["norma"] == norma and abs(q["diametro"] - d) < 0.5]
    return {"diameter": min(tem, key=lambda x: abs(x - d), default=float(d)), "screwdin": norma}


def _chumbador(v, _c) -> dict:
    from estructo.aco.fabricacao import PARAFUSOS
    return {"diameter": float(PARAFUSOS[v["diametro"]][0])}


def _linhas_do_topo(v, c) -> dict:
    e, vaos = c.encontro(), _vaos(v)
    altura = pf.perfil(e.q.nome).h / e.cos + v["sobra_cima"] + v["sobra_baixo"]
    return {"nb": int(v["linhas"]), "lbd": _texto(vaos), "rb1": float(v["borda"]), "rb2": round(altura - v["borda"] - sum(vaos), 2),
            "lbtyp": DE_CIMA, "lba": round(v["borda"] - v["sobra_cima"], 2)}


def _colunas_do_topo(v, _c) -> dict:
    vaos = [v["gabarito"]] if v["colunas"] == "2" else [v["passo_colunas"], v["gabarito"], v["passo_colunas"]]
    borda = round((v["largura"] - sum(vaos)) / 2, 2)
    return {"nw": int(v["colunas"]), "lwd": _texto(vaos), "rw1": borda, "rw2": borda, "lwtyp": DO_MEIO, "lwa": 0.0}


def _linhas_da_simples(v, _c) -> dict:
    vaos = _vaos(v)
    return {"nb": int(v["linhas"]), "lbd": _texto(vaos), "rb1": float(v["borda"]), "rb2": round(v["altura"] - v["borda"] - sum(vaos), 2),
            "lbtyp": DE_CIMA, "lba": round(v["do_topo"] + v["borda"], 2)}


def _colunas_da_simples(v, c) -> dict:
    e = c.encontro()
    fora = 0.0 if v["entre_mesas"] or not e.em_pe else max(0.0, gl._extensao(e.w, e, e.X)[1])  # noqa: SLF001
    vaos = [v["passo_colunas"]] * (v["colunas"] - 1)
    return {"nw": int(v["colunas"]), "lwd": _texto(vaos), "rw1": round(v["largura"] - fora - v["folga"] - v["borda_h"] - sum(vaos), 2), "lwa": float(v["borda_h"])}


def _placa_da_base(v, _c) -> dict:
    """Os lados vão sempre com os furos: não se sabe se o componente guarda a borda ou o espaçamento."""
    x, y = ([v[p]] * (v[n] - 1) for p, n in (("passo_x", "na_largura"), ("passo_y", "no_comprimento")))
    return {"bpl1": float(v["largura"]), "hpl1": float(v["comprimento"]), "nw": int(v["na_largura"]), "lwd": _texto(x), "nb": int(v["no_comprimento"]),
            "lbd": _texto(y)}


def _dos_dois_lados(v, _c) -> dict:
    return {"tpl1": float(v["espessura"]), "tpl2": float(v["espessura"])}


def _aco_dos_dois_lados(v, c) -> dict:
    aco = tp.aco_no_tekla(v["aco"], c.catalogo)
    return {"mat": aco, "mat2": aco}


PARAFUSO = (("diametro", "classe"), _parafuso)
# os parâmetros da ligação que cada grupo de atributos faz
GRUPOS: dict[str, tuple[tuple[tuple[str, ...], Callable], ...]] = {
    lm.TOPO: ((("espessura",), _espessura), (("aco",), _aco), PARAFUSO, (("linhas", "passos", "borda", "sobra_cima", "sobra_baixo"), _linhas_do_topo),
              (("largura", "colunas", "gabarito", "passo_colunas"), _colunas_do_topo)),
    lm.SIMPLES: ((("espessura",), _espessura), (("aco",), _aco), PARAFUSO, (("linhas", "passos", "borda", "altura", "do_topo"), _linhas_da_simples),
                 (("largura", "colunas", "passo_colunas", "borda_h"), _colunas_da_simples)),
    lm.BASE: ((("espessura",), _espessura), (("aco",), _aco), (("diametro",), _chumbador),
              (("largura", "comprimento", "borda", "na_largura", "no_comprimento", "passo_x", "passo_y"), _placa_da_base)),
    lm.ENRIJECEDORES: ((("espessura",), _dos_dois_lados), (("aco",), _aco_dos_dois_lados)),
}


def em_lista(atributos: dict) -> list[dict]:
    """Com o tipo de cada um: o componente guarda à parte inteiros, medidas e textos."""
    return [{"nome": k, "tipo": "i" if isinstance(x, int) else "d" if isinstance(x, float) else "s", "valor": x} for k, x in atributos.items()]


# --- o que vai ----------------------------------------------------------------------------------------------------------
@dataclass
class Mudanca:
    guid: str
    alvo: lm.LigacaoMetalica                                 # como o componente tem de ficar: o que ele tem com o que mudou só aqui
    pendentes: set[str]                                      # o que mudou no Tekla e ainda não veio
    atributos: dict
    texto: str
    base: dict


@dataclass
class Componentes:
    edificio: object
    dados: dict
    sem_catalogo: dict
    lido: dict                                               # o modelo antes do envio
    ler: Callable[[dict], object]                            # leitura do modelo → componentes, pelo «Atualizar pelo Tekla»
    mudancas: list[Mudanca] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    mudadas: list[str] = field(default_factory=list)
    apagadas: list[str] = field(default_factory=list)

    def anotar(self, dados: dict) -> dict:
        """O envio já casado, com o que se diz das ligações que são componentes."""
        return {**dados, "avisos": [*dados["avisos"], *self.avisos], **{k: sorted({*dados.get(k, ()), *nomes}) for k, nomes in (
            ("mudadas_no_tekla", self.mudadas), ("apagadas_no_tekla", self.apagadas))}}

    def concluir(self, ponte, registro: dict, feito: dict) -> dict:
        """Muda os componentes, depois de gravadas as peças, confere e desfaz o que não ficou como aqui. Devolve o registro com o que foi igualado."""
        if not self.mudancas:
            return registro
        avisos = feito.setdefault("avisos", [])
        try:
            return self._concluir(ponte, registro, feito, avisos)
        except (OSError, ValueError, RuntimeError) as erro:
            avisos.append(f"As mudanças das ligações {', '.join(m.alvo.nome for m in self.mudancas)}, que são componentes do Tekla, não se concluíram: {erro}. "
                          "Confira-as lá.")
            return registro

    def _concluir(self, ponte, registro, feito, avisos) -> dict:
        respostas = _mudar(ponte, {m.guid: em_lista(m.atributos) for m in self.mudancas})
        depois = ponte.ler()
        lidos = self.ler(depois)
        guardados, voltam, iguais_la = dict(registro.get("componentes") or {}), {}, set()
        for m in self.mudancas:
            r, lido = respostas.get(m.guid) or {}, lidos.get(m.guid)
            motivo = r.get("erro") or (None if r.get("mudou") else "o Tekla recusou a mudança") or _diferenca(self.edificio, m, lido)
            if motivo:
                voltam[m.guid] = r.get("antes") or []
                avisos.append(f"Ligação {m.alvo.nome}: a mudança ({m.texto}) não foi, porque {motivo}. O componente voltou ao que era; mude-o no Tekla se for o caso.")
                continue
            feito["componentes"] = feito.get("componentes", 0) + 1
            de_la = lm.conferir(lido.ligacao.tipo, lido.ligacao.parametros)
            iguais_la |= set(m.alvo.pecas)
            guardados[m.guid] = {"ligacao": m.alvo.id, "parametros": {k: m.base[k] if k in m.pendentes else v for k, v in de_la.items()}}
        voltam = {g: antes for g, antes in voltam.items() if antes}
        if voltam:
            desfeitas = _mudar(ponte, voltam)
            for m in self.mudancas:
                if m.guid in voltam and not (desfeitas.get(m.guid) or {}).get("mudou"):
                    avisos.append(f"Ligação {m.alvo.nome}: o Tekla não refez o componente como era; confira-o lá.")
        # a viga que o componente cortou de outro jeito não mudou no Tekla: foi este envio
        antes = {p.get("guid"): marca(p) for p in self.lido["pecas"]}
        pecas = {}
        for p in depois["pecas"]:
            g = p.get("guid")
            guardada = registro["pecas"].get(g) or {}
            if guardada.get("marca") and g in antes and iguais(antes[g], guardada["marca"]) and {chave_da_peca(i)[0] for i in guardada["ids"]} & iguais_la:
                pecas[g] = {**guardada, "marca": marca(p)}
        return {**registro, "pecas": {**registro["pecas"], **pecas}, **({"componentes": guardados} if guardados else {})}


def _mudar(ponte, atributos: dict[str, list[dict]]) -> dict[str, dict]:
    r = ponte.componentes({"componentes": [{"guid": g, "atributos": a} for g, a in atributos.items()]})
    return {q["guid"]: q for q in r["componentes"]}


def preparar(edificio, dados: dict, sem_catalogo: dict, lido: dict, catalogo: dict | None = None, criterios=None, substituir: bool = False) -> Componentes:
    """O envio sem as peças das ligações que são componentes do modelo, ou que foram apagadas lá, e o que muda em cada componente."""
    from estructo.tekla.atualizar import planejar

    def comparar(leitura):
        return planejar(edificio, leitura, catalogo, criterios).plano
    c = Componentes(edificio, dados, sem_catalogo, lido, lambda leitura: comparar(leitura).tekla.componentes)
    if not edificio.ligacoes_metalicas or not (edificio.ponte_tekla.get("componentes") or any(d.get("componente") for k in LISTAS for d in lido.get(k, ()))):
        return c
    plano = comparar(lido)
    ligacoes = {x.id: x for x in edificio.ligacoes_metalicas}
    fora: set[str] = set()
    if not substituir:
        for ident, _texto_ in plano.apagados:
            if ident in ligacoes:
                fora |= set(ligacoes[ident].criadas.values())
                c.apagadas.append(ligacoes[ident].nome)
    for par in plano.componentes:
        if par.ligacao is not None:
            fora |= set(par.ligacao.criadas.values())
            _do_componente(c, plano, par, catalogo, substituir)
    c.dados, c.sem_catalogo = ({**d, **{k: [q for q in d.get(k, ()) if chave_da_peca(q["id"])[0] not in fora] for k in LISTAS}} for d in (dados, sem_catalogo))
    return c


def _do_componente(c: Componentes, plano, par, catalogo, substituir: bool) -> None:
    meu, x = par.ligacao, par.lido.ligacao
    aqui = lm.conferir(meu.tipo, meu.parametros)
    base = None if par.base is None else {**lm.padroes(meu.tipo), **par.base}
    if x is None or x.tipo != meu.tipo or {plano.daqui_do_lido(i) for i in x.pecas} != set(meu.pecas):
        c.mudadas.append(meu.nome)
        return
    la = lm.conferir(x.tipo, x.parametros)
    if base is None and par.igualada:
        base = la
    ps = [p for p in lm.PARAMETROS[meu.tipo] if p.chave in lm.valendo(meu.tipo, aqui)]
    feito = _gerar(c.edificio, meu)
    valores = _resolvidos(aqui, feito) if feito is not None else aqui
    diferem = [p for p in ps if _difere(p, valores[p.chave], la[p.chave])]
    # o que o componente não diz, como o embutimento, tem o mesmo padrão nas duas leituras
    if base is None:
        if any(aqui[p.chave] not in (None, "") and la[p.chave] not in (None, "") for p in diferem) and not substituir:
            c.avisos.append(f"Ligação {meu.nome}: é um componente do Tekla e difere dele, e não se sabe de que lado mudou; ficou como está lá. "
                            "Use «Atualizar pelo Tekla» antes de enviar.")
            return
        base = la
    pendentes = set() if substituir else {p.chave for p in lm.PARAMETROS[meu.tipo] if _difere(p, base[p.chave], la[p.chave])}
    if pendentes:
        c.mudadas.append(meu.nome)
    if substituir:
        ps = [p for p in diferem if _difere(p, base[p.chave], aqui[p.chave]) or _difere(p, base[p.chave], la[p.chave])]
    else:
        ps = [p for p in diferem if _difere(p, base[p.chave], aqui[p.chave]) and p.chave not in pendentes]
    if not ps:
        return
    grupos = GRUPOS.get(meu.tipo, ())
    faz = {k for chaves, _f in grupos for k in chaves}
    vao, ficam = [p for p in ps if p.chave in faz], [p for p in ps if p.chave not in faz]

    def texto(lista):
        return "; ".join(f"{p.rotulo.lower()} {_valor(p, la[p.chave])} → {_valor(p, valores[p.chave])}" for p in lista)
    if ficam:
        c.avisos.append(f"Ligação {meu.nome}: {par.lido.feito.rotulo} não recebe daqui {texto(ficam)}; mude no Tekla.")
    if not vao:
        return
    alvo = copy.deepcopy(meu)
    alvo.parametros = {**la, **{p.chave: valores[p.chave] for p in vao}}
    try:
        como_fica, como_esta = gl.gerar(c.edificio, alvo), _gerar(c.edificio, _com(meu, la))
        if como_esta is not None and _difere_o_feito(como_fica, como_esta) is None:
            return
        v = _resolvidos(lm.conferir(alvo.tipo, alvo.parametros), como_fica)
        contexto, atributos = _Contexto(c.edificio, alvo, catalogo), {}
        for chaves, atributos_de in grupos:
            if any(p.chave in chaves for p in vao):
                # o texto vazio, de uma linha só, é o que o Tekla lê como «padrão»: não vai
                atributos.update({k: a for k, a in atributos_de(v, contexto).items() if a != ""})
    except (lm.LigacaoInvalida, cmd.ComandoRecusado) as erro:
        c.avisos.append(f"Ligação {meu.nome}: a mudança ({texto(vao)}) não foi, porque com o que há no Tekla ela não se faz: {erro}.")
        return
    c.mudancas.append(Mudanca(par.guid, alvo, pendentes, atributos, texto(vao), base))


def _gerar(edificio, x):
    try:
        return gl.gerar(edificio, x)
    except (lm.LigacaoInvalida, cmd.ComandoRecusado):
        return None


def _resolvidos(v: dict, feito: gl.Feito) -> dict:
    """Os parâmetros com o valor que o automático deu."""
    return {k: feito.auto.get(k, x) if x in (None, "") or k == "linhas" and not x else x for k, x in v.items()}


def _diferenca(edificio, m: Mudanca, lido) -> str | None:
    """Por que o componente, lido depois de mudado, não é a ligação daqui; None quando é."""
    x = lido.ligacao if lido is not None else None
    if x is None or x.tipo != m.alvo.tipo:
        return f"ele ficou diferente da ligação daqui: {lido.motivo}" if lido is not None and lido.motivo else "ele não ficou como a ligação daqui"
    a, b = _gerar(edificio, m.alvo), _gerar(edificio, _com(m.alvo, x.parametros))
    return "ele ficou com outras peças" if a is None or b is None else _difere_o_feito(a, b)


def _com(x, parametros: dict):
    outra = copy.deepcopy(x)
    outra.parametros = lm.conferir(x.tipo, parametros)
    return outra


def _difere_o_feito(a: gl.Feito, b: gl.Feito) -> str | None:
    """Em que `b`, o do Tekla, não é `a`: pelo lugar das peças, porque medidas diferentes podem dar a mesma ligação."""
    if a.chapas.keys() != b.chapas.keys() or a.parafusos.keys() != b.parafusos.keys():
        return "ele ficou com outras peças"
    for k, q in a.chapas.items():
        r = b.chapas[k]
        if not mesma_chapa(q, r) or not mesmos_furos(q, r):
            return "a chapa dele ficou com outra forma ou noutra posição"
        if q.aco != r.aco:
            return "o aço da chapa dele não mudou"
    for k, q in a.parafusos.items():
        r = b.parafusos[k]
        if not mesmos_parafusos(_dados(q), _dados(r)):
            return "os parafusos dele ficaram noutra posição"
        if (q.diametro, q.classe) != (r.diametro, r.classe):
            return "o parafuso dele é outro"
    return None
