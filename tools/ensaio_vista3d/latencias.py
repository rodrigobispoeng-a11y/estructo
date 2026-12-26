"""I.5: latências da vista 3D (O2 e O3 do PLANEJAMENTO), no caminho real do programa.

Tudo passa pela `JanelaPrincipal` com as duas vistas 3D abertas (Estrutura 3D da tela inicial e a janela 3D do
modelador no arranjo "Planta e 3D"), como no lançamento: a latência percebida é a soma das duas. Cada passo termina
com `WaitForCompletion` nas janelas VTK (a GPU terminou o quadro). Com o Qt na plataforma "offscreen" o VTK desenha
fora da tela (no Windows, janela oculta com a GPU): nada aparece na tela.

Cenários (o caminho de cada um está no relatório; limites provisórios julgados pelo p95):
- elemento: largura de uma viga pelo painel Propriedades (diferença só da viga nas vistas) ≤ 100 ms (O2);
- desfazer: Ctrl+Z dessa edição ≤ 100 ms (mesmo limite; o desfazer não revalida o modelo, só reverte);
- pavimento: comando de domínio movendo o pavimento inteiro (vigas, lajes e os pilares que nascem nele)
  ≤ 500 ms (hipótese D-28: o O2 só fixa a replicação de tipo);
- replicação: viga de um pavimento tipo com 20 repetições pelo painel Propriedades (as 20 ocorrências) ≤ 500 ms (O2);
- seleção depois de corte (O3, ≤ 100 ms): acerto no pixel, clique a 3 px de uma viga (raio) e clique no vazio
  (pior caso: o raio inteiro sem acerto).
Cada cenário tem uma rodada de aquecimento descartada.

Uso: `python -m tools.ensaio_vista3d.latencias docs/hardware/latencias-vista3d.md` (grava o relatório e imprime o
JSON).
"""
from __future__ import annotations

import json
import os
import platform
import sys
from pathlib import Path

LIMITES_MS = {"elemento": 100.0, "desfazer": 100.0, "pavimento": 500.0, "replicacao": 500.0,
              "selecao_acerto": 100.0, "selecao_raio": 100.0, "selecao_vazio": 100.0}
ROTULOS = {
    "elemento": "Viga editada no painel Propriedades → 2 vistas 3D",
    "desfazer": "Ctrl+Z dessa edição → 2 vistas 3D",
    "pavimento": "Pavimento inteiro movido (comando de domínio) → 2 vistas 3D",
    "replicacao": "Viga de tipo com 20 repetições (Propriedades) → 2 vistas 3D",
    "selecao_acerto": "Seleção depois de corte: acerto no pixel",
    "selecao_raio": "Seleção depois de corte: 3 px ao lado de uma viga",
    "selecao_vazio": "Seleção depois de corte: vazio (raio inteiro)",
}


def _janela(e, largura: int, altura: int):
    """Janela principal com o edifício na Estrutura 3D e o modelador "Planta e 3D" aberto no 6º pavimento."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    j.definir_projeto(Projeto(obra=Obra("Ensaio de latência", autores=["Estructo"]), edificios=[e]))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.definir_arranjo("Planta e 3D")
    j.abrir_editor(j.vista_principal.alvo)
    vistas = j._vistas_3d()
    for v in vistas:
        v.janela.SetSize(largura, altura)
        v.janela.SetMultiSamples(8)
        v.desenhar_agora()
    return j, vistas


def placa_de_video(janela) -> str:
    """Placa em que o VTK desenhou (linha "OpenGL renderer string" do relatório de capacidades do contexto): no
    notebook com duas placas o Windows pode escolher a integrada."""
    for linha in (janela.ReportCapabilities() or "").splitlines():
        if "renderer string" in linha:
            return linha.split(":", 1)[1].strip()
    return "não informada"


def _esperar(vistas) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()        # J.7: o Render da vista sai na volta do laço de eventos
    for v in vistas:
        v.janela.WaitForCompletion()


def _medir(passo, vistas, n: int) -> list[float]:
    from tools.ensaio_renderer.medicao import agora
    passo(-1)                                  # aquecimento descartado
    _esperar(vistas)
    tempos = []
    for k in range(n):
        t0 = agora()
        passo(k)
        _esperar(vistas)
        tempos.append(agora() - t0)
    return tempos


def _viga_pelo_painel(j, viga, pav, b: float) -> None:
    from estructo_ui.janelas import elementos as jel
    j.inspector.objetos = [jel.AtributosViga(viga, pav)]
    j._aplicar_propriedades({"b": b})


def medir(repeticoes: int = 30, largura: int = 1600, altura: int = 900) -> dict:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from tools.ensaio_renderer.cargas import edificio_modelo
    from tools.ensaio_renderer.medicao import agora, estatisticas, memoria

    tempos: dict[str, list[float]] = {}
    e = edificio_modelo()                      # ensaio I.2: 10 pavimentos, 6 × 5 pilares, vigas e lajes
    j, vistas = _janela(e, largura, altura)
    prismas = len(vistas[0].cena.prismas())
    gpu = placa_de_video(vistas[0].janela)
    pav = e.pavimentos[5]
    viga = pav.vigas[0]
    tempos["elemento"] = _medir(lambda k: _viga_pelo_painel(j, viga, pav, 0.16 + 0.01 * (k % 2)), vistas, repeticoes)
    # desfazer: cada medida desfaz uma edição feita antes, fora do tempo (a primeira é o aquecimento)
    desfazer = []
    for k in range(repeticoes + 1):
        _viga_pelo_painel(j, viga, pav, 0.18 + 0.01 * (k % 2))
        _esperar(vistas)
        t0 = agora()
        j.pilha_desfazer.undo()
        _esperar(vistas)
        desfazer.append(agora() - t0)
    tempos["desfazer"] = desfazer[1:]
    ids = [x.id for x in (*pav.vigas, *pav.lajes)] + [p.id for p in e.pilares if p.nasce_pavimento_id == pav.id]
    tempos["pavimento"] = _medir(lambda k: j._executar_dominio(cm.mover(e, ids, 0.01 if k % 2 == 0 else -0.01, 0.0)),
                                 vistas, repeticoes)
    # seleção depois de corte na Estrutura 3D: plano vertical em x = 11 m (mantém x ≥ 11)
    from estructo.cena3d import PlanoCorte
    v = vistas[0]
    v.cena.cortar(PlanoCorte((11.0, 0.0, 0.0), (1.0, 0.0, 0.0)))
    v.desenhar_agora()
    ren = v.renderer.ren

    def tela(ponto):
        ren.SetWorldPoint(*ponto, 1.0)
        ren.WorldToDisplay()
        x, y, _ = ren.GetDisplayPoint()
        return int(round(x)), int(round(y))

    alvo = next(p for p in e.pilares if abs(p.x - 15.0) < 1e-9 and abs(p.y) < 1e-9)
    acertos = {}
    for chave, (px, py), esperado in (
            ("selecao_acerto", tela((alvo.x, alvo.y, 13.5)), alvo.id),
            ("selecao_raio", _ao_lado(v, tela), "viga"),
            ("selecao_vazio", (5, 5), None)):
        achados = []
        tempos[chave] = _medir(lambda k, px=px, py=py: achados.append(v.renderer.escolher(px, py)), [v], repeticoes)
        achados = achados[1:]
        if esperado == "viga":
            ok = sum(1 for a in achados if a in {x.id for p in e.pavimentos for x in p.vigas})
        else:
            ok = sum(1 for a in achados if a == esperado)
        acertos[chave] = f"{ok}/{len(achados)}"
    mem = memoria()
    for x in vistas:
        x.fechar()
    j.deleteLater()      # sem close(): ele perguntaria "Salvar alterações?" e gravaria o layout do usuário

    # pavimento tipo com 20 repetições
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, Viga
    tipo = Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=20)
    e2 = Edificio("Replicado", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), tipo])
    xs, ys = [5.0 * i for i in range(6)], [5.0 * k for k in range(5)]
    for yy in ys:
        tipo.vigas.append(Viga("VX", b=0.15, h=0.50, pontos=[(xs[0], yy), (xs[-1], yy)]))
    for xx in xs:
        tipo.vigas.append(Viga("VY", b=0.15, h=0.50, pontos=[(xx, ys[0]), (xx, ys[-1])]))
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            tipo.lajes.append(Laje("L", contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=0.12))
    j2, vistas2 = _janela(e2, largura, altura)
    tempos["replicacao"] = _medir(lambda k: _viga_pelo_painel(j2, tipo.vigas[0], tipo, 0.16 + 0.01 * (k % 2)),
                                  vistas2, repeticoes)
    for x in vistas2:
        x.fechar()
    j2.deleteLater()      # sem close(): ele perguntaria "Salvar alterações?" e gravaria o layout do usuário
    app.processEvents()

    resultado = {"maquina": {"sistema": platform.platform(), "processador": platform.processor(),
                             "python": platform.python_version()},
                 "janela": [largura, altura], "vistas": len(vistas), "prismas_edificio": prismas, "gpu": gpu, "memoria": mem,
                 "acertos": acertos, "cenarios": {}}
    for chave in LIMITES_MS:
        est = estatisticas(tempos[chave])
        est.pop("fps_mediano", None)
        est["limite_ms"] = LIMITES_MS[chave]
        est["dentro"] = bool(est) and est["p95_ms"] <= LIMITES_MS[chave]
        resultado["cenarios"][chave] = est
    return resultado


def _ao_lado(v, tela) -> tuple[int, int]:
    """Pixel vazio 2 px abaixo da borda de baixo da viga do 1º piso na fachada da frente (y = 0, x = 17,5 m, entre os
    pilares de x = 15 e 20 m; fundo na cota 2,5 m): o térreo não tem vigas nem lajes, então abaixo dela fica o fundo e a
    viga entra só pelo raio."""
    x, y = tela((17.5, -0.075, 2.5))
    for d in range(0, 60):
        if v.renderer.escolher(x, y - d, raio=0) is None:
            return x, y - d - 2
    return x, y - 3


def relatorio(r: dict) -> str:
    linhas = ["# Latências da vista 3D (I.5)", "",
              f"Máquina: {r['maquina']['sistema']} · {r['maquina']['processador']} · Python {r['maquina']['python']}",
              f"{r['vistas']} vistas 3D abertas (Estrutura 3D e janela 3D do modelador), cada uma fora da tela em "
              f"{r['janela'][0]} × {r['janela'][1]} (FBO na GPU, sem a composição da janela visível), MSAA 8, SSAO. Edifício do ensaio I.2 com {r['prismas_edificio']} "
              f"prismas. Memória: {r['memoria'] or 'psutil ausente'}.",
              f"Placa de vídeo do VTK: {r.get('gpu', 'não informada')}.",
              f"Acertos da seleção: {r['acertos']}.", "",
              "| Cenário | n | mediana (ms) | p95 (ms) | p99 (ms) | máx. (ms) | limite p95 (ms) | dentro |",
              "|---|---|---|---|---|---|---|---|"]
    for chave, est in r["cenarios"].items():
        linhas.append(f"| {ROTULOS[chave]} | {est.get('n', 0)} | {est.get('mediana_ms', '')} | {est.get('p95_ms', '')} "
                      f"| {est.get('p99_ms', '')} | {est.get('max_ms', '')} | {est['limite_ms']:.0f} "
                      f"| {'sim' if est['dentro'] else 'NÃO'} |")
    linhas += ["", "Caminhos: a edição e a replicação passam pelo painel Propriedades (diferença só do elemento editado "
               "para as vistas); o pavimento passa pelo comando de domínio (validação do modelo incluída); o desfazer "
               "só reverte, sem revalidar. Uma rodada de aquecimento descartada por cenário.", "",
               "Limites provisórios do PLANEJAMENTO (O2: edição → 3D ≤ 100 ms por elemento e ≤ 500 ms por "
               "replicação de pavimento tipo; O3: seleção ≤ 100 ms), julgados pelo p95. O limite do pavimento inteiro "
               "movido é hipótese (D-28).", ""]
    return "\n".join(linhas)


def main() -> None:
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    r = medir()
    if destino is not None:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(relatorio(r), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
