"""No «Enviar ao Tekla», a ligação daqui que é um componente do Tekla muda o componente lá (TK.5d, D-3335). Sem Qt.

As peças dela nunca vão soltas, para os parafusos não dobrarem. O que mudou só aqui, desde que as duas foram igualadas, vai como atributos do componente;
o Tekla o refaz, e a leitura seguinte diz se ele ficou como a ligação daqui. Se não ficou, os atributos voltam ao que eram. O que não tem atributo
conhecido é dito na lista, com o valor, para se mudar lá.
"""
from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.pecas_soldadas import FILETE, TOTAL, UM_LADO
from estructo.tekla import perfis as tp
from estructo.tekla.atualizar_componentes import TOL_ESPESSURA, _difere, _valor, sem_pecas
from estructo.tekla.ligacoes import mesmos_furos, norma_no_tekla, tipo_de_solda
from estructo.tekla.marca import iguais, marca
from estructo.tekla.vinculo import chave_da_peca

LISTAS = ("pecas", "parafusos", "soldas")
IGUAIS, NA_CONFERENCIA = 0.0001, 0.0003                     # m: a mesma ligação daqui, e a relida do Tekla, com o arredondamento da medida
DO_PARAFUSO, DA_SOLDA = ("lugares", "diametro", "classe", "tipo", "embutimento"), ("tipo", "perna", "lados", "uniao", "eletrodo")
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


def _linhas_da_simples(v, c) -> dict:
    """Na viga inclinada o componente mede as bordas e `lba` perpendiculares à viga, e os espaçamentos na vertical, como a chapa inclinada daqui. `lba`
    vai até a primeira coluna, e a borda daqui é a do furo mais perto dela, que na viga que desce é o da última."""
    vaos, cos, sobra, lba = _vaos(v), 1.0, 0.0, v["do_topo"] + v["borda"]
    if v["inclinada"]:
        e = c.encontro()
        cos, sobra = e.cos, abs(e.tan) * v["passo_colunas"] * (v["colunas"] - 1) if v["colunas"] > 1 else 0.0
        lba += sobra * cos if e.tan < 0 else 0.0
    return {"nb": int(v["linhas"]), "lbd": _texto(vaos), "rb1": float(v["borda"]), "rb2": round((v["altura"] - sum(vaos) - sobra) * cos - v["borda"], 2),
            "lbtyp": DE_CIMA, "lba": round(lba, 2)}


def _colunas_da_simples(v, c) -> dict:
    e = c.encontro()
    fora = 0.0 if v["dentro"] or not e.em_pe else max(0.0, gl._extensao(e.w, e, e.X)[1])  # noqa: SLF001
    vaos = [v["passo_colunas"]] * (v["colunas"] - 1)
    return {"nw": int(v["colunas"]), "lwd": _texto(vaos), "rw1": round(v["largura"] - fora - v["folga"] - v["borda_h"] - sum(vaos), 2), "lwa": float(v["borda_h"])}


def _placa_da_base(v, _c) -> dict:
    """Os lados vão sempre com os furos: não se sabe se o componente guarda a borda ou o espaçamento."""
    x, y = ([v[p]] * (v[n] - 1) for p, n in (("passo_x", "na_largura"), ("passo_y", "no_comprimento")))
    return {"bpl1": float(v["largura"]), "hpl1": float(v["comprimento"]), "nw": int(v["na_largura"]), "lwd": _texto(x), "nb": int(v["no_comprimento"]),
            "lbd": _texto(y)}


def _talas_da_alma(v, _c) -> dict:
    return {"tpl1": float(v["t_alma"])}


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
    # na chapa inclinada as colunas mudam também a altura e o lugar dela
    lm.SIMPLES: ((("espessura",), _espessura), (("aco",), _aco), PARAFUSO,
                 (("linhas", "passos", "borda", "altura", "do_topo", "colunas", "passo_colunas"), _linhas_da_simples),
                 (("largura", "colunas", "passo_colunas", "borda_h"), _colunas_da_simples)),
    lm.BASE: ((("espessura",), _espessura), (("aco",), _aco), (("diametro",), _chumbador),
              (("largura", "comprimento", "borda", "na_largura", "no_comprimento", "passo_x", "passo_y"), _placa_da_base)),
    lm.TALAS: ((("t_alma",), _talas_da_alma),),              # as das mesas têm um atributo por mesa, e só o da de cima se conhece
    lm.ENRIJECEDORES: ((("espessura",), _dos_dois_lados), (("aco",), _aco_dos_dois_lados)),
}


# as soldas da ligação em cada componente (`w1_size`…): a numeração é de cada um, vista no Tekla mudando uma por vez
SOLDAS = {29: (1, 2, 3), 101: (1,), 144: (1, 2, 3), 103: (1,), 146: (5,), 31: (4, 5, 6), 1004: (1, 2, 3), 1042: (1, 2), 1003: (1, 2, 3)}


def _soldas_do(numero: int) -> Callable:
    def soldas(v, _c) -> dict:
        lados = ("",) if v.get("lados") == UM_LADO else ("", "2")       # cada lado do filete se guarda à parte
        return {f"w{n}_size{lado}": float(v["perna"]) for n in SOLDAS[numero] for lado in lados}
    return soldas


# o `w1_type` de cada tipo de solda: 10 é o filete de partida, e 4, o bisel simples, visto no Tekla nas soldas 1 do 144 e 5 do 146
TIPO_NO_TEKLA = {FILETE: 10, TOTAL: 4}
SO_DE_CIMA = {(1042, 1)}                                     # a do contorno do pilar na placa de base, sem nada do outro lado


def _tipo_da_solda(numero: int) -> Callable:
    """O componente guarda o tipo de cada lado à parte; no lado sem solda ele não vai, porque nasceria uma."""
    def tipos(v, _c) -> dict:
        return {f"w{n}_type{lado}": TIPO_NO_TEKLA[v["solda"]] for n in SOLDAS[numero]
                for lado in (("",) if v.get("lados") == UM_LADO or (numero, n) in SO_DE_CIMA else ("", "2"))}
    return tipos


def grupos_do(tipo: str, numero: int) -> tuple:
    return (*GRUPOS.get(tipo, ()), *(((("solda",), _tipo_da_solda(numero)), (("perna",), _soldas_do(numero))) if numero in SOLDAS else ()))


def em_lista(atributos: dict) -> list[dict]:
    """Com o tipo de cada um: o componente guarda à parte inteiros, medidas e textos."""
    return [{"nome": k, "tipo": "i" if isinstance(x, int) else "d" if isinstance(x, float) else "s", "valor": x} for k, x in atributos.items()]


# --- o que vai ----------------------------------------------------------------------------------------------------------
@dataclass
class Mudanca:
    guid: str
    alvo: lm.LigacaoMetalica                                 # como o componente tem de ficar: o que ele tem com o que mudou só aqui
    era: lm.LigacaoMetalica                                  # como ele está antes do envio
    pendentes: set[str]                                      # o que mudou no Tekla e ainda não veio
    atributos: dict
    texto: str
    base: dict
    solda: bool = False                                      # a perna da solda vai também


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
        motivos = {}
        for m in self.mudancas:
            r, lido = respostas.get(m.guid) or {}, lidos.get(m.guid)
            motivo = r.get("erro") or (None if r.get("mudou") else "o Tekla recusou a mudança") or (
                _diferenca(self.edificio, m.alvo, lido, m.solda) or _lado_de_baixo(self.lido, depois, m))
            if motivo:
                motivos[m.guid] = motivo
                if r.get("antes"):
                    voltam[m.guid] = r["antes"]
                continue
            feito["componentes"] = feito.get("componentes", 0) + 1
            de_la = lm.conferir(lido.ligacao.tipo, lido.ligacao.parametros)
            iguais_la |= set(m.alvo.pecas)
            guardados[m.guid] = {"ligacao": m.alvo.id, "parametros": {k: m.base[k] if k in m.pendentes else v for k, v in de_la.items()}}
        if voltam:
            _mudar(ponte, voltam)
            depois = ponte.ler()
            lidos = self.ler(depois)
        for m in self.mudancas:
            if m.guid in motivos:
                fim = "O componente voltou ao que era; mude-o no Tekla se for o caso."
                if m.guid not in voltam:
                    fim = "Nada mudou nele."
                elif _diferenca(self.edificio, m.era, lidos.get(m.guid)):
                    fim = "O componente não voltou ao que era: confira-o no Tekla antes de salvar."
                avisos.append(f"Ligação {m.alvo.nome}: a mudança ({m.texto}) não foi, porque {motivos[m.guid]}. {fim}")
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
    fora: set[str] = set()
    if not substituir:
        for x in plano.sumidas:
            fora |= set(x.criadas.values())
            c.apagadas.append(x.nome)
    for x in edificio.ligacoes_metalicas:
        if sem_pecas(plano, x):
            fora |= set(x.criadas.values())
            c.avisos.append(f"Ligação {x.nome}: o componente dela está no Tekla sem peça nenhuma, e nada dela foi; veja lá o que o impede, ou apague-o.")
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
        daqui = [p for p in lm.PARAMETROS[meu.tipo] if base is not None and p.chave in lm.valendo(meu.tipo, aqui) and _difere(p, base[p.chave], aqui[p.chave])]
        if daqui:
            texto = "; ".join(f"{p.rotulo.lower()} {_valor(p, base[p.chave])} → {_valor(p, aqui[p.chave])}" for p in daqui)
            c.avisos.append(f"Ligação {meu.nome}: a mudança ({texto}) não foi, porque no Tekla o componente ficou diferente do que a ligação daqui faz; mude-o lá.")
        return
    la = lm.conferir(x.tipo, x.parametros)
    if base is None and par.igualada:
        base = la
    ps = [p for p in lm.PARAMETROS[meu.tipo] if p.chave in lm.valendo(meu.tipo, aqui)]
    feito = _gerar(c.edificio, meu)
    valores = _resolvidos(aqui, feito) if feito is not None else dict(aqui)
    if "perna" in valores and not valores["perna"]:
        valores["perna"] = _perna(c.edificio, meu) or la["perna"]       # sem solda aqui, a perna fica como está lá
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
    como_esta = _gerar(c.edificio, _com(meu, la))
    grupos = grupos_do(meu.tipo, par.lido.feito.numero)
    faz = {k for chaves, _f in grupos for k in chaves}
    muda_a_solda = any(p.chave == "solda" for p in ps)
    if la.get("solda", FILETE) != FILETE and not (muda_a_solda and "solda" in faz):      # sem o tipo, a perna não faz nada lá
        faz.discard("perna")
    if muda_a_solda and valores["solda"] == FILETE and not valores["perna"]:             # apagada aqui, a solda não tem medida para dar ao filete de lá
        faz -= {"solda", "perna"}
    vao = [p for p in ps if p.chave in faz]
    if "perna" in faz and muda_a_solda and valores["solda"] == FILETE and not any(p.chave == "perna" for p in vao):
        vao.append(next(p for p in lm.PARAMETROS[meu.tipo] if p.chave == "perna"))       # a automática também: lá não havia nenhuma
    tudo = {**la, **{p.chave: valores[p.chave] for p in ps}}
    ficam = [p for p in ps if p.chave not in faz and _faz_diferenca(c.edificio, meu, tudo, p.chave, la[p.chave])]

    def texto(lista):
        return "; ".join(f"{p.rotulo.lower()} {_valor(p, la[p.chave])} → {_valor(p, valores[p.chave])}" for p in lista)
    if ficam:
        c.avisos.append(f"Ligação {meu.nome}: {par.lido.feito.rotulo} não recebe daqui {texto(ficam)}; mude no Tekla.")
    if not vao:
        return
    alvo = copy.deepcopy(meu)
    alvo.parametros = {**la, **{p.chave: valores[p.chave] for p in vao}}
    try:
        como_fica = gl.gerar(c.edificio, alvo)
        if como_esta is not None and _mesma_ligacao(como_fica, como_esta):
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
    c.mudancas.append(Mudanca(par.guid, alvo, _com(meu, la), pendentes, atributos, texto(vao), base, any(p.chave == "perna" for p in vao)))


def _gerar(edificio, x):
    try:
        return gl.gerar(edificio, x)
    except (lm.LigacaoInvalida, cmd.ComandoRecusado):
        return None


def _faz_diferenca(edificio, x, tudo: dict, chave: str, de_la) -> bool:
    """O parâmetro sem o qual a ligação sai igual, como os enrijecedores pedidos onde não há mesa, não é mudança a dizer."""
    com, sem = (_gerar(edificio, _com(x, v)) for v in (tudo, {**tudo, chave: de_la}))
    return com is None or sem is None or not _mesma_ligacao(com, sem)


def _resolvidos(v: dict, feito: gl.Feito) -> dict:
    """Os parâmetros com o valor que o automático deu."""
    return {k: feito.auto.get(k, x) if x in (None, "") or k == "linhas" and not x else x for k, x in v.items()}


def _perna(edificio, x) -> float | None:
    """A perna automática da ligação: a mínima da NBR 8800, 6.2.6.2.1 (tabela 10), que é a que vai ao Tekla."""
    from estructo.aco.conjuntos_soldados import perna_minima
    s = next((s for s in edificio.soldas_metalicas if s.id in x.criadas.values()), None)
    return None if s is None else (0.0 if x.parametros.get(lm.PROPRIAS) else s.perna) or perna_minima(edificio, s.principal, s.secundarias[:1])


def _diferenca(edificio, alvo, lido, solda: bool = False) -> str | None:
    """Por que o componente, lido depois de mudado, não é a ligação `alvo`; None quando é."""
    x = lido.ligacao if lido is not None else None
    if x is None or x.tipo != alvo.tipo:
        return f"ele ficou diferente da ligação daqui: {lido.motivo}" if lido is not None and lido.motivo else "ele não ficou como a ligação daqui"
    a, b = _gerar(edificio, alvo), _gerar(edificio, _com(alvo, x.parametros))
    if a is None or b is None or a.chapas.keys() != b.chapas.keys() or a.parafusos.keys() != b.parafusos.keys():
        return "ele ficou com outras peças"
    for k, q in a.chapas.items():
        r = b.chapas[k]
        if not _mesma_forma(q, r, NA_CONFERENCIA) or not mesmos_furos(q, r):
            return "a chapa dele ficou com outra forma ou noutra posição"
        if q.aco != r.aco:
            return "o aço da chapa dele não mudou"
    for k, q in a.parafusos.items():
        r = b.parafusos[k]
        if not _perto(q.lugares, r.lugares, NA_CONFERENCIA):
            return "os parafusos dele ficaram noutra posição"
        if (q.diametro, q.classe) != (r.diametro, r.classe):
            return "o parafuso dele é outro"
    if x.parametros.get("solda", FILETE) != alvo.parametros.get("solda", FILETE):
        return "o tipo da solda dele não mudou como aqui"
    # a perna lida é a menor das soldas: com outra maior, alguma não mudou
    if solda and (any("ficou a menor" in n for n in lido.feito.notas) or abs(float(x.parametros.get("perna") or 0.0) - float(alvo.parametros["perna"])) > TOL_ESPESSURA):
        return "a solda dele não mudou como aqui"
    return None


def _lado_de_baixo(antes: dict, depois: dict, m: Mudanca) -> str | None:
    """O tipo que a ligação guarda é o do lado de cima: o de baixo confere-se nas soldas do componente."""
    if not any("_type" in k for k in m.atributos):
        return None

    def soldas(lido):
        dele = [d for d in lido["soldas"] if (d.get("componente") or {}).get("guid") == m.guid]
        return dele, [d for d in dele if "NONE" not in str(d.get("tipo_embaixo") or "NONE")]
    (eram, eram_dos_dois), (sao, dos_dois) = soldas(antes), soldas(depois)
    if any(tipo_de_solda(str(d["tipo"])) != tipo_de_solda(str(d["tipo_embaixo"])) for d in dos_dois):
        return "o outro lado de uma solda dele não mudou de tipo"
    if len(eram) == len(sao) and len(eram_dos_dois) != len(dos_dois):
        return "uma solda dele mudou de lados"
    return None


def _com(x, parametros: dict):
    outra = copy.deepcopy(x)
    outra.parametros = lm.conferir(x.tipo, parametros)
    return outra


def _mesma_forma(a, b, tol: float) -> bool:
    return abs(a.espessura - b.espessura) <= TOL_ESPESSURA and _perto(*([q.ponto(*p) for p in q.contorno] for q in (a, b)), tol)


def _perto(a, b, tol: float) -> bool:
    """O mesmo aninhado de números e textos, com os números a menos de `tol`."""
    if isinstance(a, (list, tuple, np.ndarray)):
        return len(a) == len(b) and all(_perto(p, q, tol) for p, q in zip(a, b))
    return abs(a - b) <= tol if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b


def _mesma_ligacao(a: gl.Feito, b: gl.Feito) -> bool:
    """As duas saem do mesmo gerador, na mesma ordem: comparam-se ponto a ponto."""
    if any(getattr(a, k).keys() != getattr(b, k).keys() for k in ("chapas", "parafusos", "soldas")):
        return False
    return (all(_mesma_forma(q, b.chapas[k], IGUAIS) and q.aco == b.chapas[k].aco and _perto(q.furos, b.chapas[k].furos, IGUAIS) for k, q in a.chapas.items())
            and all(all(_perto(getattr(q, c), getattr(b.parafusos[k], c), IGUAIS) for c in DO_PARAFUSO) for k, q in a.parafusos.items())
            and all(all(getattr(q, c) == getattr(b.soldas[k], c) for c in DA_SOLDA) for k, q in a.soldas.items())
            and _perto(a.cortes, b.cortes, IGUAIS) and _perto(a.recortes, b.recortes, IGUAIS) and _perto(a.vazios, b.vazios, IGUAIS))
