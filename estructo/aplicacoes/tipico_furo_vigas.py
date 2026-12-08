"""DT.5c: o típico de reforço de furo em viga preenchido com os dados de cada furo lançado no modelo. Sem Qt.

Decisão do Eng. Rodrigo (cartão de 08/12/2026, «Folha de vigas, área de típicos»): o típico preenchido entra na área
de detalhes típicos da folha de vigas do pavimento, um por grupo de furos iguais (`tipico_furo_viga.agrupar`); o
«Det. Fk»/«Corte Fk» da prancha de cada viga não muda. O desenho é o do típico aprovado (DT.5/DT.5b,
`desenho.tipico_furo_viga`) em verdadeira grandeza da viga, com as medidas e as peças do reforço que a armação da viga
calculou (`armacao.FuroArmado`, V.6c4b2/D-416) e a numeração dela; hipóteses na D-1381.

O documento é um detalhe típico (`tipo = "detalhe_tipico"`) da pasta Vigas do pavimento, com
`aplicacao["tipo"] = APLICACAO`: o «Detalhar elementos» o compara e refaz como os detalhes das vigas, e o «Gerar
detalhamento» o põe na reserva de detalhes típicos da folha de vigas do pavimento (`gerar_folhas`).
"""
from __future__ import annotations

from estructo.desenho import tipico_furo_viga as tf

APLICACAO = "tipico_furo_viga"
PASTA = "vigas"


def nome_do_documento(m: tf.Medidas) -> str:
    """«V1-F1», «V1-F1=V3-F1» (o «=» dos grupos de iguais, como as vigas igualadas: o «Detalhar» reconhece o grupo que
    se dividiu)."""
    return "=".join(f"{v}-{f}" for v, f in ((m.viga, m.furo), *m.iguais))


def documentos(pavimento_id: str, vigas) -> tuple[list, list[str]]:
    """Os documentos dos típicos de furo do pavimento e os avisos. `vigas`: [(ResultadoViga, ArmacaoViga)] das vigas
    dimensionadas do pavimento, na ordem dos detalhes."""
    from estructo.desenho import documento as dd
    medidas, avisos = [], []
    for res, arm in vigas:
        for fa in sorted(getattr(arm, "furos", None) or [], key=lambda f: f.s):
            try:
                medidas.append(tf.medidas_do_furo(res, arm, fa))
            except (ValueError, KeyError, AttributeError, StopIteration) as erro:
                avisos.append(f"{res.entrada.nome} {fa.nome}: típico de furo não preenchido ({erro})")
    docs = []
    for m in tf.agrupar(medidas):
        nome = nome_do_documento(m)
        try:
            det = tf.detalhe(m.v, m)
        except ValueError as erro:
            avisos.append(f"{nome}: típico de furo não desenhado ({erro})")
            continue
        doc = dd.de_detalhe(det)
        doc.id = dd._novo_id()
        doc.nome, doc.pasta, doc.pavimento_id = nome, PASTA, pavimento_id
        doc.aplicacao = {"tipo": APLICACAO, "furos": [[m.viga, m.furo], *map(list, m.iguais)],
                         "variante": m.v.nome, "objetos": [o.id for o in doc.objetos]}
        docs.append(doc)
    return docs, avisos


def e_tipico_de_furo(doc) -> bool:
    return isinstance(getattr(doc, "aplicacao", None), dict) and doc.aplicacao.get("tipo") == APLICACAO
