"""SF.5 (23/12/2026): a tabela geral de cargas da prancha de locação acompanha o processamento global. Sem Qt.

A tabela (`planta_cargas_desenho`) mostra as reações do pórtico, que mudam com qualquer planta do edifício; até aqui só a
janela «Planta de cargas» a refazia, e a prancha de locação saía na emissão com as cargas de antes. Agora:

- `conferir`: ao fim do global, a tabela é refeita com o pórtico que ele guardou e comparada com a da folha; se um valor
  impresso mudou, a folha fica «Desatualizada». Sem o pórtico guardado, vale a marca do modelo (`marca`), a favor da
  segurança: modelo mudado = tabela a refazer.
- `refeita`: ao atualizar a folha e ao emitir, a tabela é refeita com as opções guardadas no edifício e o pórtico
  guardado do modelo de agora. Sem ele (modelo mudado depois do global) a tabela espera o global: atualizar e emitir
  nunca resolvem o pórtico.
"""
from __future__ import annotations

ESPERA_O_GLOBAL = "as reações mudam com o modelo; rode o processamento global e atualize a folha"
DESENHO = "planta_cargas"


def tabelas_nas_folhas(edificio, folha_ids=None) -> list[tuple]:
    """[(documento da tabela, id da folha)] das tabelas com vista (só as de `folha_ids`, se dado)."""
    from estructo.desenho.planta_folha import TIPO_PLANTA_CARGAS
    from estructo.modelo.documentos_sob_demanda import campo_do_item, id_do_item, itens_crus, por_id
    ids = {id_do_item(d) for d in itens_crus(edificio.documentos) if campo_do_item(d, "tipo") == TIPO_PLANTA_CARGAS}
    if not ids:
        return []
    docs = por_id(edificio.documentos)
    return [(docs[v.documento_id], v.folha_id) for v in edificio.vistas_folha
            if v.documento_id in ids and (folha_ids is None or v.folha_id in folha_ids)]


def marca(projeto, edificio, opcoes=None) -> str:
    """O que define a tabela: o modelo que a análise lê (as assinaturas do global), as opções e o nome das linhas."""
    import hashlib

    from estructo import processamento as prc
    from estructo.fundacoes import planta_cargas as pc
    opcoes = opcoes or pc.opcoes_do_edificio(edificio)
    linhas = [(nome, [p.id for p in ps]) for nome, _f, ps in pc.elementos(edificio, [p.id for p in edificio.pilares])]
    partes = (sorted(prc.assinaturas_da_analise(edificio, projeto.criterios).items()), opcoes.como_dict(), linhas)
    return hashlib.sha1(repr(partes).encode("utf-8")).hexdigest()


def _nova(projeto, edificio, doc, portico):
    from estructo.desenho import planta_cargas_desenho as pcd
    from estructo.fundacoes import planta_cargas as pc
    opcoes = pc.opcoes_do_edificio(edificio)
    casos, escolhidos, linhas, _avisos = pc.processar(projeto, edificio, portico, opcoes)
    if not escolhidos or not linhas:
        raise ValueError("nenhum dos casos escolhidos existe no pórtico de agora; escolha-os na Planta de cargas")
    return pcd.documento(edificio, doc.pavimento_id or pcd.pavimento_da_fundacao(edificio).id, casos, escolhidos, linhas,
                         opcoes)


def _portico_de_agora(projeto, edificio):
    """O pórtico guardado do modelo de agora, com o enrijecido e o VTN que a tabela usa, ou None."""
    from estructo import execucao_global as eg
    portico = eg.portico_guardado(projeto, edificio)
    return portico if getattr(portico, "com_extras", False) else None


def _igual(doc, nova) -> bool:
    from estructo.desenho import planta_folha as plf
    return doc.escala == nova.escala and plf.mesmo_desenho(doc, plf.dxf_do_documento(nova))


def conferir(projeto, edificio) -> list[str]:
    """Ao fim do global: marca as folhas cuja tabela não tem mais as reações de agora; devolve os títulos delas."""
    from estructo.modelo import emissao as em
    tabelas = tabelas_nas_folhas(edificio)
    if not tabelas:
        return []
    agora = marca(projeto, edificio)
    folhas = {f.id: f for f in edificio.folhas}
    titulos = []
    for doc, folha_id in tabelas:
        if folha_id not in folhas or (doc.aplicacao or {}).get("reacoes") == agora:
            continue
        portico = _portico_de_agora(projeto, edificio)
        if portico is not None:
            try:
                if _igual(doc, _nova(projeto, edificio, doc, portico)):
                    continue
            except ValueError:                      # o caso escolhido sumiu: a tabela está para trás
                pass
        em.marcar_desatualizada(folhas[folha_id], em.DETALHAMENTO, DESENHO, "")
        em.registrar_alteracao(folhas[folha_id], em.DETALHAMENTO, DESENHO, "")
        titulos.append(folhas[folha_id].titulo)
    return titulos


def refeita(projeto, edificio, doc):
    """A diferença que põe a tabela `doc` em dia com as reações de agora; None se já está. ValueError sem o
    pórtico do modelo de agora. O mesmo tamanho troca só o desenho (a posição na folha fica); outro tamanho repõe a tabela com as
    observações embaixo, com o canto superior direito onde estava (`gerar_folhas.tabela_de_cargas_na_locacao`)."""
    from estructo.desenho import documento as dd
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import comandos as cm
    agora = marca(projeto, edificio)
    if (doc.aplicacao or {}).get("reacoes") == agora:
        return None
    portico = _portico_de_agora(projeto, edificio)
    if portico is None:
        raise ValueError(ESPERA_O_GLOBAL)
    nova = _nova(projeto, edificio, doc, portico)
    nova.aplicacao["reacoes"] = agora
    if _igual(doc, nova):
        return cm.alterar(edificio, doc.id, aplicacao={**(doc.aplicacao or {}), "reacoes": agora})
    a, b = dd.caixa(doc), dd.caixa(nova)
    mesmo_tamanho = doc.escala == nova.escala and all(abs(x - y) < 1e-6 for x, y in zip(a, b))
    if mesmo_tamanho and (doc.aplicacao or {}).get("series") == nova.aplicacao.get("series"):
        return cm.alterar(edificio, doc.id, objetos=nova.objetos, aplicacao=nova.aplicacao)
    return gf.tabela_de_cargas_na_locacao(edificio, nova, projeto.criterios_pranchas)[0]


def em_dia(edificio, folha_id: str) -> None:
    """A janela «Planta de cargas» acabou de refazer a tabela: a marca dela sai da folha (as outras ficam)."""
    for f in edificio.folhas:
        if f.id == folha_id:
            f.desatualizada = [x for x in f.desatualizada if x[1] != DESENHO]
