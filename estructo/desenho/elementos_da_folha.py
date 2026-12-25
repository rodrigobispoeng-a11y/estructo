"""LF.1 (Eng. Rodrigo, 25/12/2026: «No gerenciador de folhas de emissão, cada folha terá um submenu recolhido que
apresenta os elementos que fazem parte daquela folha»): o que há em cada folha, em grupos («Vigas: V1, V2=V3»). Sem Qt.

Sai das vistas da folha (`Edificio.vistas_folha`) e do que cada documento já grava, sem montar os documentos pendentes
(M10): a obra grande abre a lista na mesma hora.

- Detalhe de armadura: o nome do detalhe, com os iguais e os lances («P1=P4 Lances 1 - 6»).
- Planta de lajes e peça pré-moldada: as lajes e as peças gravadas na aplicação; cabos em planta, as RPUs deles.
- Planta de fôrmas: os elementos do pavimento dela; o pilar, em todas as plantas por onde passa.
- Cortes, perspectivas e tabelas ficam em «Outros desenhos», no fim; títulos, notas e simbologia não entram.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from estructo.modelo.documentos_sob_demanda import campo_do_item, id_do_item, itens_crus
from estructo.modelo.emissao import CATEGORIAS, _chave_natural, e_memorial

_COMPLEMENTO = re.compile(r"\s+(?:Lances?\b|\(|- )")      # «P1 Lances 1 - 6», «V1 (capa)»: o elemento é o do começo
OUTROS_DESENHOS = "Outros desenhos"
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
                            "Vigas de rigidez", "Cabos de protensão"})
# listas do pavimento que a planta de fôrmas mostra, na ordem da lista
_NA_PLANTA = (("vigas", "Vigas"), ("lajes", "Lajes"), ("escadas", "Escadas"), ("blocos", "Blocos"),
              ("sapatas", "Sapatas"), ("tubuloes", "Tubulões"), ("vigas_alavanca", "Vigas alavanca"),
              ("muros", "Muros"), ("cortinas", "Cortinas"), ("paredes", "Paredes"), ("piscinas", "Piscinas"),
              ("consolos", "Consolos"))


@dataclass(frozen=True)
class GrupoDeElementos:
    rotulo: str                    # «Vigas»
    nomes: tuple[str, ...]         # como no título do detalhe («V1», «V2=V3»), em ordem natural

    @property
    def quantidade(self) -> int:
        """Quantos elementos: «V2=V3» conta dois; «P1 Lances 1 - 6» e «P1 Lances 7 - 8», um só."""
        return len({x.strip() for n in self.nomes for x in _COMPLEMENTO.split(n)[0].split("=") if x.strip()})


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

    def _indexar(self) -> None:
        e = self.edificio
        self._documentos = {id_do_item(d): d for d in itens_crus(e.documentos)}
        for v in e.vistas_folha:
            self._vistas.setdefault(v.folha_id, []).append(v.documento_id)
        for pav in e.pavimentos:
            rpus = {r.id: r.nome for r in pav.rpus}
            self._nomes.update((x.id, x.nome) for x in pav.lajes)
            self._nomes.update((c.id, rpus.get(c.rpu_id) or c.nome) for c in pav.cabos_laje)

    def da_folha(self, folha) -> list[GrupoDeElementos]:
        if self._documentos is None:
            self._indexar()
        plantas = {campo_do_item(d, "pavimento_id") for d in map(self._documentos.get, self._vistas.get(folha.id, ()))
                   if d is not None and campo_do_item(d, "tipo") == "planta_formas"}
        grupos: dict[str, dict[str, None]] = {}
        for i in self._vistas.get(folha.id, ()):
            doc = self._documentos.get(i)
            for rotulo, nomes in self._do_documento(doc, len(plantas) > 1) if doc is not None else ():
                grupos.setdefault(rotulo, {}).update(dict.fromkeys(n for n in nomes if n))
        saida = [GrupoDeElementos(r, tuple(sorted(nomes, key=_chave_natural))) for r, nomes in grupos.items() if nomes]
        return sorted(saida, key=lambda g: g.rotulo == OUTROS_DESENHOS)

    def _do_documento(self, doc, varias_plantas: bool = False) -> list[tuple[str, list[str]]]:
        tipo = campo_do_item(doc, "tipo", "")
        nome = campo_do_item(doc, "nome", "") or "(sem nome)"
        ap = campo_do_item(doc, "aplicacao")
        ap = ap if isinstance(ap, dict) else {}
        if tipo in _FORA_TIPOS or ap.get("tipo") in _FORA_APLICACOES:
            return []
        if tipo == "planta_formas":
            return self._da_planta(campo_do_item(doc, "pavimento_id", ""), varias_plantas) or [(OUTROS_DESENHOS, [nome])]
        if tipo in _DESENHOS:
            return [(OUTROS_DESENHOS, [nome.split(" — ")[0]])]
        rotulo = CATEGORIAS.get(tipo, ("outros elementos",))[0]
        rotulo = rotulo[0].upper() + rotulo[1:]
        if tipo.startswith("armadura_"):
            rotulo = _DA_APLICACAO.get(ap.get("elemento"), _DA_APLICACAO.get(ap.get("tipo"), rotulo))
        if ap.get("formato") == "tipico":                    # EO.4: o da parede sobre laje, na folha das lajes
            return [("Detalhes típicos", [nome])]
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
