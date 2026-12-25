"""IU.TM1 (25/12/2026): peças de tipos diferentes selecionadas juntas no painel Propriedades, como no Tekla: as
propriedades comuns a todas, a lista de tipos que filtra a seleção e um Aplicar só (um Ctrl+Z)."""
from __future__ import annotations

from collections import OrderedDict

from estructo_ui.janelas import elementos as jel

# rótulos dos elementos sem descrição no painel (os outros usam o tipo da descrição)
_NOMES = {"BlocoEstacas": "Bloco sobre estacas", "BordoLivre": "Bordo", "CubetaLaje": "Cubeta",
          "JustapostasLaje": "Vigotas justapostas", "MarcaNivelLaje": "Marca de nível", "CortePlanta": "Corte",
          "CargaInternaPlanta": "Carga", "CargaPontual": "Carga", "CargaCobertura": "Carga",
          "CargaReservatorio": "Carga", "ImpactoPilar": "Carga", "NoMetalico": "Nó", "ObjetoVolumetria": "Volumetria",
          "FuroViga": "Furo em viga", "Muro": "Muro", "CortinaEstacas": "Cortina de estacas", "Tubulao": "Tubulão",
          "VigaAlavanca": "Viga alavanca", "BarraMetalica": "Barra metálica", "Parede": "Parede de concreto",
          "ChapaMetalica": "Chapa metálica", "ParafusosMetalicos": "Parafusos"}


def _rotulo(objeto) -> str:
    nome = type(objeto).__name__
    if nome == "DesenhoPlanta":
        return objeto.tipo
    if nome == "Laje" and jel.e_rampa(objeto):
        return "Rampa"
    return _NOMES.get(nome, nome)


class SelecaoMistaMixin:
    _tipos_da_selecao: "OrderedDict[str, tuple[str, ...]] | None" = None    # rótulo → ids da seleção de partida
    _pavimentos_da_selecao: dict | None = None        # id(objeto) → pavimento, só enquanto o painel misto se monta

    def _mostrar_mista(self, dados: list[tuple]) -> bool:
        """Mostra o painel da seleção de tipos diferentes (`dados`: os da árvore; o resto está em `_fora_da_arvore`).
        Devolve False se, no fim, é de um tipo só (o painel comum serve)."""
        pilares, vigas = [d for d in dados if d[0] == "pilar"], [d for d in dados if d[0] == "viga"]
        grupos: OrderedDict[str, list] = OrderedDict()
        for ident in [*(d[-1] for d in dados if d[0] not in ("pilar", "viga")), *sorted(self._fora_da_arvore)]:
            objeto = self._elemento_fora_da_arvore(ident)
            if objeto is not None:
                grupos.setdefault(_rotulo(objeto), []).append((ident, objeto))
        if len(grupos) + bool(pilares) + bool(vigas) < 2:
            return False
        tipos: OrderedDict[str, tuple[str, ...]] = OrderedDict()
        partes, sem_painel = [], False
        self._pavimentos_da_selecao = self._pavimentos_por_objeto()
        try:
            for rotulo, lista in (("Pilar", pilares), ("Viga", vigas)):
                if lista:
                    tipos[rotulo] = tuple(d[-1] for d in lista)
                    partes.append(self._parte_da_arvore(rotulo, lista))
            for rotulo, pares in grupos.items():
                tipos[rotulo] = tuple(i for i, _o in pares)
                painel = self._painel_do_tipo([o for _i, o in pares])
                sem_painel |= painel is None
                if painel is not None:
                    partes.append(painel[:2])
        finally:
            self._pavimentos_da_selecao = None
        total = sum(len(ids) for ids in tipos.values())
        if sem_painel:                       # um tipo sem propriedades no painel: nada em comum
            self.inspector.limpar(f"{total} elementos", "Os tipos selecionados não têm propriedades em comum. Escolha "
                                                       "os tipos na lista acima.")
        else:
            self._ocorrencia_so_se_comum(partes)
            self.inspector.mostrar_varios(partes)
        partida = self._tipos_da_selecao or {}
        if any(partida.get(r) != ids for r, ids in tipos.items()):      # não é um recorte da lista que está à mostra
            self._tipos_da_selecao = tipos
        return True

    @staticmethod
    def _ocorrencia_so_se_comum(partes) -> None:
        """J.9: a ocorrência da planta só vale na mista se todos os tipos variam por ocorrência; se não, edita-se o tipo."""
        if not all(any(p.chave == "ocorrencia" for p in d.propriedades) for d, _o in partes):
            for o in (o for _d, objetos in partes for o in objetos):
                if getattr(o, "ocorrencia", 0):
                    o.ocorrencia = jel.TODAS_OCORRENCIAS

    def _parte_da_arvore(self, rotulo: str, dados: list[tuple]) -> tuple:
        """(descrição, adaptadores) dos pilares ou das vigas da seleção."""
        por_edificio = {e.id: e for e in self.projeto.edificios}
        edificio = por_edificio[dados[0][1]]
        if rotulo == "Pilar":
            pilares = {p.id: (e, p) for e in self.projeto.edificios for p in e.pilares}
            objetos = [jel.AtributosPilar(*pilares[d[2]], self.pavimento_atual) for d in dados]
            pav = next((x for x in edificio.pavimentos if x.id == self.pavimento_atual), None)
            if pav is not None and not all(o.pilar.lance(pav.id) is not None for o in objetos):
                pav = None
            descricao = jel.descricao_pilar(edificio, objetos)
        else:
            vigas = {v.id: (v, p) for e in self.projeto.edificios for p in e.pavimentos for v in p.vigas}
            objetos = [jel.AtributosViga(*vigas[d[3]]) for d in dados]
            pav = objetos[0].pavimento if all(o.pavimento is objetos[0].pavimento for o in objetos) else None
            descricao = jel.descricao_viga(edificio, objetos)
        return self._na_ocorrencia(descricao, objetos, pav), objetos

    def _pavimentos_por_objeto(self) -> dict[int, object]:
        """Uma passada só no projeto; o painel misto pergunta o pavimento de cada peça."""
        lugares = {}
        for e in self.projeto.edificios if self.projeto else ():
            for pav in e.pavimentos:
                for objeto in self._objetos_do_pavimento(pav):
                    lugares[id(objeto)] = pav
        return lugares

    def _atualizar_lista_de_tipos(self, dados: list[tuple]) -> None:
        """A lista de tipos no alto do painel. Fica a da seleção de partida enquanto o que está selecionado são tipos
        inteiros dela; outra seleção a troca."""
        tipos = self._tipos_da_selecao
        if tipos is None:
            return
        agora = {d[-1] for d in dados if isinstance(d, tuple)} | set(self._fora_da_arvore)
        marcados = [r for r, ids in tipos.items() if agora.issuperset(ids)]
        if not marcados or sum(len(tipos[r]) for r in marcados) != len(agora):
            self._tipos_da_selecao = None
            self.inspector.definir_tipos([])
            return
        self.inspector.definir_tipos([(r, len(ids), r in marcados) for r, ids in tipos.items()])

    def escolher_tipos_da_selecao(self, rotulos) -> None:
        """Marca na seleção só os tipos dados da lista (a planta e o 3D acompanham)."""
        if self._tipos_da_selecao is None:
            return
        self._selecionar_do_3d(frozenset(i for r in rotulos for i in self._tipos_da_selecao.get(r, ())))

    def _aplicar_em_varios(self, partes, alteracoes: dict) -> bool:
        """Aplica as mesmas alterações em cada tipo, num Ctrl+Z só. Recusa em um tipo desfaz o que os outros já tinham
        recebido. Os que passam pela validação do domínio vão antes."""
        partes = sorted(partes, key=lambda par: not getattr(par[1][0], "dominio", False))
        pilha = self.pilha_desfazer
        pilha.beginMacro("Alterar propriedades")
        ok = all(self._aplicar_no_tipo(objetos, dict(alteracoes)) for _d, objetos in partes)
        pilha.endMacro()
        if not ok:
            motivo = self.statusBar().currentMessage()
            comando = pilha.command(pilha.index() - 1)
            if comando is not None:
                comando.setObsolete(True)
                pilha.undo()
            self.statusBar().showMessage(motivo or "Não foi possível aplicar em todas as peças: nada mudou", 8000)
        return ok
