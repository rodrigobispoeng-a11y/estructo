"""J.7: ensaio do aceite do G05A (PLANEJAMENTO 5.3), no caminho real do programa.

Cenário: lançar um pavimento tipo com 20 pilares, 30 vigas e 12 lajes (uma com furo, uma rebaixada); replicar o tipo
em 10 pavimentos; editar um pilar no tipo e o mesmo pilar numa ocorrência; desfazer tudo. Tudo passa pela
`JanelaPrincipal` com o modelador aberto no arranjo "Planta, 3D e elevação" e a Estrutura 3D da tela inicial:
- lançamento: um comando de domínio por elemento (`_executar_dominio`, o mesmo do lançamento gráfico);
- replicação: troca do número de repetições do tipo pela pilha das configurações (`SubstituirEdificio`, como a janela
  Dados do edifício);
- edição no tipo: seção do pilar pelo painel Propriedades;
- edição numa ocorrência: comando `pavimento_tipo.alterar_ocorrencia` (a interface ainda não tem esse caminho);
- desfazer tudo: Ctrl+Z do modelo até o fim e, depois, Ctrl+Z das configurações até o fim.

Depois de cada passo, a conferência de divergências compara cada vista com o modelo recalculado do zero:
- 3D (cada vista aberta): sólidos por elemento iguais a `solidos_do_edificio` do modelo atual;
- planta (cada planta aberta): figuras iguais a `figuras_da_planta`, e um desenho para cada figura do pavimento ativo;
- árvore: os nós de pilares e vigas são exatamente os do modelo, com os nomes;
- inspector: o pilar editado, selecionado, mostra a seção do modelo na planta de trabalho;
- tabelas (J.10): o painel Tabelas fica aberto; pilares, vigas e lajes mostrados são os da planta de trabalho no modelo,
  na mesma ordem, e cada célula tem o texto do valor do modelo; o pilar selecionado tem a linha marcada.

Latências (O2, provisórias, julgadas pelo p95): edição de um pilar no tipo → vistas ≤ 100 ms; ocorrência ≤ 100 ms;
replicação do tipo em 10 ≤ 500 ms; desfazer ≤ 100 ms. Os tempos só valem no hardware de referência (Predator).

Uso: `python -m tools.ensaio_g05a.aceite docs/validacao/G05A-aceite-predator.md` (grava o relatório e imprime o JSON).
"""
from __future__ import annotations

import copy
import json
import os
import platform
import sys
from pathlib import Path

LIMITES_MS = {"elemento": 100.0, "ocorrencia": 100.0, "replicacao": 500.0, "desfazer": 100.0}
ROTULOS = {"elemento": "Pilar editado no tipo (painel Propriedades) → vistas",
           "ocorrencia": "Pilar editado numa ocorrência (comando de domínio) → vistas",
           "replicacao": "Tipo replicado em 10 pavimentos (configurações) → vistas",
           "desfazer": "Ctrl+Z de uma edição → vistas"}
XS = (0.0, 5.0, 10.0, 15.0, 20.0)       # 5 × 4 pilares a cada 5 m
YS = (0.0, 5.0, 10.0, 15.0)
REPETICOES_TIPO = 10
OCORRENCIA_EDITADA = 5


def edificio_inicial():
    """Fundação e o pavimento tipo, ainda com uma ocorrência e vazio (o lançamento vem pelos comandos)."""
    from estructo.modelo import Edificio, Pavimento
    return Edificio("Ensaio G05A", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.5, 1.5, "Fundação"), Pavimento("Tipo", 0.0, 3.0, "Tipo", repeticoes=1)])


def elementos_do_tipo(ed):
    """20 pilares, 30 vigas e 12 lajes (L5 com furo de 1 × 1 m, L8 rebaixada 5 cm), em ordem de lançamento.

    Vigas: 4 linhas em x com 4 tramos (16) e 5 linhas em y; as de x = 0 a 15 m têm 3 tramos (12) e a de x = 20 m
    tem dois (de 0 a 10 m, passando pelo pilar de y = 5 m, e de 10 a 15 m): 16 + 12 + 2 = 30."""
    from estructo.modelo import elementos as el
    fundacao, tipo = ed.pavimentos
    pilares = []
    for j, y in enumerate(YS):
        for i, x in enumerate(XS):
            p = el.Pilar(f"P{len(pilares) + 1}", x=x, y=y, nasce_pavimento_id=fundacao.id, morre_pavimento_id=tipo.id)
            el.sincronizar_lances(ed, p)
            pilares.append(p)
    vigas = []
    for y in YS:
        for x0, x1 in zip(XS, XS[1:]):
            vigas.append(el.Viga(f"V{len(vigas) + 1}", b=0.15, h=0.50, pontos=[(x0, y), (x1, y)]))
    for x in XS:
        trechos = ((0.0, 10.0), (10.0, 15.0)) if x == XS[-1] else tuple(zip(YS, YS[1:]))
        for y0, y1 in trechos:
            vigas.append(el.Viga(f"V{len(vigas) + 1}", b=0.15, h=0.50, pontos=[(x, y0), (x, y1)]))
    lajes = []
    for y0, y1 in zip(YS, YS[1:]):
        for x0, x1 in zip(XS, XS[1:]):
            n = len(lajes) + 1
            furos = [[(x0 + 2.0, y0 + 2.0), (x0 + 3.0, y0 + 2.0), (x0 + 3.0, y0 + 3.0), (x0 + 2.0, y0 + 3.0)]] \
                if n == 5 else []
            lajes.append(el.Laje(f"L{n}", contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=0.12,
                                 furos=furos, rebaixo=0.05 if n == 8 else 0.0))
    return pilares, vigas, lajes


# --- conferência de divergências ----------------------------------------------------------------------------
def _nos_da_arvore(j) -> list:
    raiz = j.nos["Edifícios"]
    pilha, dados = [raiz], []
    while pilha:
        item = pilha.pop()
        for k in range(item.rowCount()):
            filho = item.child(k)
            pilha.append(filho)
            d = filho.data()
            if isinstance(d, tuple) and d and d[0] in ("pilar", "viga"):
                dados.append((d, filho.text()))
    return dados


def divergencias(j, ed, pilar_editado=None) -> list[str]:
    """Lista do que alguma vista mostra diferente do modelo (vazia = nenhuma divergência)."""
    from estructo import planta as pl
    from estructo.geometria.solidos import solidos_do_edificio
    from PySide6.QtCore import Qt

    from estructo_ui.janelas import elementos as jel
    achados: list[str] = []
    esperado = solidos_do_edificio(ed)
    vistas = j._vistas_3d()
    if not vistas:
        achados.append("3D: nenhuma vista 3D aberta")
    for v in vistas:
        mostrado = v.cena.por_elemento
        if set(mostrado) != set(esperado):
            achados.append(f"3D ({v.objectName()}): {len(set(esperado) - set(mostrado))} elemento(s) faltando, "
                           f"{len(set(mostrado) - set(esperado))} sobrando")
        errados = [k for k in set(mostrado) & set(esperado) if list(mostrado[k]) != list(esperado[k])]
        if errados:
            achados.append(f"3D ({v.objectName()}): geometria diferente em {len(errados)} elemento(s)")
        if not v.escondida() and any(lote.sujo for lote in v.renderer.lotes.values()):
            achados.append(f"3D ({v.objectName()}): vista visível com desenho atrasado")
    plantas = j._plantas()
    if not plantas:
        achados.append("Planta: nenhuma planta aberta")
    for p in plantas:
        figuras = pl.figuras_da_planta(ed, p.pavimento_ativo, p.vizinhos) if p.pavimento_ativo else []
        if list(p.figuras) != list(figuras):
            achados.append(f"Planta: figuras diferentes do modelo no pavimento {p.pavimento_ativo}")
        ativos = {f.elemento_id for f in figuras if f.camada == "ativo" and p.visivel_no_modelo(f.tipo)}
        if not ativos <= set(p.itens):
            achados.append(f"Planta: {len(ativos - set(p.itens))} elemento(s) do pavimento ativo sem desenho")
    nos = _nos_da_arvore(j)
    na_arvore = {d[-1]: texto for d, texto in nos}
    modelo = {p.id: p.nome for p in ed.pilares} | {v.id: v.nome for pav in ed.pavimentos for v in pav.vigas}
    if set(na_arvore) != set(modelo):
        achados.append(f"Árvore: {len(set(modelo) - set(na_arvore))} elemento(s) faltando, "
                       f"{len(set(na_arvore) - set(modelo))} sobrando")
    nomes_errados = [i for i in set(na_arvore) & set(modelo) if modelo[i] not in na_arvore[i]]
    if nomes_errados:
        achados.append(f"Árvore: nome diferente em {len(nomes_errados)} nó(s)")
    if pilar_editado is not None and any(p is pilar_editado for p in ed.pilares):
        j._selecionar_do_3d(frozenset({pilar_editado.id}))
        objetos = j.inspector.objetos
        lance = pilar_editado.lance(j.pavimento_atual) or pilar_editado.lances[0]
        if not objetos or not isinstance(objetos[0], jel.AtributosPilar) or objetos[0].pilar is not pilar_editado:
            achados.append("Inspector: o pilar selecionado não aparece no painel")
        elif (objetos[0].get("b"), objetos[0].get("h")) != (lance.b, lance.h):
            achados.append(f"Inspector: seção {objetos[0].get('b')} × {objetos[0].get('h')} "
                           f"≠ modelo {lance.b} × {lance.h}")
        tab = getattr(j, "tabelas", None)
        if tab is not None:
            vista = tab.vistas["pilares"]
            marcados = {vista.model().data(i, Qt.ItemDataRole.UserRole) for i in vista.selectionModel().selectedRows()}
            if marcados != {pilar_editado.id}:
                achados.append("Tabelas: a linha do pilar selecionado não está marcada")
        j._selecionar_do_3d(frozenset())
    achados += _divergencias_das_tabelas(j, ed)
    return achados


def _divergencias_das_tabelas(j, ed) -> list[str]:
    """J.10: o painel Tabelas contra o modelo da planta de trabalho (IDs, ordem e o texto de cada célula)."""
    from estructo import tabelas_elementos as te
    from estructo_ui import tabelas as ut
    tab = getattr(j, "tabelas", None)
    if tab is None:
        return ["Tabelas: painel ausente"]
    achados = []
    if j.painel_tabelas.isVisible() and tab.atrasada:
        achados.append("Tabelas: painel visível com linhas atrasadas")
    pav = next((p for p in ed.pavimentos if p.id == j.pavimento_atual), None)
    if pav is None:
        return achados + ["Tabelas: planta de trabalho fora do edifício do ensaio"]
    no_modelo = {"pilares": [p.id for p in ed.pilares if p.lance(pav.id) is not None],
                 "vigas": [v.id for v in pav.vigas], "lajes": [lj.id for lj in pav.lajes]}
    for nome in te.TABELAS:
        mostrados = tab.ids_mostrados(nome)
        if mostrados != no_modelo[nome]:
            achados.append(f"Tabelas ({nome}): {len(set(no_modelo[nome]) - set(mostrados))} faltando, "
                           f"{len(set(mostrados) - set(no_modelo[nome]))} sobrando")
            continue
        esperado = [[ut.texto_do_valor(chave, valor) for (chave, _t), valor in zip(te.COLUNAS[nome], ln.valores)]
                    for ln in te.linhas(ed, pav.id, nome)]
        errados = sum(1 for a, b in zip(tab.textos(nome), esperado) if a != b)
        if errados:
            achados.append(f"Tabelas ({nome}): {errados} linha(s) com valor diferente do modelo")
    return achados


# --- ensaio --------------------------------------------------------------------------------------------------
def _janela(ed, largura: int, altura: int):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    j.definir_projeto(Projeto(obra=Obra("Ensaio G05A", autores=["Estructo"]), edificios=[ed]))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.definir_arranjo("Planta, 3D e elevação")
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ed.pavimentos[1].id))
    # J.7 (rodada 6): a janela aparece de verdade, em largura × altura, como o usuário a vê; cada vista 3D fica no
    # tamanho que o arranjo dá a ela, e a que está atrás de outra aba (a Estrutura 3D, com o modelador aberto) só
    # desenha quando aparecer. Sem OpenGL na tela (contêiner), as vistas desenham fora da tela em largura × altura.
    from PySide6.QtTest import QTest
    j.painel_tabelas.show()                # J.10: as tabelas abertas entram na conferência e no tempo de cada comando
    j.painel_tabelas.raise_()
    j.resize(largura, altura)
    j.show()
    QTest.qWaitForWindowExposed(j)
    vistas = j._vistas_3d()
    for v in vistas:
        if not v.na_tela:
            v.janela.SetSize(largura, altura)
        v.desenhar_agora()
    return j, vistas


def _tamanhos(vistas) -> list[dict]:
    return [{"vista": _nome_da_vista(v), "visivel": not v.escondida(), "tamanho": list(v.janela.GetSize())}
            for v in vistas]


def _nome_da_vista(v) -> str:
    return "Estrutura 3D" if type(v.parent()).__name__ == "VistaPrincipal" else "modelador"


def _esperar(j) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    for v in j._vistas_3d():
        v.janela.WaitForCompletion()


def _replicar(j, ed, repeticoes: int) -> None:
    from estructo_ui.janelas.edificio import SubstituirEdificio
    novo = copy.deepcopy(ed)
    novo.pavimentos[1].repeticoes = repeticoes
    j._configurar(SubstituirEdificio(j.projeto, ed, novo))


def _secao_pelo_painel(j, ed, pilar, b: float) -> None:
    from estructo_ui.janelas import elementos as jel
    j.inspector.objetos = [jel.AtributosPilar(ed, pilar, ed.pavimentos[1].id)]
    j._aplicar_propriedades({"b": b})


def executar(repeticoes: int = 20, largura: int = 1600, altura: int = 900) -> dict:
    if sys.platform != "win32":
        # sem tela no contêiner; no Windows (hardware de referência) a janela abre de verdade, com OpenGL (rodada 6)
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import pavimento_tipo as pt
    from tools.ensaio_renderer.medicao import agora, estatisticas, memoria

    ed = edificio_inicial()
    j, vistas = _janela(ed, largura, altura)
    tipo = ed.pavimentos[1]
    passos: list[dict] = []
    tempos: dict[str, list[float]] = {k: [] for k in LIMITES_MS}

    def registrar(nome: str, pilar=None, **extra) -> None:
        _esperar(j)
        passos.append({"passo": nome, "divergencias": divergencias(j, ed, pilar),
                       "pilares": len(ed.pilares), "vigas": sum(len(p.vigas) for p in ed.pavimentos),
                       "lajes": sum(len(p.lajes) for p in ed.pavimentos), "repeticoes": tipo.repeticoes,
                       "prismas": sum(len(x) for x in vistas[0].cena.por_elemento.values()) if vistas else 0,
                       "desfazer": j.pilha_desfazer.count(), **extra})

    registrar("Edifício vazio aberto")
    # 1. lançamento do tipo, um comando por elemento
    pilares, vigas, lajes = elementos_do_tipo(ed)
    recusados = []
    for obj in (*pilares, *vigas, *lajes):
        pav = "" if type(obj).__name__ == "Pilar" else tipo.id
        if not j._executar_dominio(cm.criar(ed, obj, pav)):
            recusados.append(obj.nome)
    registrar("Tipo lançado (20 pilares, 30 vigas, 12 lajes)", recusados=recusados,
              comandos=len(pilares) + len(vigas) + len(lajes))
    # 2. replicação: 1 → 10 (medida: 1 → 10 e volta, fora do tempo, n vezes)
    for k in range(repeticoes + 1):
        t0 = agora()
        _replicar(j, ed, REPETICOES_TIPO)
        _esperar(j)
        if k:
            tempos["replicacao"].append(agora() - t0)
        if k < repeticoes:
            j.pilha_configuracoes.undo()
            _esperar(j)
    historico_apos_replicar = j.pilha_desfazer.count()
    alvo = pilares[7]                                   # P8, interno: (10; 5)
    registrar("Tipo replicado em 10 pavimentos", alvo, desfazer_depois_de_replicar=historico_apos_replicar)
    # 3. edição no tipo (b do pilar pelo painel) e desfazer, alternando
    for k in range(repeticoes + 1):
        t0 = agora()
        _secao_pelo_painel(j, ed, alvo, 0.25 + 0.01 * (k % 2))
        _esperar(j)
        if k:
            tempos["elemento"].append(agora() - t0)
        if k < repeticoes:
            t0 = agora()
            j.pilha_desfazer.undo()
            _esperar(j)
            tempos["desfazer"].append(agora() - t0)
    registrar("Pilar P8 editado no tipo (b = 25 ou 26 cm)", alvo)
    # 4. edição numa ocorrência (exceção) e desfazer, alternando
    for k in range(repeticoes + 1):
        t0 = agora()
        j._executar_dominio(pt.alterar_ocorrencia(ed, alvo.id, tipo.id, OCORRENCIA_EDITADA, b=0.30 + 0.01 * (k % 2)))
        _esperar(j)
        if k:
            tempos["ocorrencia"].append(agora() - t0)
        if k < repeticoes:
            j.pilha_desfazer.undo()
            _esperar(j)
    excecoes = [(x.elemento_id == alvo.id, x.indice) for x in pt.listar_excecoes(ed)] \
        if hasattr(pt, "listar_excecoes") else []
    registrar(f"Pilar P8 editado só na ocorrência {OCORRENCIA_EDITADA}", alvo, excecoes=len(excecoes))
    # 5. desfazer tudo e refazer tudo. J.8: a replicação não recomeça mais o histórico do modelo, então o Ctrl+Z
    # chega ao edifício vazio (com as 10 repetições, que são configuração e não entram no Ctrl+Z, MOD-21) e o Ctrl+Y
    # devolve tudo, com a exceção da ocorrência. As configurações não têm desfazer na interface: o ensaio não as volta.
    while j.pilha_desfazer.canUndo():
        j.pilha_desfazer.undo()
    registrar("Ctrl+Z do modelo até o fim", alvo)
    while j.pilha_desfazer.canRedo():
        j.pilha_desfazer.redo()
    excecoes = [(x.elemento_id == alvo.id, x.indice) for x in pt.listar_excecoes(ed)] \
        if hasattr(pt, "listar_excecoes") else []
    registrar("Ctrl+Y do modelo até o fim", alvo, excecoes=len(excecoes))
    mem = memoria()
    tamanhos = _tamanhos(vistas)
    for v in j._vistas_3d():
        v.fechar()
    j.deleteLater()      # sem close(): ele perguntaria "Salvar alterações?" e gravaria o layout do usuário
    app.processEvents()

    resultado = {"maquina": {"sistema": platform.platform(), "processador": platform.processor(),
                             "python": platform.python_version()},
                 "janela": [largura, altura], "vistas": len(vistas), "tamanhos": tamanhos, "memoria": mem, "passos": passos,
                 "cenarios": {}}
    for chave in LIMITES_MS:
        est = estatisticas(tempos[chave])
        est.pop("fps_mediano", None)
        est["limite_ms"] = LIMITES_MS[chave]
        est["dentro"] = bool(est) and est.get("p95_ms", float("inf")) <= LIMITES_MS[chave]
        resultado["cenarios"][chave] = est
    return resultado


def relatorio(r: dict) -> str:
    linhas = ["# Aceite do G05A: ensaio do cenário da 5.3 (J.7)", "",
              f"Máquina: {r['maquina']['sistema']} · {r['maquina']['processador']} · Python {r['maquina']['python']}",
              f"Janela em {r['janela'][0]} × {r['janela'][1]}, arranjo planta, 3D e elevação, com "
              f"{r['vistas']} vistas 3D abertas: "
              + "; ".join(f"{t['vista']} {t['tamanho'][0]} × {t['tamanho'][1]}"
                          f"{'' if t['visivel'] else ' (escondida atrás de outra aba: desenha ao aparecer)'}"
                          for t in r.get("tamanhos", []))
              + f". Memória: {r['memoria'] or 'psutil ausente'}.", "",
              "## Divergências entre planta, 3D, árvore, inspector e tabelas", "",
              "| Passo | Pilares | Vigas | Lajes | Repetições | Prismas | Ações no Ctrl+Z | Divergências |",
              "|---|---|---|---|---|---|---|---|"]
    for p in r["passos"]:
        div = "; ".join(p["divergencias"]) or "nenhuma"
        linhas.append(f"| {p['passo']} | {p['pilares']} | {p['vigas']} | {p['lajes']} | {p['repeticoes']} "
                      f"| {p['prismas']} | {p['desfazer']} | {div} |")
    linhas += ["", "Tabelas (J.10): o painel Tabelas fica aberto durante o ensaio, com pilares, vigas e lajes da planta "
               "de trabalho; a conferência compara IDs, ordem e o texto de cada célula com o modelo.", "",
               "## Latências", "",
               "| Cenário | n | mediana (ms) | p95 (ms) | máx. (ms) | limite p95 (ms) | dentro |",
               "|---|---|---|---|---|---|---|"]
    for chave, est in r["cenarios"].items():
        linhas.append(f"| {ROTULOS[chave]} | {est.get('n', 0)} | {est.get('mediana_ms', '')} | {est.get('p95_ms', '')} "
                      f"| {est.get('max_ms', '')} | {est['limite_ms']:.0f} | {'sim' if est['dentro'] else 'NÃO'} |")
    linhas += ["", "Limites provisórios do PLANEJAMENTO (O2), julgados pelo p95. Cada medida inclui o comando, a "
               "atualização de todas as vistas abertas e o fim do quadro na GPU. Uma rodada de aquecimento "
               "descartada por cenário. Os tempos só valem no hardware de referência.", ""]
    return "\n".join(linhas)


def main() -> None:
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    r = executar()
    if destino is not None:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(relatorio(r), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
