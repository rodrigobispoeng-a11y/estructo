"""Detalhes de armadura na árvore do edifício (P.7i, DOC-15 e DOC-16). Sem Qt.

Os documentos de desenho do edifício (`Edificio.documentos`, D-262) aparecem nas pastas da árvore pela categoria do
tipo do documento: vigas, lajes e punção nas pastas do pavimento do documento; pilares, fundações e muros nas pastas
do edifício (como no Gerenciador do TQS); detalhes típicos, plantas e pranchas avulsas na pasta Desenhos do pavimento.
O documento de categoria do pavimento sem pavimento (ou com um pavimento que não existe mais) fica na seção Desenhos
do edifício, para não sumir. Ordem natural dos nomes (V2 antes de V10).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.desenho.montagem import chave_natural

# tipo do documento → pasta da árvore (chave do navegador)
PASTA_DO_TIPO = {
    "armadura_viga": "vigas", "armadura_laje": "lajes", "puncao": "lajes",
    "armadura_pilar": "pilares", "armadura_fundacao": "fundacoes", "armadura_muro": "contencoes",
    "armadura_escada": "escadas", "armadura_piscina": "contencoes", "forma_piscina": "contencoes",      # PS.5b: a piscina fica em Geotecnia
    "armadura_consolo": "pre_moldados", "armadura_calice": "pre_moldados",
    "forma_pre_moldado": "pre_moldados",                              # PRE.4
    "estrutura_metalica": "metalicas",                                # MET.22
    "detalhe_tipico": "desenhos", "planta_formas": "desenhos", "prancha": "desenhos",
    "perspectiva": "desenhos", "corte_esquematico": "desenhos", "corte_edificio": "desenhos",
    "ampliado_formas": "desenhos", "ampliado_armaduras": "desenhos",      # chamada de detalhe (04/12/2026)
}
PASTAS_DO_EDIFICIO = ("pilares", "fundacoes", "contencoes", "pre_moldados", "metalicas")      # o resto é pasta do pavimento
SEM_PAVIMENTO = "edificio"                                         # a seção Desenhos do edifício


@dataclass(frozen=True)
class Detalhe:
    documento_id: str
    nome: str
    descricao: str          # tipo e escala, «Armadura de fundação • 1:50»
    pavimento: str          # nome do pavimento ("" no edifício)
    em_folha: bool          # já tem vista em alguma folha
    verificacao: str = "Gerada"     # P.7j: o estado do ciclo de verificação do documento
    desatualizado: bool = False     # P.15a: editado ou verificado que o cálculo refeito daria diferente
    fora_do_projeto: bool = False   # 25/11/2026: tirado da folha de propósito (tarja «Desenho fora do projeto»)


# Eng. Rodrigo (23/11/2026): os detalhes de armadura de arrimos e contenções ficam SEMPRE na pasta Contenções, qualquer que
# seja o tipo gravado (o detalhe do muro nasce como armadura de fundação) ou a pasta escolhida ao salvar
APLICACOES_DE_CONTENCAO = frozenset({"muro", "cortina", "contencao"})


def e_contencao(doc) -> bool:
    ap = getattr(doc, "aplicacao", None)
    if isinstance(ap, dict) and ap.get("tipo") == "impossivel_dimensionar":
        ap = {"tipo": ap.get("elemento")}           # o muro e a cortina recusados também (ID.2)
    return doc.tipo == "armadura_muro" or (isinstance(ap, dict) and ap.get("tipo") in APLICACOES_DE_CONTENCAO)


def pasta_efetiva(doc) -> str:
    """A pasta da árvore do documento: Contenções para arrimos e contenções; senão a escolhida ao salvar ou a do tipo."""
    if e_contencao(doc):
        return "contencoes"
    return getattr(doc, "pasta", "") or PASTA_DO_TIPO.get(doc.tipo, "desenhos")


def pasta_do_documento(doc, pavimentos_ids=()) -> tuple[str, str]:
    """(pasta, pavimento_id): onde o documento aparece. Pasta do edifício: pavimento_id vazio."""
    pasta = pasta_efetiva(doc)
    if pasta in PASTAS_DO_EDIFICIO:
        return pasta, ""
    if doc.pavimento_id and doc.pavimento_id in pavimentos_ids:
        return pasta, doc.pavimento_id
    return SEM_PAVIMENTO, ""


def detalhes_da_pasta(edificio, pasta: str, pavimento_id: str = "") -> list[Detalhe]:
    """Os detalhes da pasta (`pasta` do navegador; `SEM_PAVIMENTO` para a seção Desenhos do edifício)."""
    from estructo.desenho.documento import TIPOS_DOCUMENTO
    ids = {p.id for p in edificio.pavimentos}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    saida = []
    for d in edificio.documentos:
        onde, pav = pasta_do_documento(d, ids)
        if onde != pasta or (pasta not in PASTAS_DO_EDIFICIO and pasta != SEM_PAVIMENTO and pav != pavimento_id):
            continue
        tipo = TIPOS_DOCUMENTO.get(d.tipo, ("", d.tipo))[1]
        saida.append(Detalhe(d.id, d.nome or "(sem nome)", f"{tipo} • 1:{d.escala}", nomes.get(d.pavimento_id, ""),
                             d.id in com_vista, d.verificacao, _desatualizado(edificio, d),
                             _fora(d)))
    return sorted(saida, key=lambda x: (chave_natural(x.nome), x.documento_id))


# --- P.7k (DOC-18): puxar os detalhes para a folha, separados por pavimento -----------------------------------------
TODOS = None                       # filtro «todos» (pavimento ou pasta)


def detalhes_para_puxar(edificio, pavimento_id=TODOS, pasta=TODOS, so_livres: bool = True) -> list[Detalhe]:
    """Os detalhes que a folha pode puxar: do pavimento dado (`""` = sem pavimento; `TODOS` = qualquer) e da
    categoria dada (pasta da árvore, `TODOS` = qualquer), sem os que já estão em alguma folha (`so_livres`). Ordem:
    pavimentos de cima para baixo, os sem pavimento no fim; dentro do pavimento, categoria e nome em ordem natural."""
    from estructo.desenho.documento import TIPOS_DOCUMENTO
    ordem_pav = {p.id: k for k, p in enumerate(sorted(edificio.pavimentos, key=lambda p: -p.cota))}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    saida = []
    for d in edificio.documentos:
        pav = d.pavimento_id if d.pavimento_id in nomes else ""
        categoria = pasta_efetiva(d)
        if (pavimento_id is not TODOS and pav != pavimento_id) or (pasta is not TODOS and categoria != pasta):
            continue
        if so_livres and d.id in com_vista:
            continue
        tipo = TIPOS_DOCUMENTO.get(d.tipo, ("", d.tipo))[1]
        # EO.4: a ordem pedida dentro da folha (lajes treliçadas, `trelicada_desenho.ORDEM_NA_FOLHA`) antes do nome
        pedida = (d.aplicacao or {}).get("ordem_na_folha", 99) if isinstance(d.aplicacao, dict) else 99
        saida.append((ordem_pav.get(pav, len(ordem_pav)), categoria, pedida, chave_natural(d.nome), d.id,
                      Detalhe(d.id, d.nome or "(sem nome)", f"{tipo} • 1:{d.escala}", nomes.get(pav, ""),
                              d.id in com_vista, d.verificacao, _desatualizado(edificio, d),
                             _fora(d))))
    saida.sort(key=lambda x: x[:5])
    return [x[-1] for x in saida]


def puxar(edificio, folha_id: str, documento_ids, criterios=None, preencher_vaos: bool = False):
    """Os detalhes escolhidos entram na folha, na ordem de `detalhes_para_puxar` (separados por pavimento): uma
    diferença só (`montagem.montar`). O que não couber volta em `nao_couberam`."""
    from estructo.desenho import montagem as mt
    escolhidos = set(documento_ids)
    ordem = [d.documento_id for d in detalhes_para_puxar(edificio, so_livres=False) if d.documento_id in escolhidos]
    return mt.montar(edificio, [folha_id], ordem, criterios, ordem=ordem, preencher_vaos=preencher_vaos)


def _preenche_vaos(folha) -> bool:
    """D-1546: só as folhas de vigas preenchem os vãos fora de ordem (pilares seguem a ordem crescente sem voltar,
    regra do Eng. Rodrigo de 08/12/2026)."""
    from estructo.desenho.folha import CONTEUDO_DA_PASTA
    # PRE.4 e MET.22: as peças pré-moldadas e as metálicas também, compridas como as vigas
    return folha.conteudo.startswith((CONTEUDO_DA_PASTA["vigas"], CONTEUDO_DA_PASTA["pre_moldados"], CONTEUDO_DA_PASTA["metalicas"]))


@dataclass
class ResultadoPuxar:
    """`puxar_com_continuacao`: as folhas de continuação a criar (antes de aplicar a diferença), a diferença das vistas
    em todas as folhas, os que não couberam nem numa folha vazia e os reduzidos de escala."""
    novas: list
    diferenca: object
    nao_couberam: list
    reduzidos: dict


def titulo_da_continuacao(titulo: str, n: int) -> str:
    """«Det. armadura pilares» → «Det. armadura pilares 2», «… 3»; o número final do título de base é trocado
    («Det. armadura vigas 1» → «… 2»), como nas folhas de continuação do escritório."""
    partes = titulo.rsplit(" ", 1)
    base = partes[0] if len(partes) == 2 and partes[1].isdigit() else titulo
    return f"{base} {n}"


def puxar_com_continuacao(edificio, folha_id: str, documento_ids, criterios=None, max_folhas: int = 20):
    """`_puxar_com_continuacao` em ordem crescente; nas folhas de vigas, também preenchendo os vãos fora de ordem, que
    fica só quando poupa folha (D-1546, hipótese; OBRA-1 Superior: 3 folhas → 2, como a entrega)."""
    from estructo.desenho import folha as fl
    with fl.memoria():          # MET.22d: a caixa de cada documento uma vez, e não a cada folha de continuação tentada
        r = _puxar_com_continuacao(edificio, folha_id, documento_ids, criterios, max_folhas)
        folha = next(f for f in edificio.folhas if f.id == folha_id)
        if not r.novas or not _preenche_vaos(folha):
            return r
        r2 = _puxar_com_continuacao(edificio, folha_id, documento_ids, criterios, max_folhas, preencher_vaos=True)
    return r2 if (len(r2.novas), len(r2.nao_couberam)) < (len(r.novas), len(r.nao_couberam)) else r


def _puxar_com_continuacao(edificio, folha_id: str, documento_ids, criterios=None, max_folhas: int = 20,
                           preencher_vaos: bool = False):
    """Puxar detalhes (DOC-18) criando as folhas de continuação: o que não cabe na folha vai para uma folha nova com o
    mesmo conteúdo, formato e pavimento («Det. armadura pilares 2», «… 3»), até caber tudo. O detalhe maior que uma
    folha vazia vai para uma folha de continuação no formato maior seguinte (A1 → A0; P.6h3b); maior que a A0 fica em
    `nao_couberam` (não gera folha). Não muda o edifício: devolve as folhas novas e uma diferença
    única das vistas, para a tela pôr as folhas e executar a diferença no desfazer (MCP: os mesmos dois passos)."""
    import copy

    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    folha = next(f for f in edificio.folhas if f.id == folha_id)
    feitas, novas, reduzidos = [], [], {}
    # 07/12/2026 (emissão de ponta a ponta): o título se repete por pavimento («Det. armadura das vigas» no Térreo e no
    # Tipo); a continuação conta só as folhas do mesmo pavimento (antes, a do Tipo saía «… vigas 3»)
    titulos = {f.titulo for f in edificio.folhas if f.pavimento_id == folha.pavimento_id}
    try:
        r = puxar(edificio, folha_id, documento_ids, criterios, preencher_vaos)
        while True:
            if not r.diferenca.vazia:
                cm.aplicar(edificio, r.diferenca)
                feitas.append(r.diferenca)
            reduzidos.update(r.reduzidos)
            resto = list(r.nao_couberam)
            if not resto or len(novas) >= max_folhas:
                break
            formato = folha.formato
            if novas and r.diferenca.vazia:          # nem a folha vazia recebeu nada: maiores que a folha
                vazia = novas.pop()
                edificio.folhas.remove(vazia)
                titulos.discard(vazia.titulo)
                # P.6h3b (pedido do Eng. Rodrigo, 27/11/2026: «se preciso, crie mais pranchas ou coloque em A0»): o
                # detalhe maior que a folha vazia vai para uma folha de continuação no formato maior seguinte
                maiores = em.FORMATOS_FOLHA[:em.FORMATOS_FOLHA.index(vazia.formato)]
                if not maiores:
                    break
                formato = maiores[-1]
            n = len(novas) + 2
            while titulo_da_continuacao(folha.titulo, n) in titulos:
                n += 1
            nova = em.Folha(titulo_da_continuacao(folha.titulo, n), folha.conteudo, formato, folha.pavimento_id)
            titulos.add(nova.titulo)
            edificio.folhas.append(nova)
            novas.append(nova)
            r = puxar(edificio, nova.id, resto, criterios, preencher_vaos)
    finally:
        for dif in reversed(feitas):
            cm.reverter(edificio, dif)
        for nova in novas:
            edificio.folhas.remove(nova)
    dif = cm.Diferenca(f"Puxar detalhes para {folha.titulo}", edificio.id,
                       criados=tuple(e for d in feitas for e in d.criados),
                       alterados=tuple(e for d in feitas for e in d.alterados),
                       apagados=tuple(e for d in feitas for e in d.apagados))
    return ResultadoPuxar([copy.deepcopy(f) for f in novas], dif, resto, reduzidos)


def _desatualizado(edificio, d) -> bool:
    """A marca ⚠: a gravada no detalhe (P.15a) ou, no detalhe com armadura do TQS, a fôrma alterada depois da
    importação (T.9), que aparece logo que a fôrma muda, antes do próximo Detalhar."""
    if d.desatualizado:
        return True
    from estructo.desenho import folha as fl
    from estructo.tqs.forma_importada import forma_mudou
    m = fl._guardado_do_modelo()
    if m is None:
        return forma_mudou(edificio, d)
    # GD.8 (14/12/2026): na `folha.memoria` (o modelo não muda sem `comandos.aplicar`, que a esquece se a diferença
    # mexe em mais que vistas), uma conta por detalhe; a montagem das folhas da OBRA-3 perguntava 9792 vezes (1,4 s)
    chave = ("forma_mudou", id(edificio), id(d))
    g = m.get(chave)
    if g is None or g[0] is not edificio or g[1] is not d:
        g = m[chave] = (edificio, d, forma_mudou(edificio, d))
    return g[2]


def _fora(d) -> bool:
    """O documento tirado da folha de propósito (tarja «Desenho fora do projeto», `tarja_igualado.N_TARJA_FORA`)."""
    from estructo.desenho.tarja_igualado import fora_do_projeto
    return fora_do_projeto(d)
