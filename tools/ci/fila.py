"""Fila de mesclagem dos PRs do Estructo (27/11/2026, pedido do Eng. Rodrigo).

Problema: com várias frentes, PRs testados contra uma main antiga eram mesclados e quebravam a main; daí todo PR
falhava e rodava de novo, e cada frente ficava parada esperando o CI para mesclar à mão.

Regra da fila (o repositório é de conta pessoal, sem a merge queue do GitHub, então a fila é este script):
- Entra na fila todo PR aberto para a main com o rótulo `pronto`, fora de rascunho e sem `fila-conflito`.
- Ordem: rótulo `prioridade` primeiro; depois o número do PR (o mais antigo primeiro).
- Um PR só é mesclado (squash, «título (#N)») quando o último CI do commit atual dele passou E o ramo já contém a main
  atual (com a exceção dos arquivos sem interseção, abaixo). Assim a main não recebe código testado contra uma main
  velha que tenha mudado o que o PR toca.
- PR verde mas atrás da main: a fila traz a main para o ramo (update-branch) e dispara o CI dele («fila PR #N»).
  Até 3 PRs ficam na vez ao mesmo tempo (decisão do Eng. Rodrigo, 27/11/2026; variável FILA_NA_VEZ); os outros
  esperam. Ao fim de cada CI a fila anda de novo.
- Exceção à «main atual»: PR verde a até 5 commits da main entra se nada do que a main ganhou depois da base testada
  mexe num arquivo do PR (os PRs que estavam juntos na vez e não se tocam entram em sequência, sem nova rodada).
- Conflito ao trazer a main: rótulo `fila-conflito` e um comentário; a frente resolve, tira o rótulo e a fila retoma.
- CI vermelho: se o ramo já contém a main atual, o PR fica parado até a frente subir a correção (novo commit, novo
  CI); se está atrás, a fila traz a main e testa de novo uma vez (a falha pode ter vindo de uma main quebrada, que
  depois foi consertada; foi o que travou 6 PRs em 27/11/2026).
- Depois de mesclar, a fila dispara na main só os testes lentos e seriais (`escopo=lentos`): o restante acabou de
  passar na mesma árvore, no CI do PR (o merge de quem já contém a main não muda a árvore).

Lote (27/11/2026, pedido do Eng. Rodrigo: «agrupar vários PRs e rodar os testes uma única vez»): quando 2 ou mais PRs
da fila precisam de uma rodada nova (atrás da main ou sem CI), a fila os junta sobre a main no ramo `fila/lote` (merge
feito pelo GitHub, PR com conflito fica de fora), roda a suíte do PR uma vez («fila lote #a@sha,#b@sha») e, verde,
mescla todos, na ordem, cada um com o commit que entrou no lote. Lote vermelho: os PRs dele seguem um a um (o caminho
de sempre, que acha o culpado); não entram em outro lote enquanto não mudarem de commit.

Falhas do lote (30/11/2026, «acelerar o CI» do Eng. Rodrigo): o um a um depois de um lote vermelho custava uma suíte
inteira por membro (51 h de runner em 29/11). Agora, se o JUnit do lote lista os arquivos que falharam, a fila monta para
cada membro um ramo `fila/falhas-N` com a main + só aquele PR e roda nele só esses arquivos («fila falhas #N@sha»,
minutos). Membro com os arquivos verdes é inocente e volta ao próximo lote; vermelho, ou já inocentado uma vez e de novo
num lote vermelho (falha que só aparece com dois PRs juntos), segue o um a um de sempre. Sem a lista (falha fora dos
testes, passo serial, Linux hospedado, mais de MAX_ARQUIVOS_FALHAS arquivos): um a um, como antes. A rodada das falhas
nunca mescla nada: só decide quem volta ao lote.

Pré-teste (30/11/2026, Eng. Rodrigo: «reduzir a incidência de falhas»): com o CI hospedado, o evento do PR `pronto`
roda no Linux do GitHub só os testes afetados pelo PR com a main atual (tools/ci/afetados.py). PR com o pré-teste
vermelho não entra no lote (derrubaria os outros); com o pré-teste rodando, espera. Sem pré-teste, segue como antes.

Sempre em lote (10/12/2026, regra do Eng. Rodrigo: «sempre que possível, mesclar em lote»):
- PR empilhado (base = ramo de outro PR da fila) entra logo depois dele e vai no mesmo lote (ou por cima do lote em que
  o de baixo está); verde, é mesclado depois do de baixo, com a base mudada para a main. Nunca vai um a um.
- Pronto sozinho não vai um a um enquanto outro PR da fila está no pré-teste: espera para entrar no lote com ele.
- Uma fila por vez monta lote (trava no ramo `fila/trava`, vencida em 10 min): duas filas quase juntas montavam dois
  lotes empilhados com o mesmo PR e mexiam no mesmo ramo ao mesmo tempo.

Mescla feita com o GITHUB_TOKEN não dispara outros workflows (regra do GitHub); por isso a fila dispara o CI ela mesma
(workflow_dispatch é a exceção permitida). Só biblioteca padrão: roda com o Python da máquina do runner.

Uso no CI: `python tools/ci/fila.py [--verde PR SHA]`. `--verde` informa que a execução atual (deste job) acabou de
passar no commit SHA do PR (a API ainda a mostra «em andamento»).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

WORKFLOW = "testes.yml"
# 22/12/2026: a roda do núcleo do app só era publicada pelo agendamento, que o GitHub atrasa por horas (VE.19/VE.20
# ficaram fora do notebook): a fila dispara o workflow do núcleo depois de cada mescla
WORKFLOW_NUCLEO = "nucleo-rust.yml"
ROTULO_PRONTO = "pronto"
ROTULO_PRIORIDADE = "prioridade"
ROTULO_CONFLITO = "fila-conflito"
PREFIXO_RODADA_FILA = "fila PR #"
PREFIXO_LOTE = "fila lote "
RAMO_LOTE = "fila/lote"
RAMO_LOTE_EMPILHADO = "fila/lote2"
RAMO_TRAVA = "fila/trava"   # 10/12/2026: uma fila por vez monta lote
TRAVA_VALIDADE_S = 600       # trava mais velha (fila que morreu no meio) é tomada
TRAVA_TENTATIVAS = 8         # 8 × 15 s: espera a outra fila soltar a trava
SOBRE = " sobre "          # título do lote empilhado: «fila lote <membros> sobre <membros do lote de baixo>»
PREFIXO_FALHAS = "fila falhas "
RAMO_FALHAS = "fila/falhas-"
MAX_ARQUIVOS_FALHAS = 20  # mais do que isso o lote quebrou de modo geral: o um a um acha o culpado
ESPERA_FALHAS_S = 600      # rodada das falhas recém-disparada pode ainda não aparecer na API
PRE_TESTE_MAX_S = 3600     # evento do PR «rodando» há mais de 1 h (preso num runner desligado) não segura o PR
LOTE_MINIMO = 2
LOTE_MAXIMO = 40  # 28/11: «agrupar o máximo de PRs» (Eng. Rodrigo)
NA_VEZ_PADRAO = 3
MAX_ATRAS = 20  # 28/11: um lote mescla vários commits de uma vez; com 5, o verde um a um nunca entrava (#696)
MAX_TENTATIVAS = 2  # rodada que caiu com o runner é refeita uma vez pela fila
IGNORADAS = (None, "skipped", "cancelled", "action_required")
RODAPE = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"


class ErroApi(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(f"{status}: {mensagem}")
        self.status = status


class Api:
    """Chamadas REST do GitHub usadas pela fila (urllib, sem dependências)."""

    TENTATIVAS_LEITURA = 4
    PAUSA_LEITURA = 5.0                         # segundos; 5, 10, 15 entre as tentativas
    _abrir = staticmethod(urllib.request.urlopen)

    def __init__(self, token: str, repo: str, base_url: str = "https://api.github.com"):
        self.token, self.repo, self.base_url = token, repo, base_url

    def _req(self, metodo: str, caminho: str, corpo: dict | None = None):
        url = caminho if caminho.startswith("http") else f"{self.base_url}/repos/{self.repo}{caminho}"
        dados = json.dumps(corpo).encode() if corpo is not None else None
        req = urllib.request.Request(url, data=dados, method=metodo, headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "estructo-fila-ci"})
        # 20/12/2026: um 503 do GitHub ao ler os PRs abertos derrubou a fila depois de um lote verde (#1851/#1852, que
        # foi refeito do zero). Leitura (GET) com falha passageira do servidor (5xx ou conexão) tenta de novo; escrita
        # não, para nunca repetir um merge ou um rótulo.
        tentativas = self.TENTATIVAS_LEITURA if metodo == "GET" else 1
        for tentativa in range(tentativas):
            ultima = tentativa + 1 >= tentativas
            try:
                with self._abrir(req, timeout=60) as r:
                    texto = r.read().decode()
                    return json.loads(texto) if texto else {}
            except urllib.error.HTTPError as e:
                if ultima or e.code < 500:
                    raise ErroApi(e.code, e.read().decode(errors="replace")) from None
            except urllib.error.URLError:
                if ultima:
                    raise
            time.sleep(self.PAUSA_LEITURA * (tentativa + 1))

    PAGINAS_MAXIMAS = 10                                  # até 1.000 PRs abertos

    # leitura
    def sha_main(self) -> str:
        return self._req("GET", "/git/ref/heads/main")["object"]["sha"]

    def prs_abertos(self) -> list[dict]:
        # todos os abertos (10/12/2026): os empilhados (base = ramo de outro PR) entram no lote junto com a base
        # 26/12/2026: com mais de 100 PRs abertos, só a 1ª página (os 100 mais novos) era lida; o #2401 (pronto e
        # prioridade, pré-teste verde) e a pilha dele ficaram na 2ª e o lote verde das 02h21 UTC não os mesclou
        # («saiu da fila»). Lê página a página até uma vir incompleta.
        prs: list[dict] = []
        for pagina in range(1, self.PAGINAS_MAXIMAS + 1):
            lote = self._req("GET", f"/pulls?state=open&per_page=100&page={pagina}")
            prs.extend(lote)
            if len(lote) < 100:
                break
        return prs

    def pr(self, numero: int) -> dict:
        return self._req("GET", f"/pulls/{numero}")

    def atras_da_main(self, sha_main: str, sha: str) -> int:
        return int(self._req("GET", f"/compare/{sha_main}...{sha}")["behind_by"])

    def tem_arquivo(self, ref: str, caminho: str) -> bool:
        try:
            self._req("GET", f"/contents/{caminho}?ref={ref}")
            return True
        except ErroApi as e:
            if e.status == 404:
                return False
            raise

    def base_comum(self, sha_main: str, sha: str) -> str:
        return self._req("GET", f"/compare/{sha_main}...{sha}")["merge_base_commit"]["sha"]

    def arquivos_entre(self, base: str, topo: str) -> set[str] | None:
        """Arquivos mudados de base a topo; None se a comparação veio cortada (300 arquivos)."""
        r = self._req("GET", f"/compare/{base}...{topo}")
        arquivos = r.get("files", [])
        return None if len(arquivos) >= 300 else {a["filename"] for a in arquivos}

    def arquivos_do_pr(self, numero: int) -> set[str] | None:
        nomes: set[str] = set()
        for pagina in range(1, 31):
            lote = self._req("GET", f"/pulls/{numero}/files?per_page=100&page={pagina}")
            nomes |= {a["filename"] for a in lote}
            if len(lote) < 100:
                return nomes
        return None

    def passos_que_falharam(self, run_id: int) -> list[str]:
        jobs = self._req("GET", f"/actions/runs/{run_id}/jobs")["jobs"]
        return [p["name"] for j in jobs for p in j.get("steps", []) if p.get("conclusion") == "failure"]

    def refazer(self, run_id: int) -> None:
        self._req("POST", f"/actions/runs/{run_id}/rerun")

    def rodadas(self, head_sha: str | None = None, status: str | None = None) -> list[dict]:
        q = ["per_page=100"]
        if head_sha:
            q.append(f"head_sha={head_sha}")
        if status:
            q.append(f"status={status}")
        return self._req("GET", f"/actions/workflows/{WORKFLOW}/runs?{'&'.join(q)}")["workflow_runs"]

    # escrita
    def mesclar(self, numero: int, sha: str, titulo: str) -> None:
        self._req("PUT", f"/pulls/{numero}/merge",
                  {"merge_method": "squash", "sha": sha, "commit_title": f"{titulo} (#{numero})"})

    def atualizar_ramo(self, numero: int, sha: str) -> None:
        self._req("PUT", f"/pulls/{numero}/update-branch", {"expected_head_sha": sha})

    def disparar(self, ref: str, entradas: dict) -> None:
        self._req("POST", f"/actions/workflows/{WORKFLOW}/dispatches", {"ref": ref, "inputs": entradas})

    def disparar_nucleo(self, ref: str) -> None:
        """O workflow do núcleo Rust (publica a roda do Windows se a árvore de nucleo/ mudou; senão, só confere)."""
        self._req("POST", f"/actions/workflows/{WORKFLOW_NUCLEO}/dispatches", {"ref": ref})

    def mover_ramo(self, ramo: str, sha: str) -> None:
        """Põe o ramo no commit (criando-o se não existe)."""
        try:
            self._req("PATCH", f"/git/refs/heads/{ramo}", {"sha": sha, "force": True})
        except ErroApi as e:
            if e.status not in (404, 422):
                raise
            self._req("POST", "/git/refs", {"ref": f"refs/heads/{ramo}", "sha": sha})

    def juntar(self, ramo: str, sha: str, mensagem: str) -> bool:
        """Merge de sha no ramo pelo GitHub; False se dá conflito."""
        try:
            self._req("POST", "/merges", {"base": ramo, "head": sha, "commit_message": mensagem})
            return True
        except ErroApi as e:
            if e.status == 409:
                return False
            raise

    def ramo_mesclado(self, ramo: str) -> bool:
        """Algum PR deste ramo já foi mesclado (o ramo não é apagado ao mesclar)."""
        owner = self.repo.split("/")[0]
        return any(p.get("merged_at") for p in
                   self._req("GET", f"/pulls?state=closed&head={owner}:{ramo}&per_page=10"))

    def contem(self, topo: str, baixo: str) -> bool:
        """O commit topo já tem o baixo inteiro (baixo é ancestral de topo)."""
        return int(self._req("GET", f"/compare/{baixo}...{topo}")["behind_by"]) == 0

    def fechar(self, numero: int, texto: str) -> None:
        self.comentar(numero, texto)
        self._req("PATCH", f"/pulls/{numero}", {"state": "closed"})

    def mudar_base(self, numero: int, base: str) -> None:
        self._req("PATCH", f"/pulls/{numero}", {"base": base})

    def travar(self, ramo: str, validade_s: float) -> bool:
        """Trava entre filas: cria o ramo (criação de ref é atômica: a segunda dá 422). O commit da trava leva a hora;
        trava mais velha que validade_s (fila que morreu no meio) é tomada."""
        agora = dt.datetime.now(dt.timezone.utc)
        arvore = self._req("GET", f"/git/commits/{self.sha_main()}")["tree"]["sha"]
        commit = self._req("POST", "/git/commits", {"message": f"trava da fila {agora.isoformat()}", "tree": arvore,
                                                    "parents": []})["sha"]
        try:
            self._req("POST", "/git/refs", {"ref": f"refs/heads/{ramo}", "sha": commit})
            return True
        except ErroApi as e:
            if e.status != 422:
                raise
        atual = self._req("GET", f"/git/ref/heads/{ramo}")["object"]["sha"]
        texto = self._req("GET", f"/git/commits/{atual}")["message"]
        try:
            quando = dt.datetime.fromisoformat(texto.rsplit(" ", 1)[-1].strip())
        except ValueError:
            quando = None
        if quando is not None and (agora - quando).total_seconds() < validade_s:
            return False
        self._req("PATCH", f"/git/refs/heads/{ramo}", {"sha": commit, "force": True})
        return True

    def destravar(self, ramo: str) -> None:
        try:
            self._req("DELETE", f"/git/refs/heads/{ramo}")
        except ErroApi as e:
            if e.status not in (404, 422):
                raise

    def rotular(self, numero: int, rotulo: str) -> None:
        self._req("POST", f"/issues/{numero}/labels", {"labels": [rotulo]})

    def comentar(self, numero: int, texto: str) -> None:
        self._req("POST", f"/issues/{numero}/comments", {"body": texto + RODAPE})


@dataclass
class Relatorio:
    acoes: list[str] = field(default_factory=list)

    def __call__(self, texto: str) -> None:
        self.acoes.append(texto)
        print(texto, flush=True)


def _rotulos(pr: dict) -> set[str]:
    return {r["name"] for r in pr.get("labels", [])}


def _de_fork(pr: dict) -> bool:
    """PR vindo de outro repositório (repositório público, 30/11/2026): nunca entra na fila, que roda nos computadores
    do escritório. Sem a informação (repositório apagado, API falsa dos testes), conta como deste repositório só se a
    base também não traz o nome."""
    cabeca = ((pr.get("head") or {}).get("repo") or {}).get("full_name")
    base = ((pr.get("base") or {}).get("repo") or {}).get("full_name")
    if cabeca is None and base is None:
        return False
    return cabeca != base


def _cadeia(pr: dict, por_ref: dict[str, dict]) -> list[dict] | None:
    """Da main até o PR: [base de todas, ..., pr]; None se algum elo não está na fila (sem `pronto`, rascunho...)."""
    caminho = [pr]
    while caminho[0]["base"]["ref"] != "main":
        pai = por_ref.get(caminho[0]["base"]["ref"])
        if pai is None or pai in caminho:
            return None
        caminho.insert(0, pai)
    return caminho


def na_fila(prs: list[dict]) -> list[dict]:
    """PRs da fila, na ordem: `prioridade` primeiro, depois o número.

    Empilhados (10/12/2026, Eng. Rodrigo: «sempre que possível, mesclar em lote»): PR cuja base é o ramo de outro PR
    da fila entra logo depois dele (a cadeia toda vai no mesmo lote e é mesclada na ordem, cada elo mudado para a main
    depois que o de baixo entra). Antes, só PR com base main entrava, e a cadeia esperava cada base mesclar e alguém
    mudar a base à mão (o repositório não apaga o ramo mesclado, então o GitHub não muda a base sozinho)."""
    elegiveis = [p for p in prs if ROTULO_PRONTO in _rotulos(p) and not p.get("draft")
                 and ROTULO_CONFLITO not in _rotulos(p) and not _de_fork(p)]
    por_ref = {p["head"]["ref"]: p for p in elegiveis}
    chaves = {}
    for p in elegiveis:
        cadeia = _cadeia(p, por_ref)
        if cadeia is not None:
            raiz = cadeia[0]
            chaves[p["number"]] = (ROTULO_PRIORIDADE not in _rotulos(raiz), raiz["number"], len(cadeia), p["number"])
    return sorted((p for p in elegiveis if p["number"] in chaves), key=lambda p: chaves[p["number"]])


def _soltar_orfaos(api: Api, prs: list[dict], log: Relatorio) -> list[dict]:
    """Empilhado `pronto` cujo PR de baixo já foi mesclado (por lote ou um a um): base passa para a main. Sem isso ele
    sumia da fila (10/12/2026: #1262 e #1267 ficaram de fora depois que #1208 e #1266 mesclaram)."""
    abertos = {p["head"]["ref"] for p in prs}
    for pr in prs:
        if (empilhado(pr) and ROTULO_PRONTO in _rotulos(pr) and not pr.get("draft") and not _de_fork(pr)
                and pr["base"]["ref"] not in abertos):
            try:
                if api.ramo_mesclado(pr["base"]["ref"]):
                    api.mudar_base(pr["number"], "main")
                    pr["base"]["ref"] = "main"
                    log(f"#{pr['number']}: o PR de baixo já entrou; base mudada para a main")
            except ErroApi as e:
                log(f"#{pr['number']}: base não mudada ({e})")
    return prs


def empilhado(pr: dict) -> bool:
    return pr["base"]["ref"] != "main"


def _pai(pr: dict, prs: list[dict]) -> dict | None:
    return next((p for p in prs if p["head"]["ref"] == pr["base"]["ref"]), None) if empilhado(pr) else None


def estado_do_ci(rodadas: list[dict], ignorar_id: int | None = None) -> str:
    """Estado do CI de um commit: «rodando», «verde», «vermelho» ou «nenhum» (sem rodada ou só puladas/canceladas).

    Vale a rodada mais recente que não foi pulada nem cancelada (cancelada = trocada por um push mais novo).
    """
    # action_required: rodada do pull_request criada pelo push do próprio bot (update-branch) e retida pelo GitHub à
    # espera de aprovação; não roda nunca e não diz nada do código (o CI da vez vem do disparo da fila)
    validas = [r for r in rodadas if r["id"] != ignorar_id and r.get("conclusion") != "action_required"]
    if any(r["status"] in ("queued", "in_progress", "waiting", "requested", "pending") for r in validas):
        return "rodando"
    concluidas = sorted((r for r in validas if r.get("conclusion") not in (None, "skipped", "cancelled")),
                        key=lambda r: r["created_at"], reverse=True)
    if not concluidas:
        return "nenhum"
    return "verde" if concluidas[0]["conclusion"] == "success" else "vermelho"


def ultima_concluida(rodadas: list[dict], ignorar_id: int | None = None) -> dict | None:
    """A rodada que vale para o estado do CI (a mais recente não pulada, cancelada nem retida)."""
    validas = [r for r in rodadas if r["id"] != ignorar_id and r.get("conclusion") not in IGNORADAS
               and r.get("status") == "completed"]
    return max(validas, key=lambda r: r["created_at"], default=None)


def queda_de_runner(api: Api, rodada: dict) -> bool:
    """Falha sem nenhum passo de teste vermelho = o runner caiu ou perdeu contato (ex.: DESKTOP-ROD em 27/11, 16h12
    UTC, os 4 runners juntos): não diz nada do código."""
    return not any(nome.startswith("pytest") for nome in api.passos_que_falharam(rodada["id"]))


# «pending» = esperando o grupo de concorrência (lotes seguidos no ramo fila/lote); sem ele três filas quase juntas
# dispararam três lotes em 29/11/2026, 16h23–16h27 UTC, e os dois últimos ficaram esperando o primeiro
STATUS_EM_CURSO = ("queued", "in_progress", "pending", "waiting", "requested")


def rodadas_da_fila_em_curso(api: Api, ignorar_id: int | None) -> int:
    """Quantos PRs estão na vez agora (rodadas «fila PR #N» na fila do runner ou rodando)."""
    total = 0
    for status in STATUS_EM_CURSO:
        for r in api.rodadas(status=status):
            if r["id"] != ignorar_id and (r.get("display_title") or r.get("name") or "").startswith(PREFIXO_RODADA_FILA):
                total += 1
    return total


def na_vez_ao_mesmo_tempo() -> int:
    """PRs testados juntos na vez (decisão do Eng. Rodrigo, 27/11/2026). Ajustável na variável FILA_NA_VEZ."""
    try:
        return max(1, int(os.environ.get("FILA_NA_VEZ") or NA_VEZ_PADRAO))
    except ValueError:
        return NA_VEZ_PADRAO


def lote_ligado() -> bool:
    """Lote ligado por padrão (decisão do Eng. Rodrigo, 27/11/2026); FILA_LOTE=0 volta ao um a um."""
    return (os.environ.get("FILA_LOTE") or "1").strip() != "0"


def _rodadas_do_pr(api: Api, sha: str) -> list[dict]:
    """Rodadas que contam para o estado do CI de um PR. Com o lote ligado, só as disparadas pela fila (o evento do PR
    não roda testes: só chama a fila, que junta o PR ao próximo lote; uma rodada dessas «verde» não testou nada)."""
    # a rodada das falhas roda num ramo próprio (outro sha), mas nunca pode contar como CI do PR: não testou tudo
    rodadas = [r for r in api.rodadas(head_sha=sha) if not _titulo(r).startswith(PREFIXO_FALHAS)]
    if lote_ligado():
        rodadas = [r for r in rodadas if r.get("event", "workflow_dispatch") == "workflow_dispatch"]
    return rodadas


def pre_teste(api: Api, sha: str, ignorar_id: int | None = None) -> str:
    """Pré-teste do PR (rodada do evento pull_request no commit): «rodando», «verde», «vermelho» ou «nenhum»."""
    agora = dt.datetime.now(dt.timezone.utc)
    rodadas = [r for r in api.rodadas(head_sha=sha) if r.get("event") == "pull_request" and r["id"] != ignorar_id
               and r.get("conclusion") != "action_required"]
    for r in rodadas:
        if r.get("status") in STATUS_EM_CURSO:
            criada = _hora(r.get("created_at"))
            if criada is None or (agora - criada).total_seconds() < PRE_TESTE_MAX_S:
                return "rodando"
    ultima = ultima_concluida(rodadas)
    if ultima is None:
        return "nenhum"
    return "verde" if ultima["conclusion"] == "success" else "vermelho"


def pode_mesclar(api: Api, main: str, pr: dict, atras: int) -> bool:
    """PR verde pode entrar se o ramo contém a main atual ou se o que a main ganhou depois da base testada não mexe
    em nenhum arquivo do PR (no máximo MAX_ATRAS commits atrás). Com 3 na vez, o 2º e o 3º verdes entram assim, sem
    nova rodada, quando os PRs não se tocam."""
    if atras == 0:
        return True
    if atras > MAX_ATRAS:
        return False
    base = api.base_comum(main, pr["head"]["sha"])
    da_main = api.arquivos_entre(base, main)
    do_pr = api.arquivos_do_pr(pr["number"])
    if da_main is None or do_pr is None:
        return False
    return not {a for a in da_main & do_pr if not so_documentacao(a)}


def so_documentacao(caminho: str) -> bool:
    """docs/ e .md não entram no CI (paths-ignore do testes.yml); ROADMAP e diários mexidos por todo PR não seguram a
    entrada (27/11: #643 e #649 só tinham docs/ROADMAP.md em comum com a main)."""
    return caminho.startswith("docs/") or caminho.endswith(".md")


def texto_do_lote(membros: list[tuple[int, str]]) -> str:
    return ",".join(f"#{n}@{sha[:12]}" for n, sha in membros)


def ler_lote(texto: str) -> list[tuple[int, str]]:
    """«#623@e51ab477c0de,#638@...» (também sem o #) -> [(623, "e51ab477c0de"), ...]."""
    membros = []
    for parte in (texto or "").split(","):
        parte = parte.strip().lstrip("#")
        if "@" in parte:
            n, sha = parte.split("@", 1)
            if n.isdigit() and sha:
                membros.append((int(n), sha))
    return membros


def _no_lote(membros: list[tuple[int, str]], n: int, sha: str) -> bool:
    return any(m == n and sha.startswith(s) for m, s in membros)


def _titulo(r: dict) -> str:
    return r.get("display_title") or r.get("name") or ""


def lote_em_curso(api: Api, ignorar_id: int | None) -> bool:
    return bool(lotes_em_curso(api, ignorar_id))


def lotes_em_curso(api: Api, ignorar_id: int | None) -> list[dict]:
    """Lotes rodando, menos o empilhado cujo lote de baixo já acabou sem passar (`lote_de_baixo_morto`): esse nunca
    mescla, e contar com ele segurava a fila até ele acabar (01/01/2027: o empilhado das 22h55 sobre o lote das 22h02,
    cortado nos 55 min às 23h03, rodou 45 min à toa com #2987, #2991, #2992, #2994, #2995 e #2996 parados)."""
    vistos: dict[int, dict] = {}
    for status in STATUS_EM_CURSO:
        for r in api.rodadas(status=status):
            if r["id"] != ignorar_id and _titulo(r).startswith(PREFIXO_LOTE):
                vistos[r["id"]] = r
    return sorted((r for r in vistos.values() if not lote_de_baixo_morto(api, ler_titulo_lote(_titulo(r))[1])),
                  key=lambda r: r["created_at"])


def lote_de_baixo_morto(api: Api, base: list[tuple[int, str]]) -> bool:
    """O lote de baixo (membros = `base`) acabou sem passar (vermelho, cancelado, cortado pelo tempo) e nenhuma
    rodada com os mesmos membros roda agora: o lote empilhado em cima dele não tem como mesclar
    (`_mesclar_empilhados_verdes` exige o de baixo verde e inteiro na main)."""
    if not base:
        return False
    alvo = set(base)
    mesmos = [r for status in ("completed", *STATUS_EM_CURSO) for r in api.rodadas(status=status)
              if _titulo(r).startswith(PREFIXO_LOTE) and set(ler_titulo_lote(_titulo(r))[0]) == alvo]
    if not mesmos or any(r.get("status") in STATUS_EM_CURSO for r in mesmos):
        return False
    return all(r.get("conclusion") != "success" for r in mesmos)


def ler_titulo_lote(titulo: str) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """«fila lote #a@x,#b@y sobre #c@z» -> (membros, base). Base = PRs do lote de baixo (lote empilhado)."""
    texto = titulo[len(PREFIXO_LOTE):] if titulo.startswith(PREFIXO_LOTE) else titulo
    membros, _, base = texto.partition(SOBRE)
    return ler_lote(membros), ler_lote(base)


def lote_de_baixo_nao_verde(api: Api, base: list[tuple[int, str]], ignorar_id: int | None = None) -> bool:
    """O lote de baixo (membros = `base`) caiu ou ainda roda. Lote empilhado vermelho sobre ele não diz nada dos
    próprios membros: a árvore dele contém o de baixo (11/12/2026: o lote das 20h58 caiu pelo import sobrando do
    #1443 e derrubou o empilhado das 21h08; #1331 e #1438 ficaram marcados vermelhos sem rodada de falhas e, empilhados,
    nunca vão um a um: pararam até um commit novo)."""
    if not base:
        return False
    alvo = set(base)
    for status in ("completed", *STATUS_EM_CURSO):
        for r in api.rodadas(status=status):
            if r["id"] == ignorar_id or not _titulo(r).startswith(PREFIXO_LOTE):
                continue
            if set(ler_titulo_lote(_titulo(r))[0]) == alvo and r.get("conclusion") not in ("cancelled", "skipped"):
                return r.get("conclusion") != "success"
    return False


def membros_vermelhos(api: Api, ignorar_id: int | None, ultimos: int = 6) -> dict[tuple[int, str], dict]:
    """Membro (PR, sha do título) -> o lote vermelho mais recente em que ele entrou, se nenhum lote concluído depois o
    teve verde. Com lotes empilhados, o último lote concluído pode ser o de cima, verde, e esconder o de baixo. Lote
    empilhado vermelho cujo lote de baixo também caiu não marca os membros (`lote_de_baixo_nao_verde`)."""
    concluidos = sorted((r for r in api.rodadas(status="completed") if r["id"] != ignorar_id
                         and _titulo(r).startswith(PREFIXO_LOTE) and r.get("conclusion") not in IGNORADAS),
                        key=lambda r: r["created_at"], reverse=True)[:ultimos]
    concluidos = [r for r in concluidos if r.get("conclusion") == "success"
                  or not lote_de_baixo_nao_verde(api, ler_titulo_lote(_titulo(r))[1], ignorar_id)]
    visto: dict[tuple[int, str], dict] = {}
    for r in concluidos:
        for m in ler_titulo_lote(_titulo(r))[0]:
            visto.setdefault(m, r)
    return {m: r for m, r in visto.items() if r.get("conclusion") != "success"}


def ultimo_lote_vermelho(api: Api, ignorar_id: int | None) -> list[tuple[int, str]]:
    """Membros de lotes vermelhos recentes (não voltam a um lote com o mesmo commit)."""
    return list(membros_vermelhos(api, ignorar_id))


def hospedado() -> bool:
    """CI no Linux do GitHub (variável CI_HOSPEDADO = 1): runners de sobra, a fila empilha um lote sobre o que roda."""
    return (os.environ.get("CI_HOSPEDADO") or "").strip() == "1"


def _juntar_candidatos(api: Api, ramo: str, candidatos: list[dict], refs_dentro: set[str], log: Relatorio,
                       aviso_conflito: str) -> list[tuple[int, str]]:
    """Junta os candidatos no ramo, na ordem; empilhado só entra se o PR de baixo já está na árvore (refs_dentro)."""
    membros = []
    for pr in candidatos[:LOTE_MAXIMO]:
        n, sha = pr["number"], pr["head"]["sha"]
        if empilhado(pr) and pr["base"]["ref"] not in refs_dentro:
            log(f"#{n}: o PR de baixo ({pr['base']['ref']}) não entrou; espera")
            continue
        if api.juntar(ramo, sha, f"lote: #{n} {pr['title']}"):
            membros.append((n, sha))
            refs_dentro.add(pr["head"]["ref"])
        else:
            log(f"#{n}: {aviso_conflito}")
    membros += _juntar_pelo_topo(api, ramo, candidatos[:LOTE_MAXIMO], refs_dentro, log)
    return membros


def _juntar_pelo_topo(api: Api, ramo: str, candidatos: list[dict], refs_dentro: set[str],
                      log: Relatorio) -> list[tuple[int, str]]:
    """Pilha cujo elo do meio conflita com a main, mas o topo já trouxe a main e resolveu (11/12/2026, pilha VI.10b3:
    #1326–#1331 em conflito, o #1340 no topo resolvido): entra só o topo, que contém os de baixo; ao mesclar, o topo
    leva a pilha e os de baixo são fechados (_mesclar)."""
    por_ref = {p["head"]["ref"]: p for p in candidatos}
    bases = {p["base"]["ref"] for p in candidatos}
    membros = []
    for topo in candidatos:
        if topo["head"]["ref"] in refs_dentro or topo["head"]["ref"] in bases or not empilhado(topo):
            continue
        abaixo, ref = [], topo["base"]["ref"]
        while ref != "main" and ref not in refs_dentro and ref in por_ref:
            abaixo.append(por_ref[ref])
            ref = por_ref[ref]["base"]["ref"]
        if not abaixo or (ref != "main" and ref not in refs_dentro):
            continue
        n, sha = topo["number"], topo["head"]["sha"]
        if not all(api.contem(sha, p["head"]["sha"]) for p in abaixo):
            continue
        if api.juntar(ramo, sha, f"lote: #{n} {topo['title']} (com {', '.join(f'#{p['number']}' for p in abaixo)})"):
            membros.append((n, sha))
            refs_dentro.update(p["head"]["ref"] for p in [*abaixo, topo])
            log(f"#{n}: entrou pelo topo da pilha, com {', '.join(f'#{p['number']}' for p in reversed(abaixo))}")
    return membros


def montar_lote_empilhado(api: Api, baixo: dict, candidatos: list[dict], log: Relatorio,
                          refs_baixo: set[str] = frozenset()) -> list[tuple[int, str]]:
    """Lote seguinte sobre a árvore do lote em curso (main + lote de baixo + estes): se os dois passam, a main recebe
    exatamente a árvore testada, sem esperar o de baixo terminar («pipeline contínuo», Eng. Rodrigo, 30/11/2026)."""
    api.mover_ramo(RAMO_LOTE_EMPILHADO, baixo["head_sha"])
    return _juntar_candidatos(api, RAMO_LOTE_EMPILHADO, candidatos, set(refs_baixo), log,
                              "conflito com o lote em curso; espera o próximo lote")


def arquivos_que_falharam(junit: str | os.PathLike, raiz: str | os.PathLike = ".") -> list[str] | None:
    """Arquivos de teste com falha ou erro no JUnit do pytest (arquivo ou pasta de arquivos), na ordem; None se não dá
    para saber (sem o arquivo, nenhuma falha listada, caso que não se acha no disco ou mais de MAX_ARQUIVOS_FALHAS)."""
    raiz, junit = Path(raiz), Path(junit)
    # uma pasta = os JUnit das partes do CI hospedado (um por parte, baixados pelo job da fila)
    xmls = sorted(junit.glob("**/*.xml")) if junit.is_dir() else [junit]
    casos = []
    for x in xmls:
        try:
            casos += list(ET.parse(x).iter("testcase"))
        except (OSError, ET.ParseError):
            return None
    arquivos: list[str] = []
    for caso in casos:
        if caso.find("failure") is None and caso.find("error") is None:
            continue
        arq = None
        nome, classe = caso.get("name") or "", caso.get("classname") or ""
        if nome.endswith(".py") and (raiz / nome).is_file():          # erro de coleta: o nome é o arquivo
            arq = nome.replace("\\", "/")
        else:
            partes = classe.split(".")
            for i in range(len(partes), 0, -1):
                cand = "/".join(partes[:i]) + ".py"
                if (raiz / cand).is_file():
                    arq = cand
                    break
        if arq is None:
            return None
        if arq not in arquivos:
            arquivos.append(arq)
    if not arquivos or len(arquivos) > MAX_ARQUIVOS_FALHAS:
        return None
    return arquivos


def _texto_falhas(n: int, sha: str) -> str:
    return f"#{n}@{sha[:12]}"


def _rodadas_das_falhas(api: Api, n: int, sha: str) -> list[dict]:
    alvo = PREFIXO_FALHAS + _texto_falhas(n, sha)
    return [r for r in api.rodadas() if _titulo(r) == alvo]


def _hora(texto: str | None) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat((texto or "").replace("Z", "+00:00"))
    except ValueError:
        return None


def situacao_das_falhas(api: Api, n: int, sha: str, lote: dict | None) -> str:
    """Depois de um lote vermelho, o que as falhas dizem do membro: «rodando», «inocente» ou «um_a_um».

    lote = a rodada do lote vermelho; None quando é a rodada deste job (a mais nova: toda rodada das falhas é de antes).
    Vale só a rodada das falhas criada depois do lote; inocentado antes e de novo num lote vermelho = um a um."""
    desde = None if lote is None else lote["created_at"]
    depois = [r for r in _rodadas_das_falhas(api, n, sha) if desde is not None and r["created_at"] > desde]
    if any(r.get("status") in STATUS_EM_CURSO for r in depois):
        return "rodando"
    concluidas = sorted((r for r in depois if r.get("conclusion") not in IGNORADAS), key=lambda r: r["created_at"])
    if concluidas:
        return "inocente" if concluidas[-1]["conclusion"] == "success" else "um_a_um"
    if lote is not None:
        # disparo de segundos atrás pode não ter chegado à lista de rodadas: espera um pouco antes do um a um
        fim = _hora(lote.get("updated_at"))
        if fim and (dt.datetime.now(dt.timezone.utc) - fim).total_seconds() < ESPERA_FALHAS_S:
            return "rodando"
    return "um_a_um"


def disparar_falhas(api: Api, main: str, pr: dict, arquivos: list[str], log: Relatorio) -> bool:
    """Ramo fila/falhas-N = main + só este PR; roda nele só os arquivos que falharam no lote."""
    n, sha = pr["number"], pr["head"]["sha"]
    ramo = f"{RAMO_FALHAS}{n}"
    try:
        api.mover_ramo(ramo, main)
        if not api.juntar(ramo, sha, f"falhas do lote: #{n} {pr['title']}"):
            log(f"#{n}: conflito com a main; segue um a um")
            return False
        api.disparar(ramo, {"escopo": "falhas", "falhas": _texto_falhas(n, sha), "testes": ",".join(arquivos)})
    except ErroApi as e:
        log(f"#{n}: falhas do lote não disparadas ({e}); segue um a um")
        return False
    log(f"#{n}: só os {len(arquivos)} arquivos que falharam no lote, com a main ({ramo})")
    return True


def montar_lote(api: Api, main: str, candidatos: list[dict], log: Relatorio) -> list[tuple[int, str]]:
    """Junta os candidatos sobre a main no ramo do lote; devolve os que entraram."""
    api.mover_ramo(RAMO_LOTE, main)
    return _juntar_candidatos(api, RAMO_LOTE, candidatos, set(), log,
                              "conflito com a main ou com o lote; fica de fora do lote")


def _lotes_concluidos(api: Api, ignorar_id: int | None, ultimos: int = 6) -> list[dict]:
    return sorted((r for r in api.rodadas(status="completed") if r["id"] != ignorar_id
                   and _titulo(r).startswith(PREFIXO_LOTE) and r.get("conclusion") not in IGNORADAS),
                  key=lambda r: r["created_at"], reverse=True)[:ultimos]


def _lotes_empilhados_verdes(api: Api, ignorar_id: int | None) -> list[dict]:
    return [r for r in _lotes_concluidos(api, ignorar_id)
            if r.get("conclusion") == "success" and ler_titulo_lote(_titulo(r))[1]]


def _membros_empilhados_esperando(api: Api, rodando: list[dict], ignorar_id: int | None) -> list[tuple[int, str]]:
    """Membros de lote empilhado verde cujo lote de baixo ainda roda: entram com ele, não vão a outro lote."""
    em_baixo = [m for r in rodando for m in ler_titulo_lote(_titulo(r))[0]]
    saida = []
    for r in _lotes_empilhados_verdes(api, ignorar_id):
        membros, base = ler_titulo_lote(_titulo(r))
        if any(b in em_baixo for b in base):
            saida += membros
    return saida


def pelo_topo(api: Api, membros: list[tuple[int, str]], fila: list[dict]) -> list[tuple[int, str]]:
    """Membros de um lote verde a mesclar: de uma pilha inteira no lote, só o topo (11/12/2026). O topo contém os de
    baixo; `_mesclar` muda a base dele para a main, mescla e fecha os de baixo. Mesclando um a um, o squash do de baixo
    deixava o de cima em conflito com a main (o lote das 21h53: #1417, #1444, #1445 e #1453 deram 405 depois do #1412 e
    do #1432 entrarem, com a árvore do lote verde)."""
    por_n = {p["number"]: p for p in fila}
    por_ref = {por_n[n]["head"]["ref"]: n for n, _ in membros if n in por_n}
    cobertos = set()
    for n, _ in membros:
        if n not in por_n:
            continue
        baixo = por_ref.get(por_n[n]["base"]["ref"])
        # só se o de cima contém mesmo o de baixo (de baixo que recebeu commit depois vai um a um, como antes)
        if baixo is not None and api.contem(por_n[n]["head"]["sha"], por_n[baixo]["head"]["sha"]):
            cobertos.add(baixo)
    return [(n, s) for n, s in membros if n not in cobertos]


def _mesclar_empilhados_verdes(api: Api, fila: list[dict], ignorar_id: int | None, log: Relatorio,
                               verde_agora: list[tuple[int, str]] = ()) -> tuple[list[dict], bool]:
    """Lote empilhado verde cujo lote de baixo já está todo na main: mescla os membros (mesmo commit do lote).
    verde_agora = o lote deste job, que acabou de passar (a API ainda o mostra em andamento)."""
    abertos = {p["number"] for p in api.prs_abertos()}
    mesclou = False
    concluidos = _lotes_concluidos(api, ignorar_id)
    for r in _lotes_empilhados_verdes(api, ignorar_id):
        membros, base = ler_titulo_lote(_titulo(r))
        # só se o lote de baixo passou e entrou inteiro: a main tem então a árvore testada (de baixo vermelho, os de
        # cima voltam a um lote novo)
        baixo_verde = list(verde_agora) == base or any(
            ler_titulo_lote(_titulo(b))[0] == base and b.get("conclusion") == "success" for b in concluidos)
        if not baixo_verde or {n for n, _ in base} & abertos:
            continue
        for n, sha in pelo_topo(api, membros, fila):
            pr = next((p for p in fila if p["number"] == n), None)
            if pr and pr["head"]["sha"].startswith(sha) and _mesclar(api, pr, log, lentos=False):
                mesclou = True
                fila = [p for p in fila if p["number"] != n]
    if mesclou:
        _disparar_lentos(api, log)
    return fila, mesclou


def _esperar_novo_head(api: Api, numero: int, sha_antigo: str, tentativas: int = 30, pausa: float = 2.0) -> str:
    for _ in range(tentativas):
        sha = api.pr(numero)["head"]["sha"]
        if sha != sha_antigo:
            return sha
        time.sleep(pausa)
    return sha_antigo


def _mesclar(api: Api, pr: dict, log: Relatorio, lentos: bool = True) -> bool:
    n = pr["number"]
    try:
        abaixo: list[dict] = []
        if empilhado(pr):
            # empilhado: só depois que o de baixo entrou, ou se ele contém os de baixo ainda abertos (pilha mesclada
            # pelo topo); a base passa para a main (o ramo de baixo não é apagado)
            por_ref = {p["head"]["ref"]: p for p in api.prs_abertos()}
            ref = pr["base"]["ref"]
            while ref != "main" and ref in por_ref and por_ref[ref] not in abaixo:
                abaixo.append(por_ref[ref])
                ref = por_ref[ref]["base"]["ref"]
            if abaixo and not all(api.contem(pr["head"]["sha"], p["head"]["sha"]) for p in abaixo):
                log(f"#{n}: o PR de baixo ({pr['base']['ref']}) ainda não entrou na main; não mescla")
                return False
            api.mudar_base(n, "main")
            log(f"#{n}: base mudada para a main" + (" (leva a pilha de baixo)" if abaixo else " (o de baixo já entrou)"))
        api.mesclar(n, pr["head"]["sha"], pr["title"])
        for p in abaixo:
            try:
                api.fechar(p["number"], f"Fila de mesclagem: entrou na main pelo #{n}, que contém este PR inteiro "
                                        "(pilha mesclada pelo topo, testada no lote).")
                log(f"#{p['number']}: fechado, entrou pelo #{n}")
            except ErroApi as e:
                log(f"#{p['number']}: não fechado ({e}); já está na main pelo #{n}")
        # PR empilhado num dos de baixo fechados, fora deste lote (13/12/2026: o #1510 ficou 1 h 30 sobre o ramo do
        # #1503, fechado ao entrar pelo #1507; fechado sem merge, o _soltar_orfaos não o via): base passa para a main
        fechados = {p["head"]["ref"] for p in abaixo}
        for q in (api.prs_abertos() if fechados else []):
            if q["number"] != n and q["base"]["ref"] in fechados:
                try:
                    api.mudar_base(q["number"], "main")
                    log(f"#{q['number']}: o PR de baixo entrou pelo #{n}; base mudada para a main")
                except ErroApi as e:
                    log(f"#{q['number']}: base não mudada ({e})")
    except ErroApi as e:
        log(f"#{n}: não mesclou ({e}); fica na fila")
        return False
    log(f"#{n}: MESCLADO na main")
    if lentos:
        _disparar_lentos(api, log)
    return True


def _so_os_abertos(api: Api, fila: list[dict]) -> list[dict]:
    """A fila depois de mesclar: sem os PRs de baixo fechados pelo topo e com a base nova dos que mudaram (13/12/2026:
    o #1503, fechado ao entrar pelo #1507, ainda foi ao um a um e levou `fila-conflito` já fechado)."""
    atuais = {p["number"]: p for p in api.prs_abertos()}
    return [atuais[p["number"]] for p in fila if p["number"] in atuais]


def _disparar_lentos(api: Api, log: Relatorio) -> None:
    try:
        api.disparar("main", {"escopo": "lentos"})
        log("main: CI dos lentos e seriais disparado")
    except ErroApi as e:
        log(f"main: CI dos lentos não disparado ({e})")
    try:
        api.disparar_nucleo("main")
        log("main: núcleo Rust conferido (publica a roda do Windows se nucleo/ mudou)")
    except ErroApi as e:
        log(f"main: núcleo Rust não disparado ({e})")


def avancar(api: Api, verde: tuple[int, str] | None = None, rodada_atual: int | None = None,
            log: Relatorio | None = None, pausa: float = 2.0,
            lote_verde: list[tuple[int, str]] | None = None,
            lote_vermelho: list[tuple[int, str]] | None = None,
            falhas_do_lote: list[str] | None = None,
            pre_vermelho: tuple[int, str] | None = None,
            lote_base: list[tuple[int, str]] | None = None) -> Relatorio:
    """Anda a fila um passo: mescla o que pode e completa a vez (main trazida + CI disparado) até N PRs."""
    log = log or Relatorio()
    fila = na_fila(_soltar_orfaos(api, api.prs_abertos(), log))
    if not fila:
        log("fila vazia")
        return log
    main = api.sha_main()

    # 1) o PR deste job acabou de passar: mescla já se o ramo contém a main
    if verde:
        numero, sha = verde
        pr = next((p for p in fila if p["number"] == numero), None)
        if pr and pr["head"]["sha"] == sha and pode_mesclar(api, main, pr, api.atras_da_main(main, sha)):
            if _mesclar(api, pr, log):
                fila = [p for p in fila if p["number"] != numero]
                main = api.sha_main()

    # 1b) o lote deste job passou: mescla os membros, na ordem, cada um com o commit que entrou no lote. Lote empilhado
    #     espera o de baixo entrar (a árvore testada tinha os dois); quem mescla os dois é a fila do lote de baixo (1c)
    abertos = {p["number"] for p in api.prs_abertos()}
    if lote_verde and lote_base and {n for n, _ in lote_base} & abertos:
        log(f"lote verde empilhado; espera o lote de baixo ({texto_do_lote(lote_base)}) entrar na main")
        lote_verde = None
    if lote_verde:
        mesclados = 0
        topos = pelo_topo(api, lote_verde, fila)
        topo_falhou = False
        for n, sha in topos:
            pr = next((p for p in fila if p["number"] == n), None)
            if not pr or not pr["head"]["sha"].startswith(sha):
                log(f"#{n}: mudou depois de entrar no lote (ou saiu da fila); não mescla por este lote")
                continue
            if _mesclar(api, pr, log, lentos=False):
                mesclados += 1
                fila = [p for p in fila if p["number"] != n]
            else:
                topo_falhou = True
        # 26/12/2026: o topo escolhido (#2421, que continha o #2440) deu 405 porque a main andou durante o lote e ele
        # passou a conflitar com ela; o #2440, limpo com a main e verde no mesmo lote, ficou de fora e o lote verde se
        # perdeu. Topo que não mescla: os de baixo que ele cobria (base main, mesmo commit do lote) entram um a um.
        if topo_falhou:
            ja = {n for n, _ in topos}
            atuais = {p["number"]: p for p in api.prs_abertos()}
            for n, sha in lote_verde:
                pr = atuais.get(n)
                if n in ja or not pr or empilhado(pr) or not pr["head"]["sha"].startswith(sha):
                    continue
                log(f"#{n}: o topo que o cobria não mesclou; entra sozinho com o commit do lote")
                if _mesclar(api, pr, log, lentos=False):
                    mesclados += 1
                    fila = [p for p in fila if p["number"] != n]
        if mesclados:
            _disparar_lentos(api, log)
            main = api.sha_main()
            fila = _so_os_abertos(api, fila)

    # 1c) lote empilhado que passou enquanto o de baixo rodava: entra assim que o de baixo inteiro estiver na main
    if lote_ligado():
        fila, mesclou = _mesclar_empilhados_verdes(api, fila, rodada_atual, log, verde_agora=lote_verde or [])
        if mesclou:
            main = api.sha_main()
            fila = _so_os_abertos(api, fila)

    # 2) antes de a fila estar na main (CI do próprio PR que a cria), não mexe nos outros ramos: trazer para eles uma
    #    main sem a fila não deixaria disparar o CI da vez
    if not api.tem_arquivo(main, "tools/ci/fila.py"):
        log("a main ainda não tem a fila; só o PR deste job pode ser mesclado")
        return log

    # 3) lote: os PRs que precisam de uma rodada nova vão juntos, numa rodada só. Seguem um a um (passo 4) só os de
    #    um lote vermelho (achar o culpado) e os que deram conflito ao entrar no lote (a fila rotula o conflito).
    um_a_um: set[int] | None = None                       # None = todos (lote desligado ou com menos de 2)
    if lote_ligado():
        # uma fila por vez monta lote (10/12/2026): duas filas de PRs quase juntas (23h28 UTC) moveram o fila/lote2 ao
        # mesmo tempo e dispararam dois lotes empilhados com o #1274 nos dois; o título de um podia não bater com a
        # árvore testada. Quem não pega a trava para: a outra fila lê a mesma fila inteira.
        # quem não pega a trava espera um pouco e tenta de novo (11/12/2026): parando na hora, o #1317 ficou fora do
        # lote quando a outra fila o tinha visto ainda no pré-teste
        travou = None
        for tentativa in range(TRAVA_TENTATIVAS):
            try:
                travou = api.travar(RAMO_TRAVA, TRAVA_VALIDADE_S)
            except ErroApi as e:
                log(f"trava da fila indisponível ({e}); segue sem ela")
                travou = None
                break
            if travou:
                break
            if tentativa + 1 < TRAVA_TENTATIVAS:
                time.sleep(15 * pausa)
        if travou is False:
            log("outra fila está montando o lote agora; esta para aqui")
            return log
        try:
            um_a_um = _passo_do_lote(api, fila, main, rodada_atual, log, lote_vermelho, falhas_do_lote, pre_vermelho,
                                     pausa, lote_base)
        finally:
            if travou:
                try:
                    api.destravar(RAMO_TRAVA)
                except ErroApi as e:
                    log(f"trava da fila não foi solta ({e}); vence em {TRAVA_VALIDADE_S // 60:.0f} min")
        main = api.sha_main()

    # 4) um a um: no máximo N PRs na vez ao mesmo tempo
    return _um_a_um(api, fila, main, um_a_um, verde, rodada_atual, log, pausa)


def _passo_do_lote(api: Api, fila: list[dict], main: str, rodada_atual: int | None, log: Relatorio,
                   lote_vermelho, falhas_do_lote, pre_vermelho, pausa: float,
                   lote_base: list[tuple[int, str]] | None = None) -> set[int]:
    """Passo 3 da fila (lote): devolve os PRs que seguem um a um."""
    rodando = lotes_em_curso(api, rodada_atual)
    # o lote que acabou de falhar é a própria rodada (ainda em curso quando a fila roda): vem por --lote-vermelho;
    # sem isso os mesmos commits voltavam ao lote seguinte e o lote falhava de novo (28/11/2026)
    vermelhos: dict[tuple[int, str], dict | None] = dict(membros_vermelhos(api, rodada_atual))
    if lote_vermelho and lote_base and lote_de_baixo_nao_verde(api, lote_base, rodada_atual):
        log("lote empilhado vermelho com o lote de baixo vermelho ou rodando; os membros voltam ao próximo lote")
    else:
        vermelhos.update({m: None for m in (lote_vermelho or [])})
    # membros de lote em curso, e de lote empilhado verde à espera do de baixo, não entram em outro lote
    ocupados = [m for r in rodando for m in ler_titulo_lote(_titulo(r))[0]]
    ocupados += _membros_empilhados_esperando(api, rodando, rodada_atual)
    um_a_um, esperando = set(), set()
    for pr in fila:
        n, sha = pr["number"], pr["head"]["sha"]
        if _no_lote(ocupados, n, sha):
            esperando.add(n)
            continue
        chave = next((m for m in vermelhos if m[0] == n and sha.startswith(m[1])), None)
        if chave is None:
            continue
        rodada_vermelha = vermelhos[chave]
        situacao = situacao_das_falhas(api, n, sha, rodada_vermelha)
        if rodada_vermelha is None:
            # rodada deste lote: quem ainda não foi inocentado roda só as falhas; quem já foi, um a um
            ja_inocente = any(r.get("conclusion") == "success" for r in _rodadas_das_falhas(api, n, sha))
            if falhas_do_lote and not ja_inocente and disparar_falhas(api, main, pr, falhas_do_lote, log):
                esperando.add(n)
            else:
                um_a_um.add(n)
        elif situacao == "rodando":
            esperando.add(n)
        elif situacao == "um_a_um":
            um_a_um.add(n)
        else:
            log(f"#{n}: os testes que falharam no lote passam com a main e só ele; volta ao próximo lote")
    candidatos, aguardam_pre = [], []
    for pr in fila:
        n, sha = pr["number"], pr["head"]["sha"]
        if n in um_a_um or n in esperando:
            continue
        # empilhado: vai no mesmo lote que o PR de baixo (este vem antes na fila) ou por cima do lote em que ele está
        pai = _pai(pr, fila)
        if pai is not None and pai["number"] not in esperando and pai not in candidatos:
            log(f"#{n}: empilhado sobre o #{pai['number']}; vai no lote junto com ele")
            continue
        estado = estado_do_ci(_rodadas_do_pr(api, sha), ignorar_id=rodada_atual)
        if estado == "rodando":
            continue
        atras = api.atras_da_main(main, sha)
        if estado == "verde" and not empilhado(pr) and pode_mesclar(api, main, pr, atras):
            if _mesclar(api, pr, log):
                main = api.sha_main()
            continue
        if estado == "vermelho" and atras == 0:
            continue
        pre = "vermelho" if pre_vermelho == (n, sha) else pre_teste(api, sha, rodada_atual)
        if pre == "rodando":
            log(f"#{n}: pré-teste (testes afetados com a main) rodando; espera")
            aguardam_pre.append(n)
            continue
        if pre == "vermelho":
            log(f"#{n}: pré-teste vermelho (testes afetados com a main); fora do lote até a correção")
            continue
        candidatos.append(pr)
    # conferir de novo: o laço acima leva minutos (CI de cada PR, mesclagens) e outra fila pode ter disparado um
    # lote nesse meio tempo; sem isso o mesmo lote rodava duas vezes e segurava a fila (29/11/2026)
    agora = lotes_em_curso(api, rodada_atual)
    if rodando or agora:
        baixo = (agora or rodando)[-1]
        ja_ocupados = [m for r in agora for m in ler_titulo_lote(_titulo(r))[0]]
        candidatos = [pr for pr in candidatos if not _no_lote(ja_ocupados, pr["number"], pr["head"]["sha"])]
        # CI hospedado: um lote por cima do que roda (no máximo dois juntos, o de baixo sem lote embaixo dele)
        if (hospedado() and len(agora or rodando) == 1 and not ler_titulo_lote(_titulo(baixo))[1]
                and baixo.get("head_sha") and len(candidatos) >= LOTE_MINIMO):
            base = ler_titulo_lote(_titulo(baixo))[0]
            refs_baixo = {p["head"]["ref"] for p in fila if _no_lote(base, p["number"], p["head"]["sha"])}
            membros = montar_lote_empilhado(api, baixo, candidatos, log, refs_baixo)
            if len(membros) >= LOTE_MINIMO:
                api.disparar(RAMO_LOTE_EMPILHADO, {"escopo": "pr", "lote": texto_do_lote(membros),
                                                  "base": texto_do_lote(base)})
                _esperar_lote_aparecer(api, rodada_atual, len(agora or rodando), pausa)
                log(f"lote empilhado com {len(membros)} PRs disparado: {texto_do_lote(membros)} sobre "
                    f"{texto_do_lote(base)}")
            else:
                log("lote empilhado com menos de 2 PRs; esperam o próximo lote")
        else:
            log("lote em curso; os prontos esperam o próximo lote")
    elif len(candidatos) >= LOTE_MINIMO:
        membros = montar_lote(api, main, candidatos, log)
        dentro = {n for n, _ in membros}
        um_a_um |= {pr["number"] for pr in candidatos if pr["number"] not in dentro}
        if len(membros) >= LOTE_MINIMO:
            api.disparar(RAMO_LOTE, {"escopo": "pr", "lote": texto_do_lote(membros)})
            _esperar_lote_aparecer(api, rodada_atual, 0, pausa)
            log(f"lote com {len(membros)} PRs disparado: {texto_do_lote(membros)}")
        else:
            um_a_um |= dentro
            log("lote com menos de 2 PRs; seguem um a um")
    elif candidatos and aguardam_pre:
        # sempre que possível, em lote (Eng. Rodrigo, 10/12/2026): um pronto sozinho espera o pré-teste dos outros, em
        # vez de ir um a um e ocupar a vez; a fila do PR seguinte (ao fim do pré-teste dele) monta o lote
        log(f"{texto_do_lote([(p['number'], p['head']['sha']) for p in candidatos])}: espera o pré-teste de "
            f"{', '.join(f'#{n}' for n in aguardam_pre)} para ir em lote")
    else:
        um_a_um |= {pr["number"] for pr in candidatos}
    return um_a_um


def _esperar_lote_aparecer(api: Api, rodada_atual: int | None, antes: int, pausa: float, tentativas: int = 15) -> None:
    """Segura a trava até o lote disparado aparecer na API (leva segundos): senão a fila seguinte não o vê e monta
    outro com os mesmos PRs."""
    for _ in range(tentativas):
        if len(lotes_em_curso(api, rodada_atual)) > antes:
            return
        time.sleep(pausa)


def _um_a_um(api: Api, fila: list[dict], main: str, um_a_um: set[int] | None, verde, rodada_atual: int | None,
            log: Relatorio, pausa: float) -> Relatorio:
    """Passo 4 da fila: no máximo N PRs na vez ao mesmo tempo (um_a_um None = todos, lote desligado)."""
    vagas = na_vez_ao_mesmo_tempo() - rodadas_da_fila_em_curso(api, rodada_atual)
    if vagas <= 0:
        log("a vez da fila está cheia; espera")
        return log

    for pr in fila:
        n, sha = pr["number"], pr["head"]["sha"]
        if um_a_um is not None and n not in um_a_um:
            continue
        if empilhado(pr):
            continue                                   # empilhado só vai em lote, junto com o PR de baixo
        estado = estado_do_ci(_rodadas_do_pr(api, sha), ignorar_id=rodada_atual)
        if verde and verde == (n, sha):
            estado = "verde"
        if estado == "rodando":
            log(f"#{n}: CI em andamento; segue para o próximo")
            continue
        if estado == "vermelho":
            ultima = ultima_concluida(_rodadas_do_pr(api, sha), rodada_atual)
            if ultima and queda_de_runner(api, ultima):
                if ultima.get("run_attempt", 1) < MAX_TENTATIVAS:
                    try:
                        api.refazer(ultima["id"])
                        log(f"#{n}: CI caiu com o runner (nenhum passo de teste falhou); refeito uma vez")
                    except ErroApi as e:
                        log(f"#{n}: CI caiu com o runner e não foi refeito ({e})")
                    continue
                log(f"#{n}: CI caiu com o runner de novo; fica para a frente olhar")
        atras = api.atras_da_main(main, sha)
        if estado == "vermelho" and atras == 0:
            log(f"#{n}: CI vermelho com a main atual; espera a correção da frente")
            continue
        if estado == "verde" and pode_mesclar(api, main, pr, atras):
            if _mesclar(api, pr, log):
                main = api.sha_main()
            continue
        # verde ou vermelho mas atrás da main (a falha pode ter vindo de uma main quebrada, como em 27/11), ou sem
        # CI: traz a main e testa (esta é a vez da fila)
        if atras:
            try:
                api.atualizar_ramo(n, sha)
            except ErroApi as e:
                if e.status == 403:
                    # ramo que muda .github/workflows: o token da fila não pode trazer a main (403 «without workflows
                    # permission», #1464, 12/12/2026); antes o erro derrubava a fila e os PRs seguintes da vez nem eram
                    # olhados (conflitos sem rótulo). A frente traz a main com push próprio.
                    log(f"#{n}: a fila não pode trazer a main (o ramo muda um workflow); a frente traz a main")
                    continue
                if e.status == 422:
                    # 422 também vem quando o ramo mudou entre a leitura e o update-branch (expected_head_sha antigo):
                    # em 24/12/2026 a fila trouxe a main para o #2135 e a volta seguinte, com o head velho, pôs
                    # `fila-conflito` sem conflito. Só é conflito se o head é o mesmo e o GitHub não diz que mescla.
                    atual = api.pr(n)
                    if atual["head"]["sha"] != sha:
                        log(f"#{n}: o ramo mudou enquanto a fila trazia a main ({sha[:7]} -> "
                            f"{atual['head']['sha'][:7]}); fica para a próxima volta")
                        continue
                    if atual.get("mergeable") is True:
                        log(f"#{n}: update-branch recusado (422), mas o GitHub diz que mescla; fica para a próxima volta")
                        continue
                    api.rotular(n, ROTULO_CONFLITO)
                    api.comentar(n, "Fila de mesclagem: a main não entra neste ramo sem conflito. Resolva o conflito "
                                    f"(mesclar a main no ramo), tire o rótulo `{ROTULO_CONFLITO}` e o PR volta à fila.")
                    log(f"#{n}: conflito com a main; rótulo {ROTULO_CONFLITO}")
                    continue
                raise
            novo = _esperar_novo_head(api, n, sha, pausa=pausa)
            log(f"#{n}: main trazida para o ramo ({sha[:7]} -> {novo[:7]})")
        try:
            api.disparar(pr["head"]["ref"], {"escopo": "pr", "pr": str(n)})
        except ErroApi as e:
            # ramo com um testes.yml anterior à fila (sem as entradas): o próximo push dele roda o CI normal
            log(f"#{n}: CI não disparado ({e}); segue para o próximo")
            continue
        log(f"#{n}: na vez da fila; CI disparado")
        vagas -= 1
        if vagas == 0:
            return log
    log("sem mais PR para pôr na vez")
    return log


def main(argv: list[str] | None = None) -> int:
    # o console do runner no Windows é cp1252: texto fora dele derrubava o passo antes de disparar o CI (27/11)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--verde", nargs=2, metavar=("PR", "SHA"))
    p.add_argument("--lote", default="", help="membros do lote que acabou de passar: #N@sha,#M@sha")
    p.add_argument("--lote-vermelho", default="", help="membros do lote que acabou de falhar: #N@sha,#M@sha")
    p.add_argument("--falhas", default="", help="JUnit do pytest do lote vermelho (arquivos que falharam)")
    p.add_argument("--pre-vermelho", nargs=2, metavar=("PR", "SHA"), help="pré-teste deste job vermelho")
    p.add_argument("--lote-base", default="", help="lote de baixo de um lote empilhado: #N@sha,...")
    a = p.parse_args(argv)
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GITHUB_TOKEN e GITHUB_REPOSITORY são obrigatórios", file=sys.stderr)
        return 2
    rodada = int(os.environ["GITHUB_RUN_ID"]) if os.environ.get("GITHUB_RUN_ID") else None
    verde = (int(a.verde[0]), a.verde[1]) if a.verde and a.verde[0] else None
    lote_vermelho = ler_lote(a.lote_vermelho)
    falhas = None
    # passo serial vermelho: as falhas dele não estão no JUnit; sem a lista inteira, um a um
    if lote_vermelho and a.falhas and os.environ.get("SERIAL_FALHOU", "") not in ("1", "true"):
        falhas = arquivos_que_falharam(a.falhas)
        print(f"falhas do lote: {falhas if falhas is not None else 'sem lista (um a um)'}", flush=True)
    avancar(Api(token, repo), verde=verde, rodada_atual=rodada, lote_verde=ler_lote(a.lote),
            lote_vermelho=lote_vermelho, falhas_do_lote=falhas,
            pre_vermelho=(int(a.pre_vermelho[0]), a.pre_vermelho[1]) if a.pre_vermelho and a.pre_vermelho[0] else None,
            lote_base=ler_lote(a.lote_base))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
