"""Fatia 1 (17/11/2026): detalhes das vigas do modelo pelo processamento de cada pavimento. Sem Qt.

Cada planta com vigas é processada pela grelha dela (`vigas.processamento.processar_pavimento`: grelha → esforços →
V.5 → V.6) e cada viga dimensionada vira um documento «armadura_viga» (`viga_desenho.documento`), no pavimento dela.
A viga que não fecha (sem apoio, esforço recusado, arranjo que não cabe) não tem detalhe e vira aviso com o nome dela.
Sem armadura fictícia: o detalhe só existe com a armação calculada (ordem do Eng. Rodrigo, 17/11/2026).
"""
from __future__ import annotations

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho.montagem import chave_natural


def estribos_no_gabarito(projeto, edificio) -> bool:
    """Critério «Vigas: mostrar as linhas dos estribos dentro da viga» (18/11/2026)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    return bool(cr.valor_efetivo("vigas_estribos_no_gabarito", crit, edificio.norma, edificio=edificio.id).valor)


def criterios_protensao(projeto, edificio) -> dict:
    """W.6: ponta para protensão e massa da monocordoalha da tabela de protensão (critérios de 23/11/2026, D-533)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    v = lambda k: float(cr.valor_efetivo(k, crit, edificio.norma, edificio=edificio.id).valor)   # noqa: E731
    return {"ponta_protensao": v("protensao_ponta_protensao"), "massa_cordoalha": v("protensao_massa_cordoalha")}


def documentos(projeto, edificio, grelhas=None) -> tuple[list, list[str]]:
    """`grelhas`: {id do pavimento: ProcessamentoGrelha} do processamento global, com as vigas já dimensionadas; a
    planta que falta é processada aqui e guardada no dicionário."""
    from estructo.vigas import processamento as pr
    docs, avisos = [], []
    gabarito = estribos_no_gabarito(projeto, edificio)
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.vigas:
            continue
        try:
            proc = grelhas.get(pav.id) if grelhas is not None else None
            if proc is None or not proc.vigas:
                proc = pr.processar_pavimento(projeto, edificio, pav.id)
                from estructo.protensao import processamento as ppr     # protendidas (23/11/2026)
                ppr.processar_protendidas(projeto, edificio, proc)
                if grelhas is not None:
                    grelhas[pav.id] = proc
        except Exception as erro:                 # grelha que não monta ou mecanismo: o pavimento inteiro fica de fora
            avisos.append(f"{pav.nome}: grelha não resolvida ({str(erro)[:160]})")
            continue
        for vp in sorted(proc.vigas.values(), key=lambda x: chave_natural(x.nome)):
            if not vp.ok:
                avisos.append(f"{pav.nome} {vp.nome}: não dimensionada ({vp.erro})")
                continue
            if getattr(vp, "protensao", None) is not None:     # viga protendida: passiva + cabos (W.6, 23/11/2026)
                from estructo.protensao import desenho as pdes
                viga = next((v for v in pav.vigas if v.id == vp.viga_id), None)
                doc = pdes.documento(vp, viga, estribos_no_gabarito=gabarito, **criterios_protensao(projeto, edificio))
                if "erro" in doc.aplicacao.get(pdes.CHAVE_APLICACAO, {}):
                    avisos.append(f"{pav.nome} {vp.nome}: cabos sem detalhe "
                                  f"({doc.aplicacao[pdes.CHAVE_APLICACAO]['erro']})")
            else:
                doc = vd.documento(vp.dimensionamento, vp.armacao, vp.nome, estribos_no_gabarito=gabarito)
            doc.pavimento_id = pav.id
            docs.append(doc)
            avisos += [f"{pav.nome} {vp.nome}: {a}" for a in vp.avisos]
    return docs, avisos
