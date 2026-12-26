"""LF.1 (Eng. Rodrigo, 25/12/2026: «No gerenciador de folhas de emissão, cada folha terá um submenu recolhido que
apresenta os elementos que fazem parte daquela folha»): o que há em cada folha, em grupos («Vigas: V1, V2=V3»). Sem Qt.

Sai das vistas da folha (`Edificio.vistas_folha`) e do que cada documento já grava, sem montar os documentos pendentes
(M10): a obra grande abre a lista na mesma hora.

- Detalhe de armadura: o nome do detalhe, com os iguais e os lances («P1=P4 Lances 1 - 6»).
- Planta de lajes e peça pré-moldada: as lajes e as peças gravadas na aplicação; cabos em planta, as RPUs deles.
- Planta de fôrmas: os elementos do pavimento dela; o pilar, em todas as plantas por onde passa.
- Folha só com plantas (fôrmas, lajes, cabos em planta): o nome de cada planta, sem os elementos (Eng. Rodrigo,
  25/12/2026: «Nas pranchas com plantas apenas, não indique os elementos nominalmente»). Cortes, tabelas, notas e
  detalhes típicos ao lado delas não mudam isso; com um detalhe de elemento na folha, valem as regras acima.
- Estrutura metálica (LF.2): os conjuntos, as chapas e as ligações com quantas vezes se repetem («PL1 (4×)»), as peças
  do modelo detalhadas nos conjuntos, as bases com os pilares delas e as plantas, elevações e vistas pelo nome.
- Cortes, perspectivas e tabelas ficam em «Outros desenhos», no fim; títulos, notas e simbologia não entram.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from estructo.desenho.emitir import e_de_planta
from estructo.modelo import vistas_desenho as vd
from estructo.modelo.documentos_sob_demanda import campo_do_item, id_do_item, itens_crus
from estructo.modelo.emissao import CATEGORIAS, _chave_natural, e_memorial

_COMPLEMENTO = re.compile(r"\s+(?:Lances?\b|\(|- )")      # «P1 Lances 1 - 6», «V1 (capa)»: o elemento é o do começo
OUTROS_DESENHOS = "Outros desenhos"
PLANTAS, TIPICOS = "Plantas", "Detalhes típicos"
ELEVACOES, CORTES, VISTAS, TORRES, BASES, LIGACOES, CONJUNTOS, PECAS, PERFIS, CHAPAS = (
    "Elevações", "Cortes", "Vistas", "Torres e escadas", "Bases", "Ligações", "Conjuntos", "Peças", "Perfis dos conjuntos", "Chapas")
_DE_MONTAGEM = frozenset({ELEVACOES, CORTES, VISTAS, TORRES})       # como as plantas: o nome do desenho, sem as peças dele
# plantas primeiro e outros desenhos no fim; os grupos que não estão aqui ficam no meio, na ordem dos desenhos na folha
_ORDEM = {PLANTAS: -5, ELEVACOES: -4, CORTES: -3, VISTAS: -2, TORRES: -1, BASES: 1, LIGACOES: 2, CONJUNTOS: 3, PECAS: 4, PERFIS: 5,
          CHAPAS: 6, OUTROS_DESENHOS: 7}
SEM_DESENHOS = "Folha sem desenhos."
SO_MEMORIAL = "Memorial de cálculo: sai em PDF, sem desenhos na folha."
_DESENHOS = frozenset({"perspectiva", "corte_esquematico", "corte_edificio", "tabela_consumo", "locacao_geral",
                       "planta_cargas", "grelha_tqs", "ampliado_formas", "ampliado_armaduras", "prancha"})
_FORA_TIPOS = frozenset({"notas_formas", "simbologia_formas"})
_FORA_APLICACOES = frozenset({"perspectiva_titulo", "perspectiva_nota", "notas_vigas_protendidas",
                              "obs_tabela_cargas"})
# aplicação (ou elemento da recusa e da reserva) da armadura → grupo; as outras seguem o tipo do documento
_DA_APLICACAO = {"sapata": "Sapatas", "corrida_l": "Sapatas", "bloco": "Blocos", "alavanca": "Vigas alavanca",
                 "estaca": "Estacas", "broca": "Estacas", "tubulao": "Tubulões", "radier": "Radier", "muro": "Muros",
                 "cortina": "Cortinas", "contencao": "Contenções",
                 "piscina": "Piscinas", "viga_rigidez": "Vigas de rigidez"}
# grupos em que o nome é o do desenho (planta, parede, face, diâmetro) e não o de um elemento: sem quantidade na tela
SEM_QUANTIDADE = frozenset({"Estacas", "Radier", "Cortinas", "Contenções", "Piscinas", "Fôrmas de piscina",
                            "Vigas de rigidez", "Cabos de protensão", PLANTAS, PECAS}) | _DE_MONTAGEM
# listas do pavimento que a planta de fôrmas mostra, na ordem da lista
_NA_PLANTA = (("vigas", "Vigas"), ("lajes", "Lajes"), ("escadas", "Escadas"), ("blocos", "Blocos"),
              ("sapatas", "Sapatas"), ("tubuloes", "Tubulões"), ("vigas_alavanca", "Vigas alavanca"),
              ("muros", "Muros"), ("cortinas", "Cortinas"), ("paredes", "Paredes"), ("piscinas", "Piscinas"),
              ("consolos", "Consolos"))


# desenhos de montagem da metálica, pelo começo do nome; os da torre têm o número do detalhe dela
_MONTAGEM = (("Planta", PLANTAS), ("Locação", PLANTAS), ("Elevação", ELEVACOES))
_FIM_EM_NUMERO = re.compile(r"(.*?)(\d+)$")
_DA_TORRE = re.compile(r"^Detalhe \d+ - |^Perspectiva - detalhe \d+$")


def _vezes(nome: str, ap: dict) -> str:
    """«PL1 (4×)»: quantas iguais há na obra."""
    n = ap.get("quantidade")
    return f"{nome} ({n}×)" if n else nome


def _em_sequencia(nomes: tuple[str, ...]) -> tuple[str, ...]:
    """Três ou mais seguidos viram «P1 a P24»: a folha de conjuntos tem dezenas de peças. `nomes` em ordem natural."""
    trechos: list[list[str]] = []
    seguinte = None
    for nome in nomes:
        if nome == seguinte:
            trechos[-1].append(nome)
        else:
            trechos.append([nome])
        m = _FIM_EM_NUMERO.match(nome)
        seguinte = m and m[1] + str(int(m[2]) + 1).zfill(len(m[2]))      # P9 → P10, P09 → P10
    return tuple(x for t in trechos for x in ([f"{t[0]} a {t[-1]}"] if len(t) > 2 else t))


@dataclass(frozen=True)
class GrupoDeElementos:
    rotulo: str                    # «Vigas»
    nomes: tuple[str, ...]         # como no título do detalhe («V1», «V2=V3»), em ordem natural

    @property
    def quantidade(self) -> int:
        """Quantos elementos: «V2=V3» conta dois; «P1 Lances 1 - 6» e «P1 Lances 7 - 8», um só."""
        return len({x.strip() for n in self.nomes for x in _COMPLEMENTO.split(n)[0].split("=") if x.strip()})


def _e_planta(doc) -> bool:
    """Planta de fôrmas, de armadura de lajes ou de cabos (a elevação dos cabos e o detalhe típico não são)."""
    tipo, ap = campo_do_item(doc, "tipo", ""), campo_do_item(doc, "aplicacao")
    return tipo == "planta_formas" or (tipo == "armadura_laje" and isinstance(ap, dict)
                                       and ap.get("tipo") in ("laje", "cabos_laje", "diafragma") and ap.get("formato") != "tipico")


class ElementosDasFolhas:
    """Os elementos de cada folha do edifício. O índice (vistas, documentos e nomes do modelo) é feito na primeira
    pergunta; `esquecer` depois de mudar os desenhos."""

    def __init__(self, edificio) -> None:
        self.edificio = edificio
        self.esquecer()

    def esquecer(self) -> None:
        self._documentos: dict | None = None
        self._vistas: dict[str, list[str]] = {}
        self._nomes: dict[str, str] = {}
        self._vistas_criadas: dict[str, str] = {}

    def _indexar(self) -> None:
        e = self.edificio
        self._documentos = {id_do_item(d): d for d in itens_crus(e.documentos)}
        for v in e.vistas_folha:
            self._vistas.setdefault(v.folha_id, []).append(v.documento_id)
        self._vistas_criadas = {v.id: {vd.PLANTA: PLANTAS, vd.ELEVACAO: ELEVACOES, vd.CORTE: CORTES}.get(v.tipo, VISTAS)
                                for v in e.vistas_desenho}
        for pav in e.pavimentos:
            rpus = {r.id: r.nome for r in pav.rpus}
            self._nomes.update((x.id, x.nome) for x in pav.lajes)
            self._nomes.update((c.id, rpus.get(c.rpu_id) or c.nome) for c in pav.cabos_laje)

    def da_folha(self, folha) -> list[GrupoDeElementos]:
        if self._documentos is None:
            self._indexar()
        if e_de_planta(self.edificio, folha):                # sem desenhos próprios: sai a planta do pavimento (P.7l1)
            pav = next((p.nome for p in self.edificio.pavimentos if p.id == folha.pavimento_id), None)
            return [GrupoDeElementos(PLANTAS, (f"{folha.titulo} — {pav}",))] if pav else []
        docs = [d for d in map(self._documentos.get, self._vistas.get(folha.id, ())) if d is not None]
        pavimentos = {campo_do_item(d, "pavimento_id") for d in docs if campo_do_item(d, "tipo") == "planta_formas"}
        lidos = [(d, self._do_documento(d, len(pavimentos) > 1)) for d in docs]
        sem_elementos = {OUTROS_DESENHOS, TIPICOS, PLANTAS, *_DE_MONTAGEM}
        so_plantas = all(_e_planta(d) or {r for r, _ in grupos} <= sem_elementos for d, grupos in lidos)
        grupos: dict[str, dict[str, None]] = {}
        for doc, do_documento in lidos:
            if so_plantas and _e_planta(doc):
                do_documento = [(PLANTAS, [campo_do_item(doc, "nome", "") or "(sem nome)"])]
            for rotulo, nomes in do_documento:
                grupos.setdefault(rotulo, {}).update(dict.fromkeys(n for n in nomes if n))
        saida = [GrupoDeElementos(r, _em_sequencia(n) if r == PECAS else n) for r, nomes in grupos.items()
                 if (n := tuple(sorted(nomes, key=_chave_natural)))]
        return sorted(saida, key=lambda g: _ORDEM.get(g.rotulo, 0))

    def _do_documento(self, doc, varias_plantas: bool = False) -> list[tuple[str, list[str]]]:
        tipo = campo_do_item(doc, "tipo", "")
        nome = campo_do_item(doc, "nome", "") or "(sem nome)"
        ap = campo_do_item(doc, "aplicacao")
        ap = ap if isinstance(ap, dict) else {}
        if tipo in _FORA_TIPOS or ap.get("tipo") in _FORA_APLICACOES:
            return []
        if tipo == "estrutura_metalica":
            return self._da_metalica(nome, ap)
        if tipo == "planta_formas":
            return self._da_planta(campo_do_item(doc, "pavimento_id", ""), varias_plantas) or [(OUTROS_DESENHOS, [nome])]
        if tipo in _DESENHOS:
            return [(OUTROS_DESENHOS, [nome.split(" — ")[0]])]
        rotulo = CATEGORIAS.get(tipo, ("outros elementos",))[0]
        rotulo = rotulo[0].upper() + rotulo[1:]
        if tipo.startswith("armadura_"):
            rotulo = _DA_APLICACAO.get(ap.get("elemento"), _DA_APLICACAO.get(ap.get("tipo"), rotulo))
        if ap.get("formato") == "tipico":                    # EO.4: o da parede sobre laje, na folha das lajes
            return [(TIPICOS, [nome])]
        if ap.get("tipo") == "elevacao_cabos_laje":
            return [("Cabos de protensão", [nome])]
        pecas = ap.get("pecas")
        if isinstance(pecas, list) and pecas and all(isinstance(x, str) for x in pecas):
            return [(rotulo, pecas)]
        for chave, grupo in (("lajes", rotulo), ("cabos", "Cabos de protensão")):
            ids = ap.get(chave)
            nomes = [self._nomes[x] for x in ids if isinstance(x, str) and x in self._nomes] \
                if isinstance(ids, list) else []
            if nomes:
                return [(grupo, nomes)]
        return [(rotulo, [nome])]

    def _da_metalica(self, nome: str, ap: dict) -> list[tuple[str, list[str]]]:
        """LF.2: pelo conjunto de folhas do desenho (`metalica_folha`) e pelo que ele grava."""
        folha, marca, vista = ap.get("folha_lajes"), ap.get("marca"), ap.get("vista_id")
        if folha == "met_montagem":
            if vista:                                        # criada pelo usuário, com o nome dele
                return [(self._vistas_criadas.get(vista, VISTAS), [nome])]
            if _DA_TORRE.search(nome):
                return [(TORRES, [nome])]
            return [(next((g for comeco, g in _MONTAGEM if nome.startswith(comeco)), VISTAS), [nome])]
        if folha == "met_ligacoes":
            if ap.get("no"):
                return [(LIGACOES, [_vezes(ap["no"], ap)])]
            if nome.startswith("Base ") and not vista:
                pilares = sorted({str(x).lstrip("*") for x in ap.get("pecas") or ()}, key=_chave_natural)
                return [(BASES, [f"{nome} ({', '.join(pilares)})" if pilares else nome])]
            return [(LIGACOES if vista or nome.startswith("Detalhe ") else OUTROS_DESENHOS, [nome])]
        if marca and folha == "met_conjuntos":
            if ap.get("peca_simples"):                       # MET.30: só o perfil do conjunto
                return [(PERFIS, [_vezes(marca, ap)])]
            pecas = ap.get("pecas") or ()                    # a escada ES1 é o conjunto e a peça: não se repete
            return [(CONJUNTOS, [_vezes(marca, ap)]), (PECAS, [] if set(pecas) == {marca} else list(pecas))]
        if marca and folha == "met_chapas":
            return [(CHAPAS, [_vezes(marca, ap)])]
        return [] if nome == "Simbologia dos furos" else [(OUTROS_DESENHOS, [nome])]

    def _da_planta(self, pavimento_id: str, com_pavimento: bool) -> list[tuple[str, list[str]]]:
        pav = next((p for p in self.edificio.pavimentos if p.id == pavimento_id), None)
        if pav is None:
            return []
        pilares = [p.nome for p in self.edificio.pilares
                   if pav.id in (p.nasce_pavimento_id, p.morre_pavimento_id)
                   or any(la.pavimento_id == pav.id for la in p.lances)]
        grupos = [("Pilares", pilares)] + [(r, [x.nome for x in getattr(pav, lista)]) for lista, r in _NA_PLANTA]
        # folha com plantas de mais de um pavimento (encarte): a L1 de um não é a L1 do outro
        return [(f"{r} — {pav.nome}" if com_pavimento else r, nomes) for r, nomes in grupos if nomes]


def aviso_sem_elementos(folha) -> str:
    return SO_MEMORIAL if e_memorial(folha) else SEM_DESENHOS
