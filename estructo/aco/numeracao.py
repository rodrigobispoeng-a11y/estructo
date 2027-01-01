"""As marcas das peças de aço: o prefixo pela função e o número, guardado no projeto ou dado na hora (AS.2). Sem Qt.

A obra sem numeração recebe os números na ordem do modelo. Depois de numerada (`modelo.marcas_fixas`), cada forma procura a sua marca:

1. a forma igual à guardada fica com a marca dela, qualquer que seja a peça;
2. a forma nova fica com a marca que as peças dela tinham, se ninguém mais ficou com essa forma guardada (a peça foi revista: «mudou»);
3. as outras levam o próximo número livre, provisório até o comando «Numerar»; número já usado nunca volta para outra peça (D-3490).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from estructo.modelo import marcas_fixas as mf
from estructo.modelo.marcas_fixas import CHAPA, PECA, PERFIL

FIXA, MUDOU, SEM_MARCA = "Numerada", "Mudou depois de numerada", "Sem marca"
_PREFIXO = re.compile(r"[^\W\d_](?:[\w.-]{0,6}[^\W\d_.]|[\w-]{0,6}\.|-)?")     # letra no começo; no fim, letra, hífen ou ponto: o número vem em seguida
DA_COBERTURA = "Contraventamento da cobertura"
# a função da peça, ou o prefixo com que `aco.fabricacao` conhece a chapa → a chave do critério «metalicas_prefixo_…»
DA_FUNCAO = {"Pilar": "pilar", "Viga": "viga", "Terça": "terca", "Viga de cobertura": "viga_cobertura", "Contraventamento": "contraventamento", DA_COBERTURA: "contraventamento_cobertura",
             "Tirante": "tirante", "Corrente": "corrente", "Longarina": "longarina", "Montante de fechamento": "montante",
             "Mão-francesa": "mao_francesa", "Tesoura": "tesoura", "Pilar treliçado": "pilar_trelicado", "Conjunto de chapas": "conjunto",
             "Longarina de escada": "longarina_escada", "Travessa de escada": "travessa_escada", "Guarda-corpo": "guarda_corpo",
             "Escada marinheiro": "marinheiro", "Escada helicoidal": "helicoidal", "Cantoneira de ligação": "cantoneira",
             "Nervura de piso": "nervura_piso", "Requadro de piso": "requadro_piso"}
DA_CHAPA = {"CH": "chapa", "B": "chapa_base", "TP": "chapa_topo", "LT": "chapa_ligacao", "ER": "enrijecedor", "AR": "arruela", "GR": "grade",
            "BC": "barra_chata", "MD": "madeira", "ES": "esticador", "MA": "manilha", "LC": "laco"}


def assinatura(forma) -> str:
    """O resumo da chave de forma, igual em toda gravação e leitura do projeto."""
    return hashlib.sha256(json.dumps(forma, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def da_chapa(c) -> tuple:
    """A forma da `fabricacao.Chapa` ou da `pecas_exatas.ChapaExata` em campos escolhidos: campo novo na classe não muda as assinaturas."""
    trabalho = tuple(getattr(c, x, ()) for x in ("dobras", "bordas", "oblongos"))          # AS.7: só na chapa trabalhada; a simples guarda a marca que tem
    return (c.prefixo, c.largura, c.altura, c.t, c.aco, c.furos, c.chanfros, *((c.contorno, c.dobra, c.vazios) if hasattr(c, "dobra") else ()),
            *((c.grade,) if getattr(c, "grade", "") else ()), *((c.barra,) if getattr(c, "barra", "") else ()),
            *(("esticador", c.esticador) if getattr(c, "esticador", "") else ()),
            *(("xadrez",) if getattr(c, "xadrez", False) else ()), *(trabalho if any(trabalho) else ()),
            *(("escareados", c.escareados) if getattr(c, "escareados", ()) else ()),
            *((("biseis", b),) if (b := getattr(c, "biseis", ())) else ()))               # a chapa sem bisel fica com a assinatura de antes


@dataclass
class Linha:
    """As peças de uma forma, com a marca que elas têm agora."""
    marca: str
    classe: str
    funcao: str
    forma: str                                        # a assinatura
    pecas: list[str]                                  # onde estão (`marcas_fixas.MarcaFixa.pecas`)
    objeto: object = None                             # uma das peças, ou a chapa
    situacao: str = SEM_MARCA
    fixa: mf.MarcaFixa | None = None                  # a guardada com esta marca
    era: tuple[str, ...] = ()                         # sem marca: as que as peças dela tinham


@dataclass
class Numerador:
    """Dá as marcas de uma geração. Uso: `preparar` com todas as formas de uma classe e `marca` para cada uma, na ordem das listas."""
    registro: mf.NumeracaoMetalica | None = None
    prefixos: dict[str, str] = field(default_factory=dict)
    linhas: list[Linha] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.usadas: dict[str, set[str]] = {c: {m.marca for m in self.guardadas if m.classe == c} for c in mf.CLASSES}
        self._numeros: Counter = Counter()
        self._dadas: dict[tuple[str, str], str] = {}

    @property
    def guardadas(self) -> list[mf.MarcaFixa]:
        return self.registro.marcas if self.registro is not None else []

    @property
    def numerada(self) -> bool:
        return bool(self.guardadas)

    def reservar(self, classe: str, marcas) -> None:
        """Marcas que já têm dono e não se dão a mais ninguém."""
        self.usadas[classe].update(marcas)

    def preparar(self, classe: str, itens) -> None:
        """`itens`: [(assinatura, função, onde está, objeto)], um por peça."""
        grupos: dict[str, Linha] = {}
        for forma, funcao, onde, objeto in itens:
            grupos.setdefault(forma, Linha("", classe, funcao, forma, [], objeto)).pecas.append(onde)
        self.linhas += grupos.values()
        # a marca trocada à mão deixa a antiga aposentada com a mesma forma: vale a que tem peças
        por_forma = {m.forma: m for m in sorted(reversed(self.guardadas), key=lambda m: bool(m.pecas)) if m.classe == classe}
        livres = {m.marca: m for m in self.guardadas if m.classe == classe}
        for x in grupos.values():
            m = por_forma.get(x.forma)
            if m is not None:
                livres.pop(m.marca, None)
                x.marca, x.situacao, x.fixa = m.marca, FIXA, m
        faltam = [x for x in grupos.values() if x.fixa is None]
        donas = {onde: m for m in self.guardadas if m.classe == classe for onde in m.pecas}
        votos = [(n, k, marca) for k, x in enumerate(faltam) for marca, n in Counter(donas[i].marca for i in x.pecas if i in donas).items()
                 if marca in livres and livres[marca].ficha.get("funcao", x.funcao) == x.funcao]
        for _n, k, marca in sorted(votos, key=lambda v: (-v[0], v[1], v[2])):
            if marca in livres and faltam[k].fixa is None:
                faltam[k].marca, faltam[k].situacao, faltam[k].fixa = marca, MUDOU, livres.pop(marca)
        for x in faltam:
            x.era = tuple(dict.fromkeys(donas[i].marca for i in x.pecas if i in donas)) if x.fixa is None else ()
        self._dadas.update({(classe, x.forma): x.marca for x in grupos.values() if x.marca})

    def marca(self, classe: str, forma: str, prefixo: str) -> str:
        """A guardada ou o próximo número livre do prefixo."""
        dada = self._dadas.get((classe, forma))
        if dada:
            return dada
        while True:
            self._numeros[(classe, prefixo)] += 1
            nova = f"{prefixo}{self._numeros[(classe, prefixo)]}"
            if not any(nova in usadas for usadas in self.usadas.values()):      # o pilar e a chapa também não dividem o mesmo nome
                break
        self.usadas[classe].add(nova)
        self._dadas[(classe, forma)] = nova
        for x in self.linhas:
            if x.classe == classe and x.forma == forma:
                x.marca = nova
        return nova

    def prefixo(self, classe: str, funcao: str) -> str:
        """Do perfil sem prefixo próprio, o da peça em minúsculas e sem ponto: pm1 é o de um PM.1."""
        da_peca = DA_FUNCAO.get(funcao, "barra")
        if classe == PERFIL:
            return self.prefixos["perfil"] or self.prefixos[da_peca].rstrip(".-").lower()
        return self.prefixos[da_peca if classe == PECA else DA_CHAPA[funcao]]

    # -- o que dizer
    @property
    def mudadas(self) -> list[Linha]:
        return [x for x in self.linhas if x.situacao == MUDOU]

    @property
    def sem_marca(self) -> list[Linha]:
        return [x for x in self.linhas if x.situacao == SEM_MARCA]

    @property
    def fora_do_modelo(self) -> list[mf.MarcaFixa]:
        """As guardadas que nenhuma peça tem agora."""
        aqui = {(x.classe, x.marca) for x in self.linhas}
        return [m for m in self.guardadas if m.classe in (PECA, PERFIL, CHAPA) and (m.classe, m.marca) not in aqui]

    def conferir(self) -> list[str]:
        """Os avisos da obra numerada."""
        if not self.numerada:
            return self.avisos
        saida = list(self.avisos)
        if self.mudadas:
            saida.append("mudaram depois de numeradas e continuam com a mesma marca; reveja as pranchas já emitidas: " + _lista(x.marca for x in self.mudadas) + ".")
        if self.sem_marca:
            saida.append("ainda sem marca guardada, com número provisório até numerar de novo: "
                         + _lista(x.marca + (f" (era {', '.join(x.era)})" if x.era else "") for x in self.sem_marca) + ".")
        outras = [x for x in self.linhas if x.situacao == FIXA and x.classe == PECA and len(x.fixa.pecas) != len(x.pecas)]
        if outras:
            saida.append("mudou a quantidade depois de numeradas: " + _lista(f"{x.marca} (de {len(x.fixa.pecas)} para {len(x.pecas)})" for x in outras) + ".")
        fora = [m for m in self.fora_do_modelo if m.classe == PECA and m.pecas]
        if fora:
            saida.append("numeradas e fora do modelo agora: " + _lista(m.marca for m in fora) + ".")
        return saida


def _lista(nomes, maximo: int = 12) -> str:
    nomes = list(nomes)
    return ", ".join(nomes[:maximo]) + (f" e mais {len(nomes) - maximo}" if len(nomes) > maximo else "")


def ordem_da_marca(marca: str) -> tuple:
    letras = marca.rstrip("0123456789")
    return letras, int(marca[len(letras):] or 0), marca


_NOVOS: ContextVar[bool] = ContextVar("passar_aos_codigos_novos", default=False)


@contextmanager
def passar_aos_codigos_novos(sim: bool = True):
    """AS.2z (D-4586): só o detalhamento da obra inteira troca os códigos da que tem desenhos com os de antes. Numerar, exportar, atualizar as folhas ou refazer
    um desenho usam os que estão nas pranchas."""
    antes = _NOVOS.set(sim)
    try:
        yield
    finally:
        _NOVOS.reset(antes)


def com_os_codigos_de_antes(edificio) -> bool:
    """A obra numerada ou detalhada antes dos códigos com ponto segue com os dela: as peças novas não misturam os dois e nenhum desenho fica sem a peça. Ao
    detalhar a obra inteira (`passar_aos_codigos_novos`), a que não está numerada nem tem desenho editado, verificado ou escolhido um a um ganha os novos."""
    from estructo.criterios.catalogo.metalicas import PREFIXOS_ANTIGOS
    registro, velhos = mf.da(edificio), set(PREFIXOS_ANTIGOS.values())

    def de_antes(marcas) -> bool:                            # com ponto ou minúscula, já é a de agora: o VG que aparece foi escolhido
        return not any("." in m or m[:1].islower() for m in marcas) and any(ordem_da_marca(m)[0] in velhos for m in marcas)
    if registro is not None and (marcas := [m.marca for m in registro.marcas if m.classe in (PECA, PERFIL, CHAPA)]):
        return de_antes(marcas)
    velhos.discard(PREFIXOS_ANTIGOS["perfil"])               # o desenho só do perfil não diz os códigos dos conjuntos
    docs = [d for d in edificio.documentos if d.tipo == "estrutura_metalica"]
    com_marca = [d for d in docs if d.aplicacao.get("marca")]
    do_arquivo = {x.marca for d in edificio.detalhamentos_metalicos for p in d.pecas for x in (p, *p.partes)}      # não saem dos critérios
    if not de_antes({str(d.aplicacao["marca"]) for d in com_marca} - do_arquivo):
        return False
    return not _NOVOS.get() or any(d.verificacao != "Gerada" for d in docs) or not all(d.aplicacao.get("inteira") for d in com_marca)


def numerador(edificio, criterios=(), do_zero: bool = False) -> Numerador:
    """`do_zero`: como se a obra nunca tivesse sido numerada."""
    from estructo.criterios import valor_efetivo
    from estructo.criterios.catalogo.metalicas import PREFIXOS, PREFIXOS_ANTIGOS
    registro = None if do_zero else mf.da(edificio)
    antiga = not do_zero and com_os_codigos_de_antes(edificio)
    prefixos, invalidos = {}, []
    for chave, (quais, padrao) in PREFIXOS.items():
        efetivo = valor_efetivo("metalicas_prefixo_" + chave, criterios, edificio.norma, edificio=edificio.id)
        v, de_antes = str(efetivo.valor).strip(), PREFIXOS_ANTIGOS.get(chave, PREFIXOS_ANTIGOS["contraventamento"])
        # o edifício guarda uma cópia de cada padrão do programa quando é criado: a dos códigos de antes não é escolha de ninguém
        if v == padrao or v == de_antes and getattr(efetivo.sobrescrita, "autor", "") == "cópia do padrão":
            v = de_antes if antiga else padrao
        if not _PREFIXO.fullmatch(v) and v != padrao:
            invalidos.append(f"{quais} («{v}»)")
            v = padrao
        prefixos[chave] = v
    if antiga and prefixos[nova := "contraventamento_cobertura"] == PREFIXOS_ANTIGOS["contraventamento"]:
        prefixos[nova] = prefixos["contraventamento"]        # antes da AS.2z era um critério só
    n = Numerador(registro, prefixos)
    if invalidos:
        n.avisos.append("prefixo de marca fora do padrão, trocado pelo do programa (até 8 letras, sem espaço e sem número no fim): " + ", ".join(invalidos) + ".")
    for d in edificio.detalhamentos_metalicos:        # a peça do arquivo que voltou aos critérios não deixa o número dela livre
        n.reservar(PECA, (*(p.marca for p in d.pecas if p.marca), *d.aposentadas))
        n.reservar(CHAPA, (x.marca for p in d.pecas for x in p.partes if x.marca))
    return n
