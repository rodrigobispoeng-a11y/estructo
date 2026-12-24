"""FR.1: conferência automática do projeto (Procedimentos França, D-1060). Sem Qt.

Os checklists de desenho do escritório (procedimentos França 9301 pilares, 9501 lajes e 9999 fôrma × armação; material
com direitos autorais, só em `privado/franca/`, nunca no repositório) viram itens de conferência escritos com as nossas
palavras. Cada item lê o modelo e os detalhes já gerados, sem cálculo novo, e sai numa de três situações:

- OK: conferido e sem ocorrência;
- ALERTA: conferido, com ocorrência (cada elemento vira um aviso na Central, código FR-PIL-nn, FR-LAJ-nn, FR-CON-nn);
- NÃO VERIFICÁVEL: o programa não tem como conferir (falta o detalhe, ou a regra ainda não existe), e o engenheiro
  confere à mão. O motivo vai junto.

Os procedimentos França são referência e não padrão do escritório (D-1060): o alerta pede atenção, não muda resultado.
A Central recebe os alertas pela origem `CONFERENCIA` (`avisos.FRENTES_DO_MODELO`); o memorial traz a tabela
«Conferência do projeto» no anexo de auditoria (`secoes_do_memorial`).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.avisos import CONFERENCIA  # origem dos avisos na Central

OK = "OK"
ALERTA = "ALERTA"
NAO_VERIFICAVEL = "NÃO VERIFICÁVEL"
SITUACOES = (OK, ALERTA, NAO_VERIFICAVEL)



@dataclass(frozen=True)
class Ocorrencia:
    """Um elemento com alerta no item: id (o link da Central), nome para a tabela, mensagem e, quando houver, a planta
    e o ponto (m) do marcador."""
    elemento_id: str | None
    elemento: str
    mensagem: str
    pavimento_id: str | None = None
    ponto: tuple[float, float] | None = None


@dataclass
class ItemConferencia:
    """Um item do checklist: código estável, o que se confere (frase curta), a situação e o motivo (no NÃO
    VERIFICÁVEL) ou o resumo (no OK)."""
    codigo: str
    descricao: str
    situacao: str
    observacao: str = ""
    ocorrencias: list[Ocorrencia] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.situacao not in SITUACOES:
            raise ValueError(f"situação {self.situacao!r} (uma de {', '.join(SITUACOES)})")
        if self.situacao == ALERTA and not self.ocorrencias:
            raise ValueError(f"{self.codigo}: alerta sem ocorrência")


def item(codigo: str, descricao: str, ocorrencias, ok: str = "") -> ItemConferencia:
    """ALERTA com as ocorrências; sem nenhuma, OK com o resumo `ok`."""
    oc = list(ocorrencias)
    return ItemConferencia(codigo, descricao, ALERTA if oc else OK, "" if oc else ok, oc)


def conferir(projeto, edificio) -> list[ItemConferencia]:
    """Todos os itens de conferência do edifício, na ordem dos códigos (pilares FR.1a, lajes FR.1b, fôrma × armação
    FR.1c)."""
    from estructo.conferencia import forma_armacao, lajes, pilares
    return (pilares.conferir(projeto, edificio) + lajes.conferir(projeto, edificio)
            + forma_armacao.conferir(projeto, edificio))


def avisos_da_conferencia(projeto, edificio) -> list:
    """A lista da Central (origem `CONFERENCIA`): um aviso por ocorrência dos itens em ALERTA. Só aviso (não bloqueia
    o processamento, regra da Central de 13/11/2026)."""
    from estructo import avisos as av
    saida = []
    for it in conferir(projeto, edificio):
        for oc in it.ocorrencias:
            saida.append(av.Aviso(it.codigo, av.AVISO, f"{oc.elemento}: {oc.mensagem}", oc.elemento_id, CONFERENCIA,
                                  oc.pavimento_id, oc.ponto))
    return saida


def secoes_do_memorial(projeto, edificio) -> list:
    """A seção «Conferência do projeto» do memorial (`memoria.Secao`): a tabela de todos os itens com a situação e,
    abaixo, os elementos de cada item em ALERTA."""
    from estructo import memoria as me
    itens = conferir(projeto, edificio)
    if not itens:
        return []
    linhas = []
    for it in itens:
        obs = it.observacao if it.situacao != ALERTA else f"{len(it.ocorrencias)} ocorrência(s); ver abaixo"
        linhas.append([it.codigo, it.descricao, it.situacao, me.limpar(obs)])
    blocos = [me.Paragrafo("Conferência automática do modelo e dos detalhes pelos checklists de desenho de "
                           "referência do escritório. ALERTA pede a atenção do engenheiro e não muda resultado; NÃO "
                           "VERIFICÁVEL fica para a conferência manual."),
              me.Tabela(["Código", "Item conferido", "Situação", "Observação"], linhas,
                        larguras=[0.15, 0.39, 0.17, 0.29])]
    from estructo.memoria_enxuta import juntar_por_texto
    juntos = juntar_por_texto((oc.elemento, (it.codigo, me.limpar(oc.mensagem))) for it in itens if it.situacao == ALERTA
                              for oc in it.ocorrencias)                   # RE.1: a mesma ocorrência numa linha só
    alertas = [[codigo, ", ".join(quais), texto] for quais, (codigo, texto) in juntos]
    if alertas:
        blocos += [me.Paragrafo("Elementos com alerta:"),
                   me.Tabela(["Código", "Elemento", "Ocorrência"], alertas, larguras=[0.15, 0.42, 0.43])]
    return [me.Secao("Conferência do projeto", blocos)]
