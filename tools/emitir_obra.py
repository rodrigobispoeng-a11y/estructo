"""Emissão completa de uma obra do TQS pelo Estructo, sem tela (pedido do Eng. Rodrigo, 07/12/2026: «importe o projeto
do TQS e gere todas as plantas e detalhamentos [...] a ideia é automatizar esse processo para outras obras»).

Faz o caminho que o engenheiro faria no programa, na janela principal fora da tela (offscreen):
1. «TQS › Importar do TQS» (`tqs.edificio_pasta`), com o fck lido dos critérios do TQS (o mesmo do `validar_obra`);
2. Processar do plano com o passo de detalhamento (`processar_global(..., detalhar=True)`);
3. «Gerar detalhamento» com todas as categorias e todos os pavimentos (fôrmas, armaduras, perspectivas);
4. «Emitir» todas as folhas em DXF e PDF (sem gerar revisão) e grava o projeto (.estr) e um resumo (JSON).

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/emitir_obra.py <pasta do edifício no TQS> <pasta de saída> [--rotulo OBRA-3] [--processos N]
                                [--obra obra.json] [--arquitetura planta.dxf] [--primeira-folha 37]
                                [--conteudo "Armação de vigas protendidas"]
                                [--arquitetura-pav 01-TERREO=planta-terreo.dxf ...]
Com um .estr de uma rodada anterior no lugar da pasta do TQS, só gera e emite as folhas (sem importar nem processar).
Os arquivos têm dados da obra: só no material privado, nunca no repositório (CLAUDE.md).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _log(texto: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {texto}", flush=True)


def obra_do_arquivo(caminho: str | None, rotulo: str, nome_tqs: str):
    """EO.5 (07/12/2026): os dados da obra (nome, clientes «Nome | CPF/CNPJ», endereço, cidade, UF, autores) de um JSON
    do material privado, como o engenheiro preencheria nos Dados do projeto; sem arquivo, só o nome (rótulo)."""
    from estructo.modelo import Obra
    dados = json.loads(Path(caminho).read_text(encoding="utf-8")) if caminho else {}
    clientes = list(dados.get("clientes") or [])
    return Obra(nome=dados.get("nome") or rotulo or nome_tqs, cliente=clientes[0].split("|")[0].strip() if clientes
                else "", clientes=clientes, cidade=dados.get("cidade", ""), uf=dados.get("uf", ""),
                endereco=dados.get("endereco", ""), autores=list(dados.get("autores") or ["Eng. Rodrigo"]))


def importar(pasta_tqs: str, rotulo: str, obra: str | None = None):
    """(projeto, edificio, avisos) da obra do TQS, com ids reproduzíveis (VI.10b5)."""
    from estructo.modelo import Projeto
    from estructo.tqs import edificio_pasta as ep
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta_tqs)
    lido = ep.ler_pasta(pasta_tqs)
    edificio, avisos = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta_tqs).name}")
    if fck_p:
        edificio.fck_pilares = fck_p
    # C3 (D-1660): os critérios da ligação viga–pilar do TQS (CRITPOR/CRITGRE), como na importação pela tela
    projeto = Projeto(obra=obra_do_arquivo(obra, rotulo, edificio.nome), edificios=[edificio],
                      criterios=ep.criterios_do_tqs(lido, edificio))
    if not projeto.obra.clientes:          # sem o JSON do material privado: o cliente que o TQS guarda (19/12/2026)
        projeto.obra.clientes = ep.clientes_do_tqs(lido)[0]
    return projeto, edificio, list(avisos)


def janela_sem_dialogos(projeto, edificio):
    """A janela principal fora da tela, com as janelas modais respondidas como o engenheiro responderia."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    from estructo_ui.janelas import gerar_detalhamento as gd
    ja.JanelaAndamento.exec = lambda self: self.executar_aqui()
    # A vista 3D não entra na emissão: sem tela, ela só gasta tempo, e um contorno que não triangula
    # (OBRA-2) derrubava a rodada inteira. O defeito da vista fica no relatório como achado.
    from estructo_ui.vista3d import widget as w3d
    w3d.Vista3D.carregar = lambda self, *a, **k: None

    def aceitar(self):              # «Gerar detalhamento»: tudo marcado, todos os pavimentos
        for c in self.caixas.values():
            c.setChecked(True)
        return True
    gd.JanelaGerarDetalhamento.exec = aceitar
    j = JanelaPrincipal()
    j.definir_projeto(projeto)
    j._edificio_de_trabalho = lambda: edificio
    j._edificio_selecionado = lambda: edificio
    j.confirmar_detalhar = lambda _t: True
    j.perguntar_forma_tqs = lambda _e, _r: False
    j.confirmar_emissao_tqs = lambda _t: True
    j.mostrar_relatorio_global = lambda *a, **k: None
    return j


def ligar_arquitetura(edificio, caminho: str) -> None:
    """A planta da arquitetura (DXF, em m, nas coordenadas do modelo do TQS) como referência externa do pavimento mais
    baixo, como o engenheiro faria no programa: dela sai o limite do terreno da locação geral dos eixos (D-1325). Uma
    vez só: a referência que já está no pavimento não se repete. Fica oculta na planta (a planta de locação da
    entrega não tem a arquitetura ao fundo; a locação geral a desenha assim mesmo)."""
    from pathlib import Path as _P

    from estructo.desenho import referencia_externa as rx
    from estructo.modelo import comandos as cm
    pav = min(edificio.pavimentos, key=lambda p: p.cota)
    alvo = str(_P(caminho).resolve())
    if any(rx.config(d).get("arquivo") == alvo for d in rx.referencias_do_pavimento(pav)):
        return
    _log(f"arquitetura {_P(caminho).name} no pavimento {pav.nome}")
    cm.aplicar(edificio, rx.inserir_referencia(edificio, pav.id, caminho, "m"))
    cm.aplicar(edificio, rx.configurar_referencia(edificio, pav.desenhos[-1].id, visivel=False))


def ligar_arquitetura_do_pavimento(edificio, nome: str, caminho: str) -> None:
    """OBRA-3 R02, folha 010 (09/12/2026): a planta da arquitetura de cada pavimento (DXF em m, nas coordenadas do
    modelo) como referência externa VISÍVEL dele, como o engenheiro faria no programa: a planta de fôrmas a desenha em
    cinza ao fundo com os ambientes (D-1322), como as folhas 009, 012 e 021 da entrega. Uma vez só por arquivo."""
    from pathlib import Path as _P

    from estructo.desenho import referencia_externa as rx
    from estructo.modelo import comandos as cm
    pav = next((p for p in edificio.pavimentos if p.nome.strip().upper() == nome.strip().upper()), None)
    if pav is None:
        _log(f"arquitetura: pavimento {nome} não existe; {_P(caminho).name} não ligada")
        return
    alvo = str(_P(caminho).resolve())
    if any(rx.config(d).get("arquivo") == alvo for d in rx.referencias_do_pavimento(pav)):
        return
    _log(f"arquitetura {_P(caminho).name} visível no pavimento {pav.nome}")
    cm.aplicar(edificio, rx.inserir_referencia(edificio, pav.id, caminho, "m"))


def aplicar_ajustes_protensao(edificio, ajustes: dict) -> list[str]:
    """Ajustes do detalhe dos cabos (os do editor da elevação, `protensao_editor.ajustes_padrao`) por viga, sobre a obra
    importada: {pavimento: {viga: {chave: valor}}}. O pavimento pelo nome (sem caixa, contido); a viga pelo nome ou
    pelo título do TQS. Ex. (Eng. Rodrigo, 19/12/2026, OBRA-14): encontro dos cabos a 5 m das ancoragens na
    VPROT304=VPROT305: {"COBERTURA": {"VPROT304": {"desvio_ini": 500, "desvio_fim": 500}}}. Pelo comando de domínio
    `comandos.alterar`. Devolve o que foi aplicado (e o que não achou)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import PROTENSAO_VIGA
    feitos = []
    ajustes = dict(ajustes)
    if "igualar" in ajustes:
        feitos += igualar_protendidas(edificio, ajustes.pop("igualar"))
    for nome_pav, vigas in ajustes.items():
        pavs = [p for p in edificio.pavimentos if nome_pav.upper() in p.nome.upper()]
        for nome_viga, valores in vigas.items():
            alvo = [(p, v) for p in pavs for v in p.vigas
                    if nome_viga.upper() in {v.nome.upper(), (getattr(v, "titulo_tqs", "") or "").upper()}]
            if not alvo:
                feitos.append(f"{nome_pav} {nome_viga}: viga não encontrada")
                continue
            for p, v in alvo:
                valores_ = dict(valores)
                # «protendida»: false tira a marca de protendida que veio do TQS (Eng. Rodrigo, 19/12/2026, OBRA-14:
                # «V212 não é mais protendida, foi armada em concreto armado»; o DIMENSOES ainda diz PROTENDIDA)
                if valores_.pop("protendida", True) is False:
                    cm.aplicar(edificio, cm.alterar(edificio, v.id, protensao=PROTENSAO_VIGA[0], protendida=False))
                    feitos.append(f"{p.nome} {v.nome}: deixa de ser protendida")
                    if not valores_:
                        continue
                # «cabo_de»: a elevação dos cabos (o cabo do TQS e os ajustes) de outra viga do pavimento (Eng. Rodrigo,
                # 19/12/2026: «iguale a elevação dos cabos da VPROT209=VPROT210» à da VPROT208); a passiva não muda
                origem = _viga_por_nome(p, valores_.pop("cabo_de")) if "cabo_de" in valores_ else None
                if "cabo_de" in valores and origem is None:
                    feitos.append(f"{p.nome} {nome_viga}: viga do cabo «{valores['cabo_de']}» não encontrada")
                    continue
                # a viga e as igualadas a ela (o grupo sai no detalhe da primeira)
                for x in [v] + [x for x in p.vigas if x is not v and getattr(x, "igualado", "") == v.id]:
                    base = (getattr(origem, "protensao_ajustes", None) if origem is not None
                            else getattr(x, "protensao_ajustes", None)) or {}
                    campos = {"protensao_ajustes": {**base, **valores_}}
                    if origem is not None:
                        campos["protensao_tqs"] = getattr(origem, "protensao_tqs", None) or {}
                    cm.aplicar(edificio, cm.alterar(edificio, x.id, **campos))
                feitos.append(f"{p.nome} {v.nome}: {valores}")
    return feitos


def _viga_por_nome(pav, nome: str):
    return next((v for v in pav.vigas
                 if nome.upper() in {v.nome.upper(), (getattr(v, "titulo_tqs", "") or "").upper()}), None)


def igualar_protendidas(edificio, grupos: dict) -> list[str]:
    """Grupos de vigas protendidas igualados à primeira, como a igualação do TQS (D-1762, D-1764): {pavimento: [[Va, Vb,
    ...]]}. Todas ficam com o desenho da passiva do TQS da primeira (o título do grupo vai no `armadura_tqs["iguais"]`
    dela), o cabo do TQS da primeira (`protensao_tqs`) e os ajustes do detalhe dos cabos dela; saem num detalhe só
    («Va=Vb=Vc»). Pedido do Eng. Rodrigo (19/12/2026, OBRA-14): «faça a VPROT208=VPROT209=VPROT210 todas com o mesmo
    traçado, mesma passiva e mesma quantidade de cabos». Os ajustes por viga (`desvio_ini`, `ativas`) que vierem
    depois, para a primeira, valem para o grupo: dê-os na primeira."""
    from estructo.modelo import comandos as cm
    feitos = []
    for nome_pav, lista in grupos.items():
        pavs = [p for p in edificio.pavimentos if nome_pav.upper() in p.nome.upper()]
        for nomes in lista:
            for p in pavs:
                membros = [_viga_por_nome(p, n) for n in nomes]
                if any(m is None for m in membros):
                    feitos.append(f"{p.nome} {'='.join(nomes)}: viga não encontrada")
                    continue
                cabeca = membros[0]
                titulos = [(getattr(m, "titulo_tqs", "") or m.nome) for m in membros]
                arm = dict(getattr(cabeca, "armadura_tqs", None) or {})
                if arm:
                    arm["iguais"] = titulos
                    cm.aplicar(edificio, cm.alterar(edificio, cabeca.id, armadura_tqs=arm))
                for m in membros:
                    campos = {"igualado": cabeca.id}
                    if m is not cabeca:
                        campos["protensao_tqs"] = getattr(cabeca, "protensao_tqs", None) or {}
                        campos["protensao_ajustes"] = getattr(cabeca, "protensao_ajustes", None) or {}
                    cm.aplicar(edificio, cm.alterar(edificio, m.id, **campos))
                feitos.append(f"{p.nome}: {'='.join(titulos)} igualadas à {cabeca.nome}"
                              + ("" if arm else " (a primeira sem desenho do TQS: passiva calculada)"))
    return feitos


def emitir_obra(pasta_tqs: str, saida: str, rotulo: str = "", grupos=None, formatos=("dxf", "pdf"),
                obra: str | None = None, arquitetura: str | None = None,
                arquitetura_pav: dict[str, str] | None = None, primeira_folha: int | None = None,
                conteudo: str | None = None, ajustes_protensao: dict | None = None) -> dict:
    from estructo import processamento as pr
    from estructo.modelo import arquivo as arq
    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    resumo: dict = {"rotulo": rotulo, "pasta_tqs": str(pasta_tqs), "tempos": {}, "avisos": []}
    t = time.perf_counter()
    ja_processado = str(pasta_tqs).lower().endswith(".estr")
    if ja_processado:               # o .estr de uma rodada anterior: só gera e emite (folhas sem refazer o cálculo)
        _log(f"abrindo {pasta_tqs}")
        projeto = arq.abrir(pasta_tqs)
        edificio = projeto.edificios[0]
    else:
        _log(f"importando {pasta_tqs}")
        projeto, edificio, avisos = importar(pasta_tqs, rotulo, obra)
        resumo["avisos"] += [f"Importação: {a}" for a in avisos]
    resumo["tempos"]["importar"] = round(time.perf_counter() - t)
    if ajustes_protensao:
        resumo["ajustes_protensao"] = aplicar_ajustes_protensao(edificio, ajustes_protensao)
    j = janela_sem_dialogos(projeto, edificio)

    t = time.perf_counter()
    grupos = tuple(grupos or (g[0] for g in pr.GRUPOS))
    r = None
    if not ja_processado:
        _log(f"processamento global com detalhamento: {', '.join(grupos)}")
        r = j.processar_global(grupos, edificio=edificio, detalhar=True)
    resumo["tempos"]["processar"] = round(time.perf_counter() - t)
    if r is not None:
        resumo["erros_processamento"] = {str(k): str(v) for k, v in r.erros.items()}
        resumo["avisos"] += [f"Detalhamento: {a}" for a in (r.avisos_detalhes or [])]
        resumo["detalhes"] = len(r.detalhes or [])
    resumo["documentos"] = len(edificio.documentos)

    if arquitetura:
        ligar_arquitetura(edificio, arquitetura)
        resumo["arquitetura"] = str(arquitetura)
    for nome, caminho in (arquitetura_pav or {}).items():
        ligar_arquitetura_do_pavimento(edificio, nome, caminho)
        resumo.setdefault("arquitetura_pav", {})[nome] = str(caminho)

    t = time.perf_counter()
    _log("gerar detalhamento (todas as categorias)")
    try:
        g = j.gerar_detalhamento()
        if g is not None:
            resumo["gerar"] = list(g.resumo)
            resumo["nao_couberam"] = list(g.nao_couberam)
    except Exception:                       # noqa: BLE001 (o resto da emissão segue; o erro vai para o resumo)
        resumo["erro_gerar"] = traceback.format_exc()
    resumo["tempos"]["gerar"] = round(time.perf_counter() - t)

    # 17/12/2026 (Eng. Rodrigo, OBRA-14: «emissão das pranchas com numeração sequencial a partir da folha 037»): só as
    # folhas de um conteúdo (ex.: «Armação de vigas protendidas»), na ordem da lista, numeradas a partir de N
    if conteudo:
        from estructo.desenho.folha import vistas_impressas
        # a folha sem nenhuma vista não é emitida e não pode tomar um número da sequência (OBRA-14, 17/12/2026)
        edificio.folhas = [f for f in edificio.folhas if f.conteudo == conteudo and vistas_impressas(edificio, f)]
        resumo["conteudo"] = conteudo
    if primeira_folha:
        edificio.primeira_folha = int(primeira_folha)
        resumo["primeira_folha"] = int(primeira_folha)
    t = time.perf_counter()
    _log(f"emitindo {len(edificio.folhas)} folha(s)")
    pasta_folhas = destino / "folhas"
    pasta_folhas.mkdir(exist_ok=True)
    # A sobreposição que trava a emissão no programa (pedido de 25/11/2026) fica no resumo como achado, e a folha sai
    # assim mesmo, para a comparação com a entrega mostrar o desenho (OBRA-7: corte esquemático sobre as notas)
    from estructo.desenho import folha as fl
    conflitos_reais = fl.conflitos_da_folha
    resumo["conflitos"] = {}

    def anotar(ed, folha, criterios, _orig=conflitos_reais):
        c = _orig(ed, folha, criterios)
        if c:
            resumo["conflitos"][folha.titulo] = list(c)
        return []
    fl.conflitos_da_folha = anotar
    try:
        e = j.emitir_folhas(str(pasta_folhas), [f.id for f in edificio.folhas], list(formatos), sem_revisao=True,
                            edificio=edificio)
        if e is not None:
            resumo["arquivos"] = [str(a) for a in e.arquivos]
            resumo["avisos"] += [f"Emissão: {a}" for a in e.avisos]
    except Exception:                       # noqa: BLE001
        resumo["erro_emitir"] = traceback.format_exc()
    fl.conflitos_da_folha = conflitos_reais
    resumo["tempos"]["emitir"] = round(time.perf_counter() - t)
    resumo["folhas"] = [{"titulo": f.titulo, "conteudo": f.conteudo, "formato": f.formato,
                         "pavimento": f.pavimento_id} for f in edificio.folhas]
    try:
        arq.salvar(projeto, str(destino / f"{rotulo or 'obra'}.estr"))
    except Exception:                       # noqa: BLE001
        resumo["erro_salvar"] = traceback.format_exc()
    (destino / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf-8")
    _log(f"pronto: {len(resumo.get('arquivos', []))} arquivo(s) em {pasta_folhas}")
    return resumo


def main(argv=None) -> int:
    # Processos de trabalho como no Windows (spawn): no Linux o padrão (fork) copia o Qt e o VTK já carregados e os
    # processos do pórtico morriam no meio (OBRA-9, OBRA-11: «process pool terminated abruptly»).
    import multiprocessing
    multiprocessing.set_start_method("spawn", force=True)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta_tqs")
    ap.add_argument("saida")
    ap.add_argument("--rotulo", default="")
    ap.add_argument("--primeira-folha", type=int, default=None, help="número da primeira folha (padrão 1)")
    ap.add_argument("--ajustes-protensao", default=None,
                    help='JSON {pavimento: {viga: {"desvio_ini": 500, "desvio_fim": 500}}} (detalhe dos cabos)')
    ap.add_argument("--conteudo", default=None, help="só as folhas deste conteúdo, ex.: «Armação de vigas protendidas»")
    ap.add_argument("--obra", default=None, help="JSON com os dados da obra (privado): nome, clientes, endereco, "
                                                 "cidade, uf, autores")
    ap.add_argument("--arquitetura", default=None, help="DXF da planta da arquitetura (em m) para o limite do terreno "
                                                        "da locação geral dos eixos")
    ap.add_argument("--arquitetura-pav", action="append", default=[], metavar="PAVIMENTO=DXF",
                    help="planta da arquitetura (DXF em m) de um pavimento, ao fundo da planta de fôrmas dele")
    a = ap.parse_args(argv)
    arq_pav = dict(x.split("=", 1) for x in a.arquitetura_pav)
    emitir_obra(a.pasta_tqs, a.saida, a.rotulo, obra=a.obra, arquitetura=a.arquitetura, arquitetura_pav=arq_pav,
                primeira_folha=a.primeira_folha, conteudo=a.conteudo,
                ajustes_protensao=json.loads(Path(a.ajustes_protensao).read_text(encoding="utf-8")
                                             if Path(a.ajustes_protensao).is_file() else a.ajustes_protensao)
                if a.ajustes_protensao else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
