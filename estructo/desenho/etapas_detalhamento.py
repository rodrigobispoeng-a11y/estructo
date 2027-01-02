"""Etapas do «Gerar detalhamento» que mudam o modelo antes de montar as folhas (fase GD, Eng. Rodrigo, 11/12/2026).
Sem Qt.

Fluxo definido pelo Eng. Rodrigo: o processamento global calcula e arma todos os elementos com o desenho rápido; o
engenheiro confere, cota as fôrmas, põe notas, lança as RPUs e confere as flechas; o «Gerar detalhamento», por
etapas, faz o acabamento (refino dos textos, cabos de protensão, 3D, renders) e monta as folhas
(`desenho.gerar_folhas`).

- Protensão (GD.2): os cabos das lajes pelas RPUs e as vigas protendidas com os cabos (`protensao.gerar_cabos
  .do_edificio`, a mesma função do botão dos editores), preservando o que foi editado à mão. O hiperestático de
  protensão entra nos esforços pelo pórtico do global (VI.10b3d): RPU lançada ou mudada depois do último processamento
  deixa os esforços sem ele. D-1990 (hipótese adotada): aviso, sem bloquear.
- Peças pré-moldadas (PRE.4): o desenho de fôrma de cada peça, pela geometria do modelo (`pecas_pre_moldadas`).
- Estrutura metálica (MET.22): a montagem, as bases, as ligações, os conjuntos, as chapas e a lista de material (`estrutura_metalica`).
- Perspectivas (GD.4): depois de montar as folhas, cada figura de perspectiva já é renderizada no tamanho do papel e
  na resolução da emissão (`renderizar_perspectivas`); abrir a folha e emitir usam a imagem pronta.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo import comandos as cm

PROTENSAO = "protensao"


@dataclass
class ResultadoEtapa:
    diferenca: cm.Diferenca
    avisos: list[str] = field(default_factory=list)
    nomes: tuple = ()                        # dos desenhos gerados (MET.22e)


def tem_protensao(edificio, pavimentos=None) -> bool:
    """O edifício tem RPU com dois pontos ou viga protendida nos pavimentos escolhidos (ids; None = todos)?"""
    from estructo.modelo import elementos as el
    for p in edificio.pavimentos:
        if pavimentos is not None and p.id not in pavimentos:
            continue
        if any(len(r.pontos) >= 2 for r in p.rpus) or any(el.viga_protendida(v) for v in p.vigas):
            return True
    return False


def rpus_depois_do_global(edificio, assinaturas_do_global: dict | None, criterios=(), pavimentos=None) -> list[str]:
    """D-1990: os nomes dos pavimentos com RPU cuja planta mudou depois do último processamento global
    (`assinaturas_do_global`: `processamento.assinaturas_da_analise` ao fim dele; a assinatura da planta leva as RPUs,
    não os cabos em planta, que a própria etapa gera: RR.12), ou todos os que têm RPU quando não se sabe (None: sem
    global nesta sessão). Chamada ANTES de gerar os cabos."""
    from estructo import processamento as prc
    atuais = prc.assinaturas_da_analise(edificio, criterios) if assinaturas_do_global is not None else {}
    nomes = []
    for p in edificio.pavimentos:
        if pavimentos is not None and p.id not in pavimentos:
            continue
        if not any(len(r.pontos) >= 2 for r in p.rpus):
            continue
        if assinaturas_do_global is None or atuais.get(p.id) != assinaturas_do_global.get(p.id):
            nomes.append(p.nome)
    return nomes


def protensao(projeto, edificio, pavimentos=None, grelhas=None, aviso=None,
              assinaturas_do_global: dict | None = None) -> ResultadoEtapa:
    """Etapa Protensão (GD.2): os cabos do edifício numa diferença só (um desfazer), com o aviso da D-1990 primeiro.
    `grelhas`: {id do pavimento: ProcessamentoGrelha} do último global (a que falta é resolvida); `aviso(texto)`:
    andamento; `assinaturas_do_global`: as do fim do último global (D-1990; None = sem global conhecido)."""
    from estructo.protensao import gerar_cabos as gc
    avisos: list[str] = []
    if not tem_protensao(edificio, pavimentos):
        return ResultadoEtapa(cm.Diferenca(), avisos)
    depois = rpus_depois_do_global(edificio, assinaturas_do_global, getattr(projeto, "criterios", ()) or (),
                                   pavimentos)
    if depois:
        quando = ("mudada depois do último processamento global" if assinaturas_do_global is not None
                  else "sem processamento global nesta sessão")
        avisos.append("Protensão: " + ", ".join(depois) + f": planta com RPU {quando}; os esforços podem estar sem o "
                      "hiperestático de protensão de agora. Reprocesse antes de emitir (D-1990).")
    if aviso is not None:
        aviso("Gerando os cabos de protensão…")
    dif = gc.do_edificio(projeto, edificio, pavimentos=pavimentos, grelhas=grelhas, aviso=avisos.append)
    return ResultadoEtapa(dif, avisos)


def protensao_no_processo(edificio_id: str, pavimentos=None, grelhas=None, assinaturas_do_global=None) -> ResultadoEtapa:
    """GD.10 (14/12/2026): a `protensao` num processo de trabalho iniciado com o projeto
    (`vigas.processamento.iniciar_processo`): o «Gerar detalhamento» calcula os cabos ali enquanto monta as folhas de
    fôrmas. O mesmo resultado (as entradas da diferença acham os objetos pelo id)."""
    from estructo.vigas import processamento as vpr
    projeto = vpr._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    return protensao(projeto, edificio, pavimentos, grelhas, assinaturas_do_global=assinaturas_do_global)


def renderizar_perspectivas(edificio, criterios=None, folha_ids=None, aviso=None) -> int:
    """GD.4 (Eng. Rodrigo, 11/12/2026: «os render são feitos» no Gerar detalhamento): renderiza cada figura das
    perspectivas postas em folha, com o tamanho de papel da vista (caixa · 1000 / N) e o estilo dos critérios, os
    mesmos de `saida_folha` na emissão; a imagem fica guardada (`perspectivas_folha.arquivo_da_figura`) e a folha e a
    emissão a reaproveitam. Figura com render pronto (ray tracing) não é refeita. `folha_ids` None = todas as folhas.
    `aviso(texto, i, n)` a cada figura. Devolve quantas imagens ficaram prontas."""
    from estructo.desenho import folha as fl
    from estructo.desenho import perspectivas_folha as pf
    docs = {d.id: d for d in edificio.documentos}
    pedidos = []
    for folha in edificio.folhas:
        if folha_ids is not None and folha.id not in folha_ids:
            continue
        for v in fl.vistas_impressas(edificio, folha, criterios):
            doc = docs.get(v.documento_id)
            if doc is None or not pf.e_perspectiva(doc):
                continue
            estilo = pf.estilo_do_documento(doc, criterios)
            for f in pf.figuras(doc):
                x0, y0, x1, y1 = f.caixa
                pedidos.append((f, estilo, (x1 - x0) * 1000.0 / v.escala, (y1 - y0) * 1000.0 / v.escala))
    prontas = 0
    memo: dict = {}                                 # EM.4: os prismas do edifício uma vez para todas as figuras
    for i, (f, estilo, lmm, amm) in enumerate(pedidos, 1):
        if aviso is not None:
            aviso(f"Renderizando a perspectiva {f.vista} ({i} de {len(pedidos)})…", i, len(pedidos))
        if pf.arquivo_da_figura(edificio, f, estilo, lmm, amm, memo) is not None:
            prontas += 1
    return prontas


def pecas_pre_moldadas(projeto, edificio) -> ResultadoEtapa:
    """PRE.4: os desenhos de fôrma das peças pré-moldadas em dia com o modelo (`_em_dia`)."""
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    return _em_dia(projeto, edificio, "pecas", pd.TIPO, "Fôrmas das peças pré-moldadas")


INTEIRA = "inteira"                # em `aplicacao`: o desenho saiu com a obra inteira, e não de uma escolha


def estrutura_metalica(projeto, edificio, escolha=None) -> ResultadoEtapa:
    """MET.22: os desenhos de montagem e fabricação da estrutura metálica em dia com o modelo (`_em_dia`). `escolha` (MET.22e,
    `metalica_desenho.Escolha`): só esses são refeitos, e os outros ficam como estão."""
    from estructo.aco import numeracao as nu
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_folha as mf
    with nu.passar_aos_codigos_novos(escolha is None or escolha.inteira):
        c = md.com_os_codigos_novos(edificio, projeto.criterios, escolha)
        m = md.com_as_marcas_dos_perfis(c.edificio, projeto.criterios, escolha)
        return c.juntar(m.juntar(_em_dia(projeto, m.edificio, "metalicas", mf.TIPO, "Desenhos da estrutura metálica", escolha)))


def estrutura_metalica_nas_folhas(projeto, edificio) -> ResultadoEtapa:
    """MET.22e, «Atualizar folhas»: em dia só os desenhos que já existem, quando a estrutura inteira ainda não foi detalhada."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_folha as mf
    m = md.com_as_marcas_dos_perfis(edificio, projeto.criterios)
    ja = {dt.chave(d) for d in m.edificio.documentos if d.tipo == mf.TIPO}
    inteira = any(d.tipo == mf.TIPO and d.aplicacao.get(INTEIRA) for d in edificio.documentos)
    das_calhas = _calhas_sem_desenho(m.edificio)
    r = m.juntar(_em_dia(projeto, m.edificio, "metalicas", mf.TIPO, "Desenhos da estrutura metálica", so=None if inteira else ja | das_calhas.keys()))
    r.avisos += [f"{nome}: os cortes das calhas saíram de «{antes}» para este desenho; use «Gerar detalhamento» para pô-lo na folha"
                 for (*_x, nome), antes in das_calhas.items() if nome in r.nomes]
    return r


def _calhas_sem_desenho(edificio) -> dict[tuple, str]:
    """AS.2z5: {chave do desenho das calhas que falta: nome do desenho do telhamento, de antes, que ainda leva os cortes delas}. O editado ou
    verificado à mão não é refeito e fica com eles."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import metalica_folha as mf
    from estructo.aplicacoes import metalica_telhamento as mtl
    from estructo.desenho import verificacao as vf
    docs, falta = {dt.chave(d): d for d in edificio.documentos if d.tipo == mf.TIPO}, {}
    for (*resto, nome), d in docs.items():
        nova = (*resto, nome.replace(mtl.CORTES, mtl.DAS_CALHAS, 1))
        if nome.startswith(mtl.CORTES) and d.verificacao == vf.GERADA and nova not in docs and any(
                o.anotacao is not None and (o.anotacao.texto or "").startswith("CORTE ") and "CALHA" in o.anotacao.texto for o in d.objetos):
            falta[nova] = nome
    return falta


def _em_dia(projeto, edificio, detalhador: str, tipo: str, descricao: str, escolha=None, so=None) -> ResultadoEtapa:
    """Os desenhos que saem só da geometria, refeitos: o editado ou verificado à mão fica, com a marca ⚠, e o gerado de uma peça que não
    existe mais sai, também da folha. Com `escolha`, só os escolhidos mudam; `so`: as chaves dos que podem entrar."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import metalica_pilar as mpl
    from estructo.aplicacoes import painel_pi_desenho as pip
    from estructo.aplicacoes import vigota_montagem_desenho as vmd
    from estructo.desenho import verificacao as vf
    docs, avisos = dt.gerar(projeto, edificio, (detalhador,), escolha=escolha)
    if getattr(escolha, "inteira", False):           # MET.34c: a obra inteira e os gabaritos pedidos
        escolha = None
    if detalhador == "metalicas" and escolha is None:          # AS.2y: o esquema dos pilares de cada folha acompanha as marcas
        docs += mpl.em_dia(edificio, docs)
    if so is not None:
        docs = [d for d in docs if dt.chave(d) in so]
    if detalhador == "metalicas":                    # quem saiu com a obra inteira continua marcado
        marcados = {dt.chave(d) for d in edificio.documentos if d.tipo == tipo and d.aplicacao.get(INTEIRA)}
        for d in docs:
            if mpl.NA_FOLHA in d.aplicacao:          # o esquema é da folha, não da obra
                continue
            if (escolha is None and so is None) or dt.chave(d) in marcados:
                d.aplicacao[INTEIRA] = True
    r = dt.detalhar(projeto, edificio, (detalhador,), docs=docs, avisos=avisos)
    atuais = {dt.chave(d) for d in docs}
    vistas = {v.id for v in edificio.vistas_desenho}                 # a vista criada só perde o desenho quando é apagada
    da_laje_pi = pip.APLICACAO if detalhador == "pecas" else None    # PRE.23a3: a prancha da laje π sai com as peças
    sobra = [] if escolha is not None else [d for d in edificio.documentos if (d.tipo == tipo or da_laje_pi and dt.chave(d)[1] == da_laje_pi)
             and d.verificacao == vf.GERADA
             and dt.chave(d) not in atuais and d.aplicacao.get("vista_id") not in vistas
             and d.aplicacao.get("tipo") != vmd.APLICACAO]           # a montagem das vigotas sai com as lajes
    ja = {x.id for x in r.diferenca.apagados}
    apagados = tuple(x for d in sobra if d.id not in ja for x in dt._entradas_apagar(edificio, d))
    dif = cm.Diferenca(descricao, edificio.id, criados=r.diferenca.criados,
                       alterados=tuple(x for x in r.diferenca.alterados if x.id not in {d.id for d in sobra}),
                       apagados=r.diferenca.apagados + apagados)
    return ResultadoEtapa(dif, [*r.avisos, *(f"{n}: editado ou verificado, não refeito" for n in r.desatualizados)],
                         tuple(d.nome for d in docs))
