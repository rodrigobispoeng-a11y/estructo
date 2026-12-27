"""Os sólidos da estrutura metálica de um comando para o outro (MT.1): a janela da vista de trabalho guarda os que leu e, com a diferença do comando,
refaz só o que ela toca. Sem Qt.

O que muda com uma barra, uma chapa ou um grupo de parafusos: a própria peça, o que as ligações cortam nas outras, os parafusos com ela no alcance e
as chapas em volta desses parafusos, que só têm o furo do que eles apertam. Qualquer outra diferença (pilar, viga, pavimento) e a mudança dos perfis do
catálogo leem o edifício inteiro.
"""
from __future__ import annotations

import numpy as np

from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.chapa_dobrada import regioes
from estructo.geometria.solidos import solidos_do_pilar
from estructo.geometria.solidos_metalicos import da_barra, do_pilar
from estructo.modelo.ligacoes_modelo import dos_perfis
from estructo.modelo.perfis_metalicos import catalogo

DA_PECA = {"BarraMetalica", "ChapaMetalica", "ParafusosMetalicos"}
# sem sólido próprio; o que a ligação corta aparece em `dos_perfis`
SEM_SOLIDO = {"LigacaoMetalica", "NoMetalico", "SoldaMetalica", "ConjuntoMetalico", "VistaTrabalho", "GrupoOrganizador", "VistaDesenho",
              "LigacaoDeProjeto", "NumeracaoMetalica", "OrganizacaoMetalica", "CasoIgnorado"}
FOLGA = 1e-6             # m


class SolidosProntos:
    def __init__(self) -> None:
        self._edificio, self._diferencas = None, []

    def mudou(self, diferenca) -> None:
        if self._edificio is not None:
            self._diferencas.append(diferenca)

    def esquecer(self) -> None:
        """O modelo pode ter mudado sem diferença: a próxima leitura é inteira."""
        self._edificio = None
        self._diferencas = []

    def ler(self, edificio) -> dict[str, list]:
        """O mesmo que `vista_de_trabalho.prontos`, num dicionário novo."""
        diferencas, self._diferencas = self._diferencas, []
        tocadas = [x for d in diferencas for x in (*d.criados, *d.alterados, *d.apagados)]
        cotas, perfis = tuple((p.id, p.cota) for p in edificio.pavimentos), catalogo()
        if self._edificio is not edificio or cotas != self._cotas or perfis is not self._perfis or not {x.tipo for x in tocadas} <= DA_PECA | SEM_SOLIDO:
            self._edificio = None                                # um erro no meio não deixa leitura pela metade
            self._ler_tudo(edificio)
            self._edificio, self._cotas, self._perfis = edificio, cotas, perfis
        elif tocadas:
            self._edificio = None
            self._ler_o_que_mudou(edificio, {x.id for x in tocadas if x.tipo in DA_PECA})
            self._edificio = edificio
        return dict(self._solidos)

    def _ler_tudo(self, edificio) -> None:
        from estructo.aplicacoes.vista_de_trabalho import prontos
        with pa.lendo(edificio):
            self._solidos = prontos(edificio)
            self._prismas: dict[str, list] = {}
            for x in pa.prismas_lidos(edificio):
                self._prismas.setdefault(x.id, []).append(x)
            self._ligadas = dos_perfis(edificio)
            self._alcances = {g.id: pa._alcance(g) for g in edificio.parafusos_metalicos}  # noqa: SLF001
            self._voltas = {c.id: _volta(c) for c in edificio.chapas_metalicas}

    def _ler_o_que_mudou(self, edificio, mudaram: set[str]) -> None:
        from estructo.aplicacoes.vista_de_trabalho import vigas_prontas
        listas = edificio.pilares, edificio.barras_metalicas, edificio.chapas_metalicas, edificio.parafusos_metalicos
        pilares, barras, chapas, grupos = ({x.id: x for x in lista} for lista in listas)
        ligadas = dos_perfis(edificio)
        cortadas = {i for i in {*ligadas, *self._ligadas} if ligadas.get(i) != self._ligadas.get(i)}
        refazer = mudaram | cortadas
        caixas = [x.caixa for i in refazer for x in self._prismas.pop(i, ())]
        for x in pa.prismas(edificio, refazer, ligadas=ligadas) if refazer else ():
            self._prismas.setdefault(x.id, []).append(x)
            caixas.append(x.caixa)
        # os parafusos que mudaram, com o lugar de antes e o de agora
        eles = [i for i in mudaram if i in self._alcances or i in grupos]
        dos_parafusos = [self._alcances.pop(i) for i in eles if i in self._alcances]
        self._alcances = {i: self._alcances.get(i) or pa._alcance(g) for i, g in grupos.items()}  # noqa: SLF001
        dos_parafusos += [self._alcances[i] for i in eles if i in grupos]
        self._voltas = voltas = {i: _volta(c) if i in mudaram or i not in self._voltas else self._voltas[i] for i, c in chapas.items()}

        novas = {i for i in mudaram if i in grupos} | _tocadas(self._alcances, caixas).keys()
        furadas = {i for i in mudaram if i in chapas} | _tocadas(voltas, [*dos_parafusos, *(self._alcances[i] for i in novas)]).keys()
        vigas = cortadas - barras.keys() - pilares.keys()
        feitos = vigas_prontas(edificio) if vigas else {i: s for i, s in self._solidos.items() if i in self._das_vigas(edificio)}
        with pa.lendo(edificio):
            pa.dar_por_lidos(edificio, [x for i in self._em_ordem(edificio) for x in self._prismas.get(i, ())] if novas or furadas else [],
                             {i: [grupos[k] for k in _tocadas(self._alcances, [voltas[i]])] for i in furadas})
            antes = self._solidos
            feitos.update((i, do_pilar(edificio, p, solidos_do_pilar(edificio, p), ligadas) if i in cortadas else antes[i]) for i, p in pilares.items())
            feitos.update((i, da_barra(edificio, b, ligadas) if i in refazer or i not in antes else antes[i]) for i, b in barras.items())
            feitos.update((i, pa.solidos_da_chapa(edificio, c) if i in furadas or i not in antes else antes[i]) for i, c in chapas.items())
            feitos.update((i, pa.solidos_dos_parafusos(edificio, g) if i in novas or i not in antes else antes[i]) for i, g in grupos.items())
        self._solidos, self._ligadas = feitos, ligadas

    @staticmethod
    def _das_vigas(edificio) -> set[str]:
        return {v.id for pav in edificio.pavimentos for v in pav.vigas}

    @staticmethod
    def _em_ordem(edificio):
        """A ordem de `pecas_de_aco.prismas`."""
        vistas = dict.fromkeys(v.id for pav in edificio.pavimentos for v in pav.vigas)
        return [*(p.id for p in edificio.pilares), *vistas, *(b.id for b in edificio.barras_metalicas), *(c.id for c in edificio.chapas_metalicas)]


def _volta(chapa) -> tuple:
    voltas = [pa._em_volta(r) for r in regioes(chapa)]  # noqa: SLF001
    return np.min([np.array(meio) - raio for meio, raio in voltas], axis=0), np.max([np.array(meio) + raio for meio, raio in voltas], axis=0)


def _tocadas(das_pecas: dict, caixas) -> dict[str, None]:
    """As peças, na ordem delas, com a caixa (mínimo, máximo) encostada em alguma de `caixas`."""
    if not das_pecas or not caixas:
        return {}
    lo, hi = (np.array([c[k] for c in das_pecas.values()], float) for k in (0, 1))
    toca = np.zeros(len(lo), bool)
    for a, b in caixas:
        toca |= np.all(lo <= np.asarray(b) + FOLGA, axis=1) & np.all(hi >= np.asarray(a) - FOLGA, axis=1)
    return {i: None for i, sim in zip(das_pecas, toca.tolist()) if sim}
